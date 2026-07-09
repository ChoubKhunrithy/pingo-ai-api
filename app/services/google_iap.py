"""
Google Play subscription/purchase verification via the Android Publisher API.

Requires a service account JSON with access to the Google Play Console API,
set via GOOGLE_SERVICE_ACCOUNT_JSON_PATH. Falls back to a clear error if not
configured so the rest of the API remains runnable without Google credentials.
"""
from datetime import datetime

from app.core.config import settings


class GooglePlayError(Exception):
    pass


async def verify_google_purchase(purchase_token: str, product_id: str) -> dict:
    if not settings.GOOGLE_SERVICE_ACCOUNT_JSON_PATH:
        raise GooglePlayError(
            "Google Play verification is not configured. "
            "Set GOOGLE_SERVICE_ACCOUNT_JSON_PATH to enable it."
        )

    # Lazy import so the package is optional unless Google IAP is actually used.
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
    except ImportError as e:
        raise GooglePlayError(
            "google-api-python-client is not installed. "
            "Run: pip install google-api-python-client google-auth"
        ) from e

    credentials = service_account.Credentials.from_service_account_file(
        settings.GOOGLE_SERVICE_ACCOUNT_JSON_PATH,
        scopes=["https://www.googleapis.com/auth/androidpublisher"],
    )
    service = build("androidpublisher", "v3", credentials=credentials)

    result = (
        service.purchases()
        .subscriptions()
        .get(
            packageName=settings.GOOGLE_PLAY_PACKAGE_NAME,
            subscriptionId=product_id,
            token=purchase_token,
        )
        .execute()
    )

    expiry_ms = int(result["expiryTimeMillis"])
    expires_at = datetime.utcfromtimestamp(expiry_ms / 1000)
    payment_state = result.get("paymentState")  # 0=pending,1=received,2=trial,3=deferred
    is_trial = payment_state == 2
    auto_renew = result.get("autoRenewing", False)

    return {
        "product_id": product_id,
        "original_transaction_id": result.get("orderId", purchase_token),
        "latest_transaction_id": result.get("orderId", purchase_token),
        "expires_at": expires_at,
        "is_trial": is_trial,
        "auto_renew": auto_renew,
        "status": "trial" if is_trial else ("active" if expires_at > datetime.utcnow() else "expired"),
    }
