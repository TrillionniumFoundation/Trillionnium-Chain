# Main and V10b on the same two persistent Node backends

**Eight configured workers reduced whole-process elapsed time in all 16 paired comparisons and increased process CPU time in all 16.** The candidate finished sooner than the baseline in only 3 of 16 comparisons at matched worker count, producer and load. No systematic throughput gain from changing revisions is established here. Each matched arm has four samples from one shared Linux host. Other lower-priority tests could run concurrently.

Both revisions reproduced every retained packet identity on two public 16-block histories. Both stores agreed on every full state, original depth and work verdicts, recovered packets and reopened confirmations. This measures development ledger transfers on a synthetic clock. It provides no estimate of useful training updates per second.

## Measured throughput and work

Each row reports medians over four processes from [summary.json](summary.json). The process rate counts distinct confirmed transfers once within one history and divides by that process's full elapsed seconds. Rates are computed per trial before taking medians. Online duration includes the six trailing blocks and observer checks. The six-step lag is the median of the per-run median time differences between the end-of-height observation marks at inclusion and confirmation. It describes local replay, including intervening work, with no claim about external arrival time.

| Batch | Revision | Workers | Process ms | Process CPU ms | Online ms | Six-step lag ms | Confirmed per process second |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | Main source | 1 | 516.36 | 515.98 | 464.92 | 186.28 | 1,239.63 |
| 64 | Main source | 8 | 469.55 | 571.70 | 416.77 | 163.65 | 1,363.10 |
| 64 | V10b | 1 | 525.15 | 524.84 | 473.73 | 187.99 | 1,218.70 |
| 64 | V10b | 8 | 498.20 | 600.23 | 441.87 | 173.62 | 1,284.77 |
| 256 | Main source | 1 | 992.20 | 991.85 | 905.02 | 394.34 | 2,580.29 |
| 256 | Main source | 8 | 803.89 | 1,149.03 | 713.57 | 294.02 | 3,189.93 |
| 256 | V10b | 1 | 986.62 | 986.31 | 903.05 | 395.37 | 2,594.79 |
| 256 | V10b | 8 | 810.61 | 1,150.20 | 724.66 | 305.27 | 3,160.31 |

Ratios below divide the first elapsed time by the second within each matched group, then take the median. Above one favors the second. For example, on the 256-transfer candidate, 1 to 8 workers improved native make time by a median factor of 1.8941, but the entire process improved by 1.2411. For the same load the two one-worker process medians favor V10b slightly, while the paired ratio favors the baseline slightly. Two of those four pairs favored each revision.

| Batch | Main / V10b at 1 | Main / V10b at 8 | Main 1 / 8 | V10b 1 / 8 |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 0.9807 | 0.9449 | 1.0965 | 1.0696 |
| 256 | 0.9978 | 0.9796 | 1.2162 | 1.2411 |

## Where the time goes

Per-backend columns are separate medians of the total time in that backend's calls over the 16 heights. The last column is the median fraction of the online interval spent on both stores' combined admission and activation. It uses each process's own totals.

| Batch | Revision | Workers | Legacy admit ms | Legacy activate ms | AuthenticatedV1 admit ms | AuthenticatedV1 activate ms | Combined share |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | Main source | 1 | 86.33 | 21.22 | 157.34 | 53.01 | 68.56% |
| 64 | Main source | 8 | 71.10 | 21.09 | 141.83 | 53.15 | 68.86% |
| 64 | V10b | 1 | 84.72 | 21.08 | 170.29 | 52.70 | 69.40% |
| 64 | V10b | 8 | 71.61 | 21.56 | 159.59 | 54.71 | 69.65% |
| 256 | Main source | 1 | 176.59 | 21.57 | 250.24 | 53.77 | 55.49% |
| 256 | Main source | 8 | 111.73 | 22.77 | 187.06 | 57.11 | 53.04% |
| 256 | V10b | 1 | 173.45 | 21.25 | 263.18 | 52.82 | 56.42% |
| 256 | V10b | 8 | 108.49 | 22.48 | 199.35 | 55.48 | 53.34% |

