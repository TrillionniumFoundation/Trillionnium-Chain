# R9 idle-wait observer and fixed Q1 experiment

This is an independent, finite experiment plan. No performance invocation has run. The reviewed core is published at `e4f30e9dbdc6ad92d60bafd1371258fe95565d72`; this candidate changes only the ordinary observer, its explicit argument selection, and experiment/analysis support. The core, old default, payload fixture, source service, store configuration and original budgets stay as published. The cancelled R8 cohorts remain separate, incomplete historical evidence.

## Question and three arms

All arms use one Linux release ELF compiled once with `normal-phase-observer`, fixed per-peer burst Q1, the original full matched-I/O matrix, and the same finite source-owner policy/lifetime. An owner is newly created for its original payload/peer/off-on scope in each process and then persists across every matching connection and repeat. This does not mean reusing a spent owner from another arm or old job.

| Arm | Explicit new flag | Actual parallel API | Interpretation |
|---|---|---|---|
| L | `--idle-wait-v1 legacy` | Original `fetch_cell_bep52_storage_parallel_ready_scheduled_v1` | Existing Q1 plus fixed 1 ms sleep |
| S | `--idle-wait-v1 bounded-sleep` | `fetch_cell_bep52_storage_parallel_ready_wait_v1` | New deadline/descriptor projection, owner checks and observations, with bounded sleep |
| P | `--idle-wait-v1 socket-readiness` | Same new API and observations as S | Safe readiness poll and remaining-original-slice guard |

`P/L` is the candidate-versus-current-path comparison. `P/S` is the readiness mechanism comparison with the new helper's observation/projection costs present in both. `S/L` reports that helper overhead and its deadline-bounding difference. The latter cannot isolate a pure clock cost because S also caps the sleep against existing deadlines. No arm is chosen after looking at results. Q64 and round-robin remain future separately registered layers.

The `window_w64` control uses its existing API under all arm labels. The new flag accepts only the three named choices, fixes Q1, rejects combinations with old quantum/schedule flags, and changes no existing default argument. New observation schemas distinguish full versus selected conditions and phase-on versus phase-off invocations.

## Matrix, owner and timing contracts

Each process keeps the original 8 MiB and 32 MiB payloads; `window_w64`, `parallel_1_w64`, `parallel_2_w64`; source budget off/on; and three repetitions in the original rotation. That is 36 observations, two headers and four final-source records per process. Within each payload, peer 0 has nine permitted connections per budget arm and peer 1 has three. Metered source CPU remains 10 seconds per peer and payload; network, read/hash accounting, chunk-load reservations, one complete readback attempt, the 500-second per-payload absolute deadline, five-second requests and original receive/send/message caps are unchanged. The exact derived ceilings are retained as `review/original-owner-limits-derived-v1.json` inside the linked preparation archive.

The complete-transfer clock remains around the native fetch plus all source completion receipts and proxy joins. It includes the library's native complete readback. The existing additional `destination.verify_complete` call remains required after that timer; fixture construction is also outside the transfer timer and separately recorded. New report JSON serialization occurs after the original complete wall/process-CPU endpoints, including when the native fetch returned an error. The caller-owned wait report is not discarded on an ordinary fetch error.

## What the wait measurements do and do not say

The published helper has 15 checked counters plus whole-helper wall time and current-thread CPU. It has no separate exclusive kernel-poll or guard-sleep duration. Its elapsed scope includes descriptor projection and owner checks; L's legacy `consumer_no_progress_sleep` phase is only the original sleep span. Those durations are not directly subtracted to claim saved sleep.

Each request duration is capped by 1 ms and already-existing global, setup, request or choke deadlines. An early readiness/INTR result retains the original slice endpoint. If the next full round is still unproductive, the guard can sleep only the remaining part of that same slice; it consumes that boundary and does not extend it. Scheduler delay can make observed wall time exceed the requested duration. Summing the maximum requested poll timeout and a later residual guard is not a measurement of actual blocking.

On successful new-path rows the analyzer checks:

- `Calls = Sleep + Poll + PeerDeadlineDue` and `Poll = Ready + Timeout + INTR + OtherError`.
- `EarlyReady <= Ready`; `GuardSleep <= Sleep`; `GuardSleep <= Ready + INTR`.
- For actual OS polls, `Ready <= ReadyFdEvents <= maximum_fds * Ready`; each ERR/HUP/NVAL count is bounded by ready-FD events, without adding overlapping event classes.
- S has no polls, guards or poll events. P's sleep calls equal its guard calls. A propagating other-poll error cannot be a successful normal row.
- Maximum descriptors are bounded by the declared one or two peers, without substituting the global eight-peer ceiling.
- S/P phase-on rows have zero old `consumer_no_progress_sleep.calls`. The wait kind cannot be mislabeled as actual legacy sleep.
- All counters and times are present, integer and complete; clock failure or counter overflow is not valid zero. Whole-helper scopes are bounded by their containing client fetch scopes.

