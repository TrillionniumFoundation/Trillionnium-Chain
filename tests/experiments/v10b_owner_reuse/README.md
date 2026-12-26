# Where V10b reuses work during receipt of a block

**Every observed 16-block history used existing packet arithmetic 515 times and computed it 16 times. The receiver still verified history 48 times.** In every profiled process those verification calls took longer over populated heights 8–10 than 2–4, with the same number of transfers per block. The implementation walks back to genesis while allowing exact input reuse. Reopening the receiver between blocks repeats work outside the measured admission and activation stages.

This is a local development measurement of the AuthenticatedV1 receiver in [V10b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c), revision `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. It covers two fixed linear histories on a synthetic clock. It gives no network, training, production finality or long-run throughput estimate.

## Controls and outcomes

[run.py](run.py) checks the [previous caller inputs](../v10b_node_replay/), adds [read-only snapshots](probes.rs.in) in a temporary caller and links the unmodified Node. The six linked library digests and the Cargo stream digest in the [receipt](observations/receipt.json) match that earlier candidate build. The caller differs. Legacy produced every packet and AuthenticatedV1 received it after a local codec round trip. Both used eight configured workers. Each process started with fresh temporary stores.

Each of the two [64](../v10b_node_replay/observations/history-64.json) and [256](../v10b_node_replay/observations/history-256.json) transfer workloads ran four times under each of four conditions. Each condition occupied each position once per load. Each ordered pair appeared once as adjacent conditions. The 32 processes all reproduced the earlier history and full response digests. The native assertions compared both active states every height, checked every due batch unconfirmed at depth five with ten work units and confirmed at depth six with twelve, reopened both stores, rechecked every packet and queried every batch again. These are 640 or 2,560 distinct confirmed transfers per history. Repetitions add no new transactions to that history.

* **Steady** retains one receiver until the common final close. **Restart** additionally drops and reopens it before each height from 2 through 16. A new owner [reads the active state, verifies history and runs recovery](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L2320) before return. No attempt was made to clear operating system caches. The resulting receiver can already have a useful parent.
* **Probes** add three snapshots per height, before admission, between calls and after activation. Controls retain the original owner counter reads and the disabled snapshot branches. At a restart, final and initial binding reads bracket the handle transition from outside its timer. Every subtraction stays within one live owner. Opening, online state reads and queries contribute no deltas to the phase counters.
* Each [sample](observations/group-0.json) retains the earlier timing row format and adds an arm number and 16 rows of `[extra_open_ns, snapshot_ns, admission_delta, activation_delta]`. Arm order by number is steady, steady with probes, restart, restart with probes. The [72 fields](verify.py) comprise arithmetic counters followed by stage and SQL site call counts and times in nanoseconds. Empty delta vectors mark controls. Snapshots check clean observer status, returned commits and absence of consensus authority.

## Cost of keeping or reopening an owner

Each cell is the median in milliseconds of four process totals, rounded separately. Receiver covers just the two caller intervals around admission and activation over all 16 heights. Service adds the 15 extra drop and open pairs when scheduled. Snapshot time only covers the three optional calls per height, including disabled branches. Online includes both owners, all intervening work and instrumentation. Process includes the common final close, reopen and rechecks. See [summary.json](summary.json) for all ratios, CPU times and counters.

| Batch | Condition | Receiver | Extra opens | Service | Snapshots | Online | Process |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | Steady | 277.38 | 0 | 277.38 | 0.03 | 558.01 | 628.89 |
| 64 | Steady with probes | 234.86 | 0 | 234.86 | 5.62 | 484.02 | 543.18 |
| 64 | Restart | 254.34 | 117.67 | 372.01 | 0.03 | 643.47 | 703.66 |
| 64 | Restart with probes | 238.73 | 115.97 | 352.97 | 5.44 | 612.44 | 669.53 |
| 256 | Steady | 339.98 | 0 | 339.98 | 0.03 | 933.74 | 1,050.89 |
| 256 | Steady with probes | 278.39 | 0 | 278.39 | 6.21 | 782.66 | 876.53 |
| 256 | Restart | 284.75 | 130.99 | 415.55 | 0.03 | 918.13 | 1,014.88 |
| 256 | Restart with probes | 286.62 | 135.24 | 421.86 | 5.88 | 948.63 | 1,049.17 |

For control processes, paired restart / steady service ratios had medians of 1.419 and 1.246. Steady was faster in 4/4 and 3/4 respective comparisons. With probes the medians were 1.530 and 1.565 and steady was faster in all eight pairs. The 256 control whole-process ratio was 0.981 with two pairs in each direction. Steady processes with probes often finished earlier despite positive getter cost. These results do not isolate an effect of instrumentation or establish a whole-process gain.

Host variation matters. Earlier unpaired receiver times at the same load, workers, revision and producer were 210–217 ms and about 249 ms, versus 242–314 ms and 268–439 ms for current steady controls. [shape.json](shape.json) preserves both sets as a range check. They are excluded from the paired comparisons.

## What changes with the parent

Every one of the 16 profiled processes had the following counts inside the 32 receiver intervals. Each pair is exact hits / computations at that layer. A hit can require fresh data access and comparison. Activation still performs the [delta application, continuity check, commitment check and active update](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L6339).

| Arithmetic or decode | Admission | Activation |
| --- | ---: | ---: |
| History record | 795 / 16 | 336 / 0 |
| Packet | 363 / 16 | 152 / 0 |
| Delta leaf | 1,814 / 72 | 804 / 0 |
| Account node decode | 511 / 70 | 224 / 0 |
| Complete commitment, steady | 139 / 21 | 32 / 0 |
| Complete commitment, restart | 144 / 16 | 32 / 0 |

The [complete commitment cache](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/arithmetic_cache.rs#L208) compares bounded current bytes and context. On steady heights 3, 6, 9, 12 and 15 an extra computation at this layer coincided with a hit at the separate exact root layer. Each admission still recorded one calculation and one checked derived application. A lower computation count after reopening excludes work done inside open.

All 32 processes recorded 16 active parent candidates and 16 checked applications with no historical candidates, rebuilds or full-root parent bindings. The phase deltas in probed processes place one [current parent binding](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L3508) and one execution in every admission, even on the six empty blocks. Each loaded admission computed six delta leaves and decoded seven nodes afresh. Each empty admission computed two leaves and decoded zero nodes afresh. A previous execution or root alone cannot certify the next parent and request. The experiment preserved current bytes, state, eligibility, execution, readback, activation and both original commits throughout.

## Logical packet input and the growing history

[Packet observation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L305) charges the length presented to the arithmetic cache before lookup. Only matching current bytes can give a hit. The enclosing packet stage also handles work without such a lookup. For example, activation recorded 184 packet stage calls and 152 cache lookups. These counters describe different scopes.

| Batch | Encoded bytes once per block, summed | Bytes presented to cache | Ratio | Bytes on hit calls, bounded |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 920,768 | 31,755,948 | 34.489 | 30,757,996–30,835,180 |
| 256 | 1,306,688 | 48,157,548 | 36.855 | 46,542,124–46,850,860 |

[shape.py](shape.py) checks a finite accounting identity against 512 individual admission or activation vectors. Let L be the width at height h, P the preceding width (zero initially) and S the sum of widths strictly before h. For packet lengths, observed admission volume equals `2S + 5P + 4L` and activation volume equals `S + 2L`. Using unit widths gives call counts. Summing over a prefix of n observed heights gives `3n(n−1)/2 + 11n − 5` calls for 1 ≤ n ≤ 16. Using new delta widths of six then two, and replacing 4L with 3L in admission, gives 2,690 observed rows for 72 new leaves.

The two packet lengths in each retained history are E = 49,508 and E + 201b for batch b. Under this two-size condition, V observed bytes across N lookups fix the loaded count at `(V − EN)/(201b)`. Summing the integral solutions gives 425 loaded and 106 empty lookups. Each admission had one miss. Assigning it to the longest or shortest size present in each phase bounds the input volume on hits. No block identity is inferred from length. These are logical input bytes. They do not count network traffic, storage reads, CPU comparison instructions or avoidable work. The relations fit these particular histories after observation. They supply no asymptotic guarantee under different histories, sizes, pruning or eviction.

## Time attribution and the next measurement

The [history verifier](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L830) follows parents to genesis. Admission called it twice and activation once per height. For a same-process comparison, sum heights 2–4 and 8–10 separately. Both windows have three equal-sized populated batches and one height in each residue class modulo three. Across the eight profiled runs per load, all four stages below took longer later in every run. Ratios are medians of later / earlier sums. Different states, query schedules, timing order and host load remain possible confounders.

| Batch | History early / late medians, ms | History ratio | Publication ratio | Admission ratio | Activation ratio |
| ---: | --- | ---: | ---: | ---: | ---: |
| 64 | 4.887 / 8.974 | 1.886 | 1.179 | 1.241 | 1.300 |
| 256 | 5.025 / 9.759 | 1.928 | 1.212 | 1.175 | 1.328 |

The following shares use each profiled process's receiver duration T. Each row uses its own measured interval total C. Under fixed serial timing of all remaining work, even deleting that entire row would give at most `T/(T−C)`. The last column is the largest such conditional bound across these 16 processes, rounded upward to five decimals. It describes no proposed change to acceptance or durability.

| Scope | Minimum share | Median share | Maximum share | Maximum bound |
| --- | ---: | ---: | ---: | ---: |
| Publication including readback | 25.92% | 28.09% | 30.33% | 1.43530 |
| History verification | 17.12% | 18.65% | 20.00% | 1.25006 |
| Execution | 7.19% | 12.55% | 17.79% | 1.21643 |
| SQL commit API calls | 0.98% | 1.07% | 1.29% | 1.01303 |
| Execution parent binding | 0.15% | 0.18% | 0.21% | 1.00209 |

**Do not add these rows.** [Publication](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L934) includes parent and child state verification and a history walk. Execution includes parent binding. [SQL observations](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L482) bracket only the existing commit calls, 16 at admission and 16 at atomic activation. Other database work remains inside the parent intervals. The small commit fraction does not bound all storage costs. The next comparison should measure row materialization and repeated traversal inside a single unchanged read snapshot, retaining all cross-write, owner and recovery checks. This experiment implements no such optimization.

## Reproduction

Run the retained checks from the repository root with Python 3.11+ and the public sibling experiments.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/v10b_owner_reuse
python3 -B "$d/test_owner.py"
python3 -B "$d/verify.py" | cmp - "$d/summary.json"
python3 -B "$d/shape.py" | cmp - "$d/shape.json"
```

The verifier reconstructs the original stdout of each process using the shared histories, checks its digest and invokes the earlier verifier. Repeating native validation requires Linux, Rust 1.95.0, offline dependencies and a separate clean V10b checkout at the pinned revision. Set V10B to its absolute root. A successful earlier Cargo stream from that same checkout may be reused with its linked files still present. A new build can have different artifact digests and timings.

```sh
set -eu
d="$PWD/tests/experiments/v10b_owner_reuse"
work=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
(cd "$V10B" && bash scripts/project-preflight.sh --audit)
(cd "$V10B/trillionnium" && CARGO_TARGET_DIR="$work/target" cargo build \
  --profile test --lib -p trnm-pon-node --locked --offline --message-format=json) > "$work/cargo.jsonl"
python3 -B "$d/run.py" --source "$PWD/tests/experiments/v10b_node_replay" \
  --root "$V10B" --cargo-json "$work/cargo.jsonl" --out "$work/owner-reuse"
python3 -B "$d/verify.py" "$work/owner-reuse"
python3 -B "$d/shape.py" "$work/owner-reuse"
```
