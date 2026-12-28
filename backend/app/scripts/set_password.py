"""
Set a user's password from the server, for an HR user who forgot theirs
(employees get a reset link from HR instead). Also unlocks the account.

Usage (from backend/):
    NEW_PASSWORD=... python -m app.scripts.set_password --login hr
"""
import argparse
import os
import sys

from pydantic import TypeAdapter, ValidationError

import app.models  # noqa: F401  (registers every model)
from app.auth.crud import get_user_by_login
from app.auth.schemas import NewPassword
from app.auth.service import set_password
from app.db.database import SessionLocal


def main() -> int:
    parser = argparse.ArgumentParser(description="Set a user's password.")
    parser.add_argument("--login", required=True, help="username or email")
    args = parser.parse_args()

    try:
        password = TypeAdapter(NewPassword).validate_python(os.environ.get("NEW_PASSWORD", ""))
    except ValidationError as exc:
        print(f"NEW_PASSWORD: {exc.errors()[0]['msg']}")
        return 1

    with SessionLocal() as db:
        user = get_user_by_login(db, args.login)
        if user is None:
            print(f"No user with the login {args.login}.")
            return 1
        set_password(user, password)
        db.commit()
        print(f"Password changed for {user.username}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
