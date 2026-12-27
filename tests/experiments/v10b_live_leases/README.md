# A per-walk SQL lease on the real admission and activation path

The 64-append development pair confirmed the same 10,240 new transfers and reopened against the same 12,800 distinct transactions. The leased run spent **71.230 ms less in 192 complete history calls** and reached the last checked live answer **51.874 ms sooner**. Whole-process CPU rose by 48.978 ms. Both runs met every six-second and eight-second deadline. There was no increase in the number of timely answers.

Only the short live pair and six pairs of original functional tests are measured here. A [conditional calculation](checkout_bound.py) uses three separately recorded 320-step control traces. The proposed long live comparison has no accepted measurements in this package. A storage headroom check prevented running it on the same disk. See the [plan](PLAN.md) and [attempts](ATTEMPTS.md).

## Live comparison

The test starts from [V10b 7f00287d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). [Setup](setup_lease.py) generates a disposable copy of one source file. The original history function becomes the control under a private name. The only added route in the timed experiment applies to an existing authenticated transaction on the receiving thread during the original live admission and activation calls. No transaction or verification is removed. The original function runs outside that scope.

The [SQL handles](plans.rs.in) follow the [fixed snapshot experiment](../v10b_dependency_walk/). Each complete history invocation owns four initially empty slots. Fetch a statement lazily from the connection's existing cache on first use. Bind the original parameters at the original call site, run the same query and execute all of the original typed-row checks. Drop each cursor and clear all bindings before returning its statement to its slot. Drop the entire set on every return, including the error path. Never carry a row, parameter, cursor or validity decision across calls. No future ancestor list is supplied. The bound is four leased handles per active walk, excluding other SQLite activity such as the ordinary anchor check. Reentrant walks could have separate leases. Memory charged by SQLite for these handles was not measured independently.

