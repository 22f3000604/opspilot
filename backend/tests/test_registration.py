from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models.organization import Organization


@pytest.fixture
def db():
    # Keep even successful registration commits inside a test-only transaction.
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            with Session(connection, join_transaction_mode="create_savepoint") as session:
                yield session
        finally:
            transaction.rollback()


def test_registration_and_duplicate_race(db, monkeypatch):
    client = TestClient(app)
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    url = "/api/v1/auth/register"
    name = f"Test {uuid4()}"
    payload = {
        "name": "Test Admin",
        "email": f"{uuid4()}@example.com",
        "password": "Test-only-password",
        "organization_name": name,
    }
    response = client.post(url, json=payload)
    assert response.status_code == 201
    assert response.json()["role"] == "admin"
    assert "password_hash" not in response.json()
    assert client.post(url, json=payload).status_code == 409

    # Simulate a stale email lookup while PostgreSQL sees the winning insert.
    with monkeypatch.context() as patch:
        patch.setattr(db, "scalar", lambda query: None)
        duplicate = client.post(url, json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "Email already registered"}
    assert db.scalar(select(func.count()).where(Organization.name == name)) == 1
