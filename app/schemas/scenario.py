from pydantic import BaseModel, ConfigDict


class ScenarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    emoji: str
    category: str
    difficulty: str
    duration_minutes: int
    is_premium: bool
    tags: list[str] = []

    @classmethod
    def from_orm_model(cls, scenario) -> "ScenarioOut":
        return cls(
            id=scenario.id,
            title=scenario.title,
            description=scenario.description,
            emoji=scenario.emoji,
            category=scenario.category,
            difficulty=scenario.difficulty,
            duration_minutes=scenario.duration_minutes,
            is_premium=scenario.is_premium,
            tags=scenario.tags_list(),
        )
