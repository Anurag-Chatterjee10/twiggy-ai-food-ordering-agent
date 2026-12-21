import hashlib, secrets, uuid
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.models import AuthToken, User

password_hasher = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)

def hash_password(plain_password: str) -> str:
    return password_hasher.hash(plain_password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hasher.verify(plain_password, hashed_password)

def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

def create_access_token(db: Session, user_id: str) -> str:
    raw_token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    db.add(AuthToken(id=f"tok_{uuid.uuid4().hex[:24]}", user_id=user_id, token_hash=hash_token(raw_token), expires_at=now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES), created_at=now))
    db.commit()
    return raw_token

def resolve_user_from_token(db: Session, raw_token: str) -> User | None:
    if not raw_token:
        return None
    now = datetime.now(timezone.utc)
    token_row = db.query(AuthToken).filter(AuthToken.token_hash == hash_token(raw_token), AuthToken.revoked_at.is_(None), AuthToken.expires_at > now).first()
    return db.query(User).filter(User.id == token_row.user_id).first() if token_row else None

def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme), db: Session = Depends(get_db)) -> User:
    if not creds or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    user = resolve_user_from_token(db, creds.credentials)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    return user
