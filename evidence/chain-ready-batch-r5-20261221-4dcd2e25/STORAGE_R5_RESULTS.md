# R5: ready-set batch publication — functional pass, negative optimization result

The new explicit ready-batch API passed its scoped functional gates and four
complete original matched matrices. **The measured candidate never combined
multiple chunks into a transaction.** Its 48 parallel observations published
240 original chunks in 240 successful batches, with largest batch equal to one
in every row. The intended transaction reduction was zero. A throughput benefit
is not demonstrated and the production/default API remains unchanged.

The preregistered primary condition was 32 MiB, two parallel peers, source
metering on. Its median B/A ratio was **2.074597442**
in the A1/B1 order and **0.519346513**
in the reverse B2/A2 order. The geometric mean of six condition/repeat-paired
B/A ratios was **0.920436289451**
(-7.956371%, descriptive).
The two order medians disagree. No confidence, causal fsync, stable speedup or
whole-project claim follows from two independent invocations per arm.

## Source and change boundary

- Tested base: `2a51c1393fda8fa42f24fc86c6e37df6121bfb35` plus the exact eight-file candidate
  and sole-plan append, in `/home/qq/chain-storage-r5-ready-batch-4dcd2e25/repo`.
- Development branch: `feature/chain-storage-ready-batch-r5-20261221-4dcd2e25`.
- Source-only patch SHA-256:
  `00e5304f471c1d4ba998211d20117848f42bf57a60040f2b1cb1f243298e6455`.
- Full patch including the execution-time plan append:
  `5bcd53447c6ab741ade0a92b2cc4563dac0c907a103c74c9f22aa0d53076fd38`.
- Materialized source manifest: `70b195faba6f1bfe2b77b3628a0d59b7dcdb9ded7d1c339a7d6d3c38cccd0dd7`.
  3,410 materialized entries were checked;
  42,729 absent sparse entries are explicitly unverified.
- Default comparison binary: `67f623fc2f598062450a7dc8e01f6c84229f61f9e98dd32e7f98a28494b1aab1`
  (4,201,792 bytes). Feature compatibility binary:
  `42c3d25dfa9dbb5a696237ca9d56ca94baef81398a431389ff1a255dcc277cf3` (4,479,520 bytes).
- Lock SHA-256: `ec9579d6471ee53e9494423c36fdc51baed76f3563e1c6727ba2bfd876e177da`. Rust 1.95.0, original locked/offline
  dependency graph and release profile were retained.

Root separately checked the current publication parent
`17a270d24baeeb9b3e9b344e391add468f300c7d`: its intervening changes are documents
and evidence, and the seven edited old-source blobs plus one new path match
this candidate's base relationship. That check does not relabel native runs as
executions of a later commit. Publication is handled separately by root.

`src/cell/bep52_storage/peer/parallel.rs` adds
`fetch_cell_bep52_storage_parallel_ready_batch_v1` and a named report. The old
entry uses a const-selected per-chunk path. Each new poll round marks only
complete chunks that passed the original storage-binding and session checks;
at its end, it borrows those existing buffers into the already present store
batch helper. There is no wait to fill a batch, payload copy, new thread or
payload queue. Three files only re-export the new entry/report. One positive
test module plus its declaration covers native successful transfers, normal
capacity refusal, reopen and the same original owner. The example and selector
add the explicit flag and reporting. The exact file list and proof obligations
are retained in the delivery inputs.

`store.rs`, `cache_wal.rs`, staging, source owners, fixture, wire protocol,
stored formats and all resource constants are unchanged. The existing store
batch helper was already used by ordinary network and retention callers; this
is integration of that existing primitive, not a newly invented storage engine.

## Commit, durability and failure semantics

Every member still passes the original full store input verification. The
existing 1..=8 member and 4 MiB per-member limits remain. The writer permit,
physical path/sidecar checks, configured/read-back pager policy, zero-WAL
TRUNCATE checkpoint, IMMEDIATE transaction, quota triggers, pre-commit deadline
check, FULL COMMIT and post-commit sidecar checks remain intact. The original
five-second writer allowance intersects the same caller absolute deadline.

Only successful store calls update missing/assigned state, released staging,
supplier records and chunk/byte counters. Successful fetch still requires the
unchanged fresh ordered complete-payload readback before completed-fetch credit.
A pre-commit SQL failure rolls back only its current batch; earlier committed
batches remain. COMMIT failure or a failing post-commit check does **not** prove
zero publication. The new API explicitly returns on a batch storage error;
it does not silently inherit the old per-peer publication-error behavior.
All original owner charges remain, and re-entry requires fresh verified reads.
Normal ext4 reopen is not a power-cut or hardware-write-cache test.

The payload staging ceiling remains P × 4 MiB for P peers. The digest-tag array
and borrowed-reference vector hold bounded metadata, and are not counted as
additional payload buffers. This ceiling excludes socket/frame/metadata/SQLite
memory and is not a bound on total process RSS.

## Gates, preserved failure and independent review

