from fastapi import HTTPException


def auth_error(
    status: int, code: str, message: str, *, headers: dict[str, str] | None = None,
) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message}, headers=headers)


def invalid_access() -> HTTPException:
    return auth_error(
        401, "invalid_access_token", "A valid account access token is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def invalid_email_token() -> HTTPException:
    return auth_error(400, "invalid_email_token", "Email token is invalid or expired.")
