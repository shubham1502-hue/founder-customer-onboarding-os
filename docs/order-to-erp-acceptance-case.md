# Order-to-ERP integration acceptance case

**Evidence type:** independent fictional implementation exercise. No employer/customer data, API endpoints, production code, platform-specific mappings or historical performance claims are used.

## Business decision

An implementation team must decide whether a purchase-order import is ready for controlled customer acceptance. Six source order lines and six downstream sales order lines have been extracted at the same cutoff. Matching totals alone does not establish completeness: one source line can be missing while another is duplicated.

The fixture intentionally models one expected target line per source line. Production integrations may have split shipments, partial orders, cancellations and legitimate many-to-one mappings; those require different matching rules.

## Control design

| Control | Evidence | Owner in the example |
| --- | --- | --- |
| Required IDs and unique grain | Source line and target line ID checks | Implementation |
| SKU and warehouse mapping | Explicit mapping table | Customer operations |
| Record completeness | Source-to-target comparison | Implementation |
| Duplicate prevention | Multiple targets for one source line flagged | Engineering |
| Quantity and price integrity | Exact comparison of quantity and decimal unit price | Operations / finance |
| Unlinked target records | Orphan target list | ERP owner |

## Reproduce

From the repository root:

```sh
python -m pip install -e ".[dev]"
python -m founder_customer_onboarding.integration_acceptance
pytest tests/test_integration_acceptance.py
```

## Expected evidence

| Source line | Result | Next investigation |
| --- | --- | --- |
| P001 | Matched | Retain as positive UAT control |
| P002 | Missing target | Check response and target lookup before any retry |
| P003 | Quantity mismatch | Verify source quantity and transformation |
| P004 | Duplicate target | Investigate retry/concurrency and quarantine duplicate |
| P005 | Warehouse mismatch | Confirm location mapping and correct through approved procedure |
| P006 | Missing mapping | Obtain approved SKU mapping before reprocessing |

S007 has no corresponding source line in the extract; confirm cutoff and lineage before treating it as an erroneous order. Five of six source lines require investigation; their source order value is INR 3,500, counted once per affected source line. This is an exposure measure, not lost revenue, a financial reconciliation balance, or a forecast.

**Decision: hold the sample batch from release.** Resolve exceptions, confirm extraction cutoff, rerun the checks, and collect customer acceptance before a go-live review. No writes, automated replays or deletion actions are performed by this project.

## Implementation trade-offs and limitations

The checker is deliberately read-only. A real integration would need a stable idempotency key, atomic uniqueness enforcement, error and retry policy, monitoring, credentials managed outside the repository, access controls, versioned mapping approval and a documented rollback plan. Successful sample checks alone do not prove production readiness. Use the separate onboarding matrix to track recorded UAT sign-off, owners and training.
