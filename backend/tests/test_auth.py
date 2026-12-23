from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import get_db
from app.main import app
from app.models.user import User
from app.security.jwt import create_access_token

AUTH = "/api/v1/auth"


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    with TestClient(app) as test_client:
        yield test_client


def test_login_and_profile(client, db):
    credentials = {"email": f"{uuid4()}@example.com", "password": "Test-only-password"}
    profile = client.post(
        f"{AUTH}/register",
        json={**credentials, "name": "Admin", "organization_name": "Test Org"},
    )
    assert profile.status_code == 201
    login = client.post(f"{AUTH}/login", json=credentials)
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    me = client.get(f"{AUTH}/me", headers=headers)
    assert me.status_code == 200
    assert me.json() == profile.json()
    assert "password_hash" not in me.json()

    for change in ({"password": "incorrect"}, {"email": f"{uuid4()}@example.com"}):
        response = client.post(f"{AUTH}/login", json={**credentials, **change})
        assert response.status_code == 401
        assert response.json() == {"detail": "Invalid email or password"}

    user = db.get(User, UUID(profile.json()["id"]))
    user.is_active = False
    db.flush()
    assert client.get(f"{AUTH}/me", headers=headers).status_code == 401
    assert client.post(f"{AUTH}/login", json=credentials).status_code == 401


def test_invalid_tokens(client, monkeypatch):
    from app.security.jwt import verify_access_token

    subject = uuid4()
    valid = create_access_token(subject)
    assert verify_access_token(valid) == subject
    monkeypatch.setattr(settings, "ACCESS_TOKEN_EXPIRE_MINUTES", -1)
    expired = create_access_token(subject)
    assert verify_access_token(expired) is None
    for token in (None, "invalid", expired, valid):  # valid signature, unknown user
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        response = client.get(f"{AUTH}/me", headers=headers)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
