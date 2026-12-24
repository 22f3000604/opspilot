from uuid import uuid4

from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models.application import Application
from app.models.organization import Organization
from app.models.user import User
from app.security.jwt import create_access_token


def test_organization_admin_only(db, monkeypatch):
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
    result = client.get(url, headers=headers).json()
    assert result["organization"] == "Local"
    assert [row["name"] for row in result["members"]] == ["Local"]
    assert "password_hash" not in result["members"][0]
    assert [row["name"] for row in result["applications"]] == ["Local"]
    user.role = "member"
    db.flush()
    assert client.get(url, headers=headers).status_code == 403
