# trnm-oracle

Owner: M11. Reusable candidate component; no consensus activation.

Application evidence aggregation, not ledger quorum or voting.

Deviation checks preserve the exact integer floor of the basis-point ratio,
capped at 10,000, over the full `i128` input range. Large baselines do not
weaken a drift threshold when scaling the absolute difference would overflow
`u128`. The ordinary checked-multiply path remains; overflow uses at most 14
bounded comparisons with representable products. Existing zero-baseline,
threshold-equality and rounding rules are unchanged. This verifies numerical
admissibility only; source truth, independence and settlement authority remain
with their respective owners.

Observation and metric counters retain their `u32` public and serialized fields.
The existing `u32` total helpers are display values that saturate at `u32::MAX`.
Sample conservation and bridge consistency use exact `u64` sums instead, so
overflow cannot wrap or saturate an invalid aggregate into a valid sample count.
Bridge consistency rejects overflowing deserialized aggregates in debug and release
builds. The normal observation path still produces one outcome with 0/1 counters;
these aggregate controls do not establish source truth or remote execution.

Domains and data schemas use a fresh portability namespace. Never open a deployed
historical database as an upgrade shortcut. Retained tests cover local behavior only.


```bash
cargo test --locked -p trnm-oracle --all-targets --all-features
```

Run from `trillionnium`. See [modules](../../../docs/modules/README.md) and
[ownership](../../../config/portability-inventory-v1.json).
