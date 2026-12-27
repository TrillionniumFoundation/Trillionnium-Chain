# Two large V10b controls under a quarter-core service budget

**One pass and one interrupted run.** Both used the same optimized test
executable, selected by exact name and run with one test thread. The two
transient Linux user services ran concurrently on a shared machine.
Each service had 25 ms per 100 ms of CPU, 2 GiB memory, zero swap allowance,
256 tasks and nice 10. The observation wrapper and test ran in the same cgroup.
The systemd manager reported a deprecated CPUAccounting option. The counters
were available. These records do not establish an exclusive host, a sustained
arrival rate, a production recovery bound or activation eligibility.

| Control | Result | Service elapsed | Group CPU | Group memory peak |
|---|---|---:|---:|---:|
| 463, preallocated genesis | Named test and source reader passed | 6,911.358 s | 1,727.099 s | 972,050,432 B |
| 539, signed growth | SQLite reported disk full, test exited 101, reader exited 1 | 6,363.911 s | 1,586.788 s | 387,022,848 B |

## Preallocated state

The original control accepted 24 native packets, with two signed transactions,
one expected rejection, 65,536 keys, refund, reentry, a detach cut and two
cold reopens. The coverage stays separate from a 65,533-transfer growth run.
All 218 original phase markers and the initial and final descriptions match
the [earlier control](../v10b_release_capacity/) after excluding elapsed fields.
There are 109 begin/end pairs, plus one final harness sample. The phase brackets
are read by the observer after emission. They can lag the internal timers.
The service was throttled in 69,080 of 69,097 reported periods. Zero accounted
block I/O deltas do not establish that the database performed no writes.

The native interval took 6,910.244 seconds, 3.966 times the earlier observed
duration. The first 20 blocks consumed 4,886.578 seconds, of which validator
admission consumed 3,519.992 seconds. That is 72.03% of this segment and
50.94% of the whole native interval. Validator activation took 938.221 seconds.
If only the two measured phases ran twice as fast and all other costs were
unchanged, the implied whole interval would still be 4,681.138 seconds.
Even deleting those costs in that model would leave 2,452.031 seconds.
This calculation omits any secondary effects. It is not a measured improvement.

## Signed growth

The last available progress sample is height 192 and 49,156 accounts.
All twelve samples through that point match [the earlier signed run](../v10b_growth_cold/)
including each corresponding tip. We do not infer the final attempted height
or maximum disk requirement from these samples. The last sampled scratch
allocation was 315,568,128 bytes. The service showed no OOM or OOM kill.
The last preflight had checked free space, without reserving it against
concurrent use. The exact cause beyond the reported SQLite condition was not
isolated. No final readback or cold reopen credit is awarded to this attempt.

## Recheck

From this directory with Python 3.11+ and sibling receipts, use

    python3 -B test_budget.py
    python3 -B resource_run.py
    python3 -B boundary.py | cmp - boundary.json

With the original candidate checkout, also run

    python3 -B boundary.py --source "$V" | cmp - boundary.json

This invokes the original named-test checker on both archived logs. The
second invocation must fail. Logs and resource events are losslessly packed
in preallocated.json and interrupted.json. The reader verifies the recorded
executable digest against the earlier controls. It does not attest the host.

For a new observation, use the same release target and an output path with
adequate reserved headroom. The example runs the preallocated test only.

    python3 -B ../v10b_account_cost_limits/repeat.py "$V" "$TARGET" "$NEW" --single 463
    mkdir "$NEW/records"
    python3 -B resource_run.py --collect "$NEW/row-0" --source "$V" --records "$NEW/records"

Use a separate fresh output with --single 539 for the full growth control.
Do not attempt to reproduce storage exhaustion. A later successful run must
retain its own operating conditions and cannot replace this failed attempt.
