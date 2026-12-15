"""Read-only fictional order integration acceptance check.

Not an API client, production reconciliation engine, or automatic retry tool.
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples" / "order_to_erp"


def read_rows(path, required):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Missing required columns: {path}")
        return list(reader)


def unique_ids(rows, field):
    ids = [row[field].strip() for row in rows]
    if not all(ids) or len(ids) != len(set(ids)):
        raise ValueError(f"Expected nonblank unique {field}")


def amounts(row):
    try:
        quantity = int(row["quantity"])
        price = Decimal(row["unit_price_inr"])
    except (ValueError, InvalidOperation, TypeError) as exc:
        raise ValueError("Invalid quantity or unit price") from exc
    if quantity <= 0 or not price.is_finite() or price < 0:
        raise ValueError("Expected positive quantity and finite nonnegative price")
    return quantity, price


def reconcile(source, target, mappings):
    if not source:
        raise ValueError("Expected source orders")
    unique_ids(source, "po_line_id")
    unique_ids(target, "so_line_id")
    lookup = {}
    for row in mappings:
        key = (row["kind"], row["source"])
        if key[0] not in {"sku", "warehouse"} or not key[1] or not row["target"] or key in lookup:
            raise ValueError("Invalid or duplicate mapping")
        lookup[key] = row["target"]
    grouped = defaultdict(list)
    for row in target:
        amounts(row)
        grouped[row["po_line_id"]].append(row)
    results = []
    known = {row["po_line_id"] for row in source}
    for row in source:
        key = row["po_line_id"]
        qty, price = amounts(row)
        item = lookup.get(("sku", row["sku"]))
        loc = lookup.get(("warehouse", row["warehouse"]))
        matches = grouped[key]
        issues = []
        if item is None or loc is None:
            issues.append("unmapped")
        if not matches:
            if not issues:
                issues.append("missing_target")
        elif len(matches) > 1:
            issues.append("duplicate_target")
        else:
            actual = matches[0]
            actual_qty, actual_price = amounts(actual)
            if item is not None and actual["item_code"] != item:
                issues.append("item_mismatch")
            if loc is not None and actual["location"] != loc:
                issues.append("warehouse_mismatch")
            if actual_qty != qty:
                issues.append("quantity_mismatch")
            if actual_price != price:
                issues.append("price_mismatch")
        results.append({"po_line_id": key, "status": "exception" if issues else "matched",
                        "issues": issues, "source_value_inr": qty * price})
    orphan_rows = [row for row in target if row["po_line_id"] not in known]
    return {"source_lines": len(source), "target_lines": len(target),
            "matched": sum(r["status"] == "matched" for r in results),
            "source_exceptions": sum(r["status"] == "exception" for r in results),
            "orphan_target_lines": len(orphan_rows),
            "orphan_ids": sorted(row["so_line_id"] for row in orphan_rows),
            "affected_source_value_inr": sum((r["source_value_inr"] for r in results
                                              if r["status"] == "exception"), Decimal("0")),
            "results": results}


def load_case(directory=FIXTURE):
    directory = Path(directory)
    source = read_rows(directory / "purchase_orders.csv", {"po_line_id", "sku", "warehouse", "quantity", "unit_price_inr"})
    target = read_rows(directory / "sales_orders.csv", {"so_line_id", "po_line_id", "item_code", "location", "quantity", "unit_price_inr"})
    mappings = read_rows(directory / "mapping.csv", {"kind", "source", "target"})
    return reconcile(source, target, mappings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=FIXTURE)
    args = parser.parse_args()
    result = load_case(args.fixture)
    for key in ("source_lines", "target_lines", "matched", "source_exceptions", "orphan_target_lines", "affected_source_value_inr"):
        print(f"{key}: {result[key]}")
    for row in result["results"]:
        print(f"{row['po_line_id']}: {', '.join(row['issues']) or 'matched'}")
    print("Orphan target IDs:", ", ".join(result["orphan_ids"]))
    print("Release decision:", "HOLD" if result["source_exceptions"] or result["orphan_target_lines"] else "Eligible for review")


if __name__ == "__main__":
    main()
