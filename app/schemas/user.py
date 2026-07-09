from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    learning_language: str
    goal: str
    level: str
    daily_minutes_goal: int
    is_onboarded: bool
    streak_days: int
    total_sessions: int
    words_learned: int
    is_pro: bool = False
    created_at: datetime


class OnboardingRequest(BaseModel):
    learning_language: str = Field(min_length=2, max_length=10)
    goal: str
    level: str
    daily_minutes_goal: int = Field(ge=1, le=180)


class UserUpdateRequest(BaseModel):
    name: str | None = None
    learning_language: str | None = None
    goal: str | None = None
    level: str | None = None
    daily_minutes_goal: int | None = Field(default=None, ge=1, le=180)
