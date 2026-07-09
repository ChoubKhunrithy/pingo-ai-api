from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # e.g. "sc_01"
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(300))
    emoji: Mapped[str] = mapped_column(String(10))
    category: Mapped[str] = mapped_column(String(30), index=True)  # Travel|Work|Social|Daily Life
    difficulty: Mapped[str] = mapped_column(String(20))  # Beginner|Intermediate|Advanced
    duration_minutes: Mapped[int] = mapped_column(Integer, default=5)
    is_premium: Mapped[bool] = mapped_column(Boolean, default=False)
    tags: Mapped[str] = mapped_column(String(300), default="")  # comma-separated
    system_prompt: Mapped[str] = mapped_column(String(2000), default="")
    opening_line: Mapped[str] = mapped_column(String(500), default="")

    def tags_list(self) -> list[str]:
        return [t.strip() for t in self.tags.split(",") if t.strip()]
