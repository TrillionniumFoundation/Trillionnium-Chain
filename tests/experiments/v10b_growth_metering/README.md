# Growth from four accounts on two storage media

**Both fresh runs reached 65,537 accounts, reopened and passed the independent current-root reader.** The active database export was byte-identical across the two paths. The original [disk-full interruption](../v10b_capacity_service/README.md) remains in the history. No work was resumed from its partial database.

| Release workload | Service elapsed s | CPU s | Group peak bytes | Periods throttled | Transfers / elapsed s |
|---|---:|---:|---:|---:|---:|
| tmpfs | 10,856.265 | 2,713.975 | 778,788,864 | 108,563 / 108,563 | 6.0364 |
| ext-family filesystem | 10,903.577 | 2,724.234 | 683,077,632 | 108,923 / 109,030 | 6.0102 |

The measurement covers the native test process with the local observer. Each transient user service read back a CPU quota of 25 ms per 100 ms, memory maximum 2 GiB, zero swap and 256 tasks. Nice was 10. The systemd manager marked CPUAccounting deprecated and the raw group counters were available. Each trial had a 17,200 s safety cap. The disk run also had a free-space guard at 2 GiB. Its minimum observed free space was 3,461,074,944 bytes. Neither record reports charged block I/O. This counter does not bound actual storage traffic or establish physical media durability.

The runs overlapped on one shared machine. The disk observation took 47.312 s longer, with no causal measurement of storage cost. These controls exceeded 180 minutes by 56.265 s and 103.577 s respectively. The comparison uses the whole original job window for just one test. It does not assert a hosted runner has this CPU allowance or that the job would fail on a different host.

## Coverage

The [V10b release selection](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/scripts/ci/ci_job.sh#L516) is called 539 in the earlier case index. The test binary and selected case match the [earlier complete observation](../v10b_growth_cold/README.md). Each new invocation selected only that ignored test with one thread. The original named-test checker ran after each execution and the original GSC2 reader checked both exported databases using their source tree.

There are 255 full batches of 256, one batch of 252, and a final one-transfer crossing. Total signed transfers and new accounts both equal 65,533. The 16 progress samples end at height 256. The remaining interval includes crossing, closing, export and shutdown work. No per-block time or customer arrival rate can be inferred from that residual. The final state has 65,537 permanent accounts and 25 working keys, balance 38,783,561, escrow zero and rewards 1,473,439. The sum is 40,257,000, matching recorded issuance.

This case relies on complete state. The original historical key profile would reject the expanded state. The separate [bounded-I/O case](../v10b_growth_bounded_io/README.md) starts at 65,520 accounts. The [preallocated capacity case](../v10b_capacity_service/README.md) has two signed transactions and its own recovery checks. Their counts cannot be combined into one production claim. The current-root reader does not establish a bounded witness, independent operators, a proof of historical work, physical power-loss recovery or hosted CI qualification.

## Recheck

Run `python3 -B test_compare.py` and `python3 -B compare.py`. The latter reproduces [summary.json](summary.json). Add `--source /path/to/V10b` to recheck the pinned test source and run the original named-test reader. [meter.py](meter.py) can also read one service archive directly, for example `python3 -B meter.py record_disk.json`. It reconciles the complete named-test transcript, service limits, progress markers and export against the fixed reference. Raw wrapper clocks are sampled on reading the emitted lines.

The two original current-root outputs are [tmpfs](root_tmpfs.json) and [disk](root_disk.json). Their identical, 439,197,696-byte databases are outside the portable package. Repeating the original full current-root operation requires one of those snapshots and the pinned V10b tree. Use the command at line 520 of the CI selection with the matching artifact directory. The offline checks compare those recorded outputs and cannot independently read absent database pages.
