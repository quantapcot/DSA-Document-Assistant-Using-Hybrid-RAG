from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func, select

from app.auth.dependencies import require_role
from app.auth.models import AccountStatus, EmailOutboxMessage, EmailToken, Purpose, RefreshToken, Role, User
from app.auth.outbox import decrypt_email
from app.auth.schemas import ChangePasswordInput, RegisterInput, ResetPasswordInput, UserResponse
from app.auth.security import opaque_token
from app.auth.security import AccessIdentity, AccessTokens, hash_password, token_hash, verify_password
from app.auth.service import Principal

PASSWORD = "correct horse battery staple"
NEW_PASSWORD = "new saltwater horse battery"


def test_argon2id_uses_a_salt_and_verifies():
    first = hash_password(PASSWORD)
    second = hash_password(PASSWORD)
    assert first.startswith("$argon2id$")
    assert first != second
    assert verify_password(PASSWORD, first) == (True, None)
    assert verify_password(NEW_PASSWORD, first) == (False, None)


@pytest.mark.parametrize("email", ["invalid", "tést@example.com", "a@example.com\nBcc:x@example.com"])
def test_rejects_invalid_or_unsupported_email(email):
    with pytest.raises(ValidationError):
        RegisterInput(email=email, password=PASSWORD)


def test_registration_normalizes_email_and_rejects_privilege_fields():
    assert RegisterInput(email=" Student@EXAMPLE.COM ", password=PASSWORD).email == "student@example.com"
    for fields in ({"role": "admin"}, {"status": "active"}, {"password": "short"}):
        with pytest.raises(ValidationError):
            RegisterInput.model_validate({"email": "student@example.com", "password": PASSWORD, **fields})


@pytest.mark.parametrize("length, valid", [(14, False), (15, True), (128, True), (129, False)])
def test_new_password_limits_apply_to_register_reset_and_change(length, valid):
    password = "a" * length
    forms = [
        lambda: RegisterInput(email="student@example.com", password=password),
        lambda: ResetPasswordInput(token=opaque_token(), new_password=password),
        lambda: ChangePasswordInput(current_password="legacy", new_password=password),
    ]
    for form in forms:
        if valid:
            form()
        else:
            with pytest.raises(ValidationError):
                form()


def _outbox_email(service, purpose):
    with service.sessions() as db:
        payloads = db.scalars(select(EmailOutboxMessage.payload).order_by(EmailOutboxMessage.created_at)).all()
    return [mail for payload in payloads if (mail := decrypt_email(service.outbox_cipher, payload)).purpose == purpose]


def test_access_jwt_verifies_all_claims(auth_settings):
    tokens = AccessTokens(auth_settings)
    identity = AccessIdentity(uuid4(), uuid4())
    raw, lifetime = tokens.issue(identity, datetime.now(UTC) + timedelta(days=7))
    assert lifetime == 900
    assert tokens.decode(raw) == identity
    decoded = jwt.decode(raw, tokens.key, algorithms=["HS256"], audience=tokens.audience)
    mutations = [
        {"iss": "other"}, {"iss": tokens.issuer[:3]}, {"aud": "other"}, {"aud": [tokens.audience]},
        {"exp": 1}, {"sid": "wrong"},
        {"nbf": decoded["nbf"] + 3600}, {"iat": str(decoded["iat"])},
    ]
    for mutation in mutations:
        malformed = jwt.encode({**decoded, **mutation}, tokens.key, "HS256", headers={"typ": "at+jwt"})
        with pytest.raises(jwt.InvalidTokenError):
            tokens.decode(malformed)
    for claims, key, header_type in [
        (decoded, b"x" * 32, "at+jwt"),
        (decoded, tokens.key, "JWT"),
        ({k: v for k, v in decoded.items() if k != "sid"}, tokens.key, "at+jwt"),
    ]:
        with pytest.raises(jwt.InvalidTokenError):
            tokens.decode(jwt.encode(claims, key, "HS256", headers={"typ": header_type}))


def test_require_role_denies_by_default_and_checks_role():
    identity = AccessIdentity(uuid4(), uuid4())
    now = datetime.now(UTC)
    user = UserResponse(
        id=identity.user_id, email="student@example.com", role=Role.USER, status=AccountStatus.ACTIVE,
        verified_at=now, created_at=now, updated_at=now,
    )
    principal = Principal(identity, user)
    assert require_role(Role.USER)(principal) == principal
    for authorize in (require_role(), require_role(Role.ADMIN)):
        with pytest.raises(HTTPException) as denied:
            authorize(principal)
        assert denied.value.status_code == 403
        assert denied.value.detail["code"] == "forbidden"


def test_concurrent_registration_creates_one_user_and_one_challenge(auth_service):
    email = "student@example.com"
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: auth_service.register(email, PASSWORD), range(2)))
    assert sorted(results) == [False, True]
    [challenge] = _outbox_email(auth_service, Purpose.VERIFY)
    with auth_service.sessions() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 1
        assert db.scalar(select(EmailToken.token_hash)) == token_hash(challenge.token)
    with pytest.raises(HTTPException) as denied:
        auth_service.verify_email(challenge.token, NEW_PASSWORD)
    assert denied.value.status_code == 400
    auth_service.verify_email(challenge.token, PASSWORD)
    with pytest.raises(HTTPException):
        auth_service.verify_email(challenge.token, PASSWORD)
    tokens = auth_service.login(email, PASSWORD)
    assert auth_service.principal(auth_service.access.decode(tokens.response.access_token)).user.email == email
    with auth_service.sessions() as db:
        assert db.scalar(select(RefreshToken.token_hash)) == token_hash(tokens.refresh_token)


def test_refresh_replay_commits_revocation_and_reset_consumes_challenges(auth_service):
    email = "replay@example.com"
    assert auth_service.register(email, PASSWORD)
    [verify] = _outbox_email(auth_service, Purpose.VERIFY)
    auth_service.verify_email(verify.token, PASSWORD)
    first = auth_service.login(email, PASSWORD)
    with ThreadPoolExecutor(max_workers=2) as pool:
        rotation = list(pool.map(auth_service.refresh, [first.refresh_token] * 2))
    [second] = [item for item in rotation if item]
    assert auth_service.refresh(second.refresh_token) is None
    with pytest.raises(HTTPException):
        auth_service.principal(auth_service.access.decode(second.response.access_token))
    other = auth_service.login(email, PASSWORD)
    auth_service.request_email(email, Purpose.RESET)
    auth_service.request_email(email, Purpose.RESET)
    reset, alternate = _outbox_email(auth_service, Purpose.RESET)
    auth_service.reset_password(reset.token, NEW_PASSWORD)
    with pytest.raises(HTTPException):
        auth_service.reset_password(alternate.token, PASSWORD)
    assert auth_service.refresh(other.refresh_token) is None
    assert auth_service.login(email, NEW_PASSWORD).response.user.email == email
