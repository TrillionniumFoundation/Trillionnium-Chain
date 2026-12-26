# How V10b receiver cost changes over a longer ledger

**The 16-height model predicted the later packet input counts and volumes exactly, yet substantially underestimated history verification time.** In the 256-transfer fixture the receiver took 15.26 ms per block in the first cycle and 87.76 ms in the last. Its history checks alone took 65.78 ms per block by then. A fit to the first cycle predicted just 38–39% of that last verification cost. These are four local development runs with no network transfer or external service.

The library and Cargo stream digests match the earlier candidate build. Each process reproduced the earlier first 16 blocks and continued the original schedule to 128 blocks. Each load produced identical block histories and complete response digests in both repetitions. Each process confirmed and then rechecked 5,120 or 20,480 distinct transfers on both stores. Repetitions and duplicate receiver observations add no new transactions.

## Observations by ledger length

Time columns headed cycle mean are milliseconds per block over the immediately preceding 16 heights, averaged over two processes. The cumulative columns start at height one. Bytes count logical packet inputs to the arithmetic cache. Misses count arithmetic computations within each cycle. Timings are nested.

| Batch | Through height | Cycle mean history ms | Cycle mean publication ms | Cycle mean receiver ms | Cumulative receiver ms | Cumulative packet bytes | Cycle misses |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 256 | 16 | 2.76 | 4.16 | 15.26 | 244.1 | 48,157,548 | 16 |
| 256 | 32 | 6.59 | 5.92 | 21.91 | 594.6 | 159,283,660 | 16 |
| 256 | 48 | 10.78 | 7.48 | 27.40 | 1,032.9 | 333,130,796 | 16 |
| 256 | 64 | 17.52 | 10.01 | 35.47 | 1,600.5 | 569,698,956 | 451 |
| 256 | 80 | 28.13 | 13.71 | 47.87 | 2,366.5 | 868,988,140 | 1,208 |
| 256 | 96 | 40.21 | 17.80 | 60.69 | 3,337.5 | 1,230,998,348 | 1,976 |
| 256 | 112 | 52.90 | 22.20 | 74.03 | 4,522.0 | 1,655,729,580 | 2,744 |
| 256 | 128 | 65.78 | 26.45 | 87.76 | 5,926.1 | 2,143,181,836 | 3,512 |
| 64 | 16 | 2.70 | 4.02 | 13.00 | 208.0 | 31,755,948 | 16 |
| 64 | 32 | 6.12 | 5.78 | 19.31 | 516.9 | 107,956,300 | 16 |
| 64 | 48 | 10.14 | 7.20 | 24.57 | 910.0 | 228,353,516 | 16 |
| 64 | 64 | 14.50 | 8.90 | 29.97 | 1,389.5 | 392,947,596 | 16 |
| 64 | 80 | 21.39 | 11.38 | 38.94 | 2,012.5 | 601,738,540 | 531 |
| 64 | 96 | 31.03 | 14.63 | 49.36 | 2,802.3 | 854,726,348 | 1,304 |
| 64 | 112 | 40.14 | 17.90 | 58.91 | 3,744.8 | 1,151,911,020 | 2,072 |
| 64 | 128 | 48.49 | 20.38 | 66.81 | 4,813.7 | 1,493,292,556 | 2,840 |

The two values in each following pair follow process order within each load. Each value divides the prediction by the observed duration for the indicated 16-block window. Ratios apply separately to each stage.

| Batch | Ending height | History | Publication | Receiver |
| ---: | ---: | --- | --- | --- |
| 256 | 32 | 0.919 / 0.895 | 0.892 / 0.964 | 0.936 / 0.958 |
| 256 | 64 | 0.708 / 0.709 | 0.715 / 0.924 | 0.842 / 0.951 |
| 256 | 128 | 0.378 / 0.391 | 0.416 / 0.615 | 0.551 / 0.679 |
| 64 | 32 | 1.008 / 0.958 | 1.028 / 0.983 | 1.049 / 1.012 |
| 64 | 64 | 0.862 / 0.886 | 1.020 / 1.099 | 1.096 / 1.151 |
| 64 | 128 | 0.564 / 0.506 | 0.854 / 0.775 | 0.967 / 0.861 |

