# Signed Head on a local development node

At public [commit 660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e), eight of ten original runs stopped on `REMOTE_RETRYABLE:BUSY:Duplicate`. Three separately paced controls each completed 256 calls with the original server library. **The original uninterrupted 256-call requirement remains open.** This is an allowlisted, classical, single-client loopback exercise. Height stayed zero. No transaction, model update, work verification or finality entered either workload.

## What the original ten runs establish

The included `unpaced-original.jsonl` is byte-identical to the prior observation journal `native-batch-final/head.jsonl`. No runs were selected out. These repeats are separate from the Node test inventory. The upstream test issues sequential calls without a waiting interval, logs three cumulative checkpoints, and joins the server before panicking on the first error. Only runs 7 and 9 finished.

| Last cumulative checkpoint | Runs | Successful calls per run | Additional BUSY calls per run |
|---|---|---|---|
| None | 1 | 0–15 | 1 |
| 16 | 3 | 16–63 | 1 |
| 64 | 4 | 64–255 | 1 |
| 256 | 2 | 256 | 0 |

Given an intact journal, the last printed checkpoint gives a lower bound. The next unprinted checkpoint minus one gives the upper bound. The first interval deliberately uses zero as a conservative log-only floor. Summing **disjoint runs** gives 816–1,736 successes, 824–1,744 calls issued, and 8 observed BUSY responses. The BUSY fraction of calls issued lies between 0.458716% and 0.970874%. The planned 2,560 slots include calls never made. The bounds describe this stopped sample only and carry no probabilistic guarantee.

| Prefix | Runs reaching it | Median of run upper medians, ms | Same statistic for the two full runs, ms |
|---|---|---|---|
| 16 | 9 | 5.146 | 4.149 |
| 64 | 6 | 4.566 | 4.412 |
| 256 | 2 | 4.952 | 4.952 |

Each run uses zero-based sorted index `n/2`. These nested prefixes cannot be added as separate requests. The eight aborted processes took 4.469 seconds in total from their rounded observations. That includes setup, successful requests and teardown. For a checkpoint of size n with upper median m and maximum x, its successful calls used at least `(n/2 − 1)m + x` nanoseconds. Subtract this floor at the latest checkpoint from each enclosing process interval, adding 1 ms per aborted process for rounding. Under the shared monotonic clock assumption, 3.576 s is a loose ceiling on the **sum** of the eight BUSY call durations. Their actual latency, CPU and ordinals were never printed.

## Where the work happens

The following source locations are relative to `trillionnium/crates`. File hashes are in `source.json`.

| Stage | Evidence | Counting rule |
|---|---|---|
| Original caller | `trnm-pon-node/src/store/authenticated_replay_tests.rs` 178–265 | Each successful call checks height, audit row count and nonce. The first error ends a run. |
| Signed request | `trnm-pon-node/src/ingress.rs` 511–545, 1812–1826, 1927–1940, 2316–2359 | A fresh socket is accepted, and request signature and session are verified before permit acquisition. |
| BUSY | `trnm-pon-node/src/ingress.rs` 553–577, 1959–1987, 2358–2370 | The authenticated branch counts busy, signs a nonterminal refusal and the caller verifies it. The nonce advances only for a terminal response. |
| Permit | `trnm-transport/src/proof_admission.rs` 39–81, 121–135 | An active payload digest in the same ingress class gives Duplicate. The permit is released on drop. This classification is independent of the replay nonce. |
| Successful reply | `trnm-pon-node/src/ingress.rs` 2048–2120 | Dispatch, acknowledgement persistence, completion accounting, socket write and scope exit occur in this order for the successful fresh call. |
| Reopen | `trnm-pon-node/src/store.rs` 232, 2882–2897, 2912–2925, 7233–7248 | Count sessions, pending requests, identity rows and retained responses independently. |

The eight refusals therefore imply eight additional client signs, server request verifications, server reply signs and client reply verifications on the fixture path. They stop before a new durable reservation or Head dispatch. The server's `authenticated_requests` metric counts later outcomes, so that counter alone misses the cost of these verified refusals. The permit's scope includes the reply write. The original journal lacks permit-release timestamps. It cannot identify the scheduling sequence for each failure or establish a general remedy.

## Paced interoperability control

A separate external caller links the exact cached Node library used by the default `native_node` integration test. It uses fresh ephemeral local development identities and a fresh temporary directory per run. The caller binds only to an ephemeral IPv4 loopback address, sends one valid request at a time, sleeps at least 160 ms after each successful response except the last, and stops at the first error without retry. The original 60 s server lifetime and all original completion, per-call and retention requirements remain. The public `Node::stats` fields expose the original internal count tuple. A separate read-only SQLite count checks the 16 retained responses after reopening. The external 80 s process guard includes startup and teardown.