The first build failed while the dependency compiler wrote temporary assembly
under `/tmp`: `Disk quota exceeded`. Its source, stderr, command and exit 101
remain in `apply-and-gate-v1`; the two new tests had not executed. No unrelated
directory was cleaned and no quota or test budget was changed. A separately
recorded continuation used R5's own ext4 `build-tmp` directory and verified the
same frozen source bytes before proceeding.

The completed scoped gates retain these actual test executions:

| Gate | Executions passed |
|---|---:|
| New normal TCP/reopen/owner and ordinary capacity behavior | 2 default + 2 feature |
| Existing batch late SQL rollback and suppressed-row contract | 1 |
| Existing CAS positive byte/binding/tree equivalence | 1 |
| Existing collector, clock and lifecycle tests | 7 |
| Existing legal parallel setup/control composition | 1 |
| Selector and diagnostic separation | 5 default + 5 feature |

Counts across configurations overlap. Both strict library/test/example Clippy
commands with `-D warnings`, original workspace formatting, locked/offline
metadata, diff check and final project preflight passed. This is a scoped
component gate, not the repository's complete test or protected-merge gate.
The eight formatted sources were independently reviewed; no source changed
between that review, successful gates and native measurement. The root review
specifically distinguishes generic collector availability from the unsupported
old per-chunk nine-part publication coverage of the new batch API.

## Frozen full-matrix experiment

Preregistration SHA-256:
`723f71520afbcc160e2f79fd1c76c9e2e8ed5d9fdb7406ca861813522742a7c0`. Native driver SHA-256:
`69d8c2d8daa0b69adc40317205b07b27aab196f1fa83445432e61bea303a83f9`.

The frozen default-feature binary ran A1/B1/B2/A2 once each. A selected the
old per-chunk API; B selected `--ready-batch-v1` for parallel modes only. The
window mode stayed unchanged. Each process ran both 8 MiB and 32 MiB payloads,
three modes, off/on source-meter arms and three original repetitions: 36
observations, two preregistrations and four source-final records. All 144
observations passed; the 16 final source records contain 32 retained arm-owner
states. This is four complete matrices, not a selected subset.

The original 10 ms one-way proxy delay, 5 s request timeout, 500 s payload
deadline and 10 s metered-source CPU ceiling stayed unchanged, together with
all read/hash/wire/connection ceilings. Each source owner persisted across all
its modes and repetitions within a payload. Separate processes were declared
as separate complete experiments before execution; they are not continuations
or budget refunds. No warmup campaign, selected rerun, extra matrix, discarded
failure or adjusted Q/buffer/time budget followed the observation.

| Cohort | Whole native process seconds | Functional observations | Rows | Source-final records | Start, America/New_York | End, America/New_York |
|---|---:|---:|---:|---:|---|---|
| A1 | 51.076365310 | 36/36 | 42 | 4 | 2026-12-21T03:29:42.709-05:00 | 2026-12-21T03:30:33.786-05:00 |
| B1 | 46.804788868 | 36/36 | 42 | 4 | 2026-12-21T03:30:35.813-05:00 | 2026-12-21T03:31:22.618-05:00 |
| B2 | 47.595325337 | 36/36 | 42 | 4 | 2026-12-21T03:31:24.793-05:00 | 2026-12-21T03:32:12.388-05:00 |
| A2 | 36.038288154 | 36/36 | 42 | 4 | 2026-12-21T03:32:14.405-05:00 | 2026-12-21T03:32:50.443-05:00 |

Whole-process time includes fixture preparation and reporting. Per-observation
goodput below uses the original complete-transfer interval, including native
fetch, all source completion receipts and all proxy forwarding. These two time
scopes are not interchangeable.

Each new process received its own TMPDIR under R5's ext4 directory, mount `/`,
device `259:2`. The bounded external probe observed the first actual source and
destination SQLite paths in each process on that device; it did not inspect
every later temporary database separately. The probe read only owned file
descriptor metadata, stopped at the first destination, and used the same fixed
policy for all cohorts. Its external overhead remains disclosed. Raw owned
wait4 resource fields are retained; block-I/O counters are not per-transfer
bytes or durable-write completion. No new per-row process-I/O or nine-part
phase collection was enabled in the default comparison.

## All conditions, including unchanged controls

Median goodput is MiB/s, three repetitions per invocation. Paired geometric
B/A is the geometric mean of six repeat-matched ratios at that condition.
It is a different descriptive statistic from the ratio of invocation medians.
There are only two independent full invocations per arm; rows within an
invocation share owners and must not be counted as independent experiments.

