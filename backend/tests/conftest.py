import pytest
from sqlalchemy.orm import Session

from app.database import engine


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


@pytest.fixture(autouse=True)
def isolate_providers(monkeypatch):
    from app.config import settings

    for field in ("OPENAI_MODEL", "OPENAI_API_KEY", "OPENAI_USER_ID", "OLLAMA_MODEL", "OTLP_URL", "REDIS_URL"):
        monkeypatch.setattr(settings, field, "")