Readiness, HUP and other poll notifications are hints; none is a received byte, completed frame, verified chunk or publication. The original I/O, validation, readback, publication and source-owner checks remain authoritative.

## Fixed order and advancement rules

The main phase has mirrored blocks `L S P P S L`, `S P L L P S`, and `P L S S L P`. The optional phase collector is disabled only in a fourth fixed `L S P P S L` sensitivity block, using the same feature ELF and retaining S/P's own helper measurements. Total: 24 native processes and 864 expected observations. There are six main and two sensitivity process repetitions per arm. Process and owner lifetimes are separate; shared-host statistical independence is not assumed.

The primary condition is 32 MiB, two peers, window 64, source budget on. Each process/condition aggregates verified payload bytes over summed complete-transfer wall time. The two process aggregates for each arm are combined geometrically inside a mirrored block; the three main block ratios are combined geometrically. All block values are retained. Shared-owner repetitions are not counted as independent samples.

The predeclared conjunctive gates are primary `P/L >= 1.10`, primary `P/S >= 1.05`, both ratios at least `0.95` in every one of the eight parallel conditions, and primary process-CPU-per-verified-byte ratios at most `1.15` against both L and S. For both ready-to-store-start and ready-to-store-return, every parallel condition requires P's observed main-phase maximum to be no greater than `1.25 * max(L,S) + 1 ms`. Original fixed histogram counts/sums/maxima are retained; exact p95/p99 are not reconstructed. Both primary sensitivity ratios must retain the above-one direction. Every native exit, expected row, original owner/source/byte check, wait counter and resource receipt must pass. A failed or missing slot makes the cohort incomplete; no performance decision is computed from successful fragments. Passing would only justify further investigation, never an automatic default or production change.

## Source delta and independent analyzer

The observer source delta consists of `examples/parallel_throughput_observer.rs`, its `selection.rs`, and a new `waiting.rs`. No core or dependency/lockfile change is proposed. The separate native runner adapts the existing bounded runner's paths and fixed argv, freezes all input identities, checks before/after identity per invocation, and retains raw stdout/stderr, wait4 resources, actual SQLite open-path device metadata, and source receipts.

The new `storage_r9_idle_wait_analyze.py` checks the new schemas and exact 24 slots, exact 42-record order per process, original matrix/order, unchanged numeric policies, both source-owner counter chains, client/source bytes, native readback/publication evidence, fixed source/ELF/runner identity and runtime resource receipts. Its original publication/phase/latency arithmetic is imported from retained root audit helpers whose current SHA values are recorded in preparation metadata and `review/analysis-helper-identities-v2.json`. One remains byte-for-byte identical; the other has only one terminal LF removed and an identical Python AST. Original source bytes and `review/analysis-helper-identities-v1.json` remain inside the linked archive; their old `main` functions, old frozen SHA constants and C/A comparison are not invoked. New entry-point logic checks L/S/P, all wait counts and all new gates. It does not run a benchmark or mutate its input evidence.

The analyzer also requires the actual outer runtime launch and authoritative terminal receipt to agree with the configured host, exact runner argv and original job ID, and binds each observed cgroup unit to that launch. These are ordinary retained execution receipts, not a claim of independent attestation against a malicious host. Missing/cancelled slots are retained with no imputed observations or replacement runs.

## Resource and execution boundary

The current finite fallback plan is AI395 under two CPUs and 4 GiB, one actual ext4 device for every arm and fresh destination directories per invocation. The latest existing-account read-only cloud evidence is zero visible Colab runtimes and Kaggle refresh HTTP 401 for all three existing aliases; the old unknown R7 identity is not replayed or relabeled. Any genuinely admitted cloud selection must be made before freeze for an entire new same-host cohort, with its exact public/private input rules preserved.

Known heavy work from this task must finish before performance starts. Other users' work is not stopped and shared-host exclusivity is not claimed; load, pressure and resource observations are retained. The native timeout is 240 seconds per process. `24 * 240 = 5760` seconds is the sum of those budgets, not an absolute wall-time bound: timeout handling includes two seconds of TERM grace before KILL, plus source hashing, launch/I/O and the runtime's unchanged teardown. The outer runtime request is bounded at 7200 seconds under the existing cancellable policy. No cancellation policy is disabled.

## Gates before any performance run

`drivers/ordinary-gate-command-plan-v1.json` inside the preparation archive lists the exact isolated source root, environment, two-CPU/4-GiB/1200-second functional gate, example-only tests and strict Clippy in both feature configurations, one release feature build, and six selected 8-MiB/2-peer/budget-on functional invocations covering L/S/P with and without the optional phase collector. Those 18 selected observations are functional evidence only and excluded from the 24-process performance cohort and effect calculations. Analysis controls use synthetic counter/metadata objects only and cannot be native or model adoption evidence.

