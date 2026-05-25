"""
ShopSphere — Authentication Module
====================================
JWT-based authentication backed by PostgreSQL (users table).
"""

import hashlib
import hmac
import os
import re
import secrets
import time
from dataclasses import dataclass
from typing import Optional

import jwt  # PyJWT
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from q2_shopsphere.backend.models import User

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
_JWT_SECRET = os.getenv("JWT_SECRET", secrets.token_hex(32))
_JWT_ALGORITHM = "HS256"
_JWT_EXPIRY_SECONDS = 24 * 60 * 60  # 24 hours
_MIN_PASSWORD_LENGTH = 4
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------
@dataclass
class AuthResult:
    """Result of an authentication operation."""

    success: bool
    message: str
    token: Optional[str] = None
    email: Optional[str] = None


def hash_password(password: str) -> str:
    """Hash a password using SHA-256 with a static salt prefix."""
    salted = f"shopsphere:{password}"
    return hashlib.sha256(salted.encode()).hexdigest()


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _validate_email(email: str) -> Optional[str]:
    """Return an error message if email is invalid, else None."""
    if not email:
        return "Email is required."
    if not _EMAIL_PATTERN.match(email):
        return "Please enter a valid email address."
    return None


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------
def create_token(email: str) -> str:
    """Create a signed JWT for the given user email."""
    payload = {
        "sub": email,
        "iat": int(time.time()),
        "exp": int(time.time()) + _JWT_EXPIRY_SECONDS,
    }
    return jwt.encode(payload, _JWT_SECRET, algorithm=_JWT_ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    """
    Decode and validate a JWT token.

    Returns:
        The decoded payload dict on success, or None on failure.
    """
    try:
        return jwt.decode(token, _JWT_SECRET, algorithms=[_JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Look up a user by normalized email."""
    return db.execute(select(User).where(User.email == email)).scalar_one_or_none()


# ---------------------------------------------------------------------------
# Registration & Login
# ---------------------------------------------------------------------------
def register_user(db: Session, email: str, password: str) -> AuthResult:
    """
    Register a new user in PostgreSQL.

    Validates email/password requirements and checks for duplicates.
    Returns an AuthResult with a JWT token on success.
    """
    email = _normalize_email(email)

    email_error = _validate_email(email)
    if email_error:
        return AuthResult(success=False, message=email_error)

    if len(password) < _MIN_PASSWORD_LENGTH:
        return AuthResult(
            success=False,
            message=f"Password must be at least {_MIN_PASSWORD_LENGTH} characters.",
        )

    if get_user_by_email(db, email) is not None:
        return AuthResult(
            success=False,
            message="An account with this email already exists.",
        )

    user = User(email=email, password_hash=hash_password(password))
    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        return AuthResult(
            success=False,
            message="An account with this email already exists.",
        )

    token = create_token(email)
    print(f"[Auth] ✓ New user registered: {email} (id={user.id})")
    return AuthResult(success=True, message="Registration successful.", token=token, email=email)


def authenticate_user(db: Session, email: str, password: str) -> AuthResult:
    """
    Authenticate a user with email and password.

    Returns an AuthResult with a JWT token on success.
    """
    email = _normalize_email(email)

    email_error = _validate_email(email)
    if email_error:
        return AuthResult(success=False, message="Invalid email or password.")

    user = get_user_by_email(db, email)
    if user is None:
        return AuthResult(success=False, message="Invalid email or password.")

    if not hmac.compare_digest(user.password_hash, hash_password(password)):
        return AuthResult(success=False, message="Invalid email or password.")

    token = create_token(email)
    print(f"[Auth] ✓ User authenticated: {email}")
    return AuthResult(success=True, message="Login successful.", token=token, email=email)
