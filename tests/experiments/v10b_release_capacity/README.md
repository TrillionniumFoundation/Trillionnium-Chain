# Opt-in release costs at the account boundary

Three explicitly ignored controls in the [initial V10b inventory](../v10b_selector_readback/README.md) ran separately in the same optimized node test executable. All three passed. The [receipts](records/execution.json) retain names and executable and log digests. The [source](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/account_archive_prototype) distinguishes three scopes.

## Account verification, index 454

Six cases used eight alternating pairs each. Both arms accepted the same 48 tree observations, visiting 2n−1 nodes for n accounts. The current arm was faster in 48/48 pairs. At 260 accounts the medians were 7.047 and 6.288 ms. The earlier test-only implementation uses a new diagnostic statement. A zero retained-statement count says nothing about total SQL reads. The terminal observation covers 256 signed transfers and equal cold reopen. Each arm flushed its prepared statement cache, leaving the OS page cache unchanged.

## Account digest, index 459

Each arm uses two separate cache instances. At each size, 204 observations yielded the same account root. The original warm p50 is the 50th smallest of 100 observations, excluding two cold observations per arm and size.

| Accounts | Record root p50 | Lifted p50 | Ratio |
|---|---:|---:|---:|
| 1,024 | 0.912 ms | 0.360 ms | 2.533 |
| 9,216 | 111.961 ms | 106.962 ms | 1.047 |

The benefit shrank at the larger size. These within-process comparisons exclude SQL verification, the complete state commitment, host processing, network and confirmation. No independent host interval is claimed.

## Full synthetic capacity, index 463

The control starts with **65,515 preallocated test keys**. Its final report has 65,536 keys, 24 accepted packets, two signed transactions, one refused growth, one refund, one reentry and two cold reopens. The named-case checker accepted this execution. The phase record includes side-branch construction and recovery. Generating every account from ordinary genesis is a different test.

| Serial stage, heights 1–20 | Sum in seconds |
|---|---:|
| Producer makes packet | 3.396 |
| Producer admits | 74.753 |
| Producer activates | 31.941 |
| Validator admits | 892.136 |
| Validator activates | 239.712 |

Let T be the total of these five stages and A the validator admission sum. T was 1,241.938 s and A/T was 71.83%. If only admission changes and the rest stays serial and unchanged, the new time is at least T−A because admission time cannot be negative. Speedup is at most T/(T−A) = 3.551 rounded upward. A factor k improvement to admission would give T/(T−A+A/k) under those assumptions. No validation step was removed. The bound makes no prediction under different work, overlap or contention.

All 109 start/end pairs, including setup and recovery, left 0.08947 s unassigned out of 1,742.442 s reported by the control. The initial state and sparse transaction workload preclude extrapolation to a transaction rate.

## Reproduction

Run `python3 -B verify.py` and `python3 -B test_controls.py` in this folder. The checker joins the three ignored cases, decodes two original JSONL streams and the capacity phase projection, checks order and reproduces [summary.json](summary.json). Inputs use zlib and base64. Full logs and executables remain local. With those inputs, `--logs` repeats collection.

Use a clean pinned V10b checkout, Rust 1.95.0 and a separate target directory for a fresh native execution. Set TRNM_NATIVE_ACCOUNT_VERIFY_COST_DIRECTORY to an absent directory and TRNM_NATIVE_ROOT_DIGEST_COST_OUTPUT to an absent file in a writable directory. In the trillionnium directory set CASE to a full name from the execution receipts.

```sh
cargo test --offline --locked --release -p trnm-pon-node --lib "$CASE" -- --exact --ignored --nocapture --test-threads=1
```

The component runs omitted `--nocapture`. Repeat timings will differ. These opt-in passes leave the original ignored results and production qualification unchanged.
