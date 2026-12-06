"""
Authentication utilities for JWT and password management.
"""
from datetime import datetime, timedelta
from typing import Optional, Dict
from jose import JWTError, jwt
from passlib.context import CryptContext
from src import models
from src.config import settings

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Login lockout: after this many consecutive failed passwords for one account, further
# attempts (even with the correct password) are rejected until LOGIN_LOCKOUT_DURATION
# has passed. Mitigates online password guessing against /auth/login, which otherwise
# has no rate limiting at all.
MAX_FAILED_LOGIN_ATTEMPTS = 5
LOGIN_LOCKOUT_DURATION = timedelta(minutes=15)


def _naive(dt: datetime) -> datetime:
    """
    Strip tzinfo if present. User.locked_until is TIMESTAMPTZ, which psycopg3 (Postgres)
    returns timezone-aware but SQLite (tests) returns naive - comparing against
    datetime.utcnow() (always naive) would raise TypeError on the aware side otherwise.
    Everything here is UTC regardless, so this is always correct, not just
    crash-avoiding (see fill_level._naive for the same situation worked out in detail).
    """
    return dt.replace(tzinfo=None) if dt.tzinfo is not None else dt


def get_lockout_remaining(user: models.User) -> Optional[timedelta]:
    """How much longer `user` is locked out, or None if they're not currently locked."""
    if user.locked_until is None:
        return None
    remaining = _naive(user.locked_until) - datetime.utcnow()
    return remaining if remaining > timedelta(0) else None


def register_failed_login(user: models.User) -> None:
    """Record one failed password attempt, locking the account if this was the one
    that crossed the threshold. Does not commit - caller's session handles that."""
    user.failed_login_attempts += 1
    if user.failed_login_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
        user.locked_until = datetime.utcnow() + LOGIN_LOCKOUT_DURATION
        user.failed_login_attempts = 0


def register_successful_login(user: models.User) -> None:
    """Clear any lockout state on a successful login. Does not commit."""
    user.failed_login_attempts = 0
    user.locked_until = None


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plain password against a hashed password.

    Args:
        plain_password: Plain text password
        hashed_password: Hashed password from database

    Returns:
        True if password matches, False otherwise
    """
    return pwd_context.verify(plain_password, hashed_password)


def hash_password(password: str) -> str:
    """
    Hash a plain password using bcrypt.

    Args:
        password: Plain text password

    Returns:
        Hashed password
    """
    return pwd_context.hash(password)


def create_access_token(data: Dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a JWT access token.

    Args:
        data: Data to encode in the token
        expires_delta: Optional expiration time delta

    Returns:
        Encoded JWT token
    """
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire, "iat": datetime.utcnow()})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

    return encoded_jwt


def create_refresh_token(data: Dict) -> str:
    """
    Create a JWT refresh token with longer expiration.

    Args:
        data: Data to encode in the token

    Returns:
        Encoded JWT refresh token
    """
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "iat": datetime.utcnow(), "type": "refresh"})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

    return encoded_jwt


def decode_token(token: str) -> Dict:
    """
    Decode and verify a JWT token.

    Args:
        token: JWT token to decode

    Returns:
        Decoded token payload

    Raises:
        JWTError: If token is invalid or expired
    """
    payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    return payload
