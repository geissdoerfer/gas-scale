"""
Authentication endpoints for login and token management.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from jose import JWTError

from src.database import get_db
from src.dependencies import get_current_user
from src import models
from src import schemas
from src import auth

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=schemas.TokenResponse)
def login(
    credentials: schemas.LoginRequest,
    db: Session = Depends(get_db)
):
    """
    Authenticate user and return JWT tokens.

    **Parameters:**
    - username: User's username
    - password: User's password

    **Returns:**
    - access_token: Short-lived JWT for API requests (1 hour)
    - refresh_token: Long-lived JWT for refreshing access token (7 days)
    - user: User information
    """
    # Find user by username
    user = db.query(models.User).filter(models.User.username == credentials.username).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )

    # Locked out from too many recent failed attempts - rejected before even checking
    # the password, so a correct password can't bypass the lockout early.
    lockout_remaining = auth.get_lockout_remaining(user)
    if lockout_remaining is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Try again in {max(1, round(lockout_remaining.total_seconds() / 60))} minute(s)."
        )

    # Verify password
    if not auth.verify_password(credentials.password, user.password_hash):
        auth.register_failed_login(user)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )

    auth.register_successful_login(user)
    db.commit()

    # Create tokens
    token_data = {
        "sub": str(user.id),  # JWT spec requires sub to be a string
        "username": user.username,
        "role": user.role
    }

    access_token = auth.create_access_token(token_data)
    refresh_token = auth.create_refresh_token({"sub": str(user.id)})

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": user
    }


@router.post("/refresh", response_model=schemas.TokenRefreshResponse)
def refresh_token(
    request: schemas.RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    """
    Refresh an access token using a refresh token.

    **Parameters:**
    - refresh_token: Valid refresh token

    **Returns:**
    - access_token: New access token
    """
    try:
        payload = auth.decode_token(request.refresh_token)

        # Verify it's a refresh token
        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )

        user_id_str = payload.get("sub")
        if user_id_str is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )

        try:
            user_id = int(user_id_str)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )

        # Verify user still exists
        user = db.query(models.User).filter(models.User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found"
            )

        # Create new access token
        token_data = {
            "sub": str(user.id),  # JWT spec requires sub to be a string
            "username": user.username,
            "role": user.role
        }
        access_token = auth.create_access_token(token_data)

        return {
            "access_token": access_token,
            "token_type": "bearer"
        }

    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )


@router.get("/me", response_model=schemas.UserResponse)
def get_current_user_info(current_user: models.User = Depends(get_current_user)):
    """
    Get current authenticated user information.

    **Returns:**
    - User information
    """
    return current_user


@router.post("/change-password", response_model=schemas.MessageResponse)
def change_password(
    request: schemas.PasswordChangeRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Change the current user's own password. Any authenticated user (admin or not) can
    use this on themselves - it only needs their current password, not admin rights.
    """
    if not auth.verify_password(request.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect"
        )

    current_user.password_hash = auth.hash_password(request.new_password)
    db.commit()

    return {"message": "Password changed successfully"}
