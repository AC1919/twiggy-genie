from typing import Literal
from pydantic import BaseModel, Field

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]

class EvalTokenProfile(BaseModel):
    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=2, max_length=80)
    budget: int = Field(default=500, ge=1, le=100000)

class EvalTokenResponse(BaseModel):
    token: str
