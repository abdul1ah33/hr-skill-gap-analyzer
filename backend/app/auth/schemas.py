from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field


def _fits_bcrypt(password: str) -> str:
    # bcrypt ignores everything after 72 bytes
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password is too long (at most 72 bytes).")
    return password


NewPassword = Annotated[str, Field(min_length=8), AfterValidator(_fits_bcrypt)]

# No "@", so a username can never look like someone else's email
Username = Annotated[str, Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9._-]+$")]


class LoginRequest(BaseModel):
    login: str # can be either email or username
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


class TokenPayload(BaseModel):
    user_id: int
    role: str
    issued_at: int = 0
    # When the user last entered their password; kept when a session is renewed
    logged_in_at: int = 0


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: NewPassword


class AccountLinkCreated(BaseModel):
    """The only time the token is visible; the database keeps its hash."""
    token: str
    purpose: Literal["invite", "reset"]
    expires_at: datetime


class AccountLinkToken(BaseModel):
    token: str


class AccountLinkInfo(BaseModel):
    purpose: Literal["invite", "reset"]
    first_name: str
    # The existing username; null for an invite
    username: str | None


class AccountLinkAccept(BaseModel):
    token: str
    password: NewPassword
    # Required for an invite, ignored for a reset
    username: Username | None = None
