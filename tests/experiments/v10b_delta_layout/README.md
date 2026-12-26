# A fresh-ledger comparison of V10b delta table layouts

**The primary-key layout saved 19–20 SQLite pages in these ledgers. The runs do not demonstrate a receiver speedup.** Admission plus activation was slower in three of four paired 128-block replays. Even the unchanged Legacy producer took 2.1–4.6% longer for its admission and activation in the four processes running a keyed receiver. Machine conditions and shared-process effects preclude a clean attribution of small time changes to table layout. Retain the existing schema on this evidence.

## Observations

SQLite 3.54.1 reported `SEARCH deltas USING INDEX sqlite_autoindex_deltas_1 (block=?)` on the original ledger and `SEARCH deltas USING PRIMARY KEY (block=?)` on the keyed ledger. The original page count includes both table and automatic index. The keyed count includes the primary structure. Both repetitions at each load reproduced the page counts exactly. Each page was 4,096 bytes and there were zero free pages after reopening.

| Transfers per populated block | Original table + index | Keyed table | Delta reduction | Original entire receiver | Keyed entire receiver | Entire receiver reduction |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 36 + 24 | 41 | 31.7% | 2,207 | 2,188 | 0.86% |
| 256 | 36 + 26 | 42 | 32.3% | 2,979 | 2,959 | 0.67% |

Each entry with two times below gives **original / keyed** in milliseconds across the entire run. The last column is keyed receiver time divided by original receiver time. The insertion interval and all commit calls are nested in the receiver interval.

| Load | Pair | Receiver | Delta stage | Insertion loop | Commits | Receiver reopen | Receiver ratio |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 0 | 6081.36 / 6461.93 | 1706.09 / 1813.22 | 7.55 / 7.89 | 24.39 / 25.69 | 41.83 / 38.98 | 1.0626 |
| 64 | 1 | 6003.42 / 6379.19 | 1687.26 / 1806.58 | 7.29 / 7.41 | 23.66 / 24.97 | 30.66 / 31.66 | 1.0626 |
| 256 | 0 | 7018.96 / 7258.95 | 1581.88 / 1616.07 | 7.38 / 7.46 | 24.77 / 25.15 | 46.63 / 40.19 | 1.0342 |
| 256 | 1 | 6869.52 / 6779.18 | 1538.91 / 1512.69 | 7.42 / 6.90 | 24.99 / 24.26 | 38.28 / 48.47 | 0.9869 |

Every full run wrote 792 logical rows. During admission and activation it observed 155,176 delta rows across 26,432 delta calls, made 384 history calls and completed 128 admission commits and 128 atomic commits. Page placement did not reduce this repeated work. The single faster pair saved 90.34 ms in total, with 26.22 ms inside delta and 64.11 ms outside. In the three slower pairs the additional delta interval accounted for 34.19–119.32 ms of a 239.99–380.57 ms increase. In the separate fixed-snapshot comparison the keyed delta stage was faster in 71 of 128 matched rounds. The complete history walk was faster in 65. Both signs occurred at both loads.

The keyed selector performs a text match and replacement whenever the owner requests its DDL. This can add cost on [storage context checks](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L2970). No correction was applied. The diagnostic walk calls the existing native reader. A future comparison could interleave both layouts' reads against two open, immutable snapshots within one process. That could better control scheduling variation. Neither additional pages under larger payloads nor migration costs were measured here.

## Scope and placement

The [delta timing experiment](../v10b_delta_stages/) found the cursor interval to be the largest measured component of a complete delta walk. It did not separate the SQLite virtual machine, index navigation, row lookup and driver. Here a single new-ledger layout change tests whether the same projection costs less end to end. No multiplication of timings from different experiments is used.

The default [table](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L119) has the composite primary key `(block,key)`, two explicitly non-null key columns and nullable blobs for the old and new values. The keyed treatment adds only `WITHOUT ROWID`. This organizes the table by the composite key. The baseline can seek using the automatic index and still needs the table values. The alternative can read both values from the primary structure. [The bounded query](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L264) retains its type and size projections, indexed block predicate and key order. The actual reader checks SQL types, limits, ordering, JSON and canonical bytes on every visit. The experiment does not change any of these operations.

[The generator](layout_setup.py) edits only two files in a clean disposable V10b copy. It appends the ignored test and adds four gated `cfg(test)` regions in the store owner. [The selector](selector.rs.in) is set once by this exact test before creating either ledger. Both settings use one test binary, separate processes, distinct temporary directories and new databases. All other tests retain the normal layout when the selector is unset. Only the AuthenticatedV1 receiver can take the keyed branch. Its [DDL selection](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L1371) feeds the original schema identifier, creation intent, metadata and exact schema check at [open](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L2000). The Legacy producer always uses the original layout.

The two measured schema identifiers **must differ**. An existing AuthenticatedV1 directory with the old identifier cannot be switched by rerunning this test or editing its metadata. No in-place migration or production-compatible upgrade is attempted. A versioned migration would require separate source and destination lifecycle checks, typed row and root reconciliation, clean restart, interruption and rollback testing. Any downstream assumption about row identifiers would need explicit review.

