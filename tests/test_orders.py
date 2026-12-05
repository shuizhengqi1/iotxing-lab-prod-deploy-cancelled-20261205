from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from shop.checkout import new_order
from shop.orders import partner_counts
from shop.partner_rules import DEFAULT_PARTNER_ID


def test_new_order_uses_default_partner():
    order = new_order(order_id="ord_test", email="chen@shop.invalid", amount_cents=1299)
    assert order["partner_id"] == DEFAULT_PARTNER_ID
    assert order["email"].endswith(".invalid")


def test_partner_counts_treats_missing_and_mixed():
    orders = [
        {"id": "a", "partner_id": "internal"},
        {"id": "b", "partner_id": "web"},
        {"id": "c"},
        {"id": "d", "partner_id": None},
    ]
    assert partner_counts(orders) == {
        "total": 4,
        "internal": 1,
        "web": 1,
        "other": 0,
        "missing": 2,
    }
