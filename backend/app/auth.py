import hashlib
import secrets
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from .db import get_db
from .models import AccessToken, User

bearer = HTTPBearer(auto_error=False)

def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def issue_token(db: Session, user: User) -> str:
    raw = secrets.token_urlsafe(36)
    db.add(AccessToken(user_id=user.id, token_hash=hash_token(raw)))
    db.commit()
    return raw

def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Bearer token required")
    record = db.query(AccessToken).filter(AccessToken.token_hash == hash_token(credentials.credentials)).first()
    if record is None:
        raise HTTPException(status_code=401, detail="Invalid bearer token")
    user = db.query(User).filter(User.id == record.user_id).first()
    if user is None:
        raise HTTPException(status_code=401, detail="Token user no longer exists")
    return user
