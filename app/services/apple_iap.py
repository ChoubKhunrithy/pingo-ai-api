"""
Apple App Store server-side receipt verification.

Docs: https://developer.apple.com/documentation/appstorereceipts/verifyreceipt
Note: Apple's verifyReceipt endpoint is legacy but still functional; for new
integrations consider migrating to the App Store Server API (JWT-based).
"""
from datetime import datetime

import httpx

from app.core.config import settings

STATUS_OK = 0
STATUS_SANDBOX_RECEIPT_SENT_TO_PROD = 21007


class AppleReceiptError(Exception):
    pass


async def verify_apple_receipt(receipt_data: str) -> dict:
    """
    Verifies a base64 receipt with Apple, automatically retrying against the
    sandbox endpoint if production responds with the sandbox-redirect status.
    Returns a normalized dict with subscription details.
    """
    payload = {
        "receipt-data": receipt_data,
        "password": settings.APPLE_SHARED_SECRET,
        "exclude-old-transactions": True,
    }

    result = await _post_to_apple(settings.APPLE_VERIFY_RECEIPT_URL_PROD, payload)

    if result.get("status") == STATUS_SANDBOX_RECEIPT_SENT_TO_PROD:
        result = await _post_to_apple(settings.APPLE_VERIFY_RECEIPT_URL_SANDBOX, payload)

    if result.get("status") != STATUS_OK:
        raise AppleReceiptError(f"Apple verification failed with status {result.get('status')}")

    latest_receipts = result.get("latest_receipt_info", [])
    if not latest_receipts:
        raise AppleReceiptError("No subscription info in receipt")

    # Most recent transaction (Apple returns them oldest-first)
    latest = max(latest_receipts, key=lambda r: int(r.get("expires_date_ms", 0)))

    expires_at = datetime.utcfromtimestamp(int(latest["expires_date_ms"]) / 1000)
    is_trial = latest.get("is_trial_period") == "true"

    # Check auto-renew status from pending_renewal_info
    auto_renew = True
    for renewal in result.get("pending_renewal_info", []):
        if renewal.get("original_transaction_id") == latest.get("original_transaction_id"):
            auto_renew = renewal.get("auto_renew_status") == "1"

    return {
        "product_id": latest["product_id"],
        "original_transaction_id": latest["original_transaction_id"],
        "latest_transaction_id": latest["transaction_id"],
        "expires_at": expires_at,
        "is_trial": is_trial,
        "auto_renew": auto_renew,
        "status": "trial" if is_trial else ("active" if expires_at > datetime.utcnow() else "expired"),
    }


async def _post_to_apple(url: str, payload: dict) -> dict:
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        return resp.json()