The control calls the original body. The alternative uses copies of six native functions. [Source checks](test_lease.py) undo just the added plumbing to compare those six bodies byte for byte. Both arms count each call to the provided progress function and forward its original result without translating errors. The [reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L822-L864), [progress rules](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/protocol/pon-nakamoto-v1/details/NATIVE_AUTHENTICATED_STORAGE_V1.md#L577-L593), graph checks, reused arithmetic qualification, logical billing counters, commit boundaries and recovery requirements remain in force. The experiment changes the lifetime of prepared statements. It neither assumes that every checkout compiles SQL nor measures physical storage reads.

The [external caller](generate_lease.py) reuses the [original horizon driver](../v10b_reserved_horizon/) and linked test-profile library. Each arm has a new process and local disk-backed databases. Both process 16 earlier blocks plus 64 appended blocks at zero planned spacing. The original gate and actual release times remain in the raw output. Each group of 16 contains ten batches of 256 development transfers and six empty blocks. Every included transaction is checked as pending at depth five and confirmed at depth six with the required accumulated work. The same live answers, before/after observations and checkpoint tags must match the original trace. Each of four handovers rechecks one confirmed batch and six pending batches. The application checkpoint format changes from version one to version two. The final reopen compares state and rechecks all distinct transfers.

| Measured quantity | Original | Leased |
|---|---:|---:|
| Additional scheduled and completed steps | 64 | 64 |
| Admissions and separate activation commits | 64 + 64 | 64 + 64 |
| Complete history calls | 192 | 192 |
| Forwarded history callbacks | 39,616 | 39,616 |
| Logical packet bytes across both phases | 820,830,592 | 820,830,592 |
| Checked delta rows across both phases | 57,170 | 57,170 |
| History timer | 1.054402 s | 0.983171 s |
| Admission interval | 1.655106 s | 1.611593 s |
| Activation interval | 0.698696 s | 0.678321 s |
| First scheduled live release through last checked live answer | 3.499029 s | 3.447155 s |
| New confirmed transfers per second over that interval | 2,926.53 | 2,970.57 |
| P95 from actual inclusion release through checked confirmation | 1.013489 s | 0.967719 s |
| Final close, reopen and rechecks after live answers | 0.478316 s | 0.474719 s |
| Whole child wall | 14.920352 s | 14.846116 s |
| Whole child CPU | 9.169208 s | 9.218186 s |
| Process peak resident size | 70,028 KiB | 69,740 KiB |

[Raw observations](short/observations/) and [summary](short/summary.json) preserve both original process outputs, the clock definitions and the paired denominators. The admission interval includes the intermediate observation before activation. The history timer is nested within the two live phases. Timers for record, packet and delta can also be reached outside those walks. Do not add nested totals. Whole-process measurements include both local owners, setup, pacing and recovery. The confirmation rate excludes the earlier prefix and closing rechecks. It has no training-quality or model-use denominator. This is one ordered pair on a shared host with other limited CPU work. The observed 1.50% higher rate is descriptive. There is no basis for a general speed, CPU or memory guarantee.

## Calls, cancellation and recovery

A walk from height H issues `2H+1` record reads, `H+1` block reads, H parent metadata reads and `H+1` delta ranges in its main loop. The separate anchor check retains its original SQL. Publication walks from h, admission also walks from h−1 and activation again walks from h. These loops require `15h+4` projection reads per step. For h greater than one they use 12 lazy checkouts in total across the three walks. At heights 17 through 80 the candidate logged 46,816 requests and 768 checkouts. The control is checked against the original source and native counters. Its separate per-class checkout fields are unobserved, recorded as null in the summary.

All 52 non-time native fields and each arithmetic-pool sample matched across both arms at every height and phase. For this fixture the admission and activation history callback counts were `8h+21` and `4h+16`. These include different residual graph callbacks and depend on this input. The constants do not apply to arbitrary delta lengths or graph traversals. [The independent model](lease_counts.py) enumerates 1,555 histories, with 35,355 stop positions or normal returns including the 256-row boundaries.

[Six existing unit cases](native_tests.py) ran directly on each route with assertions and overflow checks enabled. Their [raw receipts](native.json) contain the exact stdout and stderr streams in compressed form. The separately compiled functional binary uses optimization level zero for the Node test target only. Live measurements use level three. The functional route applies to eligible in-transaction cached history calls throughout each selected test, including fixture creation. Merely entering a route while creating a fixture gives no evidence that the tested cancellation was inside the walk.

* Each arm recorded 103 routed calls and 1,425 progress callbacks. All corresponding ordered completion flags and callback counts matched. The [direct append case](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/append_readback_tests.rs) accounts for every one of the 33 in-walk cancellations. The empty-block walk terminated at callbacks 1 through 13 and the transfer walk at 1 through 20. Every stopped prefix has the exact projected SQL count and lazy checkout pattern. The original case checks the cancellation error, transaction closure, unchanged rows, state and commit count, successful retry, then full equality after reopening.
* The other five cases cover direct-append durable facts, admission rollback, controlled final readback, authenticated graph reuse and original history cancellation. No routed walk failed in those cases. In particular, cancellations in a separate autocommit history call give no evidence for a leased cancellation there.
* These tests cover the selected normal and controlled stop paths. They leave unmeasured concurrent or reentrant callbacks, schema changes, allocator failure, cold-cache tail distributions and production eligibility.

## Which gains would be large enough?

[Short pair reconciliation](short/reconciliation.json) divides each measured path into availability of the reader and packet, history time, remaining owner time and remaining service time. FIFO replay of the two measured combinations exactly reconstructs every finished timestamp. The other 14 combinations are timing substitutions. Summing each factor's marginal effect over all 24 orders of substitution and dividing by 24 makes the attribution add up to the measured difference. This accounting does not identify independent causal effects.

The [conditional checkout bound](short/checkout_bound.json) starts from three **earlier** control processes in [history scope](../v10b_history_scope/) and [record handoff](../v10b_record_handoff/). Each input has its own digest and original observed arrival and cost series. The inputs are never pooled. No candidate node processed those long traces in this calculation.

Let `a_i` be observed release time, `u_i` all observed service time outside the history timer, `w_i` the measured history time and `N_i=15h_i−8` the reduction in checkouts of the four projections. Assume any local reduction at that height is bounded above by `min(w_i, floor(b N_i))` nanoseconds. Keep all releases, initialization, other time and FIFO order fixed. Starting with the original initial sync completion, compute

`F_i(b) = max(F_(i−1)(b), a_i) + u_i + max(0, w_i − floor(b N_i))`.

This gives the earliest times under those caps by induction on service order. If even this lower bound misses a deadline, every change satisfying those assumptions misses at least one. Larger b cannot increase any F. At a value that saturates each cap the mathematical bound removes all history time. No native run ever removes verification. Binary search finds the minimum integer b meeting all deadlines, with a failed interval for b−1. [The script](checkout_bound.py) checks 52,416 small scheduling examples against direct enumeration. It evaluates planned and actual release clocks at six and eight seconds for every step and separately for every transfer. Each inclusion at i must wait for its qualifying answer at i+6.

The short pair's nested history difference divided by 46,048 fewer checkouts is 1,546.87 ns per avoided checkout. This observed quotient includes timing noise and unrelated work within the same scopes. It is a sensitivity input, neither a proven upper bound nor a measurement of an individual SQL call. The following six-second comparison starts at scheduled inclusion. The first late count is observed. The second uses the short quotient as a hypothetical per-step saving with the original, separately measured long traces.

| Earlier control | Planned gap | Late transfers observed | Late under short quotient | Minimum integer cap for all steps | Minimum integer cap for all transfers |
|---|---:|---:|---:|---:|---:|
| history scope control | 160 ms | 28,160 | 26,112 | 30,118 ns | 31,300 ns |
| record handoff dense plain | 160 ms | 25,344 | 24,064 | 29,633 ns | 30,753 ns |
| record handoff wider plain | 268.868 ms | 9,728 | 7,680 | 5,482 ns | 8,195 ns |

On those fixed traces the short quotient is too small to clear the backlog. The model does not establish the long-path saving. Changing the release process, service mix or cost outside the history timer can also change the bound. Even when reuse helps, the original cumulative logical reads remain quadratic in height. No eligibility gate changes.

## Reproduction

Run from the repository root with Python 3.11+ and the sibling experiments present. For source equality, V10B must be a clean detached checkout of the pinned revision. Omit the source option for offline-only checks.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_live_leases"
python3 -B "$d/test_lease.py" --smoke-only --source "$V10B"
python3 -B "$d/verify_lease.py" "$d/short/observations" --smoke-only
python3 -B "$d/native_tests.py"
python3 -B "$d/analyze_lease.py" --smoke-only "$d/short/observations" | cmp - "$d/short/summary.json"
python3 -B "$d/reconcile.py" --smoke-only "$d/short/observations" | cmp - "$d/short/reconciliation.json"
python3 -B "$d/checkout_bound.py" | cmp - "$d/short/checkout_bound.json"
python3 -B "$d/checkout_bound.py" --finite
python3 -B "$d/setup_lease.py" "$V10B"
```

The two short cases have their own explicit mode and output directory. Omitting `--smoke-only` requires all six planned live runs. A missing long stage must fail full verification.

Native reproduction needs disk storage, Linux, Rust 1.95.0 and the locked offline dependencies. COPY must be a separate clean detached checkout of exactly the same source with independent files. Only that disposable copy is changed. Store Cargo streams, test executables and databases outside the source tree.

```sh
set -eu
test "$V10B" != "$COPY"
python3 -B "$d/setup_lease.py" "$COPY" --apply-to-copy
work=$(mktemp -d "$DISK/live-leases-XXXXXXXX")
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
export CARGO_TARGET_DIR="$work/target" TMPDIR="$work" RAYON_NUM_THREADS=2
(
    cd "$COPY/trillionnium"
    MALLOC_CONF="narenas:1,dirty_decay_ms:0,muzzy_decay_ms:0" cargo build --profile test \
        --lib -p trnm-pon-node --locked --offline --message-format=json
) > "$work/build.jsonl"
run_stage() {
    python3 -B "$d/run_lease.py" --reference "$V10B" --root "$COPY" \
        --cargo-json "$work/build.jsonl" --stage "$1" --out "$work/$1"
    python3 -B "$d/verify_lease.py" "$work/$1" --stage "$1"
}
run_stage smoke_native
run_stage smoke_leased
python3 -B "$d/verify_lease.py" "$work" --smoke-only --pack "$work/short"
python3 -B "$d/analyze_lease.py" --smoke-only "$work/short"
(
    cd "$COPY/trillionnium"
    MALLOC_CONF="narenas:1,dirty_decay_ms:0,muzzy_decay_ms:0" cargo test \
        --config profile.test.package.trnm-pon-node.opt-level=0 --lib -p trnm-pon-node \
        --locked --offline --no-run --message-format=json
) > "$work/functional.jsonl"
python3 -B "$d/native_tests.py" --source "$COPY" --stream "$work/functional.jsonl" --output "$work/native.json"
```

The planned extension runs in the same shell and disk environment with enough available capacity for each process. It provides no observed result until all native receipts have been collected and verified.

```sh
run_stage dense_native
run_stage dense_leased
run_stage wider_leased
run_stage wider_native
python3 -B "$d/verify_lease.py" "$work" --pack "$work/full"
python3 -B "$d/analyze_lease.py" "$work/full"
python3 -B "$d/reconcile.py" "$work/full"
```
