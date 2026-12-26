# Packet payload ownership and the cost of on-time confirmation

**The packet stage took 15.02% less time in the dense pair and 15.67% less in the wider pair.** All eight paired 80-height intervals had lower packet times. Each long arm performed all 960 complete history walks. The direct implementation still missed 139 and 9 of its 320 scheduled six-second deadlines. The evidence supports a smaller constant cost in these runs. Cumulative history work remains quadratic.

The [earlier receiver experiment](../v10b_record_handoff/) found that a dense 320-block run would still have 110 late steps even in the mathematical limit of zero record-read time. This study locates the remaining work, measures a new local packet decoder on real development nodes and solves the conditional timing problem for pairs of stages. The [plan](PLAN.md) precedes the build and has no external timestamp. This is an isolated implementation study on revision [7f00287d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c).

## Reproducing the original 110 late steps

The [starting observation](starting_point.json) is the earlier dense original process. The analysis checks its full output digest and matches all 145 plan-late steps. Holding initial availability, actual packet releases and every other measured duration fixed, subtracting the record timer alone leaves 110 steps and 17,920 late positive transfers. This is a conditional replay. The original and new processes always run every check.

The first two numeric columns give disjoint elapsed seconds summed over the indicated heights. The last column is the portion of both phases within the binding interval h295–448. The life of a service step begins when both its packet and the receiver are available and ends when the corresponding local checks and possible handover finish.

| Stage | Admission h129–448 | Activation h129–448 | Combined h295–448 |
|---|---:|---:|---:|
| Record | 10.312 | 5.109 | 10.050 |
| Packet | 20.285 | 9.886 | 19.248 |
| Delta | 11.084 | 5.555 | 10.396 |
| Transaction commit | 4.108 | 4.086 | 7.896 |
| Remaining phase time | 4.505 | 3.682 | 4.398 |
| Total | 50.295 | 28.318 | 51.987 |

The complete 84.910 s of service includes 6.298 s outside admission and activation. These consist of 0.042 s dispatch, 0.264 s decoding and checking targets, 4.890 s state comparison and confirmations and 1.101 s postchecks and handovers. Measured service excludes idle time. The plan-to-drain rate includes the elapsed idle time in its span. History timers overlap the packet, record and delta calls, so they are reported separately.

[The original reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L147) observes these three synchronous operations at separate call sites. The record loader reads the commitment, the packet loader checks the actual block and parent, and the delta reader walks the original rows. None of these timers encloses another of the three. The separate [writer commit sites](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L5453) wrap transaction commits after the checks. The analysis checks that residual time is nonnegative within each measured external interval. It does not label residuals as a specific operation or as CPU time.

## Candidate and equivalence

The packet stage consumes 30.171 s in that earlier dense run. The [earlier borrowed-row attempt](../v10b_packet_row_copy/) avoided a SQLite payload copy on ordinary exact hits. The new study keeps every original owned row copy and focuses exclusively on ordinary arithmetic **misses**. An earlier [pager comparison](../v10b_receiver_pager/) changed page residence. This experiment keeps default connection settings.

