# V10b M06 worker scaling

**Eight workers improved the median paired time by factors of 1.44 to
3.83 relative to one.** Holding parent state and key counts fixed, changing
from one shared destination to 256 distinct destinations raised native
state predictions from 1 to 256. The corresponding eight-worker median
wall times were 14.34 and 14.55 ms. Both spent most of that time computing
the final state root.

This caller compares 1, 2, 4 and 8 workers on the same 256 signed
development transfers. It uses the original public
[pon_executor::execute](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L2919)
at the [V10b revision](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c).
The call reaches `execute_with_state_inputs` through the original
commitment path. The observer neither edits the crate nor selects the
test-only forced-speculation implementation. This differs from the
[earlier paired study](../m06_paired/README.md), which fixed the
worker count at four and changed the prediction policy.

## Collected measurements

On a shared Linux x86-64 machine, a single release build produced all
five [process records](observations/receipt.json). Other development jobs
could run concurrently. Per-call CPU is unavailable for this build.
[Results](summary.json) report median elapsed milliseconds and median
same-round speedups. The last two columns use ratios within each round
from [floor.json](floor.json).

| Case | 1 worker ms | 8 workers ms | Speedup vs 1 | Speedup vs 4 | Root share at 8 |
|---|---:|---:|---:|---:|---:|
| two | 8.9482 | 2.7125 | 3.8253 | 1.3216 | 5.63% |
| sixty_four | 10.3658 | 4.1071 | 2.7159 | 1.1960 | 37.11% |
| all_shared | 14.7197 | 8.5625 | 1.7396 | 1.1118 | 67.57% |
| matched_shared | 20.4913 | 14.3361 | 1.4618 | 1.0613 | 79.44% |
| matched_distinct | 20.5821 | 14.5524 | 1.4410 | 1.0293 | 78.01% |

Eight workers beat one in 199 of 200 comparisons. The single reversal
was a matched distinct case. The four-to-eight step won 189 of 200.
Each case has 40 rounds across five processes.

For a fixed observation let T be the eight-worker wall time and R
the nested root duration. If the same root step still takes R on the
critical path, any new elapsed time must be at least R. Even eliminating
all other costs then gives a factor of at most T/R. In **each** of the
120 observations with 256 senders, 2R exceeded T. In that restricted
model it is impossible to halve the time again. The paired median upper
bounds on further speedup in the matched cases were 1.259 and 1.282.
This is a per-sample accounting identity under a specified condition.
Hardware, scheduling, caching or changes to root processing can invalidate
the fixed-cost premise. Require exact root, state and receipt agreement
when testing a different implementation.

~~~sh
python3 -B verify.py observations | cmp - summary.json
python3 -B floor.py | cmp - floor.json
~~~

## Fixed input design

The first three cases use the exact positive `fixture` from
`trnm-mvcc-fee/src/repeated_sender_tests.rs`. The last two retain 256
senders and add the same 256 prefunded recipient accounts to an equal
parent. The distinct case uses the original `account`, `signed` and
`transfer` helpers in `src/pon_executor/account_conflict_tests.rs`.
All transactions use the ordinary development profile.

| Case | Senders | Recipients | Parent keys | Final keys | Predictions above one worker |
|---|---:|---:|---:|---:|---:|
| two | 2 | 1 | 4 | 6 | 1 |
| sixty_four | 64 | 1 | 66 | 68 | 1 |
| all_shared | 256 | 1 | 258 | 260 | 1 |
| matched_shared | 256 | 1 | 514 | 515 | 1 |
| matched_distinct | 256 | 256 | 514 | 515 | 256 |

In the first three cases the new destination account and reward each
add a key. In the last two only the reward adds a key. The shared and
distinct matched cases keep starting state and key counts constant
while varying the destination pattern. Their signed bytes, updated
account values and receipts can differ across cases. Compare worker
counts **within** a case. The serial baseline predicts no state patches.
The native parallel path can prepare every transaction concurrently
even where a shared recipient prevents most state predictions.
Canonical state application order is retained.