| Run | Successful / issued | First call to last reply, s | Inside calls, s | Between calls, s | Upper median, ms | p95, ms | Maximum, ms |
|---|---|---|---|---|---|---|---|
| 1 | 256 / 256 | 51.418 | 10.173 | 41.245 | 13.132 | 202.275 | 746.722 |
| 2 | 256 / 256 | 49.187 | 7.920 | 41.267 | 10.716 | 196.119 | 421.075 |
| 3 | 256 / 256 | 52.520 | 11.273 | 41.247 | 7.147 | 134.448 | 4,285.269 |

- Each run recorded 256 sockets, 256 authenticated and completed requests, zero busy, replay, rejection or W1 calls. Reopen found one session, zero pending, 256 identity rows and 16 retained response bodies. Directory-entry lengths at 16, 64 and 256 calls summed to 605,456, 2,088,656 and 4,599,384 bytes, respectively. These sums include SQLite sidecars and do not measure physical write volume.
- The 768 calls occupied 29.366482 s. Measured gaps occupied 123.758982 s. Over 153.125463 s of observed windows, the scheduled client achieved 5.0155 calls/s. Its pooled upper median was 9.757879 ms, with nearest-rank p95 of 191.780672 ms and p99 of 460.048394 ms. The receipt CPU time covers the entire process, including listeners and startup. This measurement cannot isolate per-stage CPU or establish saturation capacity.
- The baseline used the original test binary. The control used an independently linked caller, fresh identities, logging and a deliberate gap on a shared Linux host. The groups were collected at different times. Three complete runs do not establish that pacing alone caused the difference, that a particular delay is sufficient, or that the original requirement now passes.

## Offline cost of counting completed history

The fresh admitted request takes two independent recovery paths in `trnm-pon-node/src/store.rs` 2732–2758 and 2823–2840. The completed-prefix query is at 365–377. A separate upstream test checks the two recovery calls at `src/store/authenticated_replay_tests.rs` 67–76. With one session, dense fresh requests and no restarts, successful request i has i−1 prior completions at both checks. Across N requests the query matches `2 × sum(i−1) = N(N−1)` rows, counting repetitions. Retiring response bodies after 16 preserves completion status in the predicate.

`count_prefix.rs` runs just that query twice per synthetic row in memory using the matching bundled SQLite 3.54.1, exact two table declarations and 16-body retirement rule. It uses SQLite statement VM-step counters. It excludes inserts, updates, other predicates, the node, and all socket and signature operations from the counted statements.

| N | COUNT statements | Cumulative matching rows | Cumulative VM steps |
|---|---|---|---|
| 256 | 512 | 65,280 | 457,997 |
| 512 | 1,024 | 261,632 | 1,833,229 |
| 1,024 | 2,048 | 1,047,552 | 7,336,205 |

The quadratic logical work is specific to the successful history checks. VM steps are implementation-dependent and give no wall-time attribution to a refusal. Future instrumentation should report attempt ordinal, validation, permit acquisition and release, reservation, dispatch, acknowledgement persistence and response timestamps even when a run stops. Preserve both independent checks across the mutable dispatch boundary. Any proposed history index needs separate equivalence evidence for continuity, pending state, reopen and response retention.

## Reproduce

Use Python 3.11 or later. From this folder, check all frozen evidence offline. The optional source check reads the pinned public source tree.

```sh
sha256sum -c SHA256SUMS
python3 -B verify.py
python3 -B test_verify.py
python3 -B check_sources.py "$PUBLIC_SOURCE_ROOT"
```

For new local controls use Linux and the existing trusted integration cache. The observed environment used Rust 1.95.0 with Cargo incremental off, test debuginfo off, default features, package test optimization level 0 and 512 codegen units for trnm-pon-node. The full upstream Cargo.lock digest is in `source.json`. The cache came from Cargo's locked offline test build selecting `native_node`, `native_owner_observation` and `maintenance_paired_conformance`. Set `NATIVE_NODE_JSON` to that build's `debug/.fingerprint/trnm-pon-node-*/test-integration-test-native_node.json`. Set `OUT` to a new external directory. The helper follows existing Cargo fingerprints and links only the standalone controls with rustc. It does not rebuild the service. Compare library hashes with `build.json` for local artifact identity. Rust paths and compiler differences can change hashes across hosts.

```sh
mkdir "$OUT"
python3 -B link.py "$NATIVE_NODE_JSON" "$OUT/paced" > "$OUT/build.json"
python3 -B collect.py "$OUT/paced" "$OUT/runs"
python3 -B verify.py "$OUT/runs" > "$OUT/summary.json"
python3 -B link.py "$NATIVE_NODE_JSON" "$OUT/count_prefix" --sql > "$OUT/build-sql.json"
"$OUT/count_prefix" > "$OUT/sql.csv"
cmp "$OUT/sql.csv" sql.csv
```

The collector preserves partial evidence and stops on the first failure. The summary checker requires three complete runs. It never substitutes the paced verdict for the original journal. Package digest checks demonstrate local consistency only. No source checkout, service changes, credentials, databases or executable binaries are bundled.
