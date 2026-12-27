# Rust dependency optimization failed the long-run gate

The same V10b development workload completed with **10,240 of 10,240 transfers timely in each arm**. Live admission plus activation decreased 1.70% and process CPU decreased 0.91%. Both effects fell below the [predeclared decision](PLAN.md). No 320-block measurement was launched for this treatment.

## Measured smoke pair

| Metric | Default | Six Rust libraries optimized |
|---|---:|---:|
| Initial 16-block sync, seconds | 0.355 | 0.330 |
| Live admission plus activation, seconds | 2.263 | 2.224 |
| History verification, seconds, nested | 1.077 | 1.038 |
| Live wall interval from plan to drain, seconds | 3.371 | 3.325 |
| Live transfers confirmed per second | 3,038.01 | 3,079.49 |
| Whole child CPU, seconds | 9.183 | 9.099 |
| Whole child wall time, seconds | 14.729 | 14.677 |
| Final sampled process high water, KiB | 70,068 | 70,036 |
| wait4 maximum RSS, KiB | 66,972 | 66,244 |

The base ran first. Each child used fresh local ledgers on Linux tmpfs. All 64 live blocks shared one planned due instant with the original pacing gate enabled. Every 16 blocks contain ten blocks with 256 distinct transfers each, then six empty blocks. Both arms completed all 192 history walks and 39,616 progress callbacks, delivered the same receipts and recovered 12,800 distinct confirmations including the prefix. The timing denominator excludes prefix synchronization and final readback. The plan starts ten seconds after the caller's anchor. CPU and whole child time also cover startup, local production, validation, reopen and readback. Separate process measurements can disagree. The earlier strict in-process RSS rule and independent wait4 limit both passed. Neither measurement gives a cgroup memory peak.

The [source](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c) used the [isolated progress counter](../v10b_live_leases/setup_lease.py) and [same mode 1 observer](../v10b_live_leases/generate_lease.py) in both arms. Mode 1 forwards the original walk. The alternative SQL handle lease was inactive. All 123 Cargo artifact records were compared by package, target, features and profile. The command only changes opt-level from 0 to 3 for rusqlite, hashlink, smallvec, serde, serde_core and itoa. Cargo applies the same override to the serde and serde_core build scripts. Their generated private.rs files agree byte for byte. The SQLite archive is identical. Node and the directly linked libraries retain their original test profiles, debug assertions and overflow checks. The profile inventory is an extracted, path-free record. The linked Cargo streams are bound by digest. The inventory cannot independently reconstruct those streams.

A [separate functional pair](cancel_probe.py) repeated the 256 queries originating at height 17 on tips 22 and 23. On each tip the caller requested ordinary cancellation at each of the 23 observed callback positions. Every call returned the typed cancellation, and the next complete retry returned the expected bytes. The first tip had all transfers pending, the next had all qualified under the original depth and work checks. Each build therefore checked 46 interrupted batches plus 46 retries, outside the performance pair. These are read-side examples. They do not requalify every write-side cancellation or support general recovery claims. No changes to the protocol or cache budgets were made.

One paired observation on a shared machine cannot establish a stable speedup. The read-only history count increases with height, so the short result also cannot exclude a different long-run effect. Persistent disk, production release, public delivery, economic finality and useful training throughput remain unmeasured.

## Recheck

Run from this directory with the sibling experiments available, using Python 3.10 or later.

```sh
python3 -B verify_profile.py smoke
python3 -B cancel_probe.py
python3 -B -m unittest test_profile
```

Each stdout is retained as ordered 32 KiB raw pieces with framing, length and digest. The offline checks restore the exact bytes, verify the original output digest, rerun the earlier checks and compare both arms with the previous held-out workload. The negative gate is also tested.

For fresh local execution set SOURCE to a self-contained clean checkout at the pinned commit, WORK to a new private directory name directly under /dev/shm and make Rust 1.95.0 with locked offline dependencies available. Use Linux tmpfs with execution allowed and GNU time. Build one job at a time. The capture commands below require a separate working copy of this experiment without archived result folders or smoke.json. Keep its sibling experiment paths intact.

```sh
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true
python3 -B build_profile.py "$SOURCE" "$WORK" base
python3 -B build_profile.py "$SOURCE" "$WORK" opt
python3 -B pair_profile.py "$SOURCE" "$WORK" smoke
python3 -B verify_profile.py smoke --capture "$WORK"
python3 -B cancel_probe.py --run "$SOURCE" "$WORK"
python3 -B cancel_probe.py --capture "$WORK"
```

A remeasurement is a separate result and may reach a different decision. The scripts refuse to overwrite frozen captures.
