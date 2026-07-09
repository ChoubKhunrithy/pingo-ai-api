from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.subscription import Subscription
from app.models.user import User
from app.schemas.subscription import (
    SubscriptionOut,
    SubscriptionStatusResponse,
    VerifyAppleReceiptRequest,
    VerifyGooglePurchaseRequest,
)
from app.services.apple_iap import AppleReceiptError, verify_apple_receipt
from app.services.google_iap import GooglePlayError, verify_google_purchase

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


def _subscription_out(sub: Subscription) -> SubscriptionOut:
    return SubscriptionOut(
        platform=sub.platform,
        product_id=sub.product_id,
        status=sub.status,
        is_trial=sub.is_trial,
        is_pro=sub.is_pro,
        auto_renew=sub.auto_renew,
        started_at=sub.started_at,
        expires_at=sub.expires_at,
    )


def _upsert_subscription(db: Session, user: User, platform: str, verified: dict, raw_receipt: str | None = None) -> Subscription:
    sub = user.subscription
    if not sub:
        sub = Subscription(user_id=user.id, platform=platform)
        db.add(sub)

    sub.platform = platform
    sub.product_id = verified["product_id"]
    sub.original_transaction_id = verified["original_transaction_id"]
    sub.latest_transaction_id = verified["latest_transaction_id"]
    sub.status = verified["status"]
    sub.is_trial = verified["is_trial"]
    sub.auto_renew = verified["auto_renew"]
    sub.expires_at = verified["expires_at"]
    sub.raw_receipt = raw_receipt

    db.commit()
    db.refresh(sub)
    return sub


@router.get("/me", response_model=SubscriptionStatusResponse)
def get_my_subscription(user: User = Depends(get_current_user)):
    if not user.subscription:
        return SubscriptionStatusResponse(is_pro=False, subscription=None)
    return SubscriptionStatusResponse(
        is_pro=user.subscription.is_pro,
        subscription=_subscription_out(user.subscription),
    )


@router.post("/verify/apple", response_model=SubscriptionStatusResponse)
async def verify_apple(
    payload: VerifyAppleReceiptRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        verified = await verify_apple_receipt(payload.receipt_data)
    except AppleReceiptError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    sub = _upsert_subscription(db, user, "apple", verified, raw_receipt=payload.receipt_data)
    return SubscriptionStatusResponse(is_pro=sub.is_pro, subscription=_subscription_out(sub))


@router.post("/verify/google", response_model=SubscriptionStatusResponse)
async def verify_google(
    payload: VerifyGooglePurchaseRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        verified = await verify_google_purchase(payload.purchase_token, payload.product_id)
    except GooglePlayError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    sub = _upsert_subscription(db, user, "google", verified, raw_receipt=payload.purchase_token)
    return SubscriptionStatusResponse(is_pro=sub.is_pro, subscription=_subscription_out(sub))


@router.post("/cancel", response_model=SubscriptionStatusResponse)
def cancel_subscription(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Marks the local record as cancelled. Actual cancellation happens through
    the App Store / Play Store; this simply reflects user-initiated intent
    and stops treating the subscription as auto-renewing in our own UI.
    """
    if not user.subscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="No active subscription found."
        )

    from datetime import datetime

    user.subscription.auto_renew = False
    user.subscription.cancelled_at = datetime.utcnow()
    db.commit()
    db.refresh(user.subscription)

    return SubscriptionStatusResponse(
        is_pro=user.subscription.is_pro,
        subscription=_subscription_out(user.subscription),
    )
