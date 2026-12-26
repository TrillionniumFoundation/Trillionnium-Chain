# Development service reservations across two application handovers

The [previous 80-arrival experiment](../v10b_rolling_catchup/) found that one of three trials at a fitted release interval missed a six-second budget. This experiment doubles the live suffix and keeps every scheduled request, including all work postponed by admission. It asks separately whether bounded reservations can limit released backlog and whether the original offered load can finish on time.

All stages use the same external Rust executable and pinned original [V10b development code](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). A Legacy producer and an AuthenticatedV1 receiver run on independent stores in one process. The transport is a bounded local channel holding the whole live suffix. The sender receives only a monotonically increasing height after a full receiver completion. The receiver performs the original per-height admission, activation, state comparison, ledger checks and byte-for-byte confirmation comparisons at five and six successors. Native rules, timestamps, targets, evidence checks and production refusal are unchanged.

## Workload and clocks

Each full run begins with a new receiver replaying all 128 original blocks. This completes before the first live release. Live work spans h129 through h288, with ten loaded blocks of 256 transfers per 16 and six empty blocks. The first 80 live blocks also match the preceding busy run. Each experiment counts 25,600 newly confirmed unique transfers and 46,080 total after final reopen. The smoke test uses 16 historical plus 32 new blocks. There is no multiplication across runs, no model update measure and no claim about public network throughput.

* P[i] is an immutable planned start from a monotonic host clock, ten seconds plus i times the selected interval after the receiver timer starts. The first i is zero. The entire schedule is offered even when the serial producer is late.
* A[i] is the actual start after any wait for credit. R[i] is release after native production, activation, state and comparison responses. C[i] is completion after receiver verification and any handover.
* Both C[i] - P[i] and C[i] - R[i] are scored against unchanged six and eight second scenarios. The application may wait before production. It never resets P[i]. No packet is refused permanently or removed from a denominator. All events are also retained at full nanosecond precision. Development block timestamps advance ten seconds per height, independent of these real service measurements.
* A transfer counts once when its six-successor answer is positive. Timeliness compares that answer's completion with the **sixth successor's** original due time plus six seconds. The total rate and the on-time rate use the same denominator from P[0] through the last completion, including the final queue drain. These are service scenarios separate from the installed depth and work policy. They do not make a six-second transaction finality promise.

At h135 and h215, one newly positive batch and six still pending batches are saved, checked and reopened. Other completed IDs remain in process memory. The application writes a versioned record to a fresh file, syncs, renames and syncs its directory. It closes Node and reopens the same database, checks state and file identity, validates the expected format and epoch, repeats each full answer comparison and restores live progress before acknowledging. Format one is a tuple. Format two includes an explicit prior epoch and named fields. A control uses format one for both handovers. Format choice is agreed locally in advance. This is a planned application record handoff. It provides no wire negotiation, software rollout, process-loss or power-failure guarantee.

## Observations

The table uses all 160 planned blocks in each row. Rates are distinct new confirmations per second. CPU is process time during live service measured in 100 Hz ticks, including both owners and the interval between prefix completion and the first release. The original queue policy and credit policy share the same workload and reply identities.

| Stage | Planned ms | Waited for credit | Peak released | Late from release | Late from plan | All/s | On time/s | CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rapid | 61.985919 | 0 | 90 | 86 | 86 | 904.57 | 398.01 | 39.79 |
| rapid_cap | 61.985919 | 123 | 20 | 0 | 88 | 893.86 | 375.42 | 40.42 |
| same_version | 61.985919 | 120 | 20 | 0 | 85 | 905.37 | 407.41 | 39.62 |
| middle | 160 | 0 | 19 | 0 | 0 | 858.51 | 858.51 | 40.07 |
| clear | 250 | 0 | 2 | 0 | 0 | 639.72 | 639.72 | 39.68 |
| clear_cap | 250 | 0 | 2 | 0 | 0 | 639.41 | 639.41 | 41.57 |
| contract | 268.867925 | 0 | 2 | 0 | 0 | 595.05 | 595.05 | 39.64 |

The credit policy ran in rapid_cap, same_version, middle and clear_cap. Raw confirmation rate conceals missed original delivery dates. The rapid pair completed 11,264 and 10,752 on-time new transfers respectively. The peak number offered but incomplete rose from 90 to 92 even as released stock shrank to 20. In rapid_cap the worst release-to-completion was 4.530 s and worst planned-to-completion 18.784 s. The gate moved waiting upstream.

At the second handover, the version-two record in rapid_cap was 4,040,193 bytes. The comparable version-one record was 4,040,156 bytes. The complete handovers took 240.55 and 222.95 ms. The seven replies matched exactly across both versions before and after reopen. Each setup has only one sample. Changes in host contention and underlying service prevent attributing the timing difference to format alone.

