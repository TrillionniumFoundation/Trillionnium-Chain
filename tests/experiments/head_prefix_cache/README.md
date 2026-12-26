# Transactional prefix counts on a synthetic SQLite journal

**Engineering finding.** With 1,024 sequential completions, replacing just the completed-prefix count reduced total SQLite VM steps by 56%. Median whole-run process CPU time fell from 1,149.334 ms to 756.844 ms. At 256 completions the same change increased median CPU time from 97.439 ms to 111.943 ms. Short histories and repeated cold opens can absorb any savings. Keep this as a separate development experiment until equivalence is established for the actual owner.

All results concern synthetic relational operations on fresh files. No Node service was built or modified. The experiment has no network, credentials, external database path, persistent schema change or release authority. It makes no prediction about signed Head latency, the BUSY rate, model throughput or transaction capacity. A BUSY refusal before journal admission skips the queries studied here.

## Source and control design

Public commit [660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e) provides two tables and ten SQL statements. `source.json` maps their exact lines in `trillionnium/crates/trnm-pon-node/src/store.rs`. The upstream owner has separate recovery operations at admission and acknowledgement. Each checks the completed history, pending state and absence of future rows. Lines 2174–2181 separate query-only observers from WAL writers. Lines 2485–2519 verify stored sessions on open. Lines 4438–4453 describe an existing local change-counter pattern. The experiment preserves the durable table declarations and all audit identities. Its only additional SQL object is a connection-local TEMP table.

The four treatments share two immediate transactions per request. Each transaction reads state and checks recovery under its own writer lock, then reserves or acknowledges. This places verification inside the transaction in all four arms. The upstream code takes the recovery observation before beginning the immediate write transaction. The model excludes concurrent writer scheduling and the work between the two transactions. A Node integration would need a separate lock, cancellation and deadline review.

| Arm | Incremental change from previous row | Retained operations |
|---|---|---|
| Original | Reference SQL under the common harness | Full completed count, no-pending count, exact pending bytes, future range and full retirement range |
| Prefix | Use the TEMP completed count, maintain both aggregates transactionally | Original pending checks, future range and full retirement range |
| Pending | Use the TEMP pending count for the empty-pending case | Exact row for a pending request, future range and full retirement range |
| Point | Retire the one newly expired response body by exact nonce | Exact pending and future checks, all identity rows, 16 response bodies once available |

Every run pre-seeds each synthetic session at zero completions with no pending request. Session and payload labels are opaque fixture values. They test byte equality only. The harness uses the two original write transitions and requires one affected row per expected update. The new TEMP update also requires the previous completion and pending values to match. Unexpected changes, absent rows or failed checks stop the run. `experiment.rs` never creates, drops or updates a persistent index.

## Correctness argument on the tested state space

For a session with h acknowledgements and pending bit q, the legal nonces are 1 through h+q. Rows 1 through h have status 1 or 2. A pending row, when present, has nonce h+1 and status 0. Status 1 and a retained response are required on the last min(16,h) acknowledged rows. Older rows have status 2, a response label and no response body. The aggregate is the pair (h,q) independently initialized by walking the ordered rows.

1. A fresh reservation appends exactly one pending row and changes (h,0) to (h,1). Both the aggregate and durable rows change within one transaction.
2. A successful acknowledgement changes the pending row to status 1 and (h,1) to (h+1,0). Before the transition every nonce below h+1−16 has already retired. For h+1 greater than 16, exactly one prior retained row satisfies the original range condition. Its nonce is h+1−16. Replacing the range with a point update relies on this **stronger retention invariant**.
3. The completed predicate therefore matches h rows. The next empty-pending predicate matches zero. Neither aggregate replaces the exact pending bytes or the future-row check. Prefix and Pending retain the original retirement predicate.
4. A transaction or savepoint rollback restores both main and TEMP state. The paired run checks both before rebuilding. Restart loses TEMP state. The first writer operation after a modeled rollback or observed generation change fully recomputes. A read-only handle must retain its own original checks.
5. Every cold verification uses the upstream counts and exact pending read plus an ordered walk checking contiguous nonces, identities, payload and response labels, statuses, retained bodies and total row count. No cached value establishes its own starting state.

The induction requires complete mediation of writes by the same owner, a stable session definition, and the stated legal transitions. The finite Python model separately enumerates 4,489 two-session states and 8,844 single-session transitions through 33 completions each. This includes 2,278 retirement transitions. SQLite behavior is checked by the paired runs.

A production proposal would need to invalidate on owner replacement, rollback uncertainty, restore, migration, revocation, change of generation or policy, unexpected writes, cache eviction and any failed commit. Revalidate authorization and canonical history before rebuilding, and stop on an unresolved disagreement. An in-memory aggregate cannot authorize a revoked session. The observed `data_version` and `total_changes` values are local consistency signals. They cannot establish integrity against arbitrary out-of-band changes. Coverage here includes orderly handoff of a legitimate committed change to a separate connection. It excludes real revocation, filesystem faults, crashes, concurrent administrators, full Node startup, authentication and durable media qualification.

## Observations

