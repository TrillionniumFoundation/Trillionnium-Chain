# R8 bounded scheduling for ordinary Cell storage

Date: 2026-12-21 (America/New_York). Status: explicit development candidate;
default Q1 and production qualification remain unchanged. This document covers
normal P2P byte retrieval and existing SQLite publication only.

## Source lineage

The lineage base is `1063f4d8a3a7fb0f45c2d086225c8dbdeafbecdc`, the published R6
service-quantum implementation. That commit alone does not contain R7. This
candidate explicitly carries forward the ten R7 ordinary storage source files
from the retained preparation archive, including the batch-publication observer
and its normal tests. Their original byte identities are retained separately.
It then adds the scheduled API, scheduling observer, explicit CLI selection and
normal functional tests described below. No old R7 execution is relabelled R8.

R7's retained primary 32 MiB, two-peer, source-budget-on comparison had a Q64/Q1
geometric mean goodput ratio of approximately 0.763792959. Smaller payload
conditions differed. A smaller number of publications did not establish faster
end-to-end retrieval, and these results do not prove every Q64 schedule inferior.
The new candidate must receive its own frozen source, binary and process records.

## API and unchanged default

`fetch_cell_bep52_storage_parallel_ready_scheduled_v1` accepts an explicit
`CellBep52StorageServiceScheduleV1`:

- `PerPeerBurst(SingleStep)` or `PerPeerBurst(UpTo64Steps)` keeps the original
  burst order and adds the new bounded scheduling observations.
- `RoundRobin(SingleStep)` or `RoundRobin(UpTo64Steps)` chooses the bounded
  interleaving below with the same observations.

The earlier per-chunk, ready-batch and ready-quantum APIs retain their original
entry points, defaults and no-new-timestamp path. The new API does not change a
wire format, release identity, storage schema, owner lifetime or install grant.
There is no automatic selection based on a measured result.

## One outer round

The existing setup advancement runs once before data service. At most eight
active peers then form the fixed candidate set for this outer round.

1. Each still eligible peer gets at most one call to its original nonblocking
   `ActivePeer::step` per small sweep. The original assignment is attempted
   only on that peer's first visit; it still reserves its original chunk buffer
   through the caller-owned session.
2. An actual step attempt increments the same service count, including an
   attempt that returns an error. No attempt count is refunded or reset by a
   subsequent sweep.
3. A complete chunk must pass the original binding verification and absolute
   deadline check before its digest enters the ready set. A ready peer is
   skipped for the rest of this round and cannot obtain a second chunk.
4. Failed peers retain a fixed slot until the sweeps finish. Their original
   refusal is recorded and assignment is released. The failed slots are removed
   in descending index order afterwards. Publication selects stable chunk
   digests; vector compaction cannot reinterpret an earlier ready slot.
5. A full sweep without actual network progress ends the inner loop immediately.
   There is no inner sleep, polling wait, setup wait, new admission or wait for
   a larger batch. At most Q sweeps occur.
6. Already ready chunks are borrowed by the unchanged
   `put_chunk_batch_with_deadline`. Only its successful return permits removal
   from `missing`/`assigned` and incrementing successful publication counts.
   The original outer no-progress sleep remains in its original location.

Staging totals are scanned only when a peer can first receive an assignment.
Later sweeps neither assign nor rescan the payload set. This reduces redundant
metadata scans from O(P²Q) to O(P²), without changing the staging reservation.

## Bounds and state obligations

Let P be the fixed active-peer count and s_i the number of started steps for peer
i in this round. With `Phi = sum_i max(0, Q - s_i)`, each attempted step decreases
Phi by one. A completed or failed peer only leaves the eligible set. The finite
outer sweep loop therefore implies `s_i <= Q` and total calls `<= P*Q <= 512`.
A continuously progressing peer cannot cause unlimited probes of another peer.
This is a call bound, not a frame count, byte bound or hard wall-time guarantee.

Each peer still owns at most one original chunk buffer. The new ready tags,
timestamps, call counts and failure flags have eight slots and contain no extra
payload. An incomplete failed buffer can remain until this round ends and is
included in the original staging sum. No detached worker or socket is added.