* Across 448 held-out heights (896 admission or activation intervals), the predeclared predictions for packet lookups, bytes, misses, retained packet pool and record calls matched. Both loads made 25,787 packet lookups per process. Cumulative packet input was 202.72 times the 7,366,144 unique encoded bytes for 64 and 205.02 times the 10,453,504 bytes for 256.
* The first packet arithmetic entry cost 1,576 bytes above the packet length in both cases. For 64 transfers the 64-entry limit first prevented retention at height 65. For 256 transfers the byte budget first prevented retention at height 50. At that point 4,098,252 of 4,194,304 charged bytes were used. The 102,540-byte populated entry did not fit. The 51,084-byte empty entry at height 59 did, bringing the pool to 50 entries and 4,149,336 charged bytes.
* The original six-or-two delta model failed at every height from 21 through 128. A secondary calculation accounting for reward maturity adds two changed rows per height beginning at 21, for removal of the maturing reward and credit to its owner. The resulting 792 new rows predict all 155,176 observed row visits. This correction follows the failed observer described below and is reported separately from the original predictions.
* Each 128-height receiver recorded 384 history verifications, 128 publications, 128 current-parent checked applications, 128 executions and 128 commits of each kind. The three history walks account for 24,640 packet lookups. Their source-implied logical input totals are 1,427,244,800 and 2,049,347,840 bytes, respectively 95.58% and 95.62% of all receiver packet inputs. These byte shares are separate from timing shares.

## Measurement contract

The [runner](run.py) links the same unmodified default-feature Node at [V10b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c), with eight configured workers. It derives a temporary caller from the [earlier replay](../v10b_node_replay/) and [owner snapshots](../v10b_owner_reuse/). The changes repeat a 16-block schedule, advance the transaction indices, extend the final checks and read the three cache sizes and software charges alongside the existing stage counters. The [receipt](observations/receipt.json) records the caller and runner digests, Rust profile, library digests, fixed prediction rules and native stdout digests.

Four independent Linux processes ran in order 64, 256, 256, 64 with fresh temporary stores. Each kept a Legacy producer and an AuthenticatedV1 receiver open through the full history. At each height the receiver imported a locally encoded and decoded packet. Each 16-block cycle has ten populated blocks with the specified number of transfers each and six blocks without transfers. The four development accounts continue their original nonces. These are new signed transfers under the unchanged fixture rules. A cycle repeats the workload, never the packet or transaction identifiers.

The [first attempt](first-attempt.json) stopped at height 21 of the first 64-transfer run. The short caller had assumed that every reward row remained pending indefinitely. It saw 20 rows while expecting 21. This was an incorrect observer assertion. The original runner and generated caller digests are reproducible by reverting precisely the ledger checks in [the test](test_scaling.py). No timing from that attempt enters the comparison.

