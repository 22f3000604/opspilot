import sqlite3

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.organization import Organization
from app.schemas.auth import RegisterRequest, LoginRequest
from app.security.password import hash_password, verify_password
from app.security.jwt import create_access_token


class EmailAlreadyExistsError(Exception):
    pass


def register_user(db: Session, data: RegisterRequest) -> User:

    existing_user = db.scalar(
        select(User).where(User.email == data.email)
    )

    if existing_user:
        raise EmailAlreadyExistsError("Email already registered")

    hashed_password = hash_password(data.password)

    try:
        organization = Organization(
            name=data.organization_name,
            company_url=str(data.company_url) if data.company_url else None,
        )

        db.add(organization)
        db.flush()

        user = User(
            name=data.name,
            email=data.email,
            password_hash=hashed_password,
            organization_id=organization.id,
            role="admin"
        )

        db.add(user)
        db.commit()
        db.refresh(user)

    except IntegrityError as exc:
        db.rollback()
        diag = getattr(exc.orig, "diag", None)
        sqlite_duplicate = (
            isinstance(exc.orig, sqlite3.IntegrityError)
            and str(exc.orig) == "UNIQUE constraint failed: users.email"
        )
        if getattr(diag, "constraint_name", None) == "users_email_key" or sqlite_duplicate:
            raise EmailAlreadyExistsError("Email already registered") from exc
        raise

    except Exception:
        db.rollback()
        raise

    return user


class InvalidCredentialsError(Exception):
    pass


DUMMY_HASH = hash_password("dummy-password")


def login_user(db: Session, data: LoginRequest) -> str:

    user = db.scalar(
        select(User).where(User.email == data.email)
    )

    if not user:
        verify_password(data.password, DUMMY_HASH)
        raise InvalidCredentialsError("Invalid email or password")

    if not verify_password(data.password, user.password_hash):
        raise InvalidCredentialsError("Invalid email or password")

    if not user.is_active:
        raise InvalidCredentialsError("Invalid email or password")

    token = create_access_token(user.id)

    return token
