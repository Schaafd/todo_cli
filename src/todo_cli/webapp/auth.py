"""
Authentication utilities: password hashing (bcrypt) and JWT token handling
"""
from __future__ import annotations

from datetime import timedelta, timezone
import os
from typing import Optional

import bcrypt
import jwt
from fastapi import HTTPException, Request, status

from .database import User, get_db
from .session_settings import signing_key

# ============================================================================
# Settings
# ============================================================================

ALGORITHM = os.getenv("TODO_WEB_JWT_ALG", "HS256")
SECRET_KEY = signing_key("TODO_WEB_SECRET_KEY", ALGORITHM)
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("TODO_WEB_ACCESS_TOKEN_MINUTES", "60"))


# ============================================================================
# Password hashing
# ============================================================================

def get_password_hash(password: str) -> str:
    """Hash a password using bcrypt."""
    if not isinstance(password, str):
        raise ValueError("password must be a string")
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


# ============================================================================
# JWT helpers
# ============================================================================

def create_access_token(user: User, expires_delta: Optional[timedelta] = None) -> str:
    """Bind the signed cookie to one revocable login, even for a remembered browser."""
    lifetime = expires_delta if expires_delta is not None else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    db = get_db()
    db.cleanup_expired_sessions()
    session = db.create_session(user.id, lifetime=lifetime)
    claims = {"sub": user.username, "jti": session.token, "exp": session.expires_at.replace(tzinfo=timezone.utc)}
    return jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token, raising 401 on failure."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"require": ["exp", "sub", "jti"]})
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


def _extract_bearer_from_cookie(request: Request) -> Optional[str]:
    """Extract 'Bearer <token>' from access_token cookie and return the raw token."""
    cookie = request.cookies.get("access_token")
    if not cookie:
        return None
    if cookie.startswith("Bearer "):
        return cookie[len("Bearer ") :]
    return cookie


# ============================================================================
# Authentication helpers
# ============================================================================

def authenticate_user(username: str, password: str):
    """Validate user credentials and return the user or None."""
    db = get_db()
    user = db.get_user_by_username(username)
    if not user:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def revoke_login(request: Request) -> None:
    """Invalidate this browser's session and allow idempotent logout."""
    token = _extract_bearer_from_cookie(request)
    if token:
        try:
            claims = decode_access_token(token)
        except HTTPException:
            return
        get_db().invalidate_session(claims["jti"])


async def get_current_user(request: Request):
    """Require both a verified cookie and its live, matching account session."""
    token = _extract_bearer_from_cookie(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    payload = decode_access_token(token)
    username: Optional[str] = payload.get("sub")
    if username is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")

    db = get_db()
    user = db.get_user_by_username(username)
    session = db.get_session_by_token(payload["jti"])
    if not user or not session or session.is_expired() or session.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session ended")

    return user
