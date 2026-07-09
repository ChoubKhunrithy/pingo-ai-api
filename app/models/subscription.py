import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )

    platform: Mapped[str] = mapped_column(String(10))  # "apple" | "google"
    product_id: Mapped[str] = mapped_column(String(100))  # e.g. pingo_pro_annual
    original_transaction_id: Mapped[str] = mapped_column(String(255))
    latest_transaction_id: Mapped[str] = mapped_column(String(255))

    status: Mapped[str] = mapped_column(String(20), default="trial")
    # trial | active | expired | cancelled | grace_period | on_hold

    is_trial: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_renew: Mapped[bool] = mapped_column(Boolean, default=True)

    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    raw_receipt: Mapped[str | None] = mapped_column(String(8000), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    user: Mapped["User"] = relationship(back_populates="subscription")

    @property
    def is_pro(self) -> bool:
        if self.status in ("active", "trial", "grace_period"):
            if self.expires_at is None:
                return True
            return self.expires_at > datetime.utcnow()
        return False
