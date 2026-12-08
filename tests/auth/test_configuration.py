from fastapi.testclient import TestClient
from pydantic import SecretStr
import pytest

from app.auth.application import create_auth_app


def test_production_configuration_fails_closed(auth_settings):
    with pytest.raises(RuntimeError, match="exact origins"):
        create_auth_app(auth_settings.model_copy(update={"ENV": "production"}))

    production = auth_settings.model_copy(update={
        "ENV": "production",
        "AUTH_CORS_ORIGINS": ["https://app.example.com"],
        "AUTH_APP_URL": "https://app.example.com",
        "AUTH_DATABASE_URL": SecretStr("postgresql+psycopg://user@db.example.com/accounts"),
        "AUTH_SMTP_MODE": "starttls",
        "AUTH_SMTP_USERNAME": "smtp-user",
        "AUTH_SMTP_PASSWORD": SecretStr("smtp-test-value"),
    })
    production.validate_runtime()
    for overrides, message in [
        ({"AUTH_SECRET_KEY": None}, "AUTH_SECRET_KEY"),
        ({"AUTH_DATABASE_URL": None}, "AUTH_DATABASE_URL"),
        ({"AUTH_EMAIL_OUTBOX_KEY": None}, "AUTH_EMAIL_OUTBOX_KEY"),
        ({"AUTH_CORS_ORIGINS": ["*"]}, "exact origins"),
        ({"AUTH_CORS_ORIGINS": ["http://app.example.com"]}, "exact origins"),
        ({"AUTH_APP_URL": "https://other.example.com"}, "AUTH_APP_URL"),
        ({"AUTH_COOKIE_SECURE": False}, "Secure cookies"),
        ({"AUTH_SMTP_HOST": ""}, "SMTP_HOST"),
        ({"AUTH_SMTP_MODE": "plain"}, "SMTP TLS"),
        ({"AUTH_SMTP_USERNAME": "", "AUTH_SMTP_PASSWORD": None}, "SMTP credentials"),
    ]:
        with pytest.raises(RuntimeError, match=message):
            production.model_copy(update=overrides).validate_runtime()


def test_auth_disabled_only_for_unconfigured_local_mode(auth_settings):
    local = auth_settings.model_copy(update={"AUTH_SECRET_KEY": None})
    with TestClient(create_auth_app(local)) as client:
        response = client.get("/api/auth/me")
        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "auth_unavailable"


def test_docker_local_requires_auth_and_limits_insecure_transport_to_local_services(auth_settings):
    local = auth_settings.model_copy(update={
        "ENV": "docker-local",
        "AUTH_DATABASE_URL": SecretStr("postgresql+psycopg://user@postgres/accounts"),
        "AUTH_CORS_ORIGINS": ["http://localhost:8080", "http://127.0.0.1:8080"],
        "AUTH_APP_URL": "http://localhost:8080",
        "AUTH_COOKIE_SECURE": False,
        "AUTH_SMTP_HOST": "mailpit",
    })
    local.validate_runtime()
    for overrides, message in [
        ({"AUTH_CORS_ORIGINS": []}, "exact origins"),
        ({"AUTH_CORS_ORIGINS": ["http://localhost.example:8080"]}, "loopback hosts"),
        ({"AUTH_APP_URL": "http://localhost:9090"}, "AUTH_APP_URL"),
        ({"AUTH_SECRET_KEY": None, "AUTH_DATABASE_URL": None}, "AUTH_SECRET_KEY"),
        ({"AUTH_EMAIL_OUTBOX_KEY": None}, "AUTH_EMAIL_OUTBOX_KEY"),
        ({"AUTH_COOKIE_SAMESITE": "none"}, "Secure cookies"),
        ({"AUTH_SMTP_HOST": "smtp.example.com"}, "Mailpit"),
        ({"AUTH_SMTP_USERNAME": "local", "AUTH_SMTP_PASSWORD": SecretStr("test")}, "SMTP TLS"),
    ]:
        with pytest.raises(RuntimeError, match=message):
            local.model_copy(update=overrides).validate_runtime()


def test_unmigrated_database_fails_startup(auth_settings, postgres_database):
    local = auth_settings.model_copy(update={"AUTH_DATABASE_URL": SecretStr(postgres_database)})
    with pytest.raises(RuntimeError, match="migration required"):
        with TestClient(create_auth_app(local)):
            pass


def test_openapi_documents_all_auth_operations(auth_settings):
    schema = create_auth_app(auth_settings).openapi()
    endpoints = {
        "register", "verify-email", "resend-verification", "login", "refresh", "logout", "logout-all",
        "me", "forgot-password", "reset-password", "change-password",
    }
    assert set(schema["paths"]) == {f"/api/auth/{path}" for path in endpoints}
    assert schema["components"]["securitySchemes"]["AccountBearer"]["bearerFormat"] == "JWT"
    for path in ("me", "logout-all", "change-password"):
        method = "get" if path == "me" else "post"
        assert schema["paths"][f"/api/auth/{path}"][method]["security"] == [{"AccountBearer": []}]
    for path in ("login", "refresh", "logout", "logout-all", "change-password"):
        parameters = schema["paths"][f"/api/auth/{path}"]["post"]["parameters"]
        assert {"origin", "X-CSRF-Protection"} <= {parameter["name"] for parameter in parameters}
