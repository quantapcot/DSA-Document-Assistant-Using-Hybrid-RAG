from typing import Annotated

from fastapi import Depends, Header, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt

from .audit import audit
from .errors import auth_error, invalid_access
from .models import Role
from .service import AuthService, Principal

ACCOUNT_BEARER = HTTPBearer(
    auto_error=False, scheme_name="AccountBearer", bearerFormat="JWT",
    description="Account access JWT from login/refresh. Study Session tokens use a separate scheme.",
)


def get_auth_service(request: Request) -> AuthService:
    service = getattr(request.app.state, "auth_service", None)
    if service is None:
        raise auth_error(503, "auth_unavailable", "Authentication is unavailable.")
    return service


Auth = Annotated[AuthService, Depends(get_auth_service)]


def get_current_user(
    request: Request,
    service: Auth,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(ACCOUNT_BEARER)],
) -> Principal:
    if credentials is None or len(request.headers.getlist("Authorization")) != 1:
        raise invalid_access()
    try:
        identity = service.access.decode(credentials.credentials)
    except (jwt.InvalidTokenError, TypeError, ValueError, OverflowError):
        raise invalid_access() from None
    return service.principal(identity)


def require_role(*allowed: Role):
    def authorize(principal: Annotated[Principal, Depends(get_current_user)]) -> Principal:
        if principal.user.role not in allowed:
            audit("role_denied", user_id=principal.identity.user_id, session_id=principal.identity.session_id)
            raise auth_error(403, "forbidden", "This account does not have permission.")
        return principal

    return authorize


def require_cookie_origin(
    request: Request,
    service: Auth,
    origin: Annotated[str | None, Header(description="Exact trusted browser origin.")] = None,
    csrf: Annotated[str | None, Header(alias="X-CSRF-Protection", description="Send the value 1.")] = None,
) -> None:
    # Non-simple header forces a browser cross-origin preflight; Origin validation also covers same-site requests.
    if (
        origin not in service.settings.origins
        or csrf != "1"
        or len(request.headers.getlist("Origin")) != 1
        or len(request.headers.getlist("X-CSRF-Protection")) != 1
    ):
        audit("csrf_denied")
        raise auth_error(403, "csrf_failed", "A trusted Origin and CSRF header are required.")
