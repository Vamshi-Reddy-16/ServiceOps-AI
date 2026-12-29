from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from serviceops_api.config import settings
from serviceops_api.main import app

pytestmark = pytest.mark.integration


def test_registration_login_csrf_and_logout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "security_enforced", True)
    email = f"security-{uuid4().hex}@example.com"
    with TestClient(app) as client:
        registered = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "full_name": "Security Test User",
                "password": "A-strong-passphrase-123",
            },
        )
        assert registered.status_code == 201
        assert registered.json()["role"] in {"administrator", "read_only_analyst"}

        assert client.get("/api/v1/auth/me").status_code == 401
        login = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "A-strong-passphrase-123"},
        )
        assert login.status_code == 200
        assert login.json()["email"] == email
        assert client.get("/api/v1/auth/me").status_code == 200

        csrf = client.cookies.get(settings.csrf_cookie_name)
        assert csrf
        assert client.post("/api/v1/auth/logout").status_code == 403
        assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
        assert client.get("/api/v1/auth/me").status_code == 401


def test_invalid_credentials_and_protected_resource(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "security_enforced", True)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "missing@example.com", "password": "not-the-password"},
        )
        assert response.status_code == 401
        assert client.get("/api/v1/customers").status_code == 401


def test_security_headers_request_id_and_host_rejection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "security_enforced", False)
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        assert response.headers["x-request-id"].startswith("req-")
        assert response.headers["x-content-type-options"] == "nosniff"
        rejected = client.get("/api/v1/health", headers={"host": "evil.example"})
        assert rejected.status_code == 400
