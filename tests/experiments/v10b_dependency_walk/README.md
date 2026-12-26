# Can ordered history reads be grouped when the caller knows only the tip?

**There is no second eligible key for a same-projection batch between the original progress calls.** The walk can reuse up to four compiled SQL handles. It must still bind, step and check every request in order. This experiment measures those two ideas separately.

The pinned development source is [V10b 7f00287d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). The [previous fixed-snapshot extraction](../v10b_history_scope/) supplied an entire ordered list of keys to measure projection costs. Here the external caller supplies **no** such list. The original [live driver](../v10b_reserved_horizon/) completes all admissions, activations, restarts and receipt comparisons first. A separate series then starts from the recovered active tip. The experiment has no route into ordinary admission or activation.

## What can be read when

For a verified path with tip height H, the [original reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L822-L864) iterates down to genesis. At each step the following order follows from the code.

1. Call progress. Read the [current commitment R](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L573-L612) and then the [block B](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L147-L249). The block supplies a checked header before a non-genesis parent height and work query P. A parent field observed earlier in a record does not establish this binding.
2. Call progress before the [ordered current delta range D](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L273-L315). Observe another call every 256 checked rows and at completion, then the [root return fence](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L344-L374).
3. [Compare the record to the actual block and deltas](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L614-L656). On a non-genesis step, read R for that parent and check its commitment and height. Only then can this iteration return and the walk check expected height and advance. The next iteration repeats the parent R **after another progress call**. At genesis the original snapshot, state, record, block, delta and account graph checks still run.

For the four walk projections the counts are `(2H+1, H+1, H, H+1)`, totaling `5H+3`. The separate anchor recheck adds one record, one block and one delta call, along with the snapshot and graph work. For delta lengths `d_i`, loop progress calls total `4(H+1) + sum(floor(d_i/256))`. The anchor adds its own progress. These formulas count logical queries and callback positions.

