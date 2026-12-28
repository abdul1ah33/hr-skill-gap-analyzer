from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import links, service
from app.auth.dependencies import get_current_user, get_token_payload
from app.auth.schemas import (
    AccountLinkAccept,
    AccountLinkInfo,
    AccountLinkToken,
    ChangePasswordRequest,
    LoginRequest,
    TokenPayload,
    TokenResponse,
)
from app.dependencies import get_db
from app.models.user import User


router = APIRouter()


@router.post("/login", response_model=TokenResponse)
def login_user(login_data: LoginRequest, db: Session = Depends(get_db)):
    return service.login(db, login_data)


@router.post("/refresh", response_model=TokenResponse, summary="Renew an active session")
def refresh_token(
    user: User = Depends(get_current_user),
    payload: TokenPayload = Depends(get_token_payload),
):
    return service.refresh(user, payload)


@router.post("/change-password", response_model=TokenResponse)
def change_password(
    data: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.change_password(db, user, data)


# ─── One-time links from HR (no login needed; the token is the proof) ────────

@router.post("/account-link/check", response_model=AccountLinkInfo)
def check_account_link(data: AccountLinkToken, db: Session = Depends(get_db)):
    return links.describe_link(db, data.token)


@router.post("/account-link/accept", response_model=TokenResponse)
def accept_account_link(data: AccountLinkAccept, db: Session = Depends(get_db)):
    return links.accept_link(db, data)
