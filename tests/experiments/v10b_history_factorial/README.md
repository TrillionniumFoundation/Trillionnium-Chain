# A fixed-snapshot experiment on V10b history verification

**Packet arithmetic provided the largest measured benefit from reuse at both loads and all four heights.** In all 64 comparisons matched by load, height and round, the complete walk took longer after clearing the three pools. The effect of clearing just the packet pool, averaged over the four settings of the other two pools, was positive in all 64 rounds. The current bounded pools help on the measured histories. They leave the full ancestor walk in place.

At height 128 the all-cleared / all-retained wall ratio was 1.339 for 64 transfers and 1.339 for 256. At height 48 the ratios were 2.110 and 2.796. The improvement from retaining arithmetic is already part of the original Node. This experiment introduces no additional speedup to deployment.

The following table reports median milliseconds for a single complete verification, the median of within-round ratios and median main effects on the whole verification. Each effect measures extra time when the indicated pool starts clear, averaged over the other two settings in each round. All treatments leave unrelated arithmetic outside these three pools warm. Positive effects favor reuse.

| Transfers per populated block | Height | Retain all ms | Clear all ms | Clear / retain | Records ms | Packets ms | Delta leaves ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 16 | 1.276 | 2.614 | 2.043 | 0.550 | 0.672 | 0.138 |
| 64 | 48 | 3.843 | 8.057 | 2.110 | 1.632 | 2.048 | 0.595 |
| 64 | 64 | 5.198 | 10.754 | 2.072 | 1.965 | 2.694 | 0.813 |
| 64 | 128 | 17.453 | 22.835 | 1.339 | 2.061 | 2.730 | 1.025 |
| 256 | 16 | 1.404 | 3.774 | 2.658 | 0.541 | 1.620 | 0.177 |
| 256 | 48 | 4.257 | 11.576 | 2.796 | 1.621 | 4.997 | 0.780 |
| 256 | 64 | 7.111 | 15.255 | 2.147 | 2.116 | 4.926 | 1.038 |
| 256 | 128 | 23.804 | 31.713 | 1.339 | 2.213 | 5.263 | 0.718 |

## What is varied

The [preparation script](prepare.py) appends a single ignored test module to the [original test file](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic/tests.rs) of a separate [V10b checkout](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). The [measurement body](factor.rs.in) uses the original native verifier and three original test-only `Pool::clear` operations. The caller is generated from [the earlier two-owner fixture](../v10b_history_scaling/). Its only integrations are an internal crate import, isolated paths, test parameters, result capture and the new read-only measurements after normal close, reopen and complete recovery checks. The original Node implementation and other tests remain unchanged.

A smoke run at 64 transfers covers height 16 and eight treatments. It is checked separately. Each full run builds a new 128-block ledger with the earlier ordered packet identities. At 64 or 256 transactions per populated block the native calls verify and recover 5,120 or 20,480 distinct transfers, respectively. Both stores check active states, target and work, all due confirmation answers, maturity accounting, and restored packets. The full runs each keep one reopened AuthenticatedV1 receiver. Each obtains one read-only SQLite snapshot of its ledger. All four selected heights are ancestor tips **within this same mature database**. A check at height 16 here uses the retained ancestor of the 128-block ledger. Its page layout need not match an independent 16-block database.

* The caller enables `PRAGMA query_only`, begins one deferred transaction and reads the actual active tip and block count. It checks the transaction observer, connection state, tip, query-only mode, block count, data version and total changes outside the timed interval. It ends the read by rollback.
* Each round starts each height with an independent [complete reference walk](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L803) without the optional cache. Every treatment resets the owner's arithmetic object to the original default and performs the same complete untimed warm-up. There is still one arithmetic object on this owner. The setup then clears exactly the selected pools with [the original test-only method](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L107).
* A mask assigns bit 1 to records, bit 2 to packets and bit 4 to delta leaves. A set bit clears that pool after warming. Mask 0 retains all three. Mask 7 clears all three. A cleared pool can accumulate hits during the timed walk. This treatment leaves all other warmed arithmetic intact, including complete-state and account material. It does not clear SQLite or operating-system caches.
* A timed treatment calls [verify_history_with_cache](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L812) once. It checks every current record, packet, parent link, commitment, stored work, delta, genesis source and account check on that path. It requires the same progress-callback count as the reference, successful return and exact post-walk pool occupancies and charges. The probe measures monotonic wall time and current-thread CPU. The latter excludes other workers. The [nested counters](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L763) also measure individual stages. Their durations overlap the outer interval and cannot be added to it.

The 512 timed full walks cover two batches, four prefix lengths, eight masks and eight rounds. Each round rotates height order. Each mask occupies every slot once per height and every ordered pair of distinct masks occurs exactly once in consecutive slots within rounds. There is a fresh setup walk before each timed walk. This balances positions and immediate order while leaving host scheduling, cache warmth and other time effects uncontrolled.

## Exact count checks

For height h, a successful walk has h non-genesis packets and visits both genesis and its final state. It reads 2h+2 commitment records. Every non-genesis child reads its own record and its parent. The walk then reads genesis and repeats its record check for the complete initial state. After an empty start, repeated records within this one traversal can already hit. The warmed pool holds the first 64 entries encountered in descending order, or fewer for a short prefix. The additional computations from clearing records equal min(h+1,64).