## Measurements and checks

* Each run replays the [same public development histories](../v10b_history_scaling/) with eight workers. The two short fixtures cover 16 blocks and 640 distinct transfers. Each full run covers 128 blocks, 80 of them carrying 64 or 256 transfers between the same four accounts. Repeated runs, rechecks and two stores add no distinct transfers. The first pair in each load reverses order in the second pair. The other load starts with the opposite order.
* The parent fixture checks packet identity, state, work, targets, rewards, confirmation queries and recovery. After clean close and reopen, a [new cross-check](layout.rs.in) compares all logical delta rows in explicit block and key order between the two stores, with typed equality before producing a digest. It checks the actual receiver DDL, rowid mode, expected native metadata, WAL journal mode and full synchronization. Query plans and page statistics are collected outside measured replay and reopen intervals.
* An extra timer brackets the original [insertion loop](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L5269) once per admitted receiver block in both treatments. It covers statement acquisition, state merging, progress, canonical encoding, insertions and building the expected rows. It excludes later readback and commit. A thread-local slot must be filled exactly once and consumed by the admitting thread. Original outer timings, per-stage observations and SQL commit clocks remain in place. Each insert count must match the independent per-height fixture schedule.
* The [checker](verify_layout.py) compares every user-visible replay history, every due confirmation answer, pool charges and all 52 non-time observations for admission and again for activation at each height with the pinned earlier replay. The normal replay is followed by independent complete reads in one read-only SQLite transaction per ledger. At tips 48 and 128 each layout runs eight rounds with delta arithmetic warm or cleared, rewarming before each trial. The earlier factorial's callback, byte, hit and call observations must match in every setting. The 16-block smoke trial instead uses tip 16 for one round in each setting.
* `receiver` sums native admission and activation elapsed times. The sum of the native delta stage intervals within those two sequential calls is `delta`. With `outside_delta = receiver - delta`, the gross saving in delta time minus the increase outside delta equals the net receiver saving, checked on integer nanoseconds. Other named clocks overlap their parent calls. They must never be added to receiver time. Reopen and confirmation requery are measured separately. `online_fixture` also includes producer work, encoding, probes and user observations. It excludes the final close and reopen.
* A paired whole-run ratio uses keyed time divided by rowid time within the same load and pair. Fixed-snapshot walk ratios pair rounds by tip and retention setting and then take their median. These are descriptive comparisons from two process pairs per load. Repeated walks share their snapshot. They are neither independent production samples nor a sustained throughput estimate. Page counts use logical SQLite pages at the stated points. They exclude filesystem allocation, WAL traffic, transient writes and cache pressure.

## Reproduction

Use Python 3.11+ from the repository root with the linked experiment directories. The [receipt](observations/receipt.json) pins the revision, code generation inputs, before and after file digests, test name and exact size and digest of each original output. Each reversible sample uses the existing history archive. Each table record holds its layout report and walk rows. The [summary](summary.json) excludes smoke cases.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_delta_layout"
python3 -B "$d/test_layout.py"
python3 -B "$d/verify_layout.py" "$d/observations"
python3 -B "$d/layout_summary.py" | cmp - "$d/summary.json"
```

For the source check and fresh native trials, use an independent clean detached [V10b checkout](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c) in COPY on Linux. Use a fresh target, the same installed Rust 1.95.0 and offline locked dependencies. The opt-in test requires its exact filter and one test thread per process.

```sh
set -eu
python3 -B "$d/test_layout.py" --source "$COPY"
python3 -B "$d/layout_setup.py" "$COPY" --apply-to-copy
work=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
export CARGO_TARGET_DIR="$work/target" RAYON_NUM_THREADS=2
run_layout() {
  (cd "$COPY" && bash scripts/project-preflight.sh --audit)
  (cd "$COPY/trillionnium" && TRNM_LAYOUT="$1" TRNM_FACTOR_BATCH="$2" TRNM_FACTOR_LENGTH="$3" \
    TRNM_FACTOR_OUTPUT="$work/$4-$1.json" cargo test --offline --locked -p trnm-pon-node --lib \
    store::native_authenticated::history_arithmetic::tests::delta_layout::measure_delta_layout \
    -- --exact --ignored --test-threads=1)
}
run_layout rowid 64 16 smoke
run_layout keyed 64 16 smoke
python3 -B "$d/verify_layout.py" "$work" --smoke
run_layout rowid 64 128 full-64-0
run_layout keyed 64 128 full-64-0
run_layout keyed 64 128 full-64-1
run_layout rowid 64 128 full-64-1
run_layout keyed 256 128 full-256-0
run_layout rowid 256 128 full-256-0
run_layout rowid 256 128 full-256-1
run_layout keyed 256 128 full-256-1
python3 -B "$d/verify_layout.py" "$work" --pack "$work/data"
python3 -B "$d/layout_summary.py" "$work/data"
```
