from datetime import UTC, datetime, timedelta
from email import policy
from email.parser import BytesParser
import logging
import re
from typing import Annotated

from fastapi import Depends
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select, update

from app.auth.application import create_auth_app
from app.auth.cli import set_account_lock
from app.auth.dependencies import require_role
from app.auth.models import AccountSession, EmailToken, Role
from app.auth.service import Principal

EMAIL = "student@example.com"
PASSWORD = "correct horse battery staple"
NEW_PASSWORD = "new saltwater horse battery"
COOKIE_HEADERS = {"Origin": "http://127.0.0.1:5173", "X-CSRF-Protection": "1"}
API_URL = "https://api.example.com"
PREFIX = "/api/auth"


@pytest.fixture
def api(api_settings):
    app = create_auth_app(api_settings)

    @app.get("/test/admin")
    def admin(principal: Annotated[Principal, Depends(require_role(Role.ADMIN))]):
        return {"role": principal.user.role}

    @app.get("/test/default-deny")
    def default_deny(principal: Annotated[Principal, Depends(require_role())]):
        return {"role": principal.user.role}

    with TestClient(app, base_url=API_URL) as client:
        yield client


def _email_token(smtp_capture, purpose, recipient=EMAIL):
    recipients, contents = smtp_capture[1].get(timeout=3)
    message = BytesParser(policy=policy.default).parsebytes(contents)
    assert recipients == [recipient]
    assert message["From"] == "dsa@example.com"
    link = re.search(
        rf"http://127\.0\.0\.1:5173/{purpose}#token=([A-Za-z0-9_-]{{43}})",
        message.get_body(preferencelist=("plain",)).get_content(),
    )
    assert link
    return link[1]


def _register(api, email=EMAIL):
    return api.post(f"{PREFIX}/register", json={"email": email, "password": PASSWORD})


def _verify(api, token, password=PASSWORD):
    return api.post(f"{PREFIX}/verify-email", json={"token": token, "password": password})


def _login(api, email=EMAIL, password=PASSWORD, **kwargs):
    return api.post(f"{PREFIX}/login", json={"email": email, "password": password}, **kwargs)


def _activate(api, smtp_capture, email=EMAIL):
    assert _register(api, email).status_code == 202
    assert _verify(api, _email_token(smtp_capture, "verify-email", email)).status_code == 204


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _reject(response, status, code):
    assert response.status_code == status
    assert response.json()["detail"]["code"] == code


def test_register_resend_verify_login_me_and_rbac(api, smtp_capture):
    assert _register(api, " Student@EXAMPLE.COM ").status_code == 202
    original = _email_token(smtp_capture, "verify-email")
    duplicate = _register(api)
    unknown = api.post(f"{PREFIX}/resend-verification", json={"email": "unknown@example.com"})
    assert duplicate.status_code == unknown.status_code == 202
    assert duplicate.json() == unknown.json()
    assert smtp_capture[1].empty()
    pending = _login(api, headers=COOKIE_HEADERS)
    missing = _login(api, "unknown@example.com", headers=COOKIE_HEADERS)
    _reject(pending, 401, "invalid_credentials")
    assert pending.json() == missing.json()
    assert api.post(f"{PREFIX}/resend-verification", json={"email": EMAIL}).status_code == 202
    latest = _email_token(smtp_capture, "verify-email")
    _reject(_verify(api, latest, NEW_PASSWORD), 400, "invalid_email_token")
    assert _verify(api, latest).status_code == 204
    _reject(_verify(api, original), 400, "invalid_email_token")
    _reject(_verify(api, latest), 400, "invalid_email_token")
    signed_in = _login(api, headers=COOKIE_HEADERS)
    assert signed_in.status_code == 200
    cookie = signed_in.headers["set-cookie"].lower()
    assert all(flag in cookie for flag in ("httponly", "secure", "samesite=lax", "path=/api/auth"))
    assert "domain=" not in cookie
    assert api.cookies["dsa_refresh"] not in signed_in.text
    assert signed_in.headers["cache-control"] == "no-store"
    data = signed_in.json()
    assert data["expires_in"] == 900
    headers = _bearer(data["access_token"])
    assert api.get(f"{PREFIX}/me", headers=headers).json() == data["user"]
    assert data["user"]["role"] == "user"
    _reject(api.get("/test/admin", headers=headers), 403, "forbidden")
    _reject(api.get("/test/default-deny", headers=headers), 403, "forbidden")

    admin_email = "owner@example.com"
    service = api.app.state.auth_service
    assert service.bootstrap_admin(EMAIL, PASSWORD) is None
    challenge = service.bootstrap_admin(admin_email, PASSWORD)
    assert service.mailer.deliver(challenge)
    assert _verify(api, _email_token(smtp_capture, "verify-email", admin_email)).status_code == 204
    admin = _login(api, admin_email, headers=COOKIE_HEADERS).json()["access_token"]
    assert api.get("/test/admin", headers=_bearer(admin)).json() == {"role": "admin"}


