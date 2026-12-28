from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.models.user import User
from app.models.role import Role

from datetime import datetime, UTC


def get_user_by_id(
    db: Session,
    user_id: int,
) -> User | None:
    return (
        db.query(User)
        .filter(User.id == user_id)
        .first()
    )


# To allow user to log in with either their email or username
def get_user_by_login(
    db: Session,
    login: str,
) -> User | None:

    return (
        db.query(User)
        .filter(
            or_(
                func.lower(User.username) == login.strip().lower(),
                func.lower(User.email) == login.strip().lower(),
            )
        )
        .first()
    )


def get_role_by_name(
    db: Session,
    name: str,
) -> Role | None:
    return (
        db.query(Role)
        .filter(Role.name == name)
        .first()
    )


def update_last_login(
    db: Session,
    user: User,
) -> User:
    user.last_login = datetime.now(UTC)
    db.commit()
    db.refresh(user)
    return user