All steps continue to use the original request/choke deadlines and the one
caller's absolute session deadline. The original connection, byte, frame,
source-work and staging budgets remain cumulative. Cache re-entry verifies the
stored bytes; it does not invent a new owner, reset a deadline or refund work.

The existing writer permit, sidecar checks, pager settings, zero-WAL checkpoint,
`BEGIN IMMEDIATE`, quota triggers, FULL commit and postwrite checks are retained.
The checkpoint is part of the existing physical WAL/SHM reservation, not a knob
removed for this experiment. No network service or payload construction happens
inside the writer transaction. Final ordered payload verification and the
original completed-fetch recording remain mandatory.

A batch error is returned directly. A precommit failure can roll back that batch
while earlier batches remain. A commit or postcommit error may occur after bytes
were written; `Err` never means that the store necessarily contains no new bytes.
Failed fetches have no successful aggregate scheduling report. Reopening and
reading a store demonstrates that test's persisted bytes, not power-loss safety.

## Measurement namespace and meaning

The observer accepts `--matched-io-v2 --ready-schedule-v1 burst 1`, `burst 64` or
`round-robin 64`; optional normal batch diagnostics use the existing feature and
`--normal-batch-phase-v1`. The selection is validated before fixtures or network
effects. Distinct `trnm-bep52-ready-scheduled-...-v1` schemas prevent inheritance
of old quantum experiment identities. Windowed control rows explicitly mark
scheduling inapplicable.

All scheduled arms count outer rounds, actual attempts, per-peer maximum calls,
maximum calls per round and maximum calls in rounds without network progress.
The latter must be at most P. Round-robin-only sweep counters are zero for burst
arms. Counter overflow is sticky incomplete, never a valid zero or refund.

Every binding-verified ready chunk gets one timestamp. Two identical bounded
histograms measure ready-to-original-store-call-start and
ready-to-successful-store-call-return. Each has sample count, sum, exact maximum,
seven inclusive nanosecond bounds and an overflow interval. These are coarse
latency intervals, not exact p95/p99. Store-return latency includes the complete
original call; it is not exclusive SQLite commit or fsync time. Parent timings
and their nested subphases must not be added together.

## Functional verification and performance separation

The scoped normal tests exercise all four explicit choices, one/two/three peers,
original 4 MiB chunks, reopened byte comparisons, same-owner all-local re-entry,
partially cached input, valid reversed replies and legal choke episodes. They
also exercise ordinary connection closure in the middle of the peer list, actual
capacity refusal, source delays that create empty sweeps, publication before the
next original chunk request, and a request timeout followed by valid work under
the same remaining owner. Existing positive quantum and ready-batch tests remain
separate. Default and normal-observer feature builds and strict Clippy are
recorded as their own commands; they do not imply performance improvement.

The preregistration fixes the original full 36-observation matrix, with the
32 MiB/two-peer/source-budget-on condition primary. A is observed burst Q1,
B observed burst Q64 and C observed round robin Q64. Mirrored blocks
`ABCCBA`, `BCAACB`, `CABBAC` balance pairwise ABBA order and produce six independent
process invocations per arm. The three repetitions inside one process share
owners and are not three independent process samples. A final mirrored block
disables only the normal batch collector in the same binary to check directional
sensitivity. All successful and failed rows, exits, raw output, source/binary
identities, CPU records and actual SQLite filesystem paths must be retained.

The frozen preregistration contains the exact advancement thresholds. Any failed
identity, functional, completeness, throughput, CPU, latency or resource gate
prevents advancing the performance candidate. Even passing the complete native
comparison would leave default Q1 unchanged. This is a single-host loopback
experiment with synthetic tensor bytes and warm/unspecified source page cache;
it does not qualify WAN throughput, complete real-model access, service-wide
admission, independent custody, consensus or production activation.


## Retained-source scope

This original bounded-storage research document and the associated runner and
read-only analysis methods are retained from
`728e813b9900dedf448ed0be2a083cc34afbb70d`. Historical preparation archives,
raw observations, failed runs, preregistration and measured binary identity
remain in their exact ancestor, rather than being copied into this maintained
checkout. The old R8 cancelled cohorts remain incomplete. The original R9
24-process performance cohort had not started; neither restored source nor a
functional gate completes that cohort or establishes a throughput benefit.
The maintained native source has its own independently gated current identity.
