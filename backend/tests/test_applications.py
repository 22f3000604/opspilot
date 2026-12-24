from uuid import uuid4

from fastapi.testclient import TestClient
from app.database import get_db
from app.main import app
from app.models.organization import Organization
from app.models.user import User
from app.security.jwt import create_access_token

URL = "/api/v1/applications"
DATA = {"name": "Portal", "base_url": "http://127.0.0.1:5000"}


def account(db, org=None, role="admin"):
    if org is None:
        org = Organization(name="Test")
        db.add(org)
        db.flush()
    user = User(name="Test", email=f"{uuid4()}@example.com", password_hash="unused",
                role=role, organization_id=org.id)
    db.add(user)
    db.flush()
    return org, {"Authorization": "Bearer " + create_access_token(user.id)}


def test_application_crud(db, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    client = TestClient(app)
    assert client.get(URL).status_code == 401
    org, headers = account(db)
    client.headers.update(headers)
    for bad in ({"name": "  "}, {"base_url": "ftp://example.org"},
                {"base_url": "https://user:pw@example.org"}, {"organization_id": str(uuid4())}):
        assert client.post(URL, json=DATA | bad).status_code == 422
    response = client.post(URL, json=DATA)
    assert response.status_code == 201
    app_data = response.json()
    assert app_data["organization_id"] == str(org.id)
    path = URL + "/" + app_data["id"]
    assert client.get(path).json() == app_data
    for bad in ({}, {"name": None}, {"organization_id": str(uuid4())}):
        assert client.patch(path, json=bad).status_code == 422
    edits = {"name": "Updated", "base_url": "https://example.org/", "is_active": False}
    assert client.patch(path, json=edits).json() == app_data | edits
    assert client.get(URL).json() == [app_data | edits]
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404


def test_tenant_and_member_permissions(db, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    client = TestClient(app)
    org, owner = account(db)
    _, member = account(db, org, "member")
    _, outsider = account(db)
    path = URL + "/" + client.post(URL, json=DATA, headers=owner).json()["id"]
    assert client.get(URL, headers=outsider).json() == []
    assert client.get(path, headers=outsider).status_code == 404
    assert client.get(path, headers=member).status_code == 200
    assert client.post(URL, json=DATA, headers=member).status_code == 403
    for headers, code in ((outsider, 404), (member, 403)):
        assert client.patch(path, json={"name": "Changed"}, headers=headers).status_code == code
        assert client.delete(path, headers=headers).status_code == code
    assert client.get(path, headers=owner).json()["name"] == DATA["name"]
