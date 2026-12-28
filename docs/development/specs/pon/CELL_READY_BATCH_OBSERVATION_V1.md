# Ready-batch CAS publication observation v1

This is an optional diagnostic contract for the explicit BEP52 ready-batch
receiver. It does not activate that receiver by default or qualify throughput,
data availability, WAN behavior, a complete model, or a production release.

## Boundary and identity

The `normal-phase-observer` build feature exposes a separate
`ready_batch_observer::Collector`. Starting that collector explicitly records
only ready-batch calls on the current consumer thread. The existing per-chunk
phase collector and nine publication subphases keep their existing behavior.
No collector is started by library fetch APIs. Default builds compile the hook
to the original store operation without evaluating diagnostic metadata.

The new schema is `trnm-ready-batch-cas-publication-trace-v1`. An observation is
identified by the caller's operation ID, process ID, Linux thread ID, collector
generation and batch ordinal. Each record also binds the original session
operation ID, manifest ID, ordered member digests, member count and payload
bytes. These are observation identities; the ordinal is not a SQLite transaction
ID, commit certificate or durable publication capability.

`start_monotonic_ns`, `end_monotonic_ns` and `wall_ns` are unsigned decimal
nanosecond strings. `wall_ns` is their checked difference. The timer encloses the
actual `put_chunk_batch_with_deadline` call: repeated member validation, writer
admission, the original FULL transaction and postchecks. It excludes network
transfer and waiting for a batch to fill. No cost is divided among members or
reported as the old per-chunk nine-stage measurement. No clock cost is
subtracted; scheduling and kernel work remain in elapsed time. Physical I/O and
fsync counts are not measured.

`returned_ok` and `returned_err` describe the original API return. A commit or
postcommit error can occur after bytes have been written. Consequently an error
record never asserts that no publication occurred, and successful earlier
batches remain subject to the original cache/readback contract. An interrupted
or unfinished span has `no_return_observed`, not a fabricated success.

The collector retains at most 64 records, with at most the original eight
members per batch. Overflow, missing clocks, backwards time or an unfinished
span makes diagnostic completeness false without changing the original store
result. There is no payload copy, hashing or per-call log I/O in the hook.
Clock reads, bounded metadata copies and thread-local bookkeeping still add
measurement cost and may change scheduling. Join records to their original run
receipt and exact source; an isolated trace is not proof of performance.

## Normal observer use

For one existing synthetic 8 MiB condition, preserving its three repetitions:

```sh
cargo run --manifest-path trillionnium/Cargo.toml --locked --release \
  -p trnm-data-availability --features normal-phase-observer \
  --example parallel_throughput_observer -- \
  --matched-io-v2 --ready-quantum-v1 64 --ready-batch-trace-v1 \
  --single-condition-v1 8388608 parallel_2_w64 on
```

The flag also follows `--ready-batch-v1`. It requires the observer build feature
and a ready-batch selection; it cannot combine with per-chunk phase flags.
Traced runs use new outer schemas with `ready-batch-traced` in their names.
The unchanged `window_w64` control has an empty, explicitly inapplicable batch
trace. All original deadlines, source owners, quotas, request windows,
repetitions and publication behavior are retained. Incomplete diagnostics make
the observer command fail while preserving the original operation results.

These new observations must not be inserted into or used to relabel historical
R6 data. Their purpose is to expose actual batch publication cost for later
properly controlled measurement, not infer time saved from fewer transaction
counts. The authoritative development plan remains
[TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).


## Retained source and historical qualification

This method document retains the original bounded research scope from
`9ea91dc336c4149bcb05fd7bd0d7f0ba3fe84453`. The maintained ordinary source still contains its
explicit storage API or example owner, with separately reviewed current
source and functional gates. Any quoted original performance, resource or
host observation remains tied to its original source, binary, inputs, and
host; it is not newly executed, inherited as a current qualification,
or promoted to production authority. The original raw observations are
retained only through their historical source identity.