The middle run met every measured six-second deadline, yet finished with 4.341 s of waiting plus service on its last released item. The clear runs also met every deadline but held at most two released packets. Neither result certifies sustained performance beyond this horizon.

## Two conditional guarantees

[The calculator](budget.py) uses w[i] = C[i] - max(C[i-1],R[i]). The previous prefix completed before any live release. A cost includes dispatch delay once work and reader are both ready. The [short calibration](../v10b_rolling_catchup/) supplied 448 live items outside smoke, with maxima 203.074 ms for ordinary service, 317.399 ms for a switch and 81.208 ms from actual start to release. Round allowances for this experiment are U = 300 ms per item plus an additional 300 ms for each full handover, and B = 150 ms for production and launch. These are assumed envelopes whose violations must be reported.

**Online reservation.** Before production, drain contiguous completion acknowledgements. For the remaining FIFO suffix including the new request, reserve the sum of U. Wait for further completions until that sum fits six seconds. The control records the same accounting without waiting. Every acknowledged predecessor has completed before production starts. When the new item releases, all earlier items are already available. The earliest outstanding job then needs at most its U if its measured cost is bounded. Induction over the remaining queue gives C[i] - R[i] at most the reservation provided all these costs respect U. Stale acknowledgements can only increase the reservation. The bound includes the handover before an acknowledgement may leave the reader.

A separate planned-start test at A grants a **conditional** budget only when A + B + reservation is at most P + D and production from A stays within B. At rapid_cap only 34 of 160 reservations fit the plan at start. The remaining jobs still execute. This test is accounting, independent of Node validity. The implementation does not refuse an otherwise valid block.

**Finite offered schedule.** If release from the immutable plan, including waits, obeys R[i] <= P[i] + B and every w[i] <= U[i], expanding the recurrence gives

    C[j] - P[j] <= B + max over i <= j of (sum(U[i..j]) - (P[j] - P[i])).

For uniform planned spacing and a deadline D, each singleton must have U[i] <= D - B. The least nonnegative integer spacing protecting against this entire rectangular envelope is the maximum of zero and all

    ceil((sum(U[i..j]) - D + B) / (j-i)) for i < j.

Taking every release and every cost at its upper endpoint attains the bound in the model. This does not assert those costs occur together on actual hardware. The old 80-block pattern with one handover needs 233,544,304 ns under these assumptions. For 160 and two handovers the answer is 268,867,925 ns. The contract run met the separate conditions, with maximum planned-to-ready of 127.337 ms, ordinary cost of 256.685 ms and switch cost of 441.402 ms. Its worst planned service lag was 568.739 ms. One finite passing experiment cannot certify these cost ceilings for future operation.

An additional fixed-cost comparison moves every release to P and replays the observed costs. Monotonicity makes this a lower bound conditional on those same costs. It still misses 86 and 88 original deadlines for rapid and rapid_cap. It does not model a different implementation or provide a hardware capacity limit. The [summary](summary.json) separates first synchronization, periods, held stock, both deadline budgets, process CPU, final recovery, measured costs and assumptions.

## Reproduction

Use Python 3.11+ with all neighboring experiments intact. [The verifier](verify_reserved.py) restores the original process stdout and checks library identities, every packet and response identity, both handovers, FIFO credits and final rechecks. The tests enumerate 12,600 finite spacing cases and 68,012 acknowledgement cases. Six altered observations are rejected.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_reserved_service"
python3 -B "$d/verify_reserved.py" "$d/observations"
python3 -B "$d/budget.py" | cmp - "$d/summary.json"
python3 -B "$d/test_reserved.py"
```

For fresh runs use Linux with process tick accounting available, Rust 1.95.0, a clean checkout at the linked revision and the matching offline locked test-profile Cargo library JSON stream described in [the earlier observer](../v10b_confirmation_overlap/). Only the external caller is compiled. Retain the [underlying archived histories](../v10b_history_scaling/) and [short calibration data](../v10b_rolling_catchup/).

```sh
set -eu
export RUSTUP_TOOLCHAIN=1.95.0
work=$(mktemp -d)
for stage in smoke rapid rapid_cap clear clear_cap middle same_version contract
do
    python3 -B "$d/run_reserved.py" --root "$V10B" --cargo-json "$STREAM" --out "$work/$stage" --stage "$stage"
    python3 -B "$d/verify_reserved.py" "$work/$stage" --stage "$stage"
done
python3 -B "$d/verify_reserved.py" "$work" --pack "$work/data"
python3 -B "$d/budget.py" "$work/data"
```

A first compilation stopped on a local name collision in the added caller. Renaming that variable allowed the unchanged original probe to run. The first short-horizon formula test counted two handovers in the 80-block reference. The corrected check uses the actual 80-block period for every full-prefix run. The native measurements did not change. All eight archives have been checked against their original output bytes.
