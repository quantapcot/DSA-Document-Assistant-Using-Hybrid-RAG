from datetime import UTC, datetime
import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.auth.dependencies import Auth, require_cookie_origin, require_role
from app.auth.errors import auth_error
from app.auth.models import Purpose, Role
from app.auth.schemas import (
    AcceptedResponse, ChangePasswordInput, EmailInput, ErrorResponse, LoginInput, RegisterInput,
    ResetPasswordInput, TokenResponse, UserResponse, VerifyEmailInput,
)
from app.auth.service import AuthService, IssuedTokens, Principal

logger = logging.getLogger("app.auth.api")
_AUTH_PATH = "/api/auth"
_COOKIE = "dsa_refresh"
_MAX_BODY_BYTES = 8192
_ACCEPTED = AcceptedResponse(message="If the request can be processed, you will receive an email.")
_COOKIE_DEPENDENCY = [Depends(require_cookie_origin)]
_COOKIE_DESCRIPTION = "Requires a trusted Origin and X-CSRF-Protection: 1."


class AuthRoute(APIRoute):
    def get_route_handler(self):
        route = super().get_route_handler()

        async def handle(request: Request) -> Response:
            size = 0

            async def receive():
                nonlocal size
                message = await request.receive()
                size += len(message.get("body", b""))
                if size > _MAX_BODY_BYTES:
                    raise auth_error(413, "request_too_large", "Authentication request is too large.")
                return message

            try:
                response = await route(Request(request.scope, receive=receive))
            except RequestValidationError:
                # FastAPI's default error can include submitted passwords, tokens or raw invalid JSON.
                response = _error(auth_error(422, "invalid_input", "Authentication request is invalid."))
            except HTTPException as error:
                if not isinstance(error.detail, dict):
                    error = auth_error(error.status_code, "invalid_input", "Authentication request is invalid.")
                response = _error(error)
            except SQLAlchemyError as error:
                logger.error("auth_database_error type=%s", type(error).__name__)
                response = _error(auth_error(503, "auth_unavailable", "Authentication is unavailable."))
            response.headers["Cache-Control"] = "no-store"
            return response

        return handle


def _error(error: HTTPException) -> JSONResponse:
    return JSONResponse({"detail": error.detail}, status_code=error.status_code, headers=error.headers)


def _errors(statuses: dict[int, str]) -> dict:
    return {status: {"model": ErrorResponse, "description": description} for status, description in statuses.items()}


_BODY_ERRORS = _errors({422: "invalid_input", 413: "request_too_large"})
_LIMIT = _errors({429: "rate_limited (Retry-After gives the remaining seconds)"})
_ORIGIN = _errors({403: "csrf_failed"})
_COOKIE_HEADER = {"Set-Cookie": {"description": "Host-only HttpOnly refresh cookie", "schema": {"type": "string"}}}
_ROLE_USER = Annotated[Principal, Depends(require_role(Role.USER, Role.ADMIN))]
_REFRESH = Annotated[str | None, Cookie(alias=_COOKIE, description="HttpOnly refresh cookie from login or refresh.")]

router = APIRouter(
    prefix=_AUTH_PATH, tags=["Account Authentication"], route_class=AuthRoute,
    responses=_errors({503: "auth_unavailable"}),
)


def _limit(service: AuthService, request: Request, action: str, email: str | None = None) -> None:
    # request.client only respects proxy forwarding configured as trusted by the ASGI server.
    service.limiter.check(action, request.client.host if request.client else "unknown", email)


def _cookie_options(service: AuthService) -> dict:
    return {
        "httponly": True,
        "secure": service.settings.AUTH_COOKIE_SECURE,
        "samesite": service.settings.AUTH_COOKIE_SAMESITE,
        "path": _AUTH_PATH,
    }


def _set_refresh(response: Response, issued: IssuedTokens, service: AuthService) -> TokenResponse:
    remaining = max(0, int((issued.expires_at - datetime.now(UTC)).total_seconds()))
    response.set_cookie(_COOKIE, issued.refresh_token, max_age=remaining, **_cookie_options(service))
    return issued.response


def _clear_refresh(response: Response, service: AuthService) -> None:
    response.delete_cookie(_COOKIE, **_cookie_options(service))


@router.post("/register", status_code=202, response_model=AcceptedResponse, responses=_BODY_ERRORS | _LIMIT)
def register(body: RegisterInput, request: Request, background: BackgroundTasks, service: Auth):
    """Request a new unverified account. The same response covers existing email addresses."""
    _limit(service, request, "register", body.email)
    mail = service.register(body.email, body.password.get_secret_value())
    if mail:
        background.add_task(service.mailer.deliver, mail)
    return _ACCEPTED


