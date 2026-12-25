
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .auth import get_current_user, issue_token
from .db import Base, engine, get_db
from .models import User
from .schemas import (
    EvalTokenProfile,
    EvalTokenResponse,
    ProfileUpdate,
    UserProfile,
)
from .auth_routes import router as auth_router
from .restaurant_routes import router as restaurant_router
from .cart_routes import router as cart_router
from .order_routes import router as order_router
from .chat_routes import router as chat_router
from .mcp_server import mcp, mcp_http_app


Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Commerce API",
    version="0.1.0",
    lifespan=lifespan,
)

allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(restaurant_router)
app.include_router(cart_router)
app.include_router(order_router)
app.include_router(chat_router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "twiggy-commerce-api"}


@app.post("/api/eval/token", response_model=EvalTokenResponse)
def create_eval_token(
    profile: EvalTokenProfile,
    db: Session = Depends(get_db),
):
    """Create a fresh isolated test user and return its bearer token."""
    user = User(
        diet=profile.diet,
        allergens=profile.allergens,
        city=profile.city,
        budget=profile.budget,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {"token": issue_token(db, user)}


@app.get("/api/me", response_model=UserProfile)
def get_me(user: User = Depends(get_current_user)):
    return user


@app.patch("/api/me", response_model=UserProfile)
def update_me(
    profile: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.address = profile.address.strip()
    user.diet = profile.diet
    user.allergens = profile.allergens
    user.city = profile.city.strip()
    user.budget = profile.budget

    db.commit()
    db.refresh(user)

    return user


app.mount("/mcp", mcp_http_app)
