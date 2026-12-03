from datetime import datetime, timedelta, timezone

import bcrypt as _bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

# passlib 1.7.4 still reads ``bcrypt.__about__.__version__``, which was removed in
# bcrypt 4.1. That makes passlib log a noisy traceback on every hash/verify call.
# Re-expose the attribute before building the CryptContext so the backend loads cleanly.
if not hasattr(_bcrypt, "__about__"):
    class _About:
        __version__ = getattr(_bcrypt, "__version__", "4.2.1")

    _bcrypt.__about__ = _About()

from passlib.context import CryptContext  # noqa: E402  (must import after the shim)
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import get_db
from backend.models import User

settings = get_settings()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# bcrypt truncates input at 72 bytes; hashing the prefix keeps behaviour explicit
# and avoids ValueError on newer bcrypt releases.
BCRYPT_MAX_BYTES = 72


def _clamp(password: str) -> bytes:
    return password.encode("utf-8")[:BCRYPT_MAX_BYTES]


bearer = HTTPBearer(auto_error=False)

VALID_ROLES = {"ADMIN", "AGRICULTURAL_STAFF", "FARMER"}


def hash_password(password: str) -> str:
    return pwd_context.hash(_clamp(password))


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return pwd_context.verify(_clamp(password), password_hash)
    except (ValueError, TypeError):
        return False


def create_access_token(data: dict, minutes: int | None = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=minutes or settings.access_token_expire_minutes
    )
    payload = {**data, "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    try:
        payload = jwt.decode(credentials.credentials, settings.secret_key, algorithms=[settings.algorithm])
        username = payload.get("sub")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid token.")
    except JWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token.") from exc
    user = db.query(User).filter(User.username == username).first()
    if not user or user.status != "ACTIVE":
        raise HTTPException(status_code=401, detail="Inactive or missing user.")
    return user


def require_roles(*roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="You do not have permission to access this resource.")
        return user

    return checker