These four operations took more than half the online interval in all 32 runs. Under the serial assumptions below, the largest observed ceiling was 1.90515 if those calls retain their cost and 1.19772 if only make changes. In the 256-transfer V10b eight-worker group, both-store reopening took a median 14.49 ms. Checking restored state and packets took 4.44 ms and the ten final confirmation queries per owner took 36.57 ms combined. The combined depth-five and depth-six online queries took 69.63 ms.

Per revision the AuthenticatedV1 owner recorded 256 active parent candidates when producing and 128 when receiving. Its execution-parent counters recorded 384 checked applications, zero rebuilds and zero full fallbacks. The [isolated parent comparison](../v10b_state_root_cost/README.md) showed a large difference between reconstructing and retaining a parent tree. This Node workload already used the checked path throughout its observed AuthenticatedV1 bindings. Applying that isolated speedup to these process timings would double count reuse. These counters do not cover every root calculation or prove that the Legacy backend has the same hit rate.

For this workload the next measurement should separate validation, state reads, persistence and recovery work inside AuthenticatedV1 admission while preserving complete checks. Use a longer sequence with a larger live state to study reuse across cache pressure. The observed states here contain only 8 to 23 keys.

## Source and workload controls

The two executables use the same external [caller](observer.rs) and the exact development [transfer function](transfers.rs) from [two_node_replay](../two_node_replay/replay.rs). Both use Rust 1.95.0, the original locked offline test profiles, default Node features, assertions and overflow checks. [pins.json](pins.json) records 13 source and configuration digests plus two subtree IDs per revision. Each executable uses its own original Cargo stream and independent target. The [receipt](observations/receipt.json) retains selected library and binary digests, profiles, stdout hashes and process clocks.

* The label `main` refers to the native build from [984ab6ad](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/984ab6ad177ad2cdf275f7890b427a0ae957b1a1). Its entire `trillionnium` and `config` trees match the [main source snapshot](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e) at 660e56dd. Other repository content may differ.
* The label `candidate` refers to [V10b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). Its Node, workspace manifest and lockfile differ from the baseline. The configuration used for these transfers, consensus target routine and public M06 executor are byte-identical in the pinned inputs. A paired elapsed-time difference cannot identify a particular source change as its cause.

Each process creates two disposable SQLite owners on the same Linux host. One runs Legacy and the other AuthenticatedV1. Either owner can produce. For each batch size, four groups rotate the four revision and worker combinations so that each runs once in every ordinal position. Legacy produces in groups one and four **within each batch size**. AuthenticatedV1 produces in groups two and three. The load order alternates by group pair. Each process has fresh stores. The same two workload histories repeat under these changes. There is no independent network or geographically separate machine in this measurement.

Each height uses the original synthetic clock starting at genesis plus ten seconds per height. Both nodes determine the expected target from the parent. The caller checks the packet timestamp, height, target, ID and cumulative required work. It signs ordinary fixture transactions among four development accounts, calls native make, admits and activates the packet on its producer, then passes encoded bytes in memory through decode and re-encode to the peer. The peer performs its own admission and observed activation. At every height both active tips, generations and entire states must match. The caller independently recomputes the full state root and checks each balance and nonce, issuance and reward count. At the end both databases close and reopen. Each reopened node returns the same full active state and all 16 original packet byte strings.

The installed [confirmation routine](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L6939) checks batch membership and branch history. Every included transaction appears in a complete one-block batch at depths five and six on both owners and again at the final reopened tip. Both native confirmation responses must serialize identically. The caller checks every row's network, genesis, parameters, transaction, inclusion, tip, generation, time, depth, work and policy flags. Each owner makes 30 calls covering 30 bodies and 380 ancestry steps in total. A batch with 256 observations still requires one body under this API. Pending observations, the other owner's matching answers and all post-restart answers do not add transactions. Confirmation supplies no finality or execution authority.

| Transfers per populated block | Transactions per history | Packet bytes | Attempts | Loaded logical tx/s | Logical tx/s with tail |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 640 | 920,768 | 31 | 6.4 | 4 |
| 256 | 2,560 | 1,306,688 | 39 | 25.6 | 16 |

Each history has ten populated blocks and six empty confirmation blocks. The target stays at the installed initial value through the first scheduled adjustment at height 16. Each block contributes two required work units. Five successors supply ten units and six supply the required twelve. The ten-second logical clock gives 60 seconds from inclusion to the first confirmed sample. These are scheduled ratios for a bounded fixture. The two loads have different attempt counts and transaction volumes, so their wall-time difference cannot isolate the cost of additional transactions.

