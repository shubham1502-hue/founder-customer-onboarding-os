from copy import deepcopy
from decimal import Decimal

import pytest

from founder_customer_onboarding.integration_acceptance import load_case, reconcile


def test_fictional_case_reconciles_counts_and_value():
    result = load_case()
    assert result["source_lines"] == 6
    assert result["target_lines"] == 6
    assert result["matched"] == 1
    assert result["source_exceptions"] == 5
    assert result["orphan_target_lines"] == 1
    assert result["orphan_ids"] == ["S007"]
    assert result["affected_source_value_inr"] == Decimal("3500")
    assert {r["po_line_id"]: r["issues"] for r in result["results"]} == {
        "P001": [], "P002": ["missing_target"], "P003": ["quantity_mismatch"],
        "P004": ["duplicate_target"], "P005": ["warehouse_mismatch"], "P006": ["unmapped"],
    }


def test_duplicate_source_grain_rejected():
    source = [{"po_line_id": "P1", "sku": "A", "warehouse": "N", "quantity": "1", "unit_price_inr": "5"}]
    with pytest.raises(ValueError, match="unique"):
        reconcile(source * 2, [], [])


def test_price_mismatch_and_duplicate_target_are_not_matched():
    source = [{"po_line_id": "P1", "sku": "A", "warehouse": "N", "quantity": "1", "unit_price_inr": "5"}]
    target = [{"so_line_id": "S1", "po_line_id": "P1", "item_code": "I", "location": "W", "quantity": "1", "unit_price_inr": "6"}]
    mapping = [{"kind": "sku", "source": "A", "target": "I"}, {"kind": "warehouse", "source": "N", "target": "W"}]
    assert reconcile(source, target, mapping)["results"][0]["issues"] == ["price_mismatch"]
    duplicate = deepcopy(target[0])
    duplicate["so_line_id"] = "S2"
    assert reconcile(source, target + [duplicate], mapping)["results"][0]["issues"] == ["duplicate_target"]