[observer.rs](observer.rs) computes an untimed one-worker answer for
each process and case. A separate transfer-specific bookkeeping check
replays balances, nonces, receipt IDs and fees against that answer,
recomputes its root with the native root routine, and checks subsidy,
reward amount, maturity and issued supply. Each transfer moves one unit
and pays 100 plus 199 byte units. The fee total is 76,544 units and the
height-one reward including subsidy is 77,544. These are development
units. Every invocation checks the parent remains unchanged, complete
resulting State, root, ordered receipt bytes and actual native work
counters. No failed process is converted into a performance sample.

## Timing design

Five processes rotate cohort order. Each case starts with four recorded
warmups, one per worker count, then eight measured rounds with one
observation at each count. Four rotations balance each worker's position
and all ordered adjacent pairs inside the round. Thus there are 40
matched comparisons per case per worker count, 800 measured calls, 100
warmups and 25 untimed reference calls. Rounds share machines, process
state and input. These are repeated observations without an independence
assumption.

The outer wall timer covers one original `execute` call, including
internal worker setup, join, canonical state work and the final root.
Input signing, reference construction, checks, serialization and
dropping output are outside the timer. Native transition and root
timers are nested components. They exclude some other work, including
the reward and final state checks. The reported speedup is the median
of same-round one-worker time divided by the worker's time. Values
above one favor the extra workers. Count wins and inspect process
medians to see variability. No minimum gain is required.

The caller records process CPU for each call only when the build stream
uniquely supplies a release `rustix` library with its time feature.
Otherwise that field is null. Linux waited-child CPU for each complete
process is separate and includes setup, checks and printing. The
`peak_inflight` counter is a native scheduling quantity. It cannot
measure the number of cores actually running.

This times only the M06 state transition API. Results do not establish
Node admission, durable commit, eligibility, PoN confirmations, model
quality, network capacity or production throughput.

## Run

Use Linux, Python 3.11+, Rust 1.95.0, an offline Cargo cache, a clean
candidate source tree and an isolated release target. Set `ROOT` to
the candidate repository, `DRIVER` to this experiment directory and
`WORK` to an existing temporary directory outside either source tree.
The four runtime files are [observer.rs](observer.rs), [pins.json](pins.json),
[run.py](run.py) and [verify.py](verify.py). Their directory can be
copied separately. A matching completed release build can be reused
by passing its original JSON artifact stream and preserving the same
candidate and target paths.

~~~sh
set -eu
cd "$ROOT"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true
export CARGO_TARGET_DIR="$WORK/target"
bash scripts/project-preflight.sh --audit
cargo build --manifest-path trillionnium/Cargo.toml --locked --offline \
  --release --lib -p trnm-mvcc-fee --message-format=json > "$WORK/cargo.jsonl"
python3 -B "$DRIVER/run.py" --root "$ROOT" --cargo-json "$WORK/cargo.jsonl" \
  --out "$WORK/scaling"
python3 -B "$DRIVER/verify.py" "$WORK/scaling"
~~~

The output directory must be new. The runner checks 11 pinned inputs,
selects the release M06 and linked libraries from the build stream,
compiles only the external driver in a temporary directory and
rechecks source and library identities. It records digests for the
stream and binary. Keep the original Cargo stream and artifact files
locally for provenance. The digest checks alone cannot certify an
unobserved build. Do not substitute the earlier main binaries or
interpret a missing stream as evidence.

## Offline verification

Run the unit tests from this directory with
`python3 -B test_scaling.py`. They test the design, input accounting
and reader on synthetic rows. Native timings require a separate
successful observation. [verify.py](verify.py) independently checks
the collected directory with `receipt.json` and
`run-0.jsonl` through `run-4.jsonl`. Each line contains one case with
state counts, input and receipt digests and 36 sample rows. Each row
stores round number, worker count, wall ns, native transition ns,
native root ns, optional process CPU ns, signature checks, predictions,
re-executions, commits without replay, peak inflight, serial conflict
batch count and spawned workers. Round zero is excluded from summaries.
