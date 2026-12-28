"""One-time links for new logins and password resets (HR creates, the employee uses)."""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import crud
from app.auth.schemas import (
    AccountLinkAccept,
    AccountLinkCreated,
    AccountLinkInfo,
    TokenResponse,
)
from app.auth.service import set_password, token_for
from app.core.config import INVITE_LINK_HOURS, RESET_LINK_HOURS
from app.models.account_link import AccountLink
from app.models.employee import Employee
from app.models.user import User


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_link(db: Session, employee: Employee, created_by: User) -> AccountLinkCreated:
    """A reset link if the employee has a login, otherwise an invite."""
    purpose = "reset" if employee.user else "invite"
    hours = RESET_LINK_HOURS if employee.user else INVITE_LINK_HOURS
    token = secrets.token_urlsafe(32)

    # Only the newest link works
    db.query(AccountLink).filter(
        AccountLink.employee_id == employee.id,
        AccountLink.used_at.is_(None),
    ).delete(synchronize_session=False)

    link = AccountLink(
        employee_id=employee.id,
        purpose=purpose,
        token_hash=_hash(token),
        expires_at=datetime.now(UTC) + timedelta(hours=hours),
        created_by_user_id=created_by.id,
    )
    db.add(link)
    db.commit()

    return AccountLinkCreated(token=token, purpose=purpose, expires_at=link.expires_at)


def _usable_link(db: Session, token: str, lock: bool = False) -> AccountLink:
    query = db.query(AccountLink).filter(AccountLink.token_hash == _hash(token))
    if lock:
        query = query.with_for_update()
    link = query.first()

    usable = (
        link is not None
        and link.used_at is None
        and link.expires_at > datetime.now(UTC)
        # An invite is for an employee without a login, a reset for one with
        and (link.purpose == "reset") == (link.employee.user is not None)
    )
    if not usable:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This link is invalid, has expired or was already used. Ask HR for a new one.",
        )
    return link


def describe_link(db: Session, token: str) -> AccountLinkInfo:
    link = _usable_link(db, token)
    user = link.employee.user
    return AccountLinkInfo(
        purpose=link.purpose,
        first_name=link.employee.first_name,
        username=user.username if user else None,
    )


def accept_link(db: Session, data: AccountLinkAccept) -> TokenResponse:
    link = _usable_link(db, data.token, lock=True)
    user = link.employee.user

    if user is None:
        user = _new_user(db, link.employee, data.username)

    set_password(user, data.password)
    user.last_login = datetime.now(UTC)
    link.used_at = datetime.now(UTC)

    try:
        db.commit()
    except IntegrityError:
        # Someone took the username between the check and the insert
        db.rollback()
        raise _conflict("This username is already taken.")

    return token_for(user)


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _new_user(db: Session, employee: Employee, username: str | None) -> User:
    if not username:
        raise HTTPException(
            status_code=422,
            detail="Choose a username.",
        )
    if db.query(User).filter(func.lower(User.username) == username.lower()).first():
        raise _conflict("This username is already taken.")
    if db.query(User).filter(func.lower(User.email) == employee.email.lower()).first():
        raise _conflict("Another account already uses your email. Please contact HR.")

    role = crud.get_role_by_name(db, "Employee")
    if role is None:
        raise ValueError("Employee role not found.")

    user = User(
        username=username,
        email=employee.email,
        role=role,
        employee=employee,
    )
    db.add(user)
    return user