Each interval between callbacks contains at most one request per projection, even if every future key were already known. A same-class batch of width two would therefore advance a query over a callback, or delay a required result past one. A callback may end the operation at that position under the [storage contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/protocol/pon-nakamoto-v1/details/NATIVE_AUTHENTICATED_STORAGE_V1.md#L577-L593). The bound assumes the original individual reads and observable order, including on stopped prefixes. It does not exclude a separately specified engine that could suspend a compound plan before each next read. [Finite checks](finite.py) compare this argument with dynamic programming for 1,555 path shapes and 33,800 checkpoint positions. These include 255, 256, 257 and 512 rows. Native runs use the real, shorter delta ranges from this fixture.

## What the alternative retains

[Setup](setup_dependency.py) appends an isolated reader to one file in a disposable copy. All original functions remain byte-identical. [The test](test_dependency.py) also restores the original bodies of each of the six copied functions after removing only reader plumbing, counters and the dependency log. The [ordinary driver](generate_dependency.py) continues to compare the entire recovered state after the extra transaction.

* Mode 0 calls the actual original history function.
* Mode 1 follows the generated reader, acquiring and returning a normal cached statement at each original call. It controls for copying and counters.
* Mode 2 follows the same generated reader. It lazily checks out each of the four cached statements once in this walk. The [lease](plans.rs.in) clears all bindings as each original query finishes, after any row cursor drops. Every invocation rebinds the full original parameter list, rereads the actual typed rows and applies all original checks. Remaining handles return to the connection before the timer stops. The separate anchor function keeps its own original acquisition logic, including any cost of its SQL while handles are checked out.
* Mode 3 uses the mode 1 path once at the start of each transaction. It records cumulative query counts, delta lengths and progress after each successful step. This warms the fixed snapshot and is excluded from paired timings.

There is one read transaction per recovered owner, no concurrent writer or caller in that transaction, and a counting progress function that always permits continuation. No extra row or key cache is used. No handle crosses a walk. The existing native arithmetic pools, qualification rules, costs and graph traversal remain in place. The outer timer includes the complete function and destruction of retained handles. The interval excludes the separate counter snapshots. Stage timers nest and must not be added to the walk total. Mode 0 has no added checkout counters. Its zeros in those two fields denote uninstrumented calls. The original 72 native metrics remain present for every run. The verifier compares all 52 non-time fields and arithmetic pool occupancy across timed walks.

## Measured successful walks

The [comparison plan](PLAN.md) uses all six triplet orders twice at each height. The ratios below divide summed wall time over the same 12 rounds. Median times are in milliseconds. Wins count strictly shorter times against mode 0. [The complete table](summary.json) includes ranges, cycle and order effects, full process CPU, service times and native stage counters.

| Height | Loop queries | All callbacks | Native median | Checkout median | Retain median | Checkout/native | Retain/native | Retain wins |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 80 | 403 | 336 | 10.021 | 10.031 | 9.390 | 0.99910 | 0.93249 | 12/12 |
| 448 | 2,243 | 1,808 | 97.479 | 97.573 | 93.278 | 1.00162 | 0.95886 | 12/12 |

Retaining handles also beat mode 1 in all 24 comparisons. At height 448 the time ratio to mode 0 was 0.95992 when placed earlier and 0.95781 when placed later. The paired median saving there was 3.829 ms. The relative reduction in summed wall time fell from 6.75% at the shorter history to 4.11% at the longer history.

The successful long case still performed 898 record, 450 packet and 450 delta verifications per walk, including the repeated anchor. Each observed 36,587,264 packet bytes and 2,872 checked delta rows. The two original live runs had already confirmed 10,240 and 51,200 new transfers respectively, with 12,800 and 71,680 distinct transfers rechecked after reopening. The extra transaction contributes no new transfer or model update. The peak resident high-water marks for the entire two processes were 70,140 and 203,704 KiB. These are shared process measurements across the arms.

The selected checkout count is a count of calls to the connection's existing statement cache. SQLite may already have compiled the SQL. Reducing checkouts to four changes neither the number of logical queries nor their payload. The comparison is conditional on a single warmed reader per height, repeated on shared hardware. It excludes cancellation, a mutating or reentrant callback, schema changes and allocation failures. The experiment supplies no service bound or live throughput claim.

[The separate live scope trace](../v10b_history_scope/summary.json) covers the same height spans. With publication at h, old-active readback at h−1 and activation at h, the three loop prefixes together require `2(5h+3)+5(h-1)+3 = 15h+4` projection queries per direct append. Summing over 129 through 448 gives 1,386,080 of those requests. The earlier trace observed 22,685,256,320 logical packet bytes inside these prefixes. This independent workload count is checked when that sibling is available. The three walks still require quadratic cumulative logical work as history grows. Reusing SQL handles cannot change that order.

A next live comparison would need a fresh owner and independently measured original and candidate admission, activation, cancellation, commit, restart and confirmation results, including a check on the extra SQLite statements in memory. The current post-recovery measurement leaves that production decision open.

## Reproduction

Use Python 3.11+ from the parent repository. Keep sibling experiments. V10B is a pristine, detached checkout of the pinned source. Omit the source argument for pure receipt readback with no V10b checkout.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_dependency_walk"
python3 -B "$d/verify_dependency.py" "$d/observations"
python3 -B "$d/test_dependency.py" --source "$V10B"
python3 -B "$d/analyze_dependency.py" | cmp - "$d/summary.json"
python3 -B "$d/setup_dependency.py" "$V10B"
```

Native reproduction needs Linux, Rust 1.95.0, offline locked dependencies and a disk-backed temporary root DISK. COPY must be an independent detached checkout of the same revision. The only changed source in that disposable checkout is the appended reader. Keep build settings separate from replay.

```sh
set -eu
test "$COPY" != "$V10B"
python3 -B "$d/setup_dependency.py" "$COPY" --apply-to-copy
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
work=$(mktemp -d "$DISK/dependency-walk-XXXXXXXX")
(
    cd "$COPY/trillionnium"
    MALLOC_CONF="narenas:1,dirty_decay_ms:0,muzzy_decay_ms:0" CARGO_TARGET_DIR="$work/target" cargo build --locked --offline --profile test \
        --lib -p trnm-pon-node --message-format=json
) > "$work/build.jsonl"
for stage in smoke long
do
    python3 -B "$d/run_dependency.py" --reference "$V10B" --root "$COPY" \
        --cargo-json "$work/build.jsonl" --out "$work/$stage" --stage "$stage"
    python3 -B "$d/verify_dependency.py" "$work/$stage" --stage "$stage"
done
python3 -B "$d/verify_dependency.py" "$work" --pack "$work/data"
python3 -B "$d/analyze_dependency.py" "$work/data"
```

[The verifier](verify_dependency.py) reconstructs both original process outputs from the shared baseline input and the [compressed observations](observations/). It checks the build and trace against the existing sibling evidence. Offline replay can check the recorded outcomes, totals and byte identity. A fresh native replay repeats the original equality assertions. [The test suite](test_dependency.py) also checks rejection of twelve inconsistent receipt variants.
