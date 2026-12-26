# Joining under a CPU budget

**A shifted release can hide a missed deadline.** All eight quarter-CPU receivers finished the local 128-block development workload with the original expected replies. All eight finished the successor late against its scheduled release under both delay scenarios. All eight appeared on time when the new origin was the instant at which the receiver was free to take that packet.

## Native results

The same [V10b joining observer](../v10b_bootstrap_native/) ran in 17 separate transient Linux user services. One 16-block pilot is excluded from all estimates. The other 16 services form eight adjacent pairs. Each load used both orders twice. CPU quota was 100 or 25 ms per 100 ms period, with no CPU pinning. Every service also requested a 2 GiB memory cap, zero swap allowance, 256 tasks and nice 10. The observer checked actual cgroup v2 limits, membership and process priority. The service manager printed a CPUAccounting deprecation warning. The counters were readable. Each service included an original producer and peer before the separate joining store opened. The backlog clock starts at this last open and includes the observer's checks. Service resources in the [per-run records](summary.json) include the preceding work.

| Transfers per populated block | CPU quota | Complete through height 127, s | Reach entry by 6 s | Reach entry by 8 s | Height reached at 6 s | Height reached at 8 s |
| ---: | ---: | ---: | ---: | ---: | --- | --- |
| 64 | 100% | 5.822–6.102 | 3/4 | 4/4 | 125–127 | 127 |
| 64 | 25% | 23.916–26.398 | 0/4 | 0/4 | 50–53 | 59–66 |
| 256 | 100% | 8.033–8.872 | 0/4 | 0/4 | 99–107 | 119–126 |
| 256 | 25% | 33.612–35.998 | 0/4 | 0/4 | 37–39 | 48–50 |

The median paired ratio of backlog elapsed times (25% over 100%) was 4.313. The range was 3.920–4.534. This compares local services, each subject to its own limit on a shared machine with other activity. It gives no upper bound for a live deployment. The two budgets are scenarios. There is no six-second protocol guarantee.

Each run starts with an in-memory archive available through height 127. There are 80 populated blocks in total. The program checks 5,120 or 20,480 distinct transfers and compares 240 batches of local answers with the corresponding control. Every joining record reconstructs to the saved process stdout digest. The same six linked libraries, compiler and Cargo stream as the previous observer were checked. No WAN, independent holder, external timing authority, branch switch, admission permission or model training was involved.

## Exact entry condition for a finite trace

Take an ordered, strictly increasing score path, with no score regression, a single joining follower and complete events. Write O for the end of opening, t_i for the time at which the follower finishes all checks through i, and u_i for the corresponding delivery deadline. View events at q precede qualification there, and deadlines mature after same-tick events. A member starting at q must already have every view whose deadline passed, and must have each remaining view when due. In this ordered path these requirements are equivalent to q ≥ O and t_i ≤ max(q, u_i) for every i. Necessity follows from the positive score increment at each step. For sufficiency, take the last matured index at each cut. Its completed view covers all preceding maturities and survives all later updates.

Consequently the earliest admissible time is

    q* = max({O} ∪ {t_i | t_i > u_i}).

When q* exceeds O, one tick earlier fails on an index attaining that maximum. At equal completion and deadline the index imposes no extra constraint. This is a retrospective quantity. An entrant would still need a service guarantee for future blocks.

The [reconstruction](deadlines.py) uses a request at time zero with the first 127 packets present and a nominal release at 10 s for packet 128. For a budget d of 6 or 8 s, deadline 127 is d and deadline 128 is 10 s + d. The agreement with entry at d is exact when both deadlines hold. The alternative keeps the recorded completion times but moves the last deadline to the observed release plus d. In every 25% run under nominal timing q* fell **after the last deadline**. Admission at that later cut inherits zero future floor updates. Counting this as successful ongoing participation would conceal the miss.

The [192 original checker projections](comparison.json) cover 16 runs, two budgets, two conventions and three cuts each. For every combination, q* passes, q* minus one nanosecond fails and the requested cut agrees with the formula. Each has 514 declared events and 128 maturities. The checker retains HOLD_NO_GO and all production and native qualification flags stay false. The model score, weight two, fixture clocks and resource units are scenario inputs. Tests also compare the formula with a direct chronological count in 52,920 small cases, including ties and negative relative deadlines.

## What prior work might buy

Let K be the number of earlier blocks already valid at no additional cost to reopen. Preserve the observed opening cost and each later measured cost s_i. Write C_K = O + sum of s_i for i from K+1 to 127, and g for the measured release lag beyond max(10 s, C_0). The projected final completion is max(10 s, C_K) + g + s_128. For d below 10 s the two deadlines hold exactly when C_K ≤ d and g + s_128 ≤ d. If the second test passes and O ≤ d, the smallest K follows by removing the positive costs from the front until the first test passes. The [tests](test_cuts.py) compare this rule with enumeration on 10,935 inputs.

At 25% CPU the required K in the four fixed-cost projections per load ranged from 108–110 at load 64 and 114–115 at load 256 for 6 s. The corresponding 8 s ranges were 102–104 and 109–111. These counts omit any extra reopening, revalidation and cache refill costs. They suggest experiments with actual retained stores. They do not authorize an unchecked snapshot or skipping any verification.

## Repeat the checks

Use Python 3.11+ with assertions enabled. V10B points at a read-only [7f00287d checkout](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). Without the source option the unit tests reconstruct local results and verify the recorded classifications. The source option independently reruns the original cohort checker from its pinned inputs.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_quota_entry"
python3 -B "$d/read_entry.py" "$d/observations"
python3 -B "$d/deadlines.py" | cmp - "$d/summary.json"
python3 -B "$d/deadlines.py" --source "$V10B" | cmp - "$d/comparison.json"
python3 -B "$d/test_cuts.py" --source "$V10B"
```

[repeat.py](repeat.py) consolidates the separate build, pilot and run invocations. It requires the same clean Linux checkout, locked offline build, original test profile Cargo JSON stream and Rust 1.95.0 described by the earlier observer, plus a user service manager with the specified cgroup controllers. Use a fresh private directory with free disk space. Exact identity checks limit the archive reader to matching builds. The published observations were collected with the separate invocations. Timings and stdout digests are per run.

```sh
export RUSTUP_TOOLCHAIN=1.95.0
scratch=$(mktemp -d)
python3 -B "$d/repeat.py" "$V10B" "$STREAM" "$scratch/raw"
python3 -B "$d/read_entry.py" --archive "$scratch/raw" "$scratch/output"
python3 -B "$d/deadlines.py" --observations "$scratch/output"
```