The [development configuration](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/config/pon/devnet-v1.json#L16) sets 20 blocks to maturity. At height h the [executor](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L2901) removes the reward at height h−20 when present and credits the miner. It also [adds the new reward](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L3540). The corrected observer checks each outstanding reward key against the original parent, height and miner, the full owner, maturity and amount, the exact count, the miner's cumulative balance and nonce, all sender balances and nonces, and total issuance. There are 20 pending rewards from height 20 onward. The miner account first appears at 21. The prediction contract and confirmation checks stayed unchanged.

The first cycle checks the exact retained [64](../v10b_node_replay/observations/history-64.json) or [256](../v10b_node_replay/observations/history-256.json) block rows including confirmation response digests. Both owners check native expected targets, full active state equality and original commitments every height. Each populated batch is checked at depth five with ten work units, then at depth six with twelve. After the last height, both owners reopen and check active state, every encoded packet and every confirmed batch. Intermediate prefixes use these uninterrupted histories. They do not include an additional restart at each boundary. No consensus, database or verification source was edited.

* Receiver wall time covers the two external calls for admission and activation. It excludes producer work, encoding, snapshots, separate active reads, confirmation queries and final recovery.
* The [history verifier](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L830) follows parent records through genesis. [Publication with readback](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L934) verifies state, checks the actual deltas, applies the native update, persists metadata and checks the resulting state and history. One history interval is nested in publication. Both are nested in receiver time. These durations cannot be added.
* [Packet observations](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L305) count bytes supplied to the arithmetic cache before an exact comparison. This logical volume does not measure physical reads, instructions or network traffic. Each [pool](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L31) retains at most 64 entries with 4 MiB of software charge. Entry overhead includes representation costs. The charge has no direct interpretation as resident memory.
* Each [sample](observations/sample-0.z64) retains the earlier caller timing rows. The probes at each height give zero scheduled reopen time, total snapshot time, two 72-field [counter deltas](verify.py) and three absolute pool snapshots. Each snapshot lists entry count and software charge for records, packets and deltas in order. The samples share one history per load. [verify.py](verify.py) reconstructs each native stdout, checks the recorded observational boundaries and verifies complete query coverage. A native rerun is needed to repeat actual Node validation.

## Prediction and held-out comparisons

The prediction contract in [run.py](run.py) was fixed before measuring long histories. The first 16 heights calibrate the experiment. Height one initializes the pools and is excluded from the time fit. Subsequent cycles are held out, with no refitting.

For packet input width w at height h let S be the sum of all prior widths and P the immediately prior width, with zero for an empty prefix. The earlier 16-height fit predicted admission `2S + 5P + 4w` and activation `S + 2w`. Unit widths give predicted lookup counts. This is six on the first block, then 3h + 8 per block and `3n(n−1)/2 + 11n − 5` cumulatively through n. For one additional 16-height cycle, the existing prefix alone contributes 48 times its encoded length to logical cache input. Once consecutive cycles have the same last packet size, successive 16-height input totals differ by 48 times one cycle's encoded length. Encoded packet widths give predicted logical bytes. New delta widths are six and two on populated and empty heights, respectively. Their observation model replaces 4w with 3w for admission. Record calls have a separate fit of 16 on first admission, then 4h + 17, and 2h + 4 on activation.

The packet pool starts empty. Its first charge less the observed first length fixes the entry overhead. In increasing height order, retain a new packet only if it fits both limits. No retained entry is evicted. Apply the same packet recurrence with width one for an unretained entry and zero for a retained entry, then add the first admission computation for each retained entry. This predicts misses. The rule allows a later, smaller packet to fit even after a larger one has been skipped. The per-height tests distinguish admission and activation. Aggregate agreement alone would not identify the exact order of individual row or packet accesses.

For wall times, fit each stage and process separately on heights 2–16 by least squares with an intercept for each load class and a common slope in height. [growth.py](growth.py) centers height and time within each class, then divides summed cross-products by summed squared height deviations. It uses exact rational coefficients to forecast later windows. A ratio of forecast to actual below one means the short fit underpredicted the cost. With two processes per load these are descriptive errors only. The ordered runs, host contention, growing account state, cache occupancy and other intervening work preclude a causal timing attribution.

## What could be reused

For this successful linear path, the [publication readback](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L1005) starts at h. The [admission check](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L5394) verifies the [still active tip](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L3118) at h−1. Activation [advances the active tip](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L6359) and [checks it before committing](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L6169) at h. Each [non-genesis record](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L621) reaches the [actual packet input](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L189) once per such walk. Genesis has no packet. This accounts for exactly `3h−1` packet lookups and `3S+2w` logical bytes per receiver step inside those three walks. Summing gives `(3n²+n)/2` lookups. This attribution follows the pinned source and the successful linear schedule. The counters verify aggregate coverage without providing separate per-call byte traces.

The [bounded history arithmetic](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L1) retains input-specific arithmetic. Every use still follows the original SQL conversions, limits and equality checks. A hit does not vouch for parent linkage, stored work, current state, continuity, validity of later writes or recovery. Each admission still binds the actual [current parent](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L3508). Activation still [applies the delta and checks the new state](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L6339). Each phase keeps its own commit.

A separate **post hoc** calculation asks how many packet computations an ideal fixed subset could avoid under the fitted multiplicities. Assume one entry per designated height, retention on its first access, no eviction, equal value per avoided arithmetic call and advance knowledge of final height n. The model visits packet i six times at introduction, three times on each later block and five more on the immediately following block if one exists. Retention saves `5 + 3(n−i) + 5·[i<n]` calls. Within each length class all charges agree and savings decrease with i. Exchanging any later chosen height for an earlier unused one of that class can only help. Enumerating the feasible pairs of class counts and taking the earliest entries of each class therefore maximizes hits in this model. [test_scaling.py](test_scaling.py) compares it to exhaustive subset enumeration on a restricted synthetic budget.

| Transfers per populated block | Observed misses through 128 | Minimum fixed-subset misses | Empty / populated entries at minimum | Charge for retaining all 128 entries |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 6,811 | 6,811 | 24 / 40 | 7,567,872 B |
| 256 | 9,939 | 9,421 | 29 / 26 | 10,655,232 B |

At 64 transfers the original packet pool reaches the best hit count of any fixed subset under this model. At 256 transfers even a choice informed by the entire future could remove only 518 of 9,939 computations (5.21%) in this class. It would favor more small packets, so time saved may differ. This bound covers packet arithmetic only. The distinct record and delta pools had 13,695 and 46,072 computations per process.

This fixed-subset calculation gives no guarantee for changing membership, different access orders or unequal call costs. Larger caches would still perform history traversal and compare current inputs. Any change to traversal would require an independent proof of equal validation and recovery behavior. No proposed change is activated here. Neither the development transfer rate nor the model of repeated arithmetic estimates useful training throughput.

## Reproduction

Run the retained checks from the repository root using Python 3.11+ and the two public sibling experiments.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/v10b_history_scaling
python3 -B "$d/test_scaling.py"
python3 -B "$d/verify.py" | cmp - "$d/summary.json"
```

The six [independent text records](observations/history-64.z64) use zlib and base64, with raw length and SHA-256 in each header. The verifier restores them in memory and also accepts a raw run directory. To restore all seven files into a new directory and check them explicitly, run the following commands from the same root.

```sh
work=$(mktemp -d)
python3 -B "$d/archive.py" --restore "$d/observations" "$work/raw"
python3 -B "$d/verify.py" "$work/raw" | cmp - "$d/summary.json"
```

For a new run use Linux, Rust 1.95.0 and offline dependencies. Set V10B to a clean separate checkout at the revision above. The builder also accepts the successful Cargo JSON from that checkout with its compiled libraries still present. Different builds can produce different artifact digests.

```sh
set -eu
d="$PWD/tests/experiments/v10b_history_scaling"
work=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
(cd "$V10B" && bash scripts/project-preflight.sh --audit)
(cd "$V10B/trillionnium" && CARGO_TARGET_DIR="$work/target" cargo build \
  --profile test --lib -p trnm-pon-node --locked --offline --message-format=json) > "$work/cargo.jsonl"
python3 -B "$d/run.py" --root "$V10B" --cargo-json "$work/cargo.jsonl" \
  --out "$work/history" --height 128
python3 -B "$d/verify.py" "$work/history"
```

The [summary](summary.json) groups results by batch size. `work.intervals` contains end height, cycle packet input bytes, cumulative packet input bytes, final-height packet input bytes, cycle packet hits, packet computations, record computations, delta leaf computations and ending pool snapshot. `fits_ms` lists empty intercept, populated intercept and slope for each process in run order. Each timing window lists end height, cycle total, cycle mean per block, final block, cumulative total, predicted cycle total and each process's prediction / actual ratio. Durations are in milliseconds, averaged across the two processes. The calibration window carries no held-out prediction.
