from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from serviceops_api.config import Settings, settings
from serviceops_api.db.models import User, UserRole
from serviceops_api.db.session import SessionLocal
from serviceops_api.main import app
from serviceops_api.security import hash_password

pytestmark = pytest.mark.integration


def test_registration_login_csrf_and_logout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "security_enforced", True)
    email = f"security-{uuid4().hex}@example.com"
    password = f"test-pass-{uuid4().hex}"
    with TestClient(app) as client:
        registered = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "full_name": "Security Test User",
                "password": password,
            },
        )
        assert registered.status_code == 201
        assert registered.json()["role"] in {"administrator", "read_only_analyst"}

        assert client.get("/api/v1/auth/me").status_code == 401
        login = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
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


def test_production_configuration_fails_closed() -> None:
    with pytest.raises(ValueError, match="SECURITY_ENFORCED=true"):
        Settings(app_env="production", security_enforced=False)


def _create_role_users() -> dict[str, tuple[str, str]]:
    users: dict[str, tuple[str, str]] = {}
    with SessionLocal() as db:
        for role in UserRole:
            email = f"rbac-{role.value}-{uuid4().hex}@example.com"
            password = f"test-pass-{uuid4().hex}"
            db.add(
                User(
                    id=f"user-{uuid4().hex}",
                    email=email,
                    full_name=f"RBAC {role.value}",
                    password_hash=hash_password(password),
                    role=role.value,
                )
            )
            users[role.value] = email, password
        db.commit()
    return users


def test_all_roles_and_protected_endpoint_matrix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "security_enforced", True)
    role_users = _create_role_users()
    protected_reads = [
        "/api/v1/customers",
        "/api/v1/technicians",
        "/api/v1/visits",
        "/api/v1/slots",
        "/api/v1/waiting-list",
        "/api/v1/schedule",
        "/api/v1/decision-logs",
        "/api/v1/human-escalations",
        "/api/v1/interactions/unknown/history",
        "/api/v1/visits/unknown/call-responses",
        "/api/v1/knowledge/documents",
        "/api/v1/knowledge/benchmark",
    ]
    with TestClient(app) as anonymous:
        for path in protected_reads:
            assert anonymous.get(path).status_code == 401

    for role, (email, password) in role_users.items():
        with TestClient(app) as client:
            assert (
                client.post(
                    "/api/v1/auth/login", json={"email": email, "password": password}
                ).status_code
                == 200
            )
            csrf = client.cookies.get(settings.csrf_cookie_name)
            for path in protected_reads:
                response = client.get(path)
                if path == "/api/v1/knowledge/benchmark":
                    assert response.status_code == (
                        200
                        if role
                        in {
                            UserRole.ADMINISTRATOR.value,
                            UserRole.OPERATIONS_MANAGER.value,
                            UserRole.READ_ONLY_ANALYST.value,
                        }
                        else 403
                    )
                else:
                    assert response.status_code in {200, 404}
            user_status = client.get("/api/v1/auth/users").status_code
            assert user_status == (200 if role == UserRole.ADMINISTRATOR.value else 403)
            audit_status = client.get("/api/v1/auth/audit").status_code
            assert audit_status == (
                200
                if role in {UserRole.ADMINISTRATOR.value, UserRole.OPERATIONS_MANAGER.value}
                else 403
            )
            mutation = client.post(
                "/api/v1/customers",
                headers={"X-CSRF-Token": csrf},
                json={
                    "id": f"rbac-customer-{uuid4().hex[:20]}",
                    "full_name": "Synthetic RBAC Customer",
                    "phone": f"mock-rbac-{uuid4().hex[:18]}",
                    "preferred_language": "en",
                    "address": "Synthetic Hyderabad address",
                    "landmark": "Synthetic landmark",
                },
            )
            assert mutation.status_code == (
                201
                if role in {UserRole.ADMINISTRATOR.value, UserRole.OPERATIONS_MANAGER.value}
                else 403
            )


def test_session_ownership_and_role_manipulation_are_enforced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "security_enforced", True)
    role_users = _create_role_users()
    first_email, first_password = role_users[UserRole.READ_ONLY_ANALYST.value]
    second_email, second_password = role_users[UserRole.TECHNICIAN.value]
    with TestClient(app) as first, TestClient(app) as second:
        first.post("/api/v1/auth/login", json={"email": first_email, "password": first_password})
        second.post("/api/v1/auth/login", json={"email": second_email, "password": second_password})
        other_session = second.get("/api/v1/auth/sessions").json()[0]["id"]
        csrf = first.cookies.get(settings.csrf_cookie_name)
        assert (
            first.delete(
                f"/api/v1/auth/sessions/{other_session}", headers={"X-CSRF-Token": csrf}
            ).status_code
            == 404
        )
        assert (
            first.patch(
                "/api/v1/auth/users/does-not-exist/role",
                headers={"X-CSRF-Token": csrf},
                json={"role": UserRole.ADMINISTRATOR.value},
            ).status_code
            == 403
        )
