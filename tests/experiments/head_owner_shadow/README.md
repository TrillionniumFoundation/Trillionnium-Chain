# Read-only observation of two live development stores

At [public revision 660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e), two fresh Node stores completed **512 signed Head calls**. The original library performed admission, reservation, dispatch, acknowledgement persistence, response verification and cold recovery. An independent observer compared the journal counts to a local TEMP summary on 1,462 snapshots. All comparisons agreed. Of 512 signed replies showing one pending request during dispatch, the observer sampled 434 intermediate database states directly. The other 78 remain unobserved at that stage.

This checks a legal single-client sequence and orderly restarts. It does not qualify an in-process cache, establish continuous service under load, resolve earlier unpaced BUSY responses, or measure transaction or training throughput.

## What ran

- The standalone Linux caller links the previously built, default-feature `trnm_pon_node` library used by the public `native_node` integration test. Its digest is recorded in `build.json`. No changes were made to the library or Node source. The two original writer paths are internal. The caller reaches them through the public `serve_authenticated` and `call_authenticated` APIs.
- Each profile owns a fresh temporary directory and ephemeral development identities. The first uses `Node::open`, the second `Node::open_with_authenticated_state`. These are independent persistent state backends, each using the classical authenticated development transport. Only one service and one client operate at a time. Each request uses the next nonce and an ephemeral IPv4 loopback socket. There is no retry. The caller stops on any failure and joins its server.
- Each store runs three separate service intervals of 16, 48 and 192 calls. It is closed after call 16 and call 64, reopened for the next interval and reopened once more after 256. Each service has a 60 s lifetime. At least 160 ms elapses between successive calls. The six intervals have no uninterrupted 256-call verdict.
- The observer opens the existing Node file with SQLite's read-only flag, also setting and checking `query_only=ON`. It verifies WAL mode. A separate in-memory connection owns its own TEMP table. There are no triggers, journal writes or changes to service behavior by the observer. Observation and polling add host and I/O load.
- Before each interval and at final reopen, the observer independently walks the audit journal, checks contiguous ordinals, label lengths, state, body presence and retirement, and seeds a new TEMP summary. Only public ordinal counts and timings leave the fixture. No private keys, sessions, signed payload bytes, database files or machine paths are included.

## How to read the counts

The authenticated response reports the state returned by Head at dispatch. Each reply was verified through the original library and had height zero, one session, one pending request and a cumulative audit count equal to the call ordinal. The nonce advanced by exactly one. A subsequent read-only transaction saw the new acknowledgement and no pending request. Each final Node reopen and read-only cold walk checked one session, zero pending, 256 identity rows and 16 retained response bodies.

The observer reads a transaction snapshot before the request and after the verified reply. During the request it tries up to 80 local snapshots, sleeping 1 ms between attempts while the prior state remains. It stops at the first visible pending row, a completed request or the poll limit. On a directly observed pending transition, the TEMP table conditionally changes from (n−1,0) to (n−1,1). A verified terminal reply advances the TEMP frontier to (n,0), including when polling missed the pending state. Missed events produce no intermediate comparison. That distinction avoids filling gaps with inferred observations.

The first empty snapshot for each store has no session identifier, so it checks the empty table separately. With a session present, each comparison runs the upstream completed-prefix count, pending count and future-row check at one snapshot. The TEMP pair and the persistent frontier must agree with the counts. The aggregate receives transition information from the fixture ordinal, the directly observed pending field and the verified terminal reply. The two paths share those facts. This is a consistency check, with no independent proof of the original writer's integrity.

| Profile | Signed pending | Direct pending | Missed pending | Before with session | After reply | Nonempty cold | Comparisons |
|---|---|---|---|---|---|---|---|
| Legacy | 256 | 212 | 44 | 255 | 256 | 3 | 726 |
| AuthenticatedV1 | 256 | 222 | 34 | 255 | 256 | 3 | 736 |
| Total | 512 | 434 | 78 | 510 | 512 | 6 | 1,462 |

All six server reports reconciled the exact number of accepted sockets, authenticated requests and completed requests. Busy, malformed, rejected, replayed and W1 verification counts were zero. The signed pending count and SQL pending count describe overlapping evidence for the same requests. They must not be added as separate work.

## Observer statement cost and call latency

