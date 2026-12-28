from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from jose import JWTError

from app.dependencies import get_db

from app.auth import crud
from app.auth.schemas import TokenPayload
from app.core.security import decode_access_token
from app.models.user import User



oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/auth/login",
)


def get_token_payload(
    token: str = Depends(oauth2_scheme),
) -> TokenPayload:
    try:
        return decode_access_token(token)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user(
    payload: TokenPayload = Depends(get_token_payload),
    db: Session = Depends(get_db),
) -> User:
    """
    Authenticate the current user using a JWT access token.
    """
    user = crud.get_user_by_id(
        db,
        payload.user_id,
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials.",
        )

    # A password change or reset ends the sessions opened before it
    if user.password_changed_at and payload.issued_at < int(user.password_changed_at.timestamp()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your password was changed. Please sign in again.",
        )

    return user


def get_current_hr(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Ensure the authenticated user has the HR role.
    """
    if current_user.role.name != "HR":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid authentication credentials.",
        )
    
    return current_user

def get_current_employee(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Ensure the authenticated user is an employee and is linked
    to an employee record.
    """
    if current_user.role.name != "Employee":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid authentication credentials.",
        )

    if current_user.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Employee account is not linked to an employee record.",
        )

    return current_user


def get_current_user_with_employee(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Any authenticated user linked to an employee record, whatever the role.
    Taking an assessment is about being an employee, so an HR user linked
    to an employee can take one too.
    """
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not linked to an employee record.",
        )

    return current_user
