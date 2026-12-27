# trnm-control-plane

Owner: M16. Reusable candidate component; no consensus activation.

Observer/planner/guard only; does not grant consensus authority.

The in-memory `ObserverRegistryV0` retains at most 4,096 workload observations
across its modules. At capacity a new `(module_id, workload_digest)` returns
`MeasurementCapacity`. Exact retries still succeed, conflicting facts retain
`MeasurementSubstitution`, and invalid measurements or unknown modules retain
their original errors. Refusal leaves every retained observation intact.
Registering another module or a later descriptor generation does not reset the
shared limit or evict earlier observations. This is a record-count limit, not
an allocator byte limit or a durable lifetime-retention policy. Workload keys
retain the existing V0 meaning; measurements are not newly bound to descriptor
generations by this capacity check.

Domains and data schemas use a fresh portability namespace. Never open a deployed
historical database as an upgrade shortcut. Retained tests cover local behavior only.


```bash
cargo test --locked -p trnm-control-plane --all-targets --all-features
```

Run from `trillionnium`. See [modules](../../../docs/modules/README.md) and
[ownership](../../../config/portability-inventory-v1.json).
