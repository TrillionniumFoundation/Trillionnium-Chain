# Explicit signal for the live observer test

A rerun of the unchanged V10b node library failed once in [the observer test](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/request_observation.rs#L2665-L2715). Eight isolated repeats on the same executable passed.

## Ordering argument

The [reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/request_observation.rs#L802-L822) locks the row, clones it, releases the row, calls a thread-local test hook and then locks the task. The original test holds the task mutex and polls for a busy row. Its poll has no required overlap with that earlier row critical section. A thread can correctly wait on the task with the row already available. A longer timeout would still give no ordering guarantee.

[prepare.py](prepare.py) installs a single-use sender through the existing test hook. A successful receive on the capacity-one channel establishes that the first copy occurred. The task lock is still held, so the reader cannot finish that record. The test checks thread progress and row availability, admits the second connection, releases the guard and joins the reader. The five-second deadline and original closed-snapshot assertions remain. Subsequent rows cannot send a second notification. The hook belongs only to the spawned test thread.

This argument depends on the pinned order and the absence of other writers to that first row in the test. It cannot guarantee timely scheduling or general liveness. The timeout alone cannot distinguish a missed observation from other delays.

## Execution

| Linux test profile | Passed | Failed | Ignored | Filtered |
|---|---:|---:|---:|---:|
| Unchanged full library rerun | 1,661 | 1 | 42 | 0 |
| Test change, observer namespace | 39 | 0 | 0 | 1,665 |
| Test change, full library | 1,662 | 0 | 42 | 0 |

One fresh process per arm per pair, alternating order over 32 pairs, gave 32/32 passes in both arms. This cannot quantify a change in flake rate. A previous unchanged full pass is preserved in [the selector evidence](../v10b_selector_readback/README.md). The second unchanged full run is the same record as in [the packet comparison](../v10b_packet_row_copy/library.json). Counting both references as executions would inflate coverage.

## Reproduction

Run `python3 -B check.py` and `python3 -B test_signal.py` in this directory. The [receipts](receipts.json) include full-suite log digests and individual process results. Host logs and executables remain outside the public package. Identical log digests can recur across processes. Run `python3 -B check.py --source "$CLEAN_V10B"` to derive both exact candidate files without writing on a clean detached checkout.

For a native run use a disposable detached worktree. Keep the original and candidate target directories separate.

```sh
d="$PWD"
python3 -B "$d/prepare.py" "$COPY" --apply-to-copy
cd "$COPY/trillionnium"
export CARGO_TARGET_DIR="$TARGET"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_INCREMENTAL=0
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
cargo test --offline --locked -p trnm-pon-node --lib ingress::public_v3::request_observation:: -- --test-threads=2
cargo test --offline --locked -p trnm-pon-node --lib -- --test-threads=2
```

Only a test body and a dedicated test module change. Inspect the disposable worktree with `git diff`. No production locks, endpoints or APIs change.