Each non-genesis packet is seen once. The packet pool retains the first fitting entries, up to 64 entries and 4 MiB. The warm-up starts at the selected tip, so retained membership can differ from a growing chain's oldest-first admissions. The [readback checker](verify_raw.py) recomputes occupancy and byte charge by replaying all packet lengths in descending height order. A populated packet has 49,508 + 201b bytes for batch b and an empty packet has 49,508. The earlier measured overhead is 1,576 bytes per entry.

Each delta row appears once. Heights before reward maturity have six rows on populated blocks or two on empty ones. From height 21, a matured reward disappears and its owner's account changes, adding two rows at each height. Only the most recent 64 sets can survive the descending warm-up. The checker predicts every hit, fresh computation, observed row count and packet volume in all eight treatments. It also checks the full original replay against the retained histories and per-phase non-time ledger evidence.

## Paired estimates and limitations

For each round let y(m) denote the measured time under mask m. The main effect of clearing a pool is the arithmetic mean of the four settings with that bit set minus the mean of the four with it clear. Positive values indicate more elapsed time when cleared. Each interaction uses the same signed contrast with the product of the participating bit signs, assigning +1 to a cleared bit and −1 to a retained bit. [effects.py](effects.py) verifies the inverse for every treatment. Within each round the three main effects plus the three-way interaction exactly reconstruct y(7) − y(0). Medians are then taken across eight rounds, so the displayed medians need not obey this identity.

The [summary](summary.json) reports all main effects, interactions, sign counts, stage medians, wall and CPU times. At height 128, clearing packet material increased median whole-walk thread CPU time by 2.731 ms and 5.262 ms in the two fixtures. The corresponding wall effects inside the packet stage were 2.661 and 4.971 ms. These estimates have only eight matched rounds and no independent host replication.

The number of computations avoided explains a limit on extrapolation. At height 128, retaining the three pools avoided 64 record calculations, 64 or 51 packet calculations, and 416 delta leaf calculations in the two workloads. There were 128 packet inputs and 792 delta rows. At height 64 the same number of packets could be retained. With 256 transfers, descending warm-up retained 51 packets, while the earlier oldest-first admission trace retained 50 by height 128. The starting order matters under a fixed byte cap. This comparison does not measure a live replacement policy.

Remaining work differs by load. Within the all-retained 128-height walks, median wall shares for records, packets and delta stages were 28.68%, 30.54% and 40.04% at 64 transfers. At 256 transfers they were 21.40%, 46.53% and 31.68%. Even on the 48-height 64-transfer fixture where every delta leaf hit its cache, the entire delta stage still took a median 2.344 ms of 3.843 ms elapsed. The [original reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L344) reads, converts and validates every row and reconstructs the delta root. Only the leaf calculation can be supplied by that pool. These measurements support isolating row conversion and reconstruction costs next. Their individual shares remain unknown.

The results measure the value of entering a **single complete walk** with these particular retained inputs. They cannot establish the gain of enlarging a pool, changing replacement policy or dropping an ancestor read. Every treatment has the original [independent caps](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L31) and requires exact row observations. There is no active write, publication, network delivery, change of owner or replay after a new commit inside a timing window. The measurements omit setup and validation overhead and cannot establish a live transaction rate. The experiments do not measure model updates or training.

## Evidence

The [receipt](observations/receipt.json) pins the original revision, original and amended test-file digests, generated module, source inputs, native test name and all three original output byte digests. Each run stores its [ordinary replay sample](observations/full-64-sample.z64) and [factorial rows](observations/full-64-factors.z64) as separate reversible text records. The first uses the original [replay schema](../v10b_history_scaling/). Each factorial row records height, round, slot, mask, outer wall nanoseconds, thread CPU nanoseconds, callback count, warmed, starting and ending pool snapshots and a 22-element observation delta. Pool snapshots are three pairs of entries and software charge in record, packet, delta order. Delta fields comprise record bytes, hits and computations, packet bytes, hits and computations, delta rows, payload bytes, hits and computations, then four groups of calls, wall and CPU for history, record, packet and delta. The checker restores the original output byte for byte using the pinned shared histories.

## Reproduction

From the repository root use Python 3.11+ with the preceding public replay directories present.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_history_factorial"
python3 -B "$d/test_factorial.py"
python3 -B "$d/verify_raw.py" "$d/observations"
python3 -B "$d/effects.py" | cmp - "$d/summary.json"
```

For a new native run set COPY to an independent clean detached Linux checkout of the pinned V10b revision, with offline dependencies and Rust 1.95.0. The preparation script only appends a test module to that temporary copy. Use a fresh directory for each run set. Keep the smoke check before both full runs.

```sh
set -eu
python3 -B "$d/prepare.py" "$COPY" --apply-to-copy
work=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
export CARGO_TARGET_DIR="$work/target" RAYON_NUM_THREADS=2
run_factorial() {
  (cd "$COPY" && bash scripts/project-preflight.sh --audit)
  (cd "$COPY/trillionnium" && TRNM_FACTOR_BATCH="$1" TRNM_FACTOR_LENGTH="$2" \
    TRNM_FACTOR_OUTPUT="$work/$3.json" cargo test --offline --locked -p trnm-pon-node --lib \
    store::native_authenticated::history_arithmetic::tests::fixed_snapshot::retained_history_factorial \
    -- --exact --ignored --test-threads=1)
}
run_factorial 64 16 smoke
python3 -B "$d/verify_raw.py" "$work" --smoke
run_factorial 64 128 full-64
run_factorial 256 128 full-256
python3 -B "$d/verify_raw.py" "$work" --pack "$work/data"
python3 -B "$d/effects.py" "$work/data"
```
