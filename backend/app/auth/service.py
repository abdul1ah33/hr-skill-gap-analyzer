import math
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.auth import crud
from app.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    TokenPayload,
    TokenResponse,
)
from app.core.config import (
    LOGIN_LOCK_MINUTES,
    LOGIN_MAX_ATTEMPTS,
    SESSION_MAX_HOURS,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User


def token_for(user: User, logged_in_at: int | None = None) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(
            user_id=user.id,
            role=user.role.name,
            logged_in_at=logged_in_at,
        ),
        token_type="bearer",
    )


def set_password(user: User, password: str) -> None:
    """Set a new password, unlock the account and end its other sessions."""
    user.password_hash = hash_password(password)
    user.password_changed_at = datetime.now(UTC)
    user.failed_login_attempts = 0
    user.locked_until = None


def _password_is_correct(db: Session, user: User, password: str) -> bool:
    """
    Check a password, locking the account for a while after too many wrong
    ones. The row lock makes parallel guesses count one by one.
    """
    db.refresh(user, with_for_update=True)
    now = datetime.now(UTC)

    if user.locked_until and user.locked_until > now:
        minutes = math.ceil((user.locked_until - now).total_seconds() / 60)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many wrong passwords. Try again in {minutes} minute(s).",
        )

    correct = verify_password(password, user.password_hash)

    if correct:
        user.failed_login_attempts = 0
        user.locked_until = None
    else:
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= LOGIN_MAX_ATTEMPTS:
            user.failed_login_attempts = 0
            user.locked_until = now + timedelta(minutes=LOGIN_LOCK_MINUTES)

    db.commit()
    return correct


def login(db: Session, login_data: LoginRequest) -> TokenResponse:
    """Authenticate a user and return an access token."""
    user = crud.get_user_by_login(db, login_data.login)

    if user is None or not _password_is_correct(db, user, login_data.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
        )

    crud.update_last_login(db, user)
    return token_for(user)


def refresh(user: User, payload: TokenPayload) -> TokenResponse:
    """A new token for an active session, up to SESSION_MAX_HOURS after login."""
    age = datetime.now(UTC).timestamp() - payload.logged_in_at
    if age > SESSION_MAX_HOURS * 3600:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has ended. Please sign in again.",
        )
    return token_for(user, logged_in_at=payload.logged_in_at)


def change_password(db: Session, user: User, data: ChangePasswordRequest) -> TokenResponse:
    if not _password_is_correct(db, user, data.current_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The current password is wrong.",
        )

    set_password(user, data.new_password)
    db.commit()
    return token_for(user)
