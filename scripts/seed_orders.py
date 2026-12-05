#!/usr/bin/env python3
"""Write a fixture catalog of orders with no partner_id."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "prod" / "orders.json"
EMAILS = [
    "chen@shop.invalid",
    "li@shop.invalid",
    "wang@shop.invalid",
    "zhao@shop.invalid",
    "anna@shop.invalid",
]
STATUSES = ["paid", "packed", "shipped", "paid", "shipped"]
# 30 orders, no partner_id. Amounts are toy cents, not real charges.
COUNT = 30
START = datetime(2026, 11, 1, 3, 0, tzinfo=timezone.utc)


def main() -> None:
    orders = []
    for i in range(COUNT):
        n = i + 1
        orders.append(
            {
                "id": f"ord_{1000 + n}",
                "email": EMAILS[i % len(EMAILS)],
                "amount_cents": 800 + (n * 37),
                "currency": "USD",
                "status": STATUSES[i % len(STATUSES)],
                "created_at": (START + timedelta(hours=n * 3)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(orders, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {OUT} count={len(orders)} missing_partner_id={len(orders)}")


if __name__ == "__main__":
    main()