| MiB | Mode | Meter | A1 median | B1 median | B2 median | A2 median | Paired geometric B/A | Candidate saved chunk transactions |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 8 | parallel_1_w64 | off | 15.465170 | 12.323608 | 16.953382 | 14.596940 | 1.153561 | 0 |
| 8 | parallel_1_w64 | on | 11.818872 | 15.305786 | 17.621396 | 17.332129 | 0.991294 | 0 |
| 8 | parallel_2_w64 | off | 21.880685 | 28.493407 | 27.653077 | 18.131477 | 1.406946 | 0 |
| 8 | parallel_2_w64 | on | 17.384814 | 31.755632 | 21.288714 | 29.923593 | 1.202888 | 0 |
| 8 | window_w64 | off | 16.847393 | 17.151430 | 14.872583 | 15.487208 | 1.181093 | N/A |
| 8 | window_w64 | on | 18.496782 | 16.069211 | 16.982084 | 16.924583 | 0.821354 | N/A |
| 32 | parallel_1_w64 | off | 16.521379 | 15.886121 | 16.267260 | 27.163014 | 0.980340 | 0 |
| 32 | parallel_1_w64 | on | 17.498914 | 16.711870 | 16.110809 | 27.284878 | 0.867068 | 0 |
| 32 | parallel_2_w64 | off | 22.844558 | 27.458197 | 20.878916 | 45.625285 | 0.712488 | 0 |
| 32 | parallel_2_w64 | on | 22.062654 | 45.771126 | 23.981792 | 46.176862 | 0.920436 | 0 |
| 32 | window_w64 | off | 18.038621 | 13.248523 | 13.935689 | 19.778402 | 0.789247 | N/A |
| 32 | window_w64 | on | 14.260558 | 14.689687 | 15.460383 | 27.770397 | 0.881805 | N/A |

All 48 candidate parallel rows satisfy `published_chunks=N`,
`ceil(N/P) <= successful_batches <= N`, `largest_batch <= P` and the maximum/
membership consistency bounds. Nevertheless every maximum is one. B1 has
120 chunks/120 successful batches, and B2 likewise has 120/120. The 32 MiB
metered two-peer condition specifically has 48 chunks/48 batches. Actual
multi-member behavior is **not empirically demonstrated by this matrix**.
The unchanged store's multi-member transaction behavior has its retained
functional test, but that is not proof that this receiver workload formed such
a ready set.

There is strong variation even in the unchanged window control and between A1
and A2. The results do not identify a unique cause. They specifically rule out
fewer successful chunk transactions as an explanation for this run's apparent
speedups, since no such reduction occurred. R5 therefore establishes ordinary
functional integration under its tested inputs, while leaving the effective
throughput blocker open.

## Old diagnostic compatibility, separately counted

Before ABBA, the feature binary ran only the declared 8 MiB/parallel-two/metered
condition: three observations, six JSONL rows, six original publication parents
and 54 subcalls. It passed the original 253 owner/arithmetic checks and 291
publication scope/clock/bounds checks. This selected run demonstrates the old
per-chunk diagnostic entry on the refactored source. It is not another full
matrix and is excluded from every performance comparison above.

The example parser rejects ready-batch combined with `--normal-phase-v1` or
the old publication trace. Generic library collectors are still available;
their old nine-part per-chunk publication bank does not cover batch calls.
No false per-chunk completeness is emitted for the batch mode.

## Evidence, local reproduction and remaining work

The four full matrices passed 6,724 original owner/arithmetic checks and 1,546
additional source/fixture/batch/extent checks. After complete download, seven
independent JSON results were recomputed locally and matched the frozen native
results byte for byte. All 204 manifest-listed files, their sizes/hashes and
the exact archive file set were verified. The compatibility subset remains a
separate denominator. Native processes were not repeated during recomputation.

| Raw cohort | SHA-256 |
|---|---|
| A1 | `64577cdb9617d1deceed42c6d365df3a9aa9f9e05c0ef70244ec528a2c8156cc` |
| B1 | `93f94337bc0c031b46cdf90e84d2458f41b7c9b6230d758958952a67b0f2bb26` |
| B2 | `8cab484c5e8214d990081fb8aa3f5f5f780264988f800c95cf523c287eb3ddb4` |
| A2 | `17d9dbecf05c3c12d30cb4acb34ddb3077a9db2dd8627514aaf8c3cd74b45748` |

Archive: `storage-r5-ready-batch-evidence-20261221.tar.xz`,
807,420 bytes, SHA-256 `c8d5dd0719fde6fd174ef8c1f86aa4d024e4bd43b3dd6e1b2c66cbcc90772b30`.
Manifest SHA-256: `06e7ba2b5fa48bdcd986255d0de7959ae8f238cfa875e453f01f3b48db719a3e`; 204 files totaling
8,039,821 bytes before the manifest. The archive retains
executed source, unchanged contract source, original build failure, all gates,
preregistration, raw native rows, final owner records, path/resource evidence,
independent checkers and review records. Binaries remain at their recorded
native paths and are identified by exact hashes rather than included here.
Latest preflight: PASS, project `trillionnium-chain`, 26 packages, scoped branch,
`remote_policy_mutated=false`.

The next distinct hypothesis is a fixed bounded per-peer nonblocking service
quantum over the same existing buffers, stopping at no progress, completion or
the original error, and retaining round-end publication. It may expose queued
data sooner, but R5 does not show that it will form batches, identify the unique
cause, or improve goodput. Any such increment requires its own explicit API,
fixed bounds, fairness/lifecycle reasoning, normal controls, static review and
one separately preregistered comparison. The R5 source and observations remain
frozen. WAN, independent storage fault domains, full-model access, model
evolution, consensus and whole-chain qualification remain outside this result.