The original ordinary gates completed on the archived initial eight source files. Job `1a29c13e24d-d253-7d73` passed 15 Python analysis controls, 14 default Rust example tests, 15 phase-feature Rust example tests, strict Clippy in both configurations, one release feature build, and six selected functional invocations with all 18 full-readback observations accepted. Job `1a29c17d56c-d253-7db7` passed 43 ordinary source-integrity controls. The original first gate `1a29c10d4a0-d253-7d41` is retained as failed: it passed the Python controls and default tests before strict Clippy rejected an eight-value tuple. A private named `ObserveOptions` structure replaced that tuple without changing its values, control branches or timers; no lint was suppressed.

A later complete staged diff check in job `1a29c252e65-d253-7e6c` detected one inherited EOF blank line in `independent_r7_recompute.py`. That failed check and original helper remain archived. Current source removes exactly its final LF and updates only that helper digest constant in the analyzer. Six of the eight source files remain byte-for-byte identical to the original successful gate. The helper AST is identical, and the analyzer AST differs only at that one bound digest. Revision job `1a29c28225a-d253-7e9f` passed all 15 affected Python controls and the full staged diff check with zero diagnostics; no lint or gate setting changed. The three Rust files, all 1,794 Cargo source files and the feature ELF remain unchanged. Earlier native observations retain their original source boundary; no Rust rebuild or new native invocation was used for this format revision.

The compiled feature ELF is 4,864,696 bytes with SHA-256 `da33ad60bcc99c407ee4a1778dec7dde14729a7c59cea57a98a624ee7a85c870`. All 1,794 materialized Cargo source files were checked against the tested source manifest after the gates; this is not a complete historical repository checkout claim. The 18 selected observations establish ordinary functional behavior only. They are excluded from all effect calculations and do not establish a throughput improvement.

No performance cohort has started. Before execution, the actual ordinary candidate commit, ELF, runner, analyzer/helpers, preregistration and all ordered argv must be bound and independently reviewed. The source preregistration intentionally leaves its own future commit unset; a separate exact input binds that commit before `freeze`, avoiding a self-referential source hash. The 24-process performance run remains a separate approval/execution boundary.


## Reviewable source and retained evidence

- [Observer](../../trillionnium/crates/trnm-data-availability/examples/parallel_throughput_observer.rs), [argument selection](../../trillionnium/crates/trnm-data-availability/examples/parallel_throughput_observer/selection.rs), and [wait report adapter](../../trillionnium/crates/trnm-data-availability/examples/parallel_throughput_observer/waiting.rs).
- [Bounded native runner](../../scripts/experiments/storage_r9_idle_wait_native_runner.py) and [read-only cohort analyzer](../../scripts/experiments/storage_r9_idle_wait_analyze.py).
- [Preparation metadata](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/728e813b9900dedf448ed0be2a083cc34afbb70d/evidence/chain-storage-r9-observer-20261221-518996/preparation.json) and [complete preparation archive](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/728e813b9900dedf448ed0be2a083cc34afbb70d/evidence/chain-storage-r9-observer-20261221-518996/preparation.tar.gz). Original failed and successful command logs, source manifests, source bytes, functional output, terminal receipts and submitted drivers remain separate archive members with exact checksums.
- [Preregistration before candidate-commit binding](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/728e813b9900dedf448ed0be2a083cc34afbb70d/evidence/chain-storage-r9-observer-20261221-518996/preregistration-draft.json) and [24 ordered argv](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/728e813b9900dedf448ed0be2a083cc34afbb70d/evidence/chain-storage-r9-observer-20261221-518996/ordered-argv-draft.json). These are a reviewable prospective protocol, not completed performance evidence.


## Retained-source scope

This original bounded-storage research document and the associated runner and
read-only analysis methods are retained from
`728e813b9900dedf448ed0be2a083cc34afbb70d`. Historical preparation archives,
raw observations, failed runs, preregistration and measured binary identity
remain in their exact ancestor, rather than being copied into this maintained
checkout. The old R8 cancelled cohorts remain incomplete. The original R9
24-process performance cohort had not started; neither restored source nor a
functional gate completes that cohort or establishes a throughput benefit.
The maintained native source has its own independently gated current identity.


Independent exact-source review of the retained analyzer and both pinned
arithmetic helpers ran the 15 original synthetic parser controls
with Python assertions enabled; all passed (actual raw output SHA-256
`2ea05dc1377acbb06f21f214a9ac054638103fd06ede2201a65a8eda5eaf2f67`).
The first verification attempt with Python optimization enabled was correctly
refused by the existing guard (actual raw output SHA-256
`7e206e4c59a59683fee937c04f1a28b00a9c568f8e5959354c5eaf259a6bfc18`).
No native run or measured performance cohort was launched by this source
review. The reviewed runner retains its original source/ELF/argv identity
and owner/deadline controls; do not rewrite historical pins to run it on a
different checkout.
