# Restricted static Cell reservation by integral maximum flow

This research reference constructs one static reservation before the failed domains are known. Each active Cell selects exactly `k_i + f` distinct coding rows, reserves each selected row from one actual holder, and reserves at most one row for that Cell in a domain. Domain capacity is shared across all Cells.

Full integral flow is necessary and sufficient **only for this restricted class**. An accepted plan is sufficient for the general static reservation model under the stated MDS, complete-row, version-consistency and simultaneous-service assumptions. Rejection does not establish general static infeasibility. The included two-domain MDS(4,2) counterexample demonstrates this distinction.

See the [mathematical specification](../../docs/development/specs/pon/CELL_STATIC_SPREAD_FLOW_V1.md), the [general static reservation model](../../docs/development/specs/pon/CELL_STATIC_RESERVATION_V1.md), and the [frozen evidence](../../evidence/cell-static-spread-flow-audit-20261217/README.md).

## Repository-relative rerun

From the repository root, with standard-library Python 3.10 or later and an output directory that does not yet exist:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 formal/cell-static-spread-flow-v1/run_spread_campaign.py --reference formal/cell-deadline-capacity-v1/cell_deadline_flow_v1.py --output /tmp/new-cell-static-spread-flow-observation
```

The campaign refuses an existing output directory and verifies the prior maximum-flow reference SHA256 before import. It leaves the prior reference byte-for-byte unchanged. No dependency installation or network/model execution is required. The three files `spread_flow_reference.py`, `run_spread_campaign.py` and `preregistration.json` are the original execution sources without path edits or algorithm changes.

The finite family contains 27,648 instances and 1,796 restricted-feasible instances. The independent oracle enumerates row subsets and injective domain assignments rather than using the flow graph. Both returned plans are checked against every allowed failure set for each feasible instance. These counts describe a bounded campaign, not a proof over all inputs or a throughput measurement.

For a rerun, require the original semantic counts and the complete **uncompressed** record-stream SHA256 `290ff01d1332b0cd67ca09a254378ff710b928f7294be698a98515669ccd1539`. Preserve the new result, Python/platform identity, timing and gzip SHA256 separately. The frozen original gzip SHA256 is `ad2f9c7e27c2fe13d89bf8b39c1cbacd41380d6941340e5cdde2c7da802fed64`; gzip container bytes can differ across Python versions without changing the record stream. Do not rewrite original evidence to match a later interpreter.

This reference does not validate actual service capacities, physical fault-domain independence, model quality, networking throughput, production data availability, or an adaptive online scheduler. A capacity vector must already be jointly serviceable, or shared bottlenecks must be represented explicitly. Active Cells require `k_i >= 1`; zero-demand Cells can be removed before calling this implementation.
