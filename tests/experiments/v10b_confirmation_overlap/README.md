# Overlapping confirmation reads at an unchanged height

**Issuing both required reads together reduced total elapsed time in all six full comparisons with a direct serial caller.** The median within-round ratio was 0.9604 for the complete process, 0.5843 for the query envelopes alone and 1.0117 for process CPU time. The two native read intervals intersected in all 1,440 paired calls across the full runs. These observations support concurrent reads when an application already requires independent matching answers. They provide no reason to add a second reader to an application that currently needs only one.

## Results

The [full run set](observations/full.json) contains 18 independent processes. Each load has three rounds of all three schedules. Each schedule occupies each position once per load. Opposite orders across loads balance adjacent transitions. The [smoke runs](observations/smoke.json) exercise all three modes on the shorter 16-block branch and do not enter this table.

| Transfers per populated block | Schedule | Distinct confirmations per process second | Distinct confirmations per online second | Inclusion to positive observation p95 ms |
| ---: | --- | ---: | ---: | ---: |
| 64 | Direct serial | 545.03 | 577.72 | 737.24 |
| 64 | Worker serial | 545.88 | 578.70 | 720.55 |
| 64 | Worker paired | 566.07 | 586.33 | 715.77 |
| 256 | Direct serial | 1,640.02 | 1,753.17 | 947.39 |
| 256 | Worker serial | 1,592.89 | 1,701.92 | 974.01 |
| 256 | Worker paired | 1,690.68 | 1,766.26 | 921.52 |

Entries are medians of three per-process measurements. Each rate counts distinct positive transfers exactly once. Process time runs from launching the observer to its return, including startup, production, both owners' checks, recovery, requery, output and shutdown. Online time covers all 128 heights, ending before close and recovery. The lag is the difference between end-of-height marks at inclusion and observation in the same run. The nearest-rank 95th percentile uses the 76th of 80 equally sized batches. The fixture advances logical time by ten seconds per block. Every first positive observation still required six successors, or 60 logical seconds. These local execution rates cannot estimate live chain TPS or useful training updates per second.

**The gain depends on the denominator.** The median paired/direct online time ratio was 0.9812. Five matches improved. In the second 256-transfer round online time rose 0.89% and the observation p95 rose 0.07%, although whole-process time fell. Against the worker serial control, the paired schedule used less online and total wall time in all six matches, with median ratios of 0.9742 and 0.9521. The [summary](summary.json) also reports the corresponding CPU, handoff and unmeasured-by-query totals. These ratios are formed within each load and round before taking the median. They do not divide the marginal medians in the table.

The most variable 256-transfer comparison illustrates why overlap alone is insufficient. In round 1, the paired query intervals overlapped by 864.74 ms. Compared with the direct run, the summed owner durations increased by 218.60 ms and the remaining query overhead increased by 1.88 ms. The net query saving was 644.26 ms. Other process time increased by 429.91 ms, leaving 214.35 ms saved overall. Shared resources, elapsed-time variation, clone and channel overhead and thread placement remain part of this comparison. Each observation is one local host run with ordinary transfers. No independent-site or production service guarantee follows.

## What remained fixed

The earlier [native query experiment](../confirmation_native_schedule/) delayed some reads to combine requests. [Work scheduling](../confirmation_work_cost/) predicted eligibility from local increments. The [two-owner barrier](../paired_receiver_barrier/) verified a prepared archive with independent stores. Here the two stores produce and receive an entire [128-block V10b history](../v10b_history_scaling/) within the measured process. The only concurrency investigated is between **two copies of the same required confirmation call**. There is no next-height dispatch before both answers and all comparisons finish.

A Legacy producer and AuthenticatedV1 receiver have separate SQLite owners, separate state and independent calls to the [native confirmation API](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L6939). The caller has eight configured workers and preserves the earlier development settings. Each full replay signs, produces, transfers encoded packets in memory, admits, activates and compares both active states at every height. This includes six trailing blocks per cycle. The producer and receiver still execute their usual checks. No observations are reused between owners.

* Each set of 16 heights has 10 populated blocks. A branch contains 80 populated blocks. At load 64 there are 5,120 distinct transfers. At 256 there are 20,480. Counts are per history and cannot be added across repeat runs.
* Each populated block produces one observation after five successors, another after six and one after both stores are reopened. Both owners independently compute every response, including the final duplicate at the same tip. Each response pair must match byte for byte. The caller checks transaction identities and inclusion blocks, ancestry, observed tip, generation, observation time, work, depth, authority flags and confirmation decisions. It also rechecks every retained packet and restored state. The [offline verifier](verify_pairs.py) requires identical packet and response histories to the earlier fixture and the same 52 non-time fields per admission and per activation.
* The 160 online and 80 reopened query pairs per full process give 480 native calls. The 80 online batches below threshold earn no credit. The 80 online positive batches count once. The last 80 confirm recovery only. Six successors suffice in this fixed-work fixture. They [can be insufficient on other development histories](../confirmation_work_windows/). No query grants finality, execution authority, model adoption or a service payment.

