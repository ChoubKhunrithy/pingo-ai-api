from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import OnboardingRequest, UserOut, UserUpdateRequest

router = APIRouter(prefix="/users", tags=["Users"])


def _user_out(user: User) -> UserOut:
    is_pro = bool(user.subscription and user.subscription.is_pro)
    return UserOut.model_validate(user, from_attributes=True).model_copy(
        update={"is_pro": is_pro}
    )


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return _user_out(user)


@router.put("/me", response_model=UserOut)
def update_me(
    payload: UserUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return _user_out(user)


@router.post("/me/onboarding", response_model=UserOut)
def complete_onboarding(
    payload: OnboardingRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.learning_language = payload.learning_language
    user.goal = payload.goal
    user.level = payload.level
    user.daily_minutes_goal = payload.daily_minutes_goal
    user.is_onboarded = True
    db.commit()
    db.refresh(user)
    return _user_out(user)


@router.delete("/me", status_code=204)
def delete_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(user)
    db.commit()
    return None
