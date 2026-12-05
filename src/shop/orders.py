from __future__ import annotations

import json
from pathlib import Path


def load_orders(path: Path) -> list[dict]:
    data = json.loads(path.read_text())
    if not isinstance(data, list):
        raise ValueError("orders.json must be a list")
    return data


def save_orders(path: Path, orders: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(orders, indent=2, ensure_ascii=False) + "\n")


def partner_counts(orders: list[dict]) -> dict[str, int]:
    counts = {"total": len(orders), "internal": 0, "web": 0, "other": 0, "missing": 0}
    for order in orders:
        partner = order.get("partner_id")
        if not partner:
            counts["missing"] += 1
        elif partner == "internal":
            counts["internal"] += 1
        elif partner == "web":
            counts["web"] += 1
        else:
            counts["other"] += 1
    return counts


def get_order(orders: list[dict], order_id: str) -> dict:
    for order in orders:
        if order["id"] == order_id:
            return order
    raise KeyError(order_id)
