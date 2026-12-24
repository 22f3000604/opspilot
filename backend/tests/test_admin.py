from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models.application import Application
from app.models.organization import Organization
from app.models.user import User
from app.security.jwt import create_access_token


def test_super_admin_only(db, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    client = TestClient(app)
    url = "/api/v1/admin/overview"
    assert client.get(url).status_code == 401
    for name in ("Other", "Local"):
        org = Organization(name=name)
        db.add(org)
        db.flush()
        user = User(name=name, organization_id=org.id, role="admin",
                    email=f"{uuid4()}@example.com", password_hash="unused")
        db.add(user)
        db.add(Application(name=name, organization_id=org.id, base_url="https://example.com"))
    db.flush()
    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}
    assert client.get(url, headers=headers).status_code == 403
    user.role = "super_admin"
    db.flush()
    result = client.get(url, headers=headers).json()
    for key in ("organizations", "members", "applications"):
        assert {"Local", "Other"} <= {row["name"] for row in result[key]}
    assert all("password_hash" not in row for row in result["members"])
    user.role = "member"
    db.flush()
    assert client.get(url, headers=headers).status_code == 403


def test_signup_cannot_grant_platform_access(db, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    response = TestClient(app).post("/api/v1/auth/register", json={
        "email": f"{uuid4()}@example.com", "password": "test-password",
        "name": "Owner", "role": "super_admin", "organization_name": "Demo",
        "company_url": "https://example.org",
    })
    assert response.status_code == 201
    assert response.json()["role"] == "admin"
    assert db.get(Organization, UUID(response.json()["organization_id"])).company_url == "https://example.org/"