def test_refresh_replay_logout_and_logout_all(api, smtp_capture, caplog):
    _activate(api, smtp_capture)
    signed_in = _login(api, headers=COOKIE_HEADERS)
    original = signed_in.cookies["dsa_refresh"]
    old_access = signed_in.json()["access_token"]
    rotated = api.post(f"{PREFIX}/refresh", headers=COOKIE_HEADERS)
    assert rotated.status_code == 200
    assert rotated.cookies["dsa_refresh"] != original
    access = rotated.json()["access_token"]
    with caplog.at_level(logging.INFO, logger="app.auth.audit"):
        replay = api.post(f"{PREFIX}/refresh", headers={**COOKIE_HEADERS, "Cookie": f"dsa_refresh={original}"})
    _reject(replay, 401, "invalid_refresh_token")
    assert "refresh_reuse_detected" in caplog.text
    assert original not in caplog.text
    for token in (old_access, access):
        _reject(api.get(f"{PREFIX}/me", headers=_bearer(token)), 401, "invalid_access_token")
    _reject(api.post(f"{PREFIX}/refresh", headers=COOKIE_HEADERS), 401, "invalid_refresh_token")

    sibling = _login(api, headers=COOKIE_HEADERS).json()["access_token"]
    current = _login(api, headers=COOKIE_HEADERS).json()["access_token"]
    logged_out = api.post(f"{PREFIX}/logout", headers=COOKIE_HEADERS)
    assert logged_out.status_code == 204
    assert "Max-Age=0" in logged_out.headers["set-cookie"]
    assert api.post(f"{PREFIX}/logout", headers=COOKIE_HEADERS).status_code == 204
    assert api.get(f"{PREFIX}/me", headers=_bearer(sibling)).status_code == 200
    _reject(api.get(f"{PREFIX}/me", headers=_bearer(current)), 401, "invalid_access_token")

    newest = _login(api, headers=COOKIE_HEADERS).json()["access_token"]
    assert api.post(f"{PREFIX}/logout-all", headers={**COOKIE_HEADERS, **_bearer(newest)}).status_code == 204
    for token in (sibling, newest):
        _reject(api.get(f"{PREFIX}/me", headers=_bearer(token)), 401, "invalid_access_token")


def test_forgot_reset_change_and_lock_revoke_sessions(api, smtp_capture):
    _activate(api, smtp_capture)
    original = _login(api, headers=COOKIE_HEADERS).json()["access_token"]
    sibling = _login(api, headers=COOKIE_HEADERS).json()["access_token"]
    missing = api.post(f"{PREFIX}/forgot-password", json={"email": "unknown@example.com"})
    requested = api.post(f"{PREFIX}/forgot-password", json={"email": EMAIL})
    assert missing.status_code == requested.status_code == 202
    assert missing.json() == requested.json()
    token = _email_token(smtp_capture, "reset-password")
    _reject(_verify(api, token), 400, "invalid_email_token")
    reset = {"token": token, "new_password": NEW_PASSWORD}
    assert api.post(f"{PREFIX}/reset-password", json=reset).status_code == 204
    _reject(api.post(f"{PREFIX}/reset-password", json=reset), 400, "invalid_email_token")
    for token in (original, sibling):
        _reject(api.get(f"{PREFIX}/me", headers=_bearer(token)), 401, "invalid_access_token")
    _reject(api.post(f"{PREFIX}/refresh", headers=COOKIE_HEADERS), 401, "invalid_refresh_token")
    _reject(_login(api, headers=COOKIE_HEADERS), 401, "invalid_credentials")

    current = _login(api, password=NEW_PASSWORD, headers=COOKIE_HEADERS).json()["access_token"]
    auth = {**COOKIE_HEADERS, **_bearer(current)}
    change = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    _reject(api.post(f"{PREFIX}/change-password", headers=auth, json=change), 400, "invalid_current_password")
    change = {"current_password": NEW_PASSWORD, "new_password": PASSWORD}
    assert api.post(f"{PREFIX}/change-password", headers=auth, json=change).status_code == 204
    _reject(api.get(f"{PREFIX}/me", headers=_bearer(current)), 401, "invalid_access_token")

    unlocked = _login(api, headers=COOKIE_HEADERS).json()["access_token"]
    sessions = api.app.state.auth_service.sessions
    assert set_account_lock(sessions, EMAIL, locked=True)
    _reject(api.get(f"{PREFIX}/me", headers=_bearer(unlocked)), 401, "invalid_access_token")
    _reject(api.post(f"{PREFIX}/refresh", headers=COOKIE_HEADERS), 401, "invalid_refresh_token")
    _reject(_login(api, headers=COOKIE_HEADERS), 401, "invalid_credentials")
    assert set_account_lock(sessions, EMAIL, locked=False)
    _reject(api.get(f"{PREFIX}/me", headers=_bearer(unlocked)), 401, "invalid_access_token")
    assert _login(api, headers=COOKIE_HEADERS).status_code == 200


