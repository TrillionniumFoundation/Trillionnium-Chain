# Classic transfer scheduling and the retained executor tests

Two separately built release examples passed the same reference transitions and failed the same three retained counter assertions. The conservative account hints in the [executor](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs) defer dependent state work until its canonical turn. An operation deferred before a prediction is made does not need a second application. Requiring a replay in that case disagrees with the implementation.

The [original tests](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/formal/pon-nakamoto-v1/test_native_execution.py) each finished with 16 passes and three failures. [fix.py](fix.py) generates a candidate change to that test file only. Each release executable passed all 20 cases with the generated test suite. The original checkout, its configuration and consensus rules have no changes. These observations do not imply hosted CI success. Both versions used the V10b Python harness and configuration for a controlled comparison.

## What is checked

For this family of signed classic transfers, every block is independently applied by Python and by the ordinary Rust example at worker counts 1, 2, 4 and 8. The existing method compares complete state, receipts and state root at each step, then checks that the input state is unchanged. The update retains the original 19 test names, all their block inputs and that comparison method. Historical test names still refer to replay because other source registries can address those names.

| Final block shape | Old required reapplications | Current reapplications | Predictions at 2, 4 and 8 workers |
|---|---:|---:|---:|
| 16 different senders to one recipient | 15 | 0 | 1 |
| 32 different senders to one recipient | 31 | 0 | 1 |
| Next sender funded by the preceding transfer | 1 | 0 | 1 |
| 16 disjoint transfers | 0 | 0 | 16 |
| 16 transfers with a single sender | 0 | 0 | 0 |
| Additional mixed block | no old case | 0 | 2 |

In the mixed block, A pays B, B pays C, D pays C and E pays F. The third transaction overlaps the second, which was already deferred. Merely tracking the first predicted transaction would miss that dependency. Deferring all work would also fail the disjoint and mixed checks.

With one worker the expected speculation count is always zero. Each fixture explicitly checks seven counters at every worker setting, including the number of signature verifications, the bounded width, worker creation and the count of commits without replay. These exact values describe the pinned scheduling policy, not universal ledger invariants. Other command classes, partial-state execution, future scheduling changes and useful training performance need separate evidence.

## Reproduction

The public baseline revision is 660e56ddb933c9a30740599d86ea932d07dc6f5e. The retained baseline build used 984ab6ad177ad2cdf275f7890b427a0ae957b1a1 with the same trillionnium and config trees. The candidate was 7f00287d4b0a1a6af9bc55d33b002afc1de5556c. The two executors were built offline on Linux using Rust 1.95.0, original dependency locks and separate targets. The release example and its execution source were byte-identical across the builds. Binary and log hashes in [observations.json](observed/observations.json) identify these particular runs. File paths and timing can change those hashes.

Use a fresh empty work directory outside both checkouts. The first three commands validate the retained records, show the proposed change and check its applicability. The remaining commands rebuild and run the test matrix. Both the unchanged suite and its candidate run in temporary directories. The caller records the original failures rather than suppressing them.

```sh
d="$PWD/tests/experiments/account_hint_conformance"
python3 -B "$d/test_fix.py"
python3 -B "$d/fix.py" "$V10B" > "$work/test.patch"
git -C "$V10B" apply --check --whitespace=error-all "$work/test.patch"
(cd "$BASE/trillionnium" && CARGO_TARGET_DIR="$work/main" cargo build --locked --offline --release -p trnm-mvcc-fee --example pon_execute)
(cd "$V10B/trillionnium" && CARGO_TARGET_DIR="$work/candidate" cargo build --locked --offline --release -p trnm-mvcc-fee --example pon_execute)
python3 -B "$d/replay.py" --source "$V10B" --baseline "$work/main/release/examples/pon_execute" \
  --candidate "$work/candidate/release/examples/pon_execute" > "$work/new.json"
```

Inspect the per-case maps in the new output. Reproduction of the original discrepancy requires exactly three named failures in each original arm, then 20 passes in each candidate arm. The offline checker covers the retained case roster, the original comparison and block call syntax, the patch digest and all 168 single-counter changes in the six fixture shapes.
