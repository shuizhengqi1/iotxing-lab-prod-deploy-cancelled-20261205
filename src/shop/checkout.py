from __future__ import annotations

from datetime import datetime, timezone

from shop.partner_rules import DEFAULT_PARTNER_ID


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_order(*, order_id: str, email: str, amount_cents: int, status: str = "paid") -> dict:
    """Open a new order under the current default partner rule."""
    return {
        "id": order_id,
        "email": email,
        "amount_cents": amount_cents,
        "currency": "USD",
        "status": status,
        "created_at": utc_now(),
        "partner_id": DEFAULT_PARTNER_ID,
    }
