# Which component savings survive a CPU quota?

**The account-root change still saved CPU at 9,216 accounts. At a 25% quota it won 389 of 400 warm pairs on thread time and 335 on elapsed time.** Across four processes its total elapsed time was lower in all four. Keep the two clocks separate when deciding whether component work meets a deadline.

The two original [release controls](../v10b_release_capacity/) ran in the same V10b optimized test executable. The [observations](observations/) preserve 19 attempts. The first 454 invocation exited 101 before measurement because the new output directory variable was absent from the transient service environment. Its checker exited 1. The setup was corrected and 454 and 459 each passed once at 25%. Neither pilot contributes to estimates. All 16 planned services then passed their named test and the first-party test reader. Every field except the six timing fields matched the corresponding earlier control stream exactly. Across the 16 planned runs this comparison includes 784 lines for verification and 3,304 for account roots.

## Design

Four groups of four services crossed each load and quota twice in either order. The [fixed run order](inputs.py) gives four processes per load and quota. Each transient Linux user service used 25 or 100 ms of CPU per 100 ms period, a memory cap of 2 GiB, zero swap allowance, 256 tasks and nice 10. Membership, priority and limits were read back, with no OOM or OOM kill reported. The service manager printed a CPUAccounting deprecation warning. The counters were present. Other jobs shared the machine. CPU quota is a service budget and does not reserve a physical core.

The paired process elapsed ratios for quarter over one CPU equivalent ranged from 3.982 to 4.176. Recorded service CPU use ratios ranged from 0.997 to 1.123. Quota 25% showed throttling in all 89 reported periods for verification and all 3,568 periods for the root computation. The 100% services showed 0 of 22 and 162 of 862 respectively. The counters cover the whole measurement. They cannot assign a specific pause to a particular inner call.

## Verification of complete account trees

Six states with 4, 68, 132, 196, 260 and 4 accounts each used eight alternating pairs per process. Each case had the same block, state-key count, 2n−1 node visits and successful outcome in both arms. The current arm retained the statement across visits. A zero count for the original diagnostic statement does not measure total SQL operations. Each process checked 256 signed transfers and equal cold reopen. Only elapsed time is available inside this control.

* At 100%, current won 192 of 192 pairs. At 25%, it won 169 of 192. The pooled 260-account p50 changed from 6.468 to 5.768 ms at 100%, and from 7.174 to 6.077 ms at 25%.
* At 132 accounts and 25%, current won 24 of 32 comparisons, yet the original-to-current ratio of total elapsed time was 0.710. Current took longer in aggregate. The pooled p50 was lower for current. This illustrates why wins, medians and total time answer different questions.
* Across all six cases at 25%, 25 original and 18 current observations exceeded 50 ms, compared with zero in both arms at 100%. The process counters do not establish which events coincided with throttling.

## Account root construction

Each size in a process had 51 crossed rounds with two cache instances per arm. Pair observations within each round and instance. Exclude the two cold observations per arm and size from warm estimates. Each displayed p50 is the nearest rank among 400 warm observations in that arm, in milliseconds. Each wins column counts strictly lower measurements for the lifted implementation. A ratio of sums above one favors the lifted implementation.

| Accounts | Quota | Elapsed p50, record → lifted | Elapsed wins | Thread p50, record → lifted | Thread wins | Elapsed ratio of sums | Thread ratio of sums |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,024 | 100% | 0.842 → 0.319 | 399 | 0.842 → 0.319 | 400 | 2.655 | 2.628 |
| 1,024 | 25% | 0.846 → 0.324 | 395 | 0.844 → 0.324 | 400 | 3.512 | 2.565 |
| 9,216 | 100% | 103.362 → 99.516 | 398 | 103.315 → 99.507 | 400 | 1.041 | 1.038 |
| 9,216 | 25% | 408.061 → 403.213 | 335 | 106.989 → 103.112 | 389 | 1.042 | 1.040 |

At 9,216 accounts and 25%, elapsed wins split 167 and 168 across the two orders. The [complete table](summary.json) retains cold counts, p99, medians of paired differences, order splits and per-process sums. The small raw CPU saving at the larger size cannot support a claim about speeding up the whole node. The root control excludes account parsing, SQL graph verification, full state commitment, network and confirmation.

## Recheck

From this directory use Python 3.11+ with assertions enabled.

```sh
python3 -B inputs.py observations
python3 -B cost.py | cmp - summary.json
python3 -B test_cost.py
```

[repeat.py](repeat.py) consolidates the separate live commands. Use the clean [V10b checkout](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c), its original matching release target directory, a Linux user service manager with the above delegated controls and a fresh destination. The recorded test binary and 1,704-name registry are checked before each invocation. The output remains local. A separate 454 execution through this consolidated driver passed and was excluded from the series.

```sh
out=$(mktemp -d)
python3 -B repeat.py "$V10B" "$TARGET" "$out/check" --single 454
python3 -B repeat.py "$V10B" "$TARGET" "$out/full"
```

The first command performs one 25% check. The second runs the 16 successful-plan entries and does not repeat the setup error or pilots. The optional 463 and 539 selectors are distinct resource-intensive controls, excluded from these component results. The release executable is pinned, and a fresh build may have a different identity. The independent experimental directory leaves the original optimized program and branch configuration unchanged.