@router.post(
    "/verify-email", status_code=204, responses=_BODY_ERRORS | _LIMIT | _errors({400: "invalid_email_token"}),
)
def verify_email(body: VerifyEmailInput, request: Request, service: Auth):
    """Activate the account with the emailed token and the account password."""
    _limit(service, request, "verify")
    service.verify_email(body.token, body.password.get_secret_value())


@router.post(
    "/resend-verification", status_code=202, response_model=AcceptedResponse, responses=_BODY_ERRORS | _LIMIT,
)
def resend_verification(body: EmailInput, request: Request, background: BackgroundTasks, service: Auth):
    """Request another verification link for a pending account."""
    _limit(service, request, "resend", body.email)
    mail = service.request_email(body.email, Purpose.VERIFY)
    if mail:
        background.add_task(service.mailer.deliver, mail)
    return _ACCEPTED


@router.post(
    "/login", response_model=TokenResponse, dependencies=_COOKIE_DEPENDENCY,
    responses=_BODY_ERRORS | _LIMIT | _ORIGIN | _errors({401: "invalid_credentials"}) | {200: {"headers": _COOKIE_HEADER}},
    description=f"Sign in with verified account credentials. {_COOKIE_DESCRIPTION}",
)
def login(body: LoginInput, request: Request, response: Response, service: Auth):
    _limit(service, request, "login", body.email)
    return _set_refresh(response, service.login(body.email, body.password.get_secret_value()), service)


@router.post(
    "/refresh", response_model=TokenResponse, dependencies=_COOKIE_DEPENDENCY,
    responses=_LIMIT | _ORIGIN | _errors({401: "invalid_refresh_token"}) | {200: {"headers": _COOKIE_HEADER}},
    description=f"Rotate the refresh cookie and issue a new access token. {_COOKIE_DESCRIPTION}",
)
def refresh(request: Request, response: Response, service: Auth, token: _REFRESH = None):
    _limit(service, request, "refresh")
    issued = service.refresh(token)
    if issued is None:
        error = _error(auth_error(401, "invalid_refresh_token", "Refresh session is invalid or expired."))
        _clear_refresh(error, service)
        return error
    return _set_refresh(response, issued, service)


@router.post(
    "/logout", status_code=204, dependencies=_COOKIE_DEPENDENCY,
    responses=_ORIGIN | {204: {"headers": _COOKIE_HEADER}},
    description=f"Revoke the session identified by the refresh cookie and clear it. {_COOKIE_DESCRIPTION}",
)
def logout(response: Response, service: Auth, token: _REFRESH = None):
    service.logout(token)
    _clear_refresh(response, service)


@router.post(
    "/logout-all", status_code=204, dependencies=_COOKIE_DEPENDENCY,
    responses=_errors({401: "invalid_access_token", 403: "csrf_failed or forbidden"}) | {204: {"headers": _COOKIE_HEADER}},
    description=f"Revoke all sessions belonging to the account authenticated by JWT. {_COOKIE_DESCRIPTION}",
)
def logout_all(response: Response, service: Auth, principal: _ROLE_USER):
    service.logout_all(principal.identity)
    _clear_refresh(response, service)


@router.get("/me", response_model=UserResponse, responses=_errors({401: "invalid_access_token", 403: "forbidden"}))
def me(principal: _ROLE_USER):
    """Read the verified account profile using an account access JWT."""
    return principal.user


@router.post("/forgot-password", status_code=202, response_model=AcceptedResponse, responses=_BODY_ERRORS | _LIMIT)
def forgot_password(body: EmailInput, request: Request, background: BackgroundTasks, service: Auth):
    """Request a reset link. A response can be returned even if the address cannot receive a link."""
    _limit(service, request, "forgot", body.email)
    mail = service.request_email(body.email, Purpose.RESET)
    if mail:
        background.add_task(service.mailer.deliver, mail)
    return _ACCEPTED


@router.post(
    "/reset-password", status_code=204, responses=_BODY_ERRORS | _LIMIT | _errors({400: "invalid_email_token"}),
)
def reset_password(body: ResetPasswordInput, request: Request, service: Auth):
    """Consume the emailed reset token, replace the password and revoke all account sessions."""
    _limit(service, request, "reset")
    service.reset_password(body.token, body.new_password.get_secret_value())


@router.post(
    "/change-password", status_code=204, dependencies=_COOKIE_DEPENDENCY,
    responses=_BODY_ERRORS | _LIMIT | _errors({
        400: "invalid_current_password", 401: "invalid_access_token", 403: "csrf_failed or forbidden",
    }) | {204: {"headers": _COOKIE_HEADER}},
    description=f"Change the password using the account JWT and current password. {_COOKIE_DESCRIPTION}",
)
def change_password(
    body: ChangePasswordInput, request: Request, response: Response, service: Auth, principal: _ROLE_USER,
):
    _limit(service, request, "change")
    service.change_password(principal.identity, body.current_password.get_secret_value(), body.new_password.get_secret_value())
    _clear_refresh(response, service)
