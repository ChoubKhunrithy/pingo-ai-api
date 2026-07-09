from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class StartSessionRequest(BaseModel):
    scenario_id: str


class StartSessionResponse(BaseModel):
    session_id: str
    scenario_id: str
    opening_message: str


class SendMessageRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    role: str
    content: str
    feedback: str | None = None
    created_at: datetime


class SendMessageResponse(BaseModel):
    user_message: MessageOut
    ai_message: MessageOut


class EndSessionRequest(BaseModel):
    duration_seconds: int = Field(ge=0)


class FeedbackItemOut(BaseModel):
    label: str
    emoji: str
    comment: str
    is_positive: bool


class EndSessionResponse(BaseModel):
    session_id: str
    scenario_title: str
    mastery_percent: int
    words_used: int
    duration_seconds: int
    vocabulary_learned: list[str]
    feedback_items: list[FeedbackItemOut]
    new_streak_days: int
    total_sessions: int


class SessionHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    scenario_id: str
    status: str
    started_at: datetime
    ended_at: datetime | None
    duration_seconds: int
    words_used: int
    mastery_percent: int
