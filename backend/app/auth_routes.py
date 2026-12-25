
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from pwdlib import PasswordHash

from .db import get_db
from .models import User, AccessToken
from .auth import get_current_user, issue_token, hash_token, bearer
from .schemas import (
    SignupRequest,
    LoginRequest,
    AuthResponse,
    ProfileUpdate,
    UserProfile,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

password_hasher = PasswordHash.recommended()


@router.post("/signup", response_model=AuthResponse, status_code=201)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()

    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=email,
        password_hash=password_hasher.hash(payload.password),
        address=payload.address.strip(),
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city.strip(),
        budget=payload.budget,
    )

    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered")

    token = issue_token(db, user)
    return {"access_token": token, "token_type": "bearer"}


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()

    user = db.query(User).filter(User.email == email).first()

    if (
        user is None
        or user.password_hash is None
        or not password_hasher.verify(payload.password, user.password_hash)
    ):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = issue_token(db, user)
    return {"access_token": token, "token_type": "bearer"}


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(status_code=401, detail="Bearer token required")

    token_record = (
        db.query(AccessToken)
        .filter(
            AccessToken.user_id == user.id,
            AccessToken.token_hash == hash_token(credentials.credentials),
        )
        .first()
    )

    if token_record:
        db.delete(token_record)
        db.commit()

    return {"message": "Logged out successfully"}
