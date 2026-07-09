from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.message import ConversationSession, Message
from app.models.scenario import Scenario
from app.models.user import User
from app.schemas.conversation import (
    EndSessionRequest,
    EndSessionResponse,
    FeedbackItemOut,
    MessageOut,
    SendMessageRequest,
    SendMessageResponse,
    SessionHistoryOut,
    StartSessionRequest,
    StartSessionResponse,
)
from app.services.ai_service import ai_service

router = APIRouter(prefix="/conversations", tags=["Conversations"])


def _require_scenario(db: Session, scenario_id: str, user: User) -> Scenario:
    scenario = db.get(Scenario, scenario_id)
    if not scenario:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
    if scenario.is_premium:
        is_pro = bool(user.subscription and user.subscription.is_pro)
        if not is_pro:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="This scenario requires Pingo Pro.",
            )
    return scenario


def _require_session(db: Session, session_id: str, user: User) -> ConversationSession:
    session = db.get(ConversationSession, session_id)
    if not session or session.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Conversation session not found."
        )
    if session.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="This session has already ended."
        )
    return session


@router.post("/start", response_model=StartSessionResponse, status_code=status.HTTP_201_CREATED)
async def start_session(
    payload: StartSessionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scenario = _require_scenario(db, payload.scenario_id, user)

    session = ConversationSession(user_id=user.id, scenario_id=scenario.id, status="active")
    db.add(session)
    db.flush()  # assigns session.id without committing yet

    opening = await ai_service.get_opening_message(scenario)
    opening_msg = Message(session_id=session.id, role="ai", content=opening)
    db.add(opening_msg)
    db.commit()

    return StartSessionResponse(
        session_id=session.id, scenario_id=scenario.id, opening_message=opening
    )


@router.post("/{session_id}/messages", response_model=SendMessageResponse)
async def send_message(
    session_id: str,
    payload: SendMessageRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = _require_session(db, session_id, user)
    scenario = db.get(Scenario, session.scenario_id)

    # Persist user message
    user_msg = Message(session_id=session.id, role="user", content=payload.text)
    db.add(user_msg)
    db.flush()

    session.words_used += len(payload.text.split())

    # Build history for AI context
    history = [
        {"role": m.role, "content": m.content}
        for m in db.query(Message)
        .filter(Message.session_id == session.id)
        .order_by(Message.created_at)
        .all()
    ]

    ai_text = await ai_service.get_reply(
        scenario=scenario,
        conversation_history=history,
        user_message=payload.text,
        language=user.learning_language,
        level=user.level,
    )
    ai_msg = Message(session_id=session.id, role="ai", content=ai_text)
    db.add(ai_msg)
    db.commit()
    db.refresh(user_msg)
    db.refresh(ai_msg)

    return SendMessageResponse(
        user_message=MessageOut.model_validate(user_msg),
        ai_message=MessageOut.model_validate(ai_msg),
    )


@router.post("/{session_id}/end", response_model=EndSessionResponse)
def end_session(
    session_id: str,
    payload: EndSessionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = _require_session(db, session_id, user)
    scenario = db.get(Scenario, session.scenario_id)

    user_messages = [
        m.content
        for m in db.query(Message)
        .filter(Message.session_id == session.id, Message.role == "user")
        .all()
    ]

    vocab = ai_service.extract_vocabulary(scenario, user_messages)
    avg_words = (session.words_used / len(user_messages)) if user_messages else 0.0
    mastery = ai_service.score_mastery(len(user_messages), avg_words)
    feedback = ai_service.build_feedback(scenario, user_messages)

    session.status = "completed"
    session.ended_at = datetime.utcnow()
    session.duration_seconds = payload.duration_seconds
    session.mastery_percent = mastery
    session.vocabulary_learned = ",".join(vocab)

    # Update user progress/streak
    user.total_sessions += 1
    user.words_learned += len(vocab)
    user.streak_days += 1
    user.last_session_at = datetime.utcnow()

    db.commit()

    return EndSessionResponse(
        session_id=session.id,
        scenario_title=scenario.title,
        mastery_percent=mastery,
        words_used=session.words_used,
        duration_seconds=session.duration_seconds,
        vocabulary_learned=vocab,
        feedback_items=[FeedbackItemOut(**f) for f in feedback],
        new_streak_days=user.streak_days,
        total_sessions=user.total_sessions,
    )


@router.get("/history", response_model=list[SessionHistoryOut])
def get_history(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(ConversationSession)
        .filter(ConversationSession.user_id == user.id, ConversationSession.status == "completed")
        .order_by(ConversationSession.ended_at.desc())
        .limit(50)
        .all()
    )
    return [SessionHistoryOut.model_validate(s) for s in sessions]


@router.get("/{session_id}/messages", response_model=list[MessageOut])
def get_session_messages(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = db.get(ConversationSession, session_id)
    if not session or session.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")

    messages = (
        db.query(Message).filter(Message.session_id == session_id).order_by(Message.created_at).all()
    )
    return [MessageOut.model_validate(m) for m in messages]
