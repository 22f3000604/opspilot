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
