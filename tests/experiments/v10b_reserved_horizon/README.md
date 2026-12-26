# The cost of a longer service window

The [frozen holdout plan](PLAN.md) doubles the prior [160-arrival service experiment](../v10b_reserved_service/) again. On a 160 ms schedule both independent processes met every original six-second budget in their first 160 blocks. Extending each run through 320 without a reset produced **150 and 143 late completions**. Reusing the short observed costs underestimates the load in the second half.

All observations use the same Linux host class, original [V10b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c) library bytes and one external caller. A new AuthenticatedV1 receiver replays the original 128-block development history before the first Legacy release. The native owners use separate stores and threads, a local channel, logical development timestamps at ten seconds per height and actual monotonic start, release and completion times. The [only caller changes](horizon.py) allow four scheduled application handovers and the longer horizon. Every handover checks one positive and six pending groups before and after a clean reopen. Application format one is used at h135, format two at h215, h295 and h375.

All four full runs contain identical 320 new blocks, each 16-block period containing ten blocks of 256 transfers and six empty successors. All restore the same 71,680 distinct confirmations including 51,200 new positives. The first 160 live packet and answer identities match the shorter reference. A separate 16 plus 64 smoke test also exercises all four handovers. Every process finished all work. Count repeats once per process and never pool their numerators.

## One deadline, different horizons

P is the fixed planned production start, R the actual release after all source checks and C the receiver completion including any handover. Every delay is a monotonic wall-clock measurement. Development packet timestamps advance by ten seconds per height. The same six-second and eight-second scenarios apply throughout. Each transfer must receive its original positive at six successors. Timeliness uses the completion of that successor relative to its original plan or actual release. All requested and postponed work counts. Rates divide by the full span from the first plan through the final drain.

Assume the prefix is complete before releases, all R - P are at most 150 ms and each receiver cost C[i] - max(C[i-1],R[i]) is bounded by 300 ms plus another 300 ms for an application handover. Under these explicit assumptions the [finite bound](../v10b_reserved_service/budget.py) takes the maximum required spacing over every contiguous interval. At six seconds the least uniform planned interval increases with the number of arrivals.

| Arrivals | Handovers | Conditional minimum interval |
|---:|---:|---:|
| 80 | 1 | 233,544,304 ns |
| 160 | 2 | 268,867,925 ns |
| 320 | 4 | 286,363,637 ns |

These are worst-case spacings for the stated cost envelope. Each full 320 run checks whether the envelope was respected. A result outside it cannot be supported by this theorem.

## Outstanding work at actual clock cuts

In middle_cap, before starting another production the driver requires acknowledgements until the unacknowledged reservations including the next block fit six seconds. Each prior confirmation is returned only after the existing evidence checks. The paired middle_free process uses the same workload with no credit wait. Additional controls use the short and long sufficient intervals without a gate.

| Prefix of middle_cap | Mean service in latest 80 | Not released at last plan | Released and waiting or active | Completed | Incomplete six seconds after last plan |
|---|---:|---:|---:|---:|---:|
| 80 | 142.00 ms | 1 | 2 | 77 | 0 |
| 160 | 214.56 ms | 1 | 20 | 139 | 0 |
| 240 | 279.72 ms | 30 | 20 | 190 | 28 |
| 320 | 357.37 ms | 67 | 18 | 235 | 68 |

Each row uses its own prefix, with no service reset. At the final release of the 320 run, 300 had completed and 20 were still waiting or active. The ungated process had 236 complete and 84 outstanding at its final release. After all work drained, all 320 blocks were complete in both cases. The number incomplete at a common cut differs from the number that missed each item's individual due time.

The measured middle_cap receiver costs increased by 215.38 ms per block from the first to the last group of 80. The native admission call rose from 84.84 to 216.84 ms and activation from 42.88 to 115.18 ms. Together they account for about 94.9% of that increase. State checks and confirmations rose from 11.16 to 19.51 ms. The call boundaries include validation and persistence. No separate physical storage cost can be inferred from those timers.