## Scheduling and accounting

[The caller generator](caller.py) starts from the frozen earlier observation program. Direct runs use two local owners. In queued and paired runs [a dedicated thread](owner.rs.in) creates, operates and drops the receiver. It uses a bounded channel. At most one request is outstanding. The receiver never shares its SQL connection or mutable state. The queued control waits for the left result before submitting the right query. Paired runs submit the right query, run the left one and wait for both. The request list is cloned for the right call in all three settings. All other inter-owner operations remain synchronous. The direct control thus measures the original ordering with common timing and request-copy costs. The queued control isolates the scheduling change when both arms use the worker.

### A bound before the new run

Write `a_j` and `b_j` for elapsed times of the left and right reads in one original serial pair. With fixed service times and no other work moved, the serial duration is `a_j + b_j` and the best synchronized duration is `max(a_j,b_j)`. The maximum saving is their minimum. Across the original online pairs, `G = sum(min(a_j,b_j))`. A uniform nonnegative integer charge per pair still leaves a strict gain in this idealized model only up to `floor((G-1)/160)` nanoseconds. If the slower service times also increase by a fraction `s`, the remaining allowance becomes `G - s * sum(max(a_j,b_j))` before handoff costs.

The original reopened record has only the two owner totals. Its unknown pair overlap is bounded by zero and the smaller total. With nonnegative durations either extreme can occur for the same two sums. The [finite checks](test_overlap.py) enumerate small schedules and all three-pair partitions of small aggregate totals. The earlier four traces therefore permit at most 3.33–3.82% of their checked interval to be saved by online read overlap alone, or at most 5.52–6.54% including the optimistic reopened bound. These are conditional elapsed-time reductions. They exclude the external process-launch interval. The new processes have their own measured service times.

### New interval evidence

Each entry in [the query clock trace](read.rs.in) contains the phase, origin height, observed height, left start and end, right start and end and total elapsed time. Phase 0 is online and phase 1 is after recovery. The last five fields are integer nanoseconds relative to one monotonic origin per query. The envelope starts before the clone and ends after both results reach the caller. Native service durations overlap by the length of the intersection of those two intervals. Elapsed time outside the union accounts for the remaining handoff, local preparation and scheduling time. Answer encoding and subsequent assertions stay outside this envelope and inside the process budget.

For each query, `span = left + right - overlap + outside`. The checker charges the whole envelope once against its enclosing block or final recovery window. It separately matches each owner's duration to the original per-height timing fields or the final owner totals. Given a serial reference, the observed query saving equals paired overlap minus the change in the sum of owner times and the change in outside time. Net process saving additionally subtracts the change in all work outside these envelopes. [Accounting](account.py) checks both identities on integer nanoseconds. Actual overlapping intervals do not directly measure simultaneous CPU execution.

## Reproduction

From the repository root use Python 3.11+ and the linked experiment directories. The two metadata files preserve the original Cargo stream and linked library digests, compiler flags, standalone binary identity and per-process records. Sample and interval archives use reversible compressed text. The pinned shared history restores the exact original stdout. The smoke runs are checked separately from the summary.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_confirmation_overlap"
python3 -B "$d/verify_pairs.py" "$d/observations"
python3 -B "$d/test_overlap.py"
python3 -B "$d/account.py" | cmp - "$d/summary.json"
```

For a fresh run, set COPY to a clean detached [candidate checkout](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). Use Linux, Rust 1.95.0 and the [original build inputs](../v10b_node_replay/). Set STREAM to the matching JSON output of the locked offline Cargo test-profile library build. The runner requires the recorded library digests and effective profiles. A different build requires a separately identified evidence set. Only the external observer is compiled here.

```sh
set -eu
export RUSTUP_TOOLCHAIN=1.95.0
work=$(mktemp -d)
python3 -B "$d/run_pairs.py" --root "$COPY" --cargo-json "$STREAM" --out "$work/smoke" --smoke
python3 -B "$d/verify_pairs.py" "$work/smoke" --smoke
python3 -B "$d/run_pairs.py" --root "$COPY" --cargo-json "$STREAM" --out "$work/full"
python3 -B "$d/verify_pairs.py" "$work" --pack "$work/data"
python3 -B "$d/account.py" "$work/data"
```
