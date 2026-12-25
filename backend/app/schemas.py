
from typing import Literal

from pydantic import BaseModel, Field, EmailStr, ConfigDict


Diet = Literal["veg", "jain", "eggetarian", "nonveg"]


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    address: str = Field(min_length=5, max_length=500)
    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=2, max_length=80)
    budget: int = Field(default=500, ge=1, le=100000)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProfileUpdate(BaseModel):
    address: str = Field(min_length=5, max_length=500)
    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=2, max_length=80)
    budget: int = Field(default=500, ge=1, le=100000)


class UserProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr | None
    address: str | None
    diet: Diet
    allergens: list[str]
    city: str
    budget: int


class EvalTokenProfile(BaseModel):
    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=2, max_length=80)
    budget: int = Field(default=500, ge=1, le=100000)


class EvalTokenResponse(BaseModel):
    token: str