* The [patch generator](prepare_packet.py) uses the original [packet decoder, identity method and root loop](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/lib.rs#L193) as input. Only a disposable copy of native_authenticated.rs changes. No production file is patched in place.
* Original SQL projection, byte limits, extraction order, rows, exact-cache lookup and hits stay in place. After an ordinary miss the existing owned immutable byte vector already contains the complete current packet. A local view borrows the validated transaction and proof slices of this vector, eliminating their additional owned copies. The slice vector itself still allocates. Every original header, envelope, transaction wire and proof-length check runs in order. No SQL cursor lifetime changes. Every slice expires before the parent lookup, final digest and original bounded retention.
* At each transaction boundary the original parser copied exactly the bytes of a validated slice. The view references precisely that slice for the life of the immutable owner. Induction on transaction count gives the same offsets, checks and bytes. The final proof is the same suffix. The identity method is unchanged. The transaction sequence computation uses the same item order, positions, complete bytes, labels, odd-width treatment and calls. The two invariant label strings are formatted at most once per call. Empty handling is unchanged. Neither optimization supplies an earlier validity result. The experiment does not distinguish their separate timing effects.
* The [shadow](shadow.rs.in) independently runs the original decoder, encoded header comparison, full ordered transaction equality, proof byte equality, ID comparison and original root calculation on every measured miss. The normal context, parent-work and digest checks still run. Original callback sites, transaction scope, rollback, post-write integrity and recovery logic remain present. No forced cancellation, rollback or malformed input was tested. Clock-dependent observed outcomes are allowed to vary.
* The [mode and five counters](counters.rs.in) are thread-local in the instrumented copy. The receiver selects them for the live admission and activation calls only. The control uses the original body with the dispatch guard, the direct candidate enables the view and the shadow additionally checks the complete owned result. The counters hold no bytes or validity state. Candidate counts incur extra work, including another traversal to report the lengths. Each phase reports packet projections, transaction occurrences, transaction payload bytes, proof bytes and independent reparses.

The original confirmation responses, retained arithmetic pool charges, state, application progress and all 52 non-time fields are compared across arms and against the prior fixture where available. One executable serves every arm. Production activation remains off.

## How much copying is available to remove?

Each full run starts with 128 blocks and receives 320 more. Ten blocks per group of sixteen contain 256 transfers, then six are empty. An empty packet has 49,508 bytes, comprising 318 header bytes, a two-byte count and 49,188 proof bytes. A loaded packet adds 256 × (2 + 199) = 51,456 bytes. These dimensions are specific to this legal development fixture.

[The original immutable pools](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L75) retain at most 64 entries and 4 MiB each. In the measured long runs the packet pool after each phase contains K = 50 entries and a software charge Q = 4,149,336 bytes. Each entry contributes its whole wire payload, a 1,024 byte accounting overhead, and additional nonnegative struct size. Thus an upper bound J on the number of loaded entries is

    J = min(K, floor((Q − (49,508 + 1,024) K) / 51,456)) = 31.

There is no eviction within these measured calls, so the final pool of each phase contains every entry which could have supplied a hit earlier in that phase. Each complete walk of d non-genesis blocks visits distinct heights. At least max(0, d−K) packets and max(0, L(d)−J) loaded packets must miss, where L(d) = 10 floor(d/16) + min(d mod 16, 10). Admission has complete walks of lengths h and h−1 and activation has one of length h. Other reads are additional. The [charge calculation](copy_budget.py) checks each phase's ending occupancy independently after handovers and counts each wire position using the original byte meter.

| Count over 320 heights | Guaranteed by full walks and these charges | Shadow and direct paths |
|---|---:|---:|
| Ordinary packet misses | 228,640 | 231,500 |
| Misses containing 256 transactions | 144,940 | 146,720 |
| Bytes exposed to additional payload copies in the original path | 18,630,167,680 | 18,861,525,680 |
| Repeated label formats in the original path | 73,774,460 | 74,680,480 |

The long shadow verifies **231,500** owned projections including 37,560,320 transaction occurrences. The short shadow verifies 1,681. Both paths still read all original SQL bytes. At 256 transactions each traversal has 256 leaf labels and 255 internal labels. Formatting the two strings once saves 509 repeated formats per loaded miss. The direct path removes 37,791,820 explicit payload-copy operations in the source. It still constructs descriptors, parses transactions, computes all original results and reads 22,920,460,160 packet bytes. The [copy totals](coverage.json) count source-level material, including repeated visits. They are neither physical I/O nor measured memory traffic.

## Matched development series

The [external observer](generate_view.py) extends the [fixed horizon fixture](../v10b_reserved_horizon/). A Legacy producer and AuthenticatedV1 receiver use independent fresh disk stores in one process. The short shadow has a 16-block prefix and 64 live steps. The remaining five processes each have a 128-block prefix and 320 live steps. Run order is short shadow, long shadow, dense original, dense view, wider view, wider original. Each process starts from new stores. There is one process per arm per schedule, and other jobs may share the host.

The dense arm uses the prior fixture's 160 ms plan with no application reservation gate. The wider arm uses the existing gate and a 268.867925 ms plan. Timing comparisons are within pairs. Both retain the original local development workload, admission criteria, targets and confirmation rules. The protocol clock advances ten seconds per development block. The service measurements use elapsed wall time. Early answers remain pending at depth five. Positive answers require at least six successors and twelve additional work units here. The driver compares full confirmations with the original producer and tracks each transaction identity once. It reopens at four handovers and rechecks pending work while the application checkpoint format changes. The active states of both stores, 448 packets and 71,680 total confirmations are checked on final reopen.

Every long process yields 51,200 distinct live positive transfer answers. A service step is late when that step's completion including any handover exceeds its planned release by more than six seconds. A separate clock starts at the packet's actual readiness. Rates use the same denominator from the first scheduled live release to the last live completion including drain. Startup and final independent recovery are recorded separately. Starting the six-second clock at the original inclusion plan adds the scheduled gap of six successor blocks compared with the confirming step's plan. This additional measure still excludes waiting for first inclusion. Process CPU after the prefix includes both workers and is reported independently of elapsed time.

## Observations

Entries read original → candidate for both pairs. The wider pair ran in the reverse order. Times are seconds.

| Pair | Packet | Admission | Activation | Two commits | CPU after prefix |
|---|---:|---:|---:|---:|---:|
| Dense | 31.918 → 27.123 | 49.305 → 45.146 | 26.005 → 24.254 | 1.016 → 1.907 | 107.88 → 100.18 |
| Wider | 32.195 → 27.151 | 49.777 → 46.581 | 26.210 → 24.703 | 1.276 → 3.773 | 108.99 → 100.34 |

| Pair | Steps over 6 s from plan | Steps over 6 s from readiness | Steps more than 8 s late | All/s | Positives per second within 6 s of plan |
|---|---:|---:|---:|---:|---:|
| Dense | 154 → 139 | 153 → 138 | 135 → 119 | 615.121 → 662.339 | 307.561 → 364.286 |
| Wider | 45 → 9 | 44 → 8 | 26 → 0 | 530.413 → 552.976 | 450.851 → 528.092 |

| Pair | Timely transfers from inclusion plan | Timely/s from inclusion plan | Inclusion plan p95 (s) |
|---|---:|---:|---:|
| Dense | 25,088 → 26,368 | 301.409 → 341.105 | 29.108 → 24.081 |
| Wider | 40,192 → 46,080 | 416.374 → 497.678 | 10.818 → 6.861 |

The short shadow had no late steps. The long shadow spent 44.211 s in the packet stage and had 196 late steps, reflecting the deliberate second decode and full control computation. The shadow is an equivalence check. The pair comparisons use only the original and direct arms. At every measurement including the last the driver checks Linux process high-water readings against 2 GiB. The maximum observed was 213,468 KiB. The single compiler job peaked at 1,754,164 KiB. The host memory qualification remains open.

## A conditional bound for changing two stages at once

Elapsed intervals cannot be scaled independently to claim a live speedup, but exact conditional limits help decide what deserves a test. Hold the measured releases, initial availability and every unselected service interval fixed. For each step k let P[k] be the current packet duration, X[k] another selected duration, and U[k] all remaining service. Let p and x be nonnegative duration factors in [0,1]. If a[j] is the actual release time, replace a[0] by the later of release and initial synchronization completion.

Expanding the serial completion recurrence gives the following **necessary and sufficient** inequalities for this fixed trace, for every start j and finish i with j ≤ i. D[i] is the originally planned release plus six seconds. Sums range from j through i.

    x sum(X) + p sum(P) ≤ D[i] − a[j] − sum(U)

Necessity follows because none of the steps in that interval can finish its work before a[j]. For sufficiency, the completion recurrence is the maximum over all such starts of a[j] plus the corresponding service sum. [The exact solver](feasible_pairs.py) intersects the unit square with all 51,360 half-planes in each long process. A vertex [u,v,d] in [the results](regions.json) is the rational pair (u/d,v/d). Every vertex is checked by direct FIFO replay. With both factors equal, the tightest right-hand side divided by the sum of both selected durations gives the common ceiling. A negative ceiling means even the ideal zero-duration pair cannot meet all deadlines.

For the [original dense trajectory](starting_point.json) the h295–448 interval supplies the binding common ceiling in the three pairs below.

| Other selected stage X | Budget for both stages (s) | X measured (s) | Packet measured (s) | Common duration factor at most |
|---|---:|---:|---:|---:|
| Record | 3.905 | 10.050 | 19.248 | 0.13328 |
| Delta | 4.250 | 10.396 | 19.248 | 0.14338 |
| Commit | 1.750 | 7.896 | 19.248 | 0.06448 |

Even a hypothetical zero record duration leaves only 20.287% of the original packet duration at the tightest six-second constraint. Keeping the record stage measured and setting packet duration alone to zero still leaves 71 late steps. Setting record and commit durations to zero leaves 78. No experiment reduces a check or commit to zero. No assumption here licenses changing the original persistence or verification requirements.

## Measured versus recombined clocks

The [service accounting](service_mix.py) reports full [phase measurements](summary.json), [four periods](periods.json), [inclusion and confirmation clocks](clocks.json) and [timing limits](projections.json). The [crossed table](contrasts.json) varies four inputs in a matched pair. These are initial availability together with releases, packet time, commit time and all other service. The two diagonals reproduce the actual completions. The remaining fourteen cases are fixed-trace projections. They are not measurements. The [allocation](allocation.json) computes changes for all 24 orders of replacing these four inputs. Each order telescopes to the measured difference. The sums divided by 24 give an order-averaged accounting of that difference. The range shows sensitivity to replacement order. Host contention and timing feedback can affect multiple factors together, so this decomposition cannot assign causality.

On the new dense pair, replacing only packet intervals in the original trace predicts 142 late steps, versus 154 originally and 139 actually measured in the direct arm. Replacing only the commit times predicts 154. Across all 24 substitution orders, switching packet times reduces the count by 10 to 13. The order-averaged change in total late steps is −11.917 from packet time, +1.083 from commit time, +0.250 from initial availability and releases, and −4.417 from everything else. The exact components sum to −15.

The new dense original process has a different timing constraint from the earlier source of the 110-step question. For instance, cumulative commit time here is 1.016 s against 8.194 s in that previous process. Even with all identical logical work, the new dense original trace has just four late steps in the mathematical zero-packet limit compared with 71 previously. The equal record-and-packet factors in the new dense original and direct processes must be no greater than 0.326 and 0.400 respectively for all deadlines. These bounds use their individual remaining measured costs. The large variation makes a single host-specific calendar an unreliable service guarantee.

On the wider pair, replacing packet time alone predicts 17 late steps and replacing commit time alone predicts 53. The corresponding measured counts were 45 and 9 for the two complete arms. Across orders packet changes reduce the count by 28 to 29 while commit changes increase it by 7 to 8. Packet timing improved throughout the four consecutive 80-height periods in each pair. Those periods are dependent portions of one history. Both direct arms spent more time in commit. This excludes a faster overall commit timer as a sufficient explanation of the measured gains. Separate replication remains necessary before generalization.

The next useful engineering test would separate borrowing from label formatting in the same binary, randomize order across independent stores and repeat under controlled synchronization costs. A revised production implementation would also need the original storage, cancellation and error regression suites. The present results concern local transfer confirmations. They supply no network throughput, training quality, external model adoption or production-eligibility evidence.

## Reproduction

Run with Python 3.11+ from the repository root and keep sibling experiment directories. Set V10B to a clean detached checkout of revision `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. For a fully offline readback without that checkout omit the source flag. The final command below displays the diff.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_packet_reuse"
python3 -B "$d/verify_view.py" "$d/observations"
python3 -B "$d/test_packet.py" --source "$V10B"
python3 -B "$d/service_mix.py" --table summary | cmp - "$d/summary.json"
python3 -B "$d/feasible_pairs.py" | cmp - "$d/regions.json"
python3 -B "$d/copy_budget.py" | cmp - "$d/coverage.json"
python3 -B "$d/prepare_packet.py" "$V10B"
```

Use a disposable independent detached checkout of the same revision as COPY. Set DISK to a local disk-backed temporary root. Native reproduction requires a Linux host, Rust 1.95.0, the same test profile and cached locked dependencies. Run one build job and keep the target directory isolated. The allocator environment below applies only to compilation.

```sh
set -eu
test "$COPY" != "$V10B"
python3 -B "$d/prepare_packet.py" "$COPY" --apply-to-copy
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
work=$(mktemp -d "$DISK/packet-ownership-XXXXXXXX")
(
    cd "$COPY/trillionnium"
    MALLOC_CONF="narenas:1,dirty_decay_ms:0,muzzy_decay_ms:0" CARGO_TARGET_DIR="$work/target" cargo build --locked --offline --profile test \
        --lib -p trnm-pon-node --message-format=json
) > "$work/build.jsonl"
for stage in smoke shadow dense_plain dense_view wider_view wider_plain
do
    python3 -B "$d/run_packet.py" --reference "$V10B" --root "$COPY" \
        --cargo-json "$work/build.jsonl" --out "$work/$stage" --stage "$stage"
    python3 -B "$d/verify_view.py" "$work/$stage" --stage "$stage"
done
python3 -B "$d/verify_view.py" "$work" --pack "$work/data"
python3 -B "$d/service_mix.py" "$work/data"
python3 -B "$d/feasible_pairs.py" "$work/data"
python3 -B "$d/copy_budget.py" "$work/data"
```

The [readback](verify_view.py) reconstructs the raw process stdout from the pinned prior history and [compressed observations](observations/), verifies the stored digests and requires the same linked executable and libraries. [The tests](test_packet.py) reconstruct all tables, cross-check 257 label schedules, 98,292 finite pool cases and 51,600 finite service comparisons, and reject nine internally inconsistent observations. With the source option they undo the isolated substitutions to recover the original decoder, identity code and traversal. These checks do not attest to host identity or establish a production reliability bound.
