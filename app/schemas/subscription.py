from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class VerifyAppleReceiptRequest(BaseModel):
    receipt_data: str = Field(description="Base64-encoded App Store receipt")


class VerifyGooglePurchaseRequest(BaseModel):
    purchase_token: str
    product_id: str
    is_subscription: bool = True


class SubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    platform: str
    product_id: str
    status: str
    is_trial: bool
    is_pro: bool
    auto_renew: bool
    started_at: datetime
    expires_at: datetime | None


class SubscriptionStatusResponse(BaseModel):
    is_pro: bool
    subscription: SubscriptionOut | None = None
