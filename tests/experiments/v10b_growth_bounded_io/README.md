# Growth V2 across 65,536 with explicit zero-balance history

The unmodified ignored release case passed on tmpfs and an ext-family disk. Both exported the same five packet digests, database digest, settings, source map and result. **The active tip finishes with 65,520 accounts.** The 65,552-account branch remains in history.

The tested source is [V10b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). See [the release case](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/growth/tests.rs#L1943) and [the CI selection](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/scripts/ci/ci_job.sh#L525). We invoked the existing locked release binary with the exact ignored test name, nocapture and a single test thread. Each run used a fresh output directory and the original named-test reader. This checks execution of the selected binary, separate from a fresh workspace build or hosted CI.

## What changes at each step

1. Genesis includes a returning account with a zero balance and nonce 7. The first block adds 32 new owners and funds that account with 200,000 units. The new state agrees with the full reference commitment and has six working keys. There are 33 signed transfers and 34 account changes, including the sender.
2. A second block spends the returning balance and advances the nonce to 8. The native assertions cover persistence before and after reopening. The two-block branch still holds 65,552 permanent accounts.
3. Three empty successors on a separate branch descend from genesis. The stored transition undoes two blocks and applies three. The new tip has nonce 7 for the returning account. Historical nonce 8 is still readable. There are two reopen operations overall, seven recorded events and three activation generations.

| Measurement | tmpfs | Disk |
|---|---:|---:|
| Test harness duration in seconds | 88.34 | 91.96 |
| Outer elapsed seconds | 88.337343169 | 91.959147857 |
| CPU seconds | 22.070190 | 22.813159 |
| Service memory peak in bytes | 254,111,744 | 319,438,848 |
| Throttled periods / periods | 884 / 884 | 909 / 920 |

Both services read back 25 ms CPU per 100 ms, 2 GiB, zero swap and 256 tasks. A separate 2,400 s watchdog protected each run. The whole-test clock includes setup, reopens and export. These are two observations on one host. No steady-state transactions-per-second claim follows from them.

| Original operation | Recorded | Strict upper threshold |
|---|---:|---:|
| Extra archive nodes after first block | 417 | 4,096 |
| Point reads for the selected four-owner multiproof | 59 | 1,024 |
| Serialized bytes for that proof | 3,722 | 64,000 |

The proof call allocated no expanded witnesses. Its counters apply to one selection. Its wire size does not describe the 285,747 bytes in all five exported packets. It gives no universal bound on other selections.

## Independent readback

[bounded.py](bounded.py) reads both original exports in immutable SQLite mode. The same 25,841,664-byte file identity was observed on both media. It matches all five packet files to stored rows, follows every stored root, unpacks owner, balance and nonce, and replays all account changes from each parent. The 131,039 genesis nodes equal twice 65,520 minus one. The first block adds 417 nodes and the next adds 34. All 131,490 nodes are reachable, and no new account nodes are needed for the alternate path. Every state balances issued units against permanent accounts, rewards and escrow. This comparison checks recorded state transitions and their storage. It does not recompute signatures, branch weight, commitment algorithms or the consensus proof.

Run `python3 -B test_bounded.py` or `python3 -B bounded.py` here for the portable records. Pass `--source /path/to/V10b` to recheck all 13 embedded source entries and rerun the original named-test reader. Add `--snapshots /path/to/tmpfs-export /path/to/disk-export` to repeat the complete archive walks against those exact originals. The repository includes compact recorded results, logs, service telemetry and manifests. The large raw SQLite and packet files remain outside this package. The default check verifies the recorded summaries and their identities and cannot traverse an absent database.

This case starts with 65,520 preallocated accounts. The reference growth case from four accounts and the authenticated capacity case have different initial conditions and different acceptance requirements. Neither can be substituted by these observations.
