from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.scenario import Scenario
from app.models.user import User
from app.schemas.scenario import ScenarioOut

router = APIRouter(prefix="/scenarios", tags=["Scenarios"])


@router.get("", response_model=list[ScenarioOut])
def list_scenarios(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Scenario)
    if category and category != "All":
        query = query.filter(Scenario.category == category)
    if search:
        like = f"%{search.lower()}%"
        query = query.filter(
            (Scenario.title.ilike(like))
            | (Scenario.description.ilike(like))
            | (Scenario.tags.ilike(like))
        )
    scenarios = query.all()
    return [ScenarioOut.from_orm_model(s) for s in scenarios]


@router.get("/{scenario_id}", response_model=ScenarioOut)
def get_scenario(
    scenario_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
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

    return ScenarioOut.from_orm_model(scenario)
