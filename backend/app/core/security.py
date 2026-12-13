# File Name: security.py
# Description: Security utilities including password hashing and JWT token management.
# Created At: 2026-07-16
# Created By: Tam Khang
# Updated At: 2026-10-04
# Updated By: Tam Khang

import os
from datetime import datetime, timedelta, timezone
from typing import Optional, Any, Union
from jose import jwt
from passlib.context import CryptContext
import bcrypt

# Monkeypatch bcrypt to avoid passlib bug check ValueError and missing __about__ on Python 3.13 / bcrypt >= 4.0
if not hasattr(bcrypt, "__about__"):
    class DummyAbout:
        __version__ = getattr(bcrypt, "__version__", "4.0.0")
    bcrypt.__about__ = DummyAbout()

_original_hashpw = bcrypt.hashpw
def _patched_hashpw(password, salt):
    if isinstance(password, bytes) and len(password) > 72:
        password = password[:72]
    return _original_hashpw(password, salt)
bcrypt.hashpw = _patched_hashpw

# Configuration: fail fast in production/staging if SECRET_KEY is missing or weak.
_raw_secret = os.environ.get("SECRET_KEY", "").strip()
_app_env = os.environ.get("APP_ENV", "development").strip().lower()
if not _raw_secret:
    if _app_env in ("production", "prod", "staging"):
        raise RuntimeError("SECRET_KEY environment variable must be set in production/staging.")
    _raw_secret = "dev-only-insecure-secret-key-do-not-use-in-prod"
elif _app_env in ("production", "prod", "staging") and len(_raw_secret) < 32:
    raise RuntimeError("SECRET_KEY must be at least 32 characters in production/staging.")
SECRET_KEY = _raw_secret
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plain password against the hashed password.
    """
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """
    Hash a password using bcrypt.
    """
    return pwd_context.hash(password)

STREAM_TICKET_TTL_SECONDS = 30
STREAM_TICKET_TYPE = "sse"


def create_stream_ticket(user_id: Any) -> str:
    """Short-lived, single-purpose JWT for opening the SSE stream (EventSource cannot send headers).
    Never usable as an access token: resolve_user_from_token rejects typ=sse."""
    expire = datetime.now(timezone.utc) + timedelta(seconds=STREAM_TICKET_TTL_SECONDS)
    return jwt.encode({"sub": str(user_id), "typ": STREAM_TICKET_TYPE, "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


def create_access_token(subject: Union[str, Any], role: str, expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a JWT access token containing subject (user_id), role, and expiration time.
    """
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode = {
        "sub": str(subject),
        "role": role,
        "exp": expire
    }
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt
