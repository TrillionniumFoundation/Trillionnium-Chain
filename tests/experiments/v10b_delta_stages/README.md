# Where the V10b history delta stage spends its time

**Advancing the SQLite result cursor was the largest timed interval in all 64 detailed walks.** At height 128 with the normal warmed pools it occupied 66.8% or 67.1% of the measured delta stage, depending on transfer load. The same stage occupied 39.9% or 30.3% of a complete walk through the original reader. These percentages have different denominators and observation costs.

The original reader ran a complete walk in 17.083 or 22.825 ms at height 128 with warm arithmetic. Clearing only the delta pool increased original delta time in 32 of 32 matched comparisons across loads and heights. Median within-round increases by group were 0.481–1.119 ms. This confirms that retaining leaf calculations already helps here. Most measured delta time remains outside leaf calculation.

| Transfers per populated block | Tip | Delta pool | Original walk ms | Original delta ms | Detailed delta ms | Cursor ms | Cursor share | All SQL share | JSON share | Leaf share |
| ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 48 | Warm | 3.657 | 2.254 | 2.351 | 1.735 | 73.6% | 79.4% | 8.3% | 0.0% |
| 64 | 48 | Cleared | 4.195 | 2.783 | 2.929 | 1.838 | 62.7% | 67.4% | 6.9% | 15.8% |
| 256 | 48 | Warm | 3.896 | 2.286 | 2.383 | 1.752 | 73.6% | 79.1% | 7.8% | 0.0% |
| 256 | 48 | Cleared | 4.493 | 2.851 | 2.981 | 1.880 | 63.2% | 67.8% | 6.9% | 15.8% |
| 64 | 128 | Warm | 17.083 | 6.812 | 7.098 | 4.730 | 66.8% | 72.2% | 8.1% | 9.0% |
| 64 | 128 | Cleared | 18.016 | 7.693 | 7.967 | 4.928 | 61.9% | 66.8% | 7.4% | 16.9% |
| 256 | 128 | Warm | 22.825 | 6.910 | 7.282 | 4.829 | 67.1% | 72.3% | 8.1% | 9.0% |
| 256 | 128 | Cleared | 24.106 | 8.012 | 8.119 | 5.062 | 62.3% | 67.0% | 7.2% | 17.0% |

Times are medians over eight rounds. Each share is the median within-walk fraction of the **detailed** delta stage. All SQL includes cursor time, statement acquisition, binding, typed conversions and bounds checks. The cursor interval includes SQLite virtual machine work on the [bounded projection](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L264), database access and the driver. It does not isolate storage latency or any one SQL operation.

**Instrumentation changes elapsed time.** Across the eight groups the median delta-wall ratio of the copy with timers disabled to the original reader ranged from 0.993 to 1.019. Enabling the region timers cost 3.1–5.3% relative to the disabled copy by that measure. Running the empty timers cost 3.5–5.4%. At height 128 the warm cursor's paired interval minus its immediate timer control was 4.711 or 4.811 ms. This subtraction only tests sensitivity to clock cost. It leaves instruction placement, machine conditions and bookkeeping effects unresolved. The whole-walk and native stage clocks remain separate from the new intervals.

The [original table](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L119) has a composite primary key on block and key and a separate rowid. A useful follow-up would compare independent fresh ledgers with the original layout and a primary-key-organized layout, preserving every SQL expression and validation. It would have to include write, page and recovery costs. These data measure neither that change nor any gain in transaction, model publication or training throughput.

## What the controls measure

[The previous factorial](../v10b_history_factorial/) isolated the benefit of retaining arithmetic in three independent pools. This experiment asks what still happens inside the delta stage. All eight treatments run in the same test binary. Each treatment starts with a fresh native arithmetic cache, performs one untimed complete warm-up and either keeps its delta entries or clears only those entries. Record and packet retention stays on. A cleared delta pool does **not** imply a cold SQLite or operating system page cache.

| Low two mask bits | Reader | Clock placement |
| --- | --- | --- |
| 0 | Original `verify_history_with_cache` | Original aggregate clocks only |
| 1 | Test copy of four functions | Region timers disabled |
| 2 | Same copy | One timer per measured operation |
| 3 | Same copy | Immediate start and stop before each operation, with the entire operation still executed |

The high mask bit 4 selects clearing after warm-up. The native stage clocks remain on in all modes. Within each height and transfer load, eight rounds place each mask in every slot once and each ordered pair of distinct masks in adjacent slots once within rounds. Heights alternate first position. All ratios pair the **same round**. Extremes describe those eight observed ratios. Repetitions on the same ledger share one process and one database snapshot. They cannot justify independent-sample uncertainty estimates.

[Preparation](delta_setup.py) appends a single ignored Rust test to a fresh detached [V10b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c) test file. It derives the measured functions directly from the original [delta visitor](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L273), [root reconstruction](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L344), [record binding](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L614) and [history walk](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L822). A [separate check](test_delta.py) erases the inserted calls and temporary bindings and requires all four function texts to return byte for byte. The original SQL projection and bounds, typed reads, ordering, canonical comparisons, row limits, leaf eligibility, tree arithmetic, progress, state and genesis checks stay in place.

Each full run first constructs and reopens two native development stores using the same [128-block histories](../v10b_history_scaling/). The ordinary replay covers 5,120 or 20,480 transfers and checks packet identity, state, target, work, expiry of pending rewards, confirmation answers and recovery. The checker compares all 52 non-time observations for **each** of admission and activation at every height. A separate 16-block smoke run covers 640 transfers. It does not enter the timing summaries.

After recovery the AuthenticatedV1 receiver opens a single SQLite read transaction under `query_only` per ledger, reads its tip and block count and checks data version, changes, ownership and transaction scope before rollback. Both measured ancestor heights refer to that 128-block ledger. An unmeasured reference walk without the optional cache fixes callback counts. Each subsequent walk checks the callbacks, warmed and ending pools and unmodified native verifier result. [Offline checks](verify_delta.py) additionally match the corresponding prior factorial treatment for tip, round, starting pool, hits, byte counts, calls and progress. There is no live writer or cross-transaction cache of verification decisions.

## Reading the counters

For tip height `h`, the ancestor walk visits `h + 1` records including genesis. Its final state check verifies genesis again through the original reader. This last call has zero delta rows and contributes to the native total of `h + 2` delta stages. Only the ancestor walk receives sub-timers. All sub-intervals are disjoint.

| Height | Actual rows | Present values | Warm hits | Warm misses | Cleared misses |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 72 | 128 | 72 | 0 | 72 |
| 48 | 272 | 467 | 272 | 0 | 272 |
| 128 | 792 | 1,347 | 416 | 376 | 792 |

Ten of every sixteen blocks carry transfers between four existing accounts at both loads. Supply and a new pending reward add two changed rows and three present values per block. From block 21, removing a matured reward and crediting its owner add two rows, with two present values on first credit and three thereafter. The [independent fixture simulation](test_delta.py) checks these counts through each height. Increasing transfers per populated block in this fixture increases packet size without increasing the number of changed accounts. Other workloads can give a different ranking.

| Category | Clock regions and boundaries |
| --- | --- |
| SQL | `prepare_bind` acquires the cached statement and starts the query. `step` advances through each row and the end marker. `typed` reads lengths and typed columns and applies size, order, change and count checks. |
| JSON | `parse` parses each present before or after value. `canonical` re-encodes the value and checks byte equality. |
| Pool | `pass_begin` and `pass_end` open and finish the delta pass. `lookup` requests the exact row leaf. `capture` passes the row and leaf to retention. |
| Leaf | `leaf` measures the original row encoding and leaf calculation on misses only. |
| Tree | `combine` pushes each leaf. `root_finish` finishes each root including the first genesis visit. |
| Unassigned | Includes elapsed-time bookkeeping, untimed control flow, key copying, destruction, callbacks, cursor release and the final genesis check inside the native delta stage. |

The [receipt](observations/receipt.json) pins three raw byte lengths and digests, revision, generated module, before and after test files, reader and harness inputs. Reversible text records use the [previous archive format](../v10b_history_scaling/). A stage row extends the previous factorial row with two arrays in [declared field order](verify_delta.py), first operation counts and then cumulative wall nanoseconds. Control modes 0 and 1 return zero arrays. Mode 3 measures the immediate clock interval at each site. Region totals are checked against the native delta envelope. The [summary](summary.json) records matched comparisons, whole-walk and delta wall and thread CPU times and signed differences of paired detailed intervals minus empty intervals. No difference is clipped. Raw shares use the timed arm's own delta wall denominator. Region medians need not sum to the median total.

## Reproduction

Use Python 3.11+ at the repository root with the referenced experiment directories available.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_delta_stages"
python3 -B "$d/verify_delta.py" "$d/observations"
python3 -B "$d/test_delta.py"
python3 -B "$d/summarize.py" | cmp - "$d/summary.json"
```

The source projection test requires a checkout of the pinned revision. Set COPY to an independent clean detached checkout on Linux with Rust 1.95.0 and available offline dependencies. All writes below target that temporary checkout and a fresh work directory. The first command adds the source projection check to the offline suite.

```sh
set -eu
python3 -B "$d/test_delta.py" --source "$COPY"
python3 -B "$d/delta_setup.py" "$COPY" --apply-to-copy
work=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
export CARGO_TARGET_DIR="$work/target" RAYON_NUM_THREADS=2
run_delta() {
  (cd "$COPY" && bash scripts/project-preflight.sh --audit)
  (cd "$COPY/trillionnium" && TRNM_FACTOR_BATCH="$1" TRNM_FACTOR_LENGTH="$2" \
    TRNM_FACTOR_OUTPUT="$work/$3.json" cargo test --offline --locked -p trnm-pon-node --lib \
    store::native_authenticated::history_arithmetic::tests::delta_stages::measure_delta_stages \
    -- --exact --ignored --test-threads=1)
}
run_delta 64 16 smoke
python3 -B "$d/verify_delta.py" "$work" --smoke
run_delta 64 128 full-64
run_delta 256 128 full-256
python3 -B "$d/verify_delta.py" "$work" --pack "$work/data"
python3 -B "$d/summarize.py" "$work/data"
```