| Profile | Completed COUNT steps | Pending COUNT steps | TEMP read steps | TEMP update steps | Partial setup steps |
|---|---|---|---|---|---|
| Legacy | 650,957 | 474,024 | 6,534 | 10,296 | 8,564 |
| AuthenticatedV1 | 661,145 | 481,494 | 6,624 | 10,516 | 8,564 |
| Total | 1,312,102 | 955,518 | 13,158 | 20,812 | 17,128 |

The counts above are **observer-side SQLite statement VM steps**. The two COUNT statements were executed together on every sampled snapshot, including post-reply snapshots. The original owner uses an exact row lookup for a pending payload. Its internal query mix and connection differ from the observer. The setup column covers the ordered scan, TEMP table creation and initial insert. It omits opening, polling, phase reads, verification of future rows and retained-body counts, transactions, SQLite preparation and Rust work. The TEMP update runs in a separate memory database outside the writer transaction. No ratio of the columns is a Node speedup or CPU share. A production decision requires owner-integrated measurements and independent checks across both mutable operations.

| Profile | Ordinals | Direct pending / calls | Upper median ms | p95 ms | Largest ms |
|---|---|---|---|---|---|
| Legacy | 1–16 | 13 / 16 | 6.474 | 205.622 | 205.622 |
| Legacy | 17–64 | 39 / 48 | 9.705 | 87.360 | 151.511 |
| Legacy | 65–256 | 160 / 192 | 14.370 | 88.348 | 697.438 |
| AuthenticatedV1 | 1–16 | 11 / 16 | 21.205 | 68.472 | 68.472 |
| AuthenticatedV1 | 17–64 | 43 / 48 | 13.241 | 63.425 | 96.394 |
| AuthenticatedV1 | 65–256 | 168 / 192 | 10.455 | 206.158 | 610.776 |

For all 512 calls the upper median was 11.592 ms and nearest-rank p95 was 114.891 ms. Observations are from one sequence per profile, in fixed order, on a shared host using tmpfs. Time spent inside the caller API excludes deliberate gaps, cold opening and post-reply reads. Background observation can affect scheduling. The results cannot rank the two backends.

## Provenance and checks

All paths below are relative to `trillionnium/crates/trnm-pon-node` in the pinned source.

| Source | Meaning |
|---|---|
| `src/store.rs` 1622–1654 and 2174–2181 | Original owner entry points and query-only versus WAL settings |
| `src/store.rs` 365–419 and 2485–2519 | Recovery predicates and checks on open |
| `src/store.rs` 2732–2820 and 2823–2897 | Internal reserve and acknowledgement transactions with body retirement |
| `src/store.rs` 7233–7248 | Stats fields observed during dispatch and after reopening |
| `src/ingress.rs` 1142–1149, 1927–1988, 2048–2120, 2316–2370 | Head dispatch, admission, durable completion and verified nonce change |
| `src/store/authenticated_replay_tests.rs` 178–265 | Original uninterrupted test that remains a separate requirement |

Use Python 3.11 or later. The first commands are fully offline. The last reads the six pinned source files.

```sh
sha256sum -c SHA256SUMS
python3 -B verify.py
python3 -B test_verify.py
python3 -B verify.py --source "$PUBLIC_SOURCE_ROOT"
```

For a separate local run use Linux with Rust 1.95.0 and a matching trusted, already built integration cache. Set NATIVE_NODE_JSON to its `debug/.fingerprint/trnm-pon-node-*/test-integration-test-native_node.json`. The original cache used default features, locked dependencies, one Cargo job, incremental compilation disabled, no test debuginfo, package optimization level zero and 512 code generation units. Only the standalone caller is linked. Set OUT to a fresh directory. Never use a deployed data directory.

```sh
set -eu
mkdir "$OUT"
python3 -B link.py "$NATIVE_NODE_JSON" "$OUT/observer" > "$OUT/build.json"
RAYON_NUM_THREADS=1 "$OUT/observer" > "$OUT/calls.csv" 2> "$OUT/events.jsonl"
python3 -B verify.py "$OUT" > "$OUT/summary.json"
```

`calls.csv` contains one row per completed client request. The reads field counts local observation attempts during that call. The comparison and VM step counters are cumulative within each service interval. `events.jsonl` contains the six join summaries and two final reopens. Observation coverage and clocks can vary on a fresh run. `verify.py` checks the nine-step TEMP read and 22-step update recorded for the fixed SQLite 3.54.1 build. Other SQLite builds may require a separate calibration.