The same Rust executable produced two series. Each starts with three paired variants, followed by seven schedules, four consecutive treatment rotations and four arms. The two series yield 224 cost observations, eight per cell, and six separate paired runs. Median times use all eight samples. SQL step totals matched exactly across rotations and series. `summary.json` also retains timing ranges. The Linux host was shared, and its temporary filesystem was tmpfs. WAL and synchronous FULL were asserted. Disk persistence across power loss was outside the exercise.

| Completions per session | Extra opens | Original VM steps | Prefix | Pending | Point |
|---|---|---|---|---|---|
| 4 | None | 2,181 | 2,478 | 2,362 | 2,362 |
| 16 | None | 8,667 | 8,328 | 7,426 | 7,426 |
| 64 | None | 69,435 | 46,968 | 35,722 | 29,938 |
| 256 | None | 865,467 | 431,928 | 264,106 | 119,986 |
| 1,024 | None | 12,896,955 | 5,658,168 | 3,020,842 | 480,178 |
| 256 | Every 32 | 886,376 | 453,264 | 285,442 | 141,322 |
| 64 | Every 1 | 124,680 | 106,056 | 94,810 | 89,026 |

| Completions | Extra opens | Original CPU ms | Prefix | Pending | Point |
|---|---|---|---|---|---|
| 4 | None | 3.399 | 3.424 | 3.607 | 3.915 |
| 16 | None | 4.977 | 9.698 | 8.301 | 7.888 |
| 64 | None | 16.387 | 18.570 | 15.130 | 14.185 |
| 256 | None | 97.439 | 111.943 | 91.005 | 61.830 |
| 1,024 | None | 1,149.334 | 756.844 | 542.994 | 196.809 |
| 256 | Every 32 | 115.620 | 89.315 | 84.867 | 61.984 |
| 64 | Every 1 | 97.562 | 118.146 | 113.206 | 97.621 |

Each cost row includes opening and initializing the file, 2N transactions, the extra scheduled opens, one mandatory final reopen with full recovery, a final independent state check and connection close. The two clocks start just before initial opening and finish just after final close. VM totals sum all explicit prepared SQL statements via `SQLITE_STMTSTATUS_VM_STEP`, including TEMP updates, transaction controls, epoch queries, cold verification and the final check. SQLite's internal I/O, implicit cleanup, statement compilation and Rust work affect timing separately. Raw VM counters are operation counts for this SQLite version. Treat the CPU and wall results as local observations with wide ranges.

At N=1,024, Prefix still spent 2,654,734 VM steps on pending checks and 2,587,032 on retiring responses. Point reduced those terms to 17,408 and 46,368. Its TEMP and epoch operations together cost 106,514 steps. The 26.86-fold ratio of total VM steps translates here to a 5.84-fold ratio of median CPU times. At 64 completions with a reopen after each one, Point spent 61,092 of 89,026 VM steps in the cold group and showed essentially the same median CPU time as Original. These observations do not establish a fixed operating threshold.

With one continuously open connection the two completed-prefix counts visit N(N−1) matching rows across the request transitions. Prefix removes that term but leaves repeated scans for empty pending state and range retirement. The conditional point variant replaces each such scan with a bounded number of indexed operations. It still incurs index traversal, page maintenance and a full walk on each cold start. With a full rebuild every k completions, the visited history across cold starts grows on the order of N²/k + N. TEMP space follows the number of sessions. Persistent identity rows still grow with N.

## Reconciliation and reproduction

Each paired run executes a legal three-session schedule through 64 completions each. It compares original and TEMP counts 1,004 times, checks 36 savepoint rollbacks, 36 full rollbacks and four separate-connection handoffs. Nine opens and 76 invalidations require 85 full passes. They revisit 6,961 audit rows, including 126 pending rows and 3,384 retained bodies. These are repeated checks. The final durable state has 192 identity rows and 48 response bodies. Paired-mode statement counters describe the observed owner only. They exclude the independent writer's statements and are kept out of the cost comparison.

Use Python 3.11 or later. Run the following offline. The last command accepts the pinned public source root.

```sh
sha256sum -c SHA256SUMS
python3 -B verify.py
python3 -B state_model.py
python3 -B test_verify.py
python3 -B verify.py --source "$PUBLIC_SOURCE_ROOT"
```

For a fresh run use a Linux host with Rust 1.95.0 and the existing trusted Cargo test cache. `build.json` identifies rusqlite 0.41.1 with bundled SQLite 3.54.1, tempfile and rustix artifacts. Set the three RLIB variables to those matching files from the same dependency directory and OUT to a new external directory. Only the standalone caller compiles. Each CSV row uses a new temporary directory that is removed on close.

```sh
set -eu
mkdir "$OUT"
python3 -B link.py "$RUSQLITE_RLIB" "$TEMPFILE_RLIB" "$RUSTIX_RLIB" "$OUT/model" > "$OUT/build.json"
"$OUT/model" > "$OUT/runs.csv"
"$OUT/model" > "$OUT/repeat.csv"
python3 -B verify.py "$OUT/runs.csv" "$OUT/repeat.csv" > "$OUT/summary.json"
```

The verifier rebuilds the paired schedule from phase numbers, reconciles all cost groups and checks the treatment order and cold accounting. Fresh times can vary. The receipt and checksum files support local consistency checks. The package contains source and observations only.