| Stage | Planned ms | Plan misses 6 / 8 s | Release misses 6 / 8 s | Items over service allowance | Total positives/s | Timely positives/s | Live CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| middle_cap | 160 | 150 / 129 | 85 / 0 | 92 | 630.53 | 327.88 | 104.26 |
| middle_free | 160 | 143 / 124 | 142 / 123 | 99 | 638.68 | 351.28 | 103.89 |
| short_bound | 268.867925 | 24 / 5 | 24 / 4 | 87 | 543.09 | 494.21 | 104.14 |
| long_bound | 286.363637 | 0 / 0 | 0 / 0 | 90 | 527.66 | 527.66 | 105.07 |

The shorter interval at 268.867925 ms was sufficient under the conditions of the previous 160 trial. In this independent run, the first 240 deadlines held, yet 24 of the last 80 completions missed their original six-second deadlines. At the longer interval the measured worst planned-to-completion was 5.683 s. Its last planned tick had 15 items outstanding. Even this trial exceeded the receiver envelope 90 times, and the maximum schedule-to-release lag was 164.360 ms. None of the four long runs establishes the cost hypotheses at 320 arrivals. A passing observed window is different from a uniform guarantee.

## Counterfactual controls

The [calculator](windows.py) expands the single-reader recurrence C[i] = max(C[i-1],R[i]) + w[i] using measured step costs. Both diagonals reproduce every native completion. Crossed release and service traces and idealized instant releases are conditional replays only. Changing the producer may also change CPU contention, so substituting a release vector does not predict that intervention.

At 160 ms, replacing every production by instant release and repeating the **earlier** 80-block cost vector four times predicted zero original deadline misses. Repeating the prior 160 costs twice predicted 14. Using the two new 320 cost vectors with the same instant releases gave 149 and 142. Holding costs fixed, earlier releases cannot increase completion times. Thus for these costs changing only production delays could not meet all original six-second budgets. Swapping the two observed release vectors gave 150 and 143 planned misses for the respective cost vectors, while counts against actual release changed appreciably. No conclusion about a new implementation follows.

The [full report](summary.json) stores stock as ordered counts of offered, still upstream, released but incomplete, and complete. It separates prefix replay, 100 Hz process CPU, simultaneous service, terminal reopen, costs, envelope excesses and both sets of deadlines. Each phase is a nonoverlapping wall interval. Backlog includes the item in service. The comparison excludes network transport, mixed branches, unplanned loss, long-run guarantees and model training. This public development fixture does not qualify production.

## Reproduction

Use Python 3.11+ and the complete adjacent experiments. The plan digest is checked. It is an internal prospective plan without independent timestamp attestation. [The reader](verify_horizon.py) recovers exact stdout from the original shared archive and grouped observations and checks matching library artifacts, native outcomes, FIFO bookkeeping and checkpoint files. The [tests](test_horizon.py) check 27,846 finite cut cases, all five processes, eight comparisons and five inconsistent observations.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_reserved_horizon"
python3 -B "$d/verify_horizon.py" "$d/observations"
python3 -B "$d/windows.py" | cmp - "$d/summary.json"
python3 -B "$d/test_horizon.py"
```

For fresh measurements use Linux, Rust 1.95.0, the unmodified pinned checkout and the same locked offline library JSON stream and artifacts as [the prior experiment](../v10b_reserved_service/). Only an external observer is compiled. Timings may differ.

```sh
set -eu
export RUSTUP_TOOLCHAIN=1.95.0
work=$(mktemp -d)
for stage in smoke middle_cap middle_free short_bound long_bound
do
    python3 -B "$d/run_horizon.py" --root "$V10B" --cargo-json "$STREAM" --out "$work/$stage" --stage "$stage"
    python3 -B "$d/verify_horizon.py" "$work/$stage" --stage "$stage"
done
python3 -B "$d/verify_horizon.py" "$work" --pack "$work/data"
python3 -B "$d/windows.py" "$work/data"
```