def test_expired_challenges_and_sessions(api, smtp_capture):
    assert _register(api).status_code == 202
    token = _email_token(smtp_capture, "verify-email")
    sessions = api.app.state.auth_service.sessions
    with sessions.begin() as db:
        db.execute(update(EmailToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=2)))
    _reject(_verify(api, token), 400, "invalid_email_token")
    assert api.post(f"{PREFIX}/resend-verification", json={"email": EMAIL}).status_code == 202
    assert _verify(api, _email_token(smtp_capture, "verify-email")).status_code == 204
    assert api.post(f"{PREFIX}/forgot-password", json={"email": EMAIL}).status_code == 202
    reset = _email_token(smtp_capture, "reset-password")
    with sessions.begin() as db:
        db.execute(update(EmailToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=2)))
    _reject(api.post(f"{PREFIX}/reset-password", json={"token": reset, "new_password": NEW_PASSWORD}),
            400, "invalid_email_token")
    credentials = _login(api, headers=COOKIE_HEADERS).json()
    with sessions.begin() as db:
        session = db.scalar(select(AccountSession))
        session.expires_at = datetime.now(UTC) - timedelta(seconds=2)
    _reject(api.post(f"{PREFIX}/refresh", headers=COOKIE_HEADERS), 401, "invalid_refresh_token")
    _reject(api.get(f"{PREFIX}/me", headers=_bearer(credentials["access_token"])), 401, "invalid_access_token")


def test_auth_csrf_cors_and_redacted_validation(api, smtp_capture):
    injection = {"email": EMAIL, "password": "test-secret-sensitive", "role": "admin"}
    response = api.post(f"{PREFIX}/register", json=injection)
    _reject(response, 422, "invalid_input")
    assert injection["password"] not in response.text
    oversized = api.post(f"{PREFIX}/register", json={**injection, "password": "x" * 9000})
    _reject(oversized, 413, "request_too_large")
    _activate(api, smtp_capture)
    headers_to_deny = (
        {},
        {"Origin": COOKIE_HEADERS["Origin"]},
        {**COOKIE_HEADERS, "Origin": "http://malicious.example.com"},
    )
    for headers in headers_to_deny:
        _reject(_login(api, headers=headers), 403, "csrf_failed")
    access = _login(api, headers=COOKIE_HEADERS).json()["access_token"]
    for route in ("refresh", "logout", "logout-all"):
        for headers in headers_to_deny:
            _reject(api.post(f"{PREFIX}/{route}", headers={**headers, **_bearer(access)}), 403, "csrf_failed")
    _reject(api.post(f"{PREFIX}/change-password", headers=_bearer(access),
                     json={"current_password": PASSWORD, "new_password": NEW_PASSWORD}), 403, "csrf_failed")
    assert api.get(f"{PREFIX}/me", headers=_bearer(access)).status_code == 200
    preflight = {
        "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-csrf-protection,content-type",
    }
    allowed = api.options(f"{PREFIX}/refresh", headers={**preflight, "Origin": COOKIE_HEADERS["Origin"]})
    assert allowed.headers["access-control-allow-origin"] == COOKIE_HEADERS["Origin"]
    assert allowed.headers["access-control-allow-credentials"] == "true"
    denied = api.options(f"{PREFIX}/refresh", headers={**preflight, "Origin": "https://malicious.example.com"})
    assert denied.status_code == 400
    assert "access-control-allow-origin" not in denied.headers


def test_rate_limit_is_shared_across_app_instances(api, api_settings):
    with TestClient(create_auth_app(api_settings), base_url=API_URL) as other_worker:
        for attempt in range(10):
            worker = api if attempt % 2 == 0 else other_worker
            _reject(_login(worker, "absent@example.com", headers=COOKIE_HEADERS), 401, "invalid_credentials")
        limited = _login(other_worker, " ABSENT@EXAMPLE.COM ", headers=COOKIE_HEADERS)
        _reject(limited, 429, "rate_limited")
        assert 1 <= int(limited.headers["retry-after"]) <= 900
        for route, attempts in (("forgot-password", 3), ("resend-verification", 3), ("register", 5)):
            body = {"email": "rate@example.com"}
            if route == "register":
                body["password"] = PASSWORD
            for attempt in range(attempts):
                worker = other_worker if attempt % 2 == 0 else api
                assert worker.post(f"{PREFIX}/{route}", json=body).status_code == 202
            _reject(api.post(f"{PREFIX}/{route}", json=body), 429, "rate_limited")
