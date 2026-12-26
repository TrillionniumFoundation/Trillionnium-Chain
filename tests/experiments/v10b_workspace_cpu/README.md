# V10b original workspace CPU and growth receipts

The exact [original workspace workflow](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/.github/workflows/pon-original-workspace-large-state-cpu.yml)
was the source for six shell blocks. A local Linux x86-64 run built all targets and
features, then ran four original Node selectors, 69 selected Node and M06 checks and
one explicitly selected growth observation. The default-feature [CPU pair](../v10b_original_cpu/)
is a separate run. Both use the same 8,625,548-byte fixture. The full workspace Node
libtest listed 1,804 tests. The M06 libtest listed 210. This is selective execution.

The pinned toolchain was rustc 1.95.0 with the original static OpenSSL 3.5.9 provider.
The build took 15m08.74s with a reported 4,987,420 KiB process peak. The original
test profile kept debug information, debug assertions and overflow checks. Optimization
levels were 3 for Node and 1 for M06 including its rlib. Two build jobs, one test
thread and no incremental compilation were used. The SHA-256 sums of both test ELFs
were read back after the runs. One local workstation, an offline Cargo cache,
a fresh temporary target and concurrent unrelated work limit comparisons.

The first semantic selection attempt stopped before execution because the sparse
checkout omitted the tracked historical registry. The same Git blob was restored.
Its decompressed identity, identical workflow block and both identical current
registries were checked on retry. Both failure exits remain in workspace.json.
This local replay did not run the hosted source or prospective merge stages and
does not attest the machine or authorize deployment.

## Measurements

The three dispatch receipts charged 450.766, 470.703 and 473.182 ms CPU. The
original 2 s burst, 250 ms/s refill, 100 ms starting reserve and two-worker limit
were unchanged. The replay checks worker ownership, live and residual payment,
remaining credit and identical parent and state. Each of these dispatches starts
from the original full bucket. They do not demonstrate sustained service.

Each cohort used eight consecutive samples and the same three touched owners.
Below are midpoints of the middle pair in milliseconds. The two-stage duration
is summed per sample before taking its median. Reopen is a separate single
sample per cohort. The database was reopened in the workflow's local environment.
This does not imply cache eviction at the OS or device.

| Accounts | Warmup blocks | Admission | Activation | Paired total | Cold reopen |
|---:|---:|---:|---:|---:|---:|
| 64 | 0 | 4.431 | 1.025 | 5.446 | 29.9 |
| 64 | 16 | 7.443 | 1.918 | 9.365 | 92.7 |
| 64 | 128 | 7.584 | 1.924 | 9.508 | 630.0 |
| 1024 | 0 | 4.906 | 1.039 | 5.988 | 81.1 |
| 1024 | 16 | 8.395 | 2.009 | 10.360 | 153.1 |
| 1024 | 128 | 7.946 | 1.924 | 9.868 | 669.7 |
| 16384 | 0 | 4.789 | 1.027 | 5.817 | 896.2 |
| 16384 | 16 | 8.923 | 2.093 | 11.033 | 998.2 |
| 16384 | 128 | 9.180 | 2.107 | 11.306 | 1538.6 |

Each admission interval equals the sum of pre-persistence, persistence and readback,
and the final return interval. These are measured wall times. They exclude packet
construction, distributed confirmation and independent model evaluation. No stage
CPU, full-network throughput or p99 estimate follows. One planned cancellation per
cohort is counted separately. The original reader reports 144 accepted and nine
rejected returns. All 72 complete-state comparisons and nine reopens passed.

## Replay

Use Python 3.11+ from this directory with the adjacent v10b_original_cpu package present.
Use a clean trusted checkout of the exact V10b commit for the final command.

```sh
python3 -B test_workspace.py
python3 -B replay.py | cmp - summary.json
python3 -B replay.py --source "$V10B" | cmp - summary.json
```

The receipts keep compressed bytes of all 74 libtest logs, both registry listings
and all ten JSONL files. Replay checks the 785 structured lines against all 478,776
file bytes in order, including the two outer run records. Source mode additionally
replays the original embedded registry selector and both original Python readers.
The original growth reader suite passed 48 tests separately. The 13 checks here
exercise this receipt projection. These counts refer to different tasks.

`capture.py SOURCE RECEIPTS OUTPUT` projects this specific run layout including the
initial sparse refusal. It requires the original executables and the six executed
shell blocks named in capture.py, plus semantic-a.sh and semantic-controls-sparse.
It excludes workstation paths and raw build logs. A fresh run can have different
timestamps, output lengths and digests. The exact replay here is for this recording.