## What the timing includes

* The online loop starts after the two opens. It includes signing, target queries, packet construction, all four admission and activation calls, the codec, both active reads, the depth-five and depth-six confirmation calls, full-state checks, observer comparisons and loop overhead. Tail time is measured from the last populated row's time mark through the end of this loop.
* Process elapsed time comes from the parent process. It also includes startup, creation, close and reopen, every recovered packet read, all final confirmation calls, output and shutdown. Temporary-directory creation and removal by the parent are outside this interval. Child CPU time covers the whole process including workers. It cannot assign CPU time to one backend.
* `persistence_pair` is the sum of both owners' admission and activation durations. These composite operations include native validation. It does not isolate storage or synchronization. The owner totals group by actual backend even when producer and peer swap roles.
* For a measured online duration T and the disjoint sum P of these four calls over all blocks, retaining these durations on the same serial path limits speedup to T/P. If only packet construction of duration M can improve, the corresponding upper bound is T/(T−M). These accounting limits do not cover a change in execution order, contention or validation cost.

[history-64.json](observations/history-64.json) and [history-256.json](observations/history-256.json) retain the common per-height identities. Each block row gives height, block ID, actual target, unit and cumulative work, attempts, packet and proof lengths, packet digest, state and receipt roots, active key count and due observations. Observation rows give inclusion height, depth, delta, required work, confirmation, count and full response digest. The array `final` is the reopened observation at height 16 for each populated height.

Each [group](observations/group-0.json) keeps four samples. A timing row contains signing, make, producer admission, producer activation, wire round trip, peer admission, peer activation, both active reads, both depth-five queries, both depth-six queries and cumulative elapsed nanoseconds in that order. Absent query windows have zero duration. `authenticated_bindings` records deltas of the original [AuthenticatedV1 counters](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L369) for active and historical parent candidates, checked apply, rebuilt tree and full root. A candidate count alone cannot establish a successful application. The caller samples these counters before closing. Legacy has no corresponding parent binding sample here.

The [offline checker](verify.py) reconstructs each exact native stdout from one common history and the individual sample. It checks the recorded decisions, timing windows and pairing against [earlier packet IDs](../two_node_replay/observations/run-1.csv). Native re-execution is needed to repeat signature and full-state verification. No claim is made about fault recovery, network throughput, unrelated model tasks, independently useful work or paid updates.

## Reproduction

Use Python 3.11+ and the public sibling experiments for the retained checks.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/v10b_node_replay
python3 -B "$d/test_replay.py"
python3 -B "$d/verify.py" | cmp - "$d/summary.json"
```

To check the baseline mapping in a repository containing both Git objects, compare the subtree IDs below in order.

```sh
git rev-parse 984ab6ad177ad2cdf275f7890b427a0ae957b1a1:trillionnium 660e56ddb933c9a30740599d86ea932d07dc6f5e:trillionnium
git rev-parse 984ab6ad177ad2cdf275f7890b427a0ae957b1a1:config 660e56ddb933c9a30740599d86ea932d07dc6f5e:config
```

For a new run set BASE and V10B to the exact separate source checkouts above, with Rust 1.95.0 and offline dependencies. Use the successful Cargo JSON streams from two independent builds or create them as follows. This runner rejects ambiguous dependencies. It writes only to the supplied fresh output directory and temporary caller and database directories. New timings and artifact hashes can vary.

```sh
set -eu
d="$PWD/tests/experiments/v10b_node_replay"
work=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
build_replay_input() {
  (cd "$1" && bash scripts/project-preflight.sh --audit)
  (cd "$1/trillionnium" && CARGO_TARGET_DIR="$work/$2" cargo build \
    --profile test --lib -p trnm-pon-node --locked --offline --message-format=json) > "$work/$2.jsonl"
}
build_replay_input "$BASE" baseline
build_replay_input "$V10B" candidate
python3 -B "$d/run.py" --main-root "$BASE" --main-cargo-json "$work/baseline.jsonl" \
  --candidate-root "$V10B" --candidate-cargo-json "$work/candidate.jsonl" --out "$work/data"
python3 -B "$d/verify.py" "$work/data"
```
