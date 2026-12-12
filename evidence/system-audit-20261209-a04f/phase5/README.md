# Phase 5: complete strong-content owner component

Baseline: `bf8121942397043195a1f82e295786f668668b0b`. This directory records
component implementation and exact-source observations. It is not a production,
availability, authority, model-execution or consensus qualification.

## Current combined result

The single final combined native job `1a25e256100-10ced-c0b` has an
authoritative [succeeded / 0 terminal receipt](native-combined-terminal.json).
It tested the V3 owner together with the phase 4b checked-byte optimization and
root's final plan, inventory and current-source mapping updates. The exact
[1,886-input frozen manifest](root-final-combined-source.json) has SHA-256
`a8ca734df19bbc3ffe67824e363a246d6703c30a1f5a4e1f19e3887e0f3dfb57`.
Seven before/after source checks retained the same identity, with no missing,
mismatched or unexpected inputs.

| Gate on this exact combined tree | Observed result |
|---|---|
| DA default-feature all-target tests | **1,093 passed**: 1,024 library + 69 other target tests; zero failed/ignored |
| DA documentation tests | **17 passed** |
| Strict DA Clippy, all targets | Passed with `-D warnings` |
| Workspace formatting | Passed |
| Locked/offline dependency graph | 26 workspace packages, 183 resolved nodes |
| Generated source inventory | `--check` passed |
| `trnm-pon-node` examples | Locked/offline `cargo check` passed |
| Late sealed cancellation test | Passed once in the full suite, covering both late checkpoints |

The [machine-readable result](combined-native/result.json),
[original job output](native-combined-job.stdout.jsonl),
[local archive verification](native-combined-archive-verified.json) and
[root's independent readback](root-final-readback-verification.json) retain the
evidence. The complete original [combined archive](native-combined-review.tar.gz)
is 687,709 bytes with SHA-256
`7d1dd6bf61666f64795509ec78840ff86c5266c1c4fb9958e370b576b7b2d612`.
All 49 regular entries and the stdout/stderr hashes for its 13 command receipts
were verified after transfer. The manifest and final incremental patch in the
archive exactly match root's frozen input bytes.

This is a DA component regression and consumer compilation result. It does not
claim all-feature coverage, a full-workspace test run, GitHub CI success, real
large-model performance or production qualification. Earlier targeted selectors
are subsets of these 1,093 tests and are not added to the denominator. No new
performance matrix was run in phase 5.

## Historical implementation and targeted stages

| Stage | Identity | Observation |
|---|---|---|
| Static design | [design](COMPLETE_STRONG_OWNER_DESIGN_ZH.md), [20-source identity](SOURCE_IDENTITY.json) | Read-only fixed-commit design; no new implementation/test claim |
| Initial patch | [review 01](complete-strong-v3-review-01.patch), SHA-256 `e71fc409f31072d248457e709669484810126ed8f10d5fed928b548c398fdc4b` | Retained unformatted implementation input |
| Strengthened identity control | [review 02](complete-strong-v3-review-02.patch), SHA-256 `3ec377049197dc54a53769471a0d57ef26d907d865d5d70083f5a52215807a08` | Both same-ID/root owners first succeed independently before exchanging readbacks |
| Native formatted candidate | [patch](complete-strong-v3.patch), SHA-256 `d9953816d4e4b58b969a1cf8d7a2998a6981cdb276b010dc3f87b519bb214f62`; [source hashes](source-final.json) | Exact 9-file formatted candidate: **12 owner + 2 scanner tests passed** |
| Late sealed checkpoint control | [test-only delta](sealed-late-control-review-03.patch), SHA-256 `d062cce24c33a5de9659247837d8873a82ddaf77769f81f2d682b87fec754773`; [identity](sealed-late-control-review-03.source.json) | One additional test with two late cancellation cases; added after the targeted stage and **passed in the final combined suite above** |

The native original job `1a25e15203e-10ced-9c8` has an authoritative
`succeeded / 0` terminal receipt. Formatting, compilation and all 14 selected
tests passed on the first run; no substantive repair followed that run.
The 1,007 / 1,017 filtered unit tests in its two selectors were not executed.
Do not add the two selectors to any later full-suite denominator.

The complete archive is [native-targeted-review.tar.gz](native-targeted-review.tar.gz),
SHA-256 `2562d151cc2f70a2c863fcf78df1910b228d2b93e1110fcad5bc9f22c951f4e8`.
It contains original stdout/stderr, command receipts, before/after hashes and
the formatted source. Transfer was pinned across two chunks to one immutable
remote version; independent per-chunk and full-archive hashes were verified.

The local final comparison initially rejected literal patch text because remote
Git used 7-character object abbreviations and local Git used 9. All 9 source files
already matched. [The failed postprocessing observation](postprocess-attempt01.json)
is retained. A command-local explicit `core.abbrev=7` produced a byte-identical
patch without changing source, tests or global configuration. This was not a
native test failure and no test rerun was used to resolve it.

## What the candidate connects

The new opt-in V3 plan binds the complete original transport plan and full TCV2
root under a fresh domain. One non-cloneable owner retains the original peer
engine, complete-readback ledger, finite member attempts and conservative two-pass
member cache-read reservations. No member or retry receives a fresh deadline,
cancel latch, network allowance, refusal set or final-read allowance.

Final verification reads all actual model/environment bytes. An additional
validator checks the original BEP52 mapping on the same slices used by the TCV2
scanner. The result is private and tied to the exact owner allocation; reused
caller operation IDs do not identify another owner's observation. Linux binding
then retains both real immutable sealed objects and their actual post-seal SHA-512
observations. The nine-member positive test reads the exact returned FDs and
independently checks the original payload bytes and TCV2 payload domains.

The late sealed test adds a positive baseline before each fault, targets the
post-environment-file and paired-return checkpoints, re-reads both exact FDs
before signalling the original peer cancellation handle, rejects the pair and
checks that clearing the external flag cannot revive the original public owner.
It changes no production function or hook. Its passing native outcome belongs to
the final combined identity, not the earlier 14-test identity. The
[local invariant argument](OWNER_INVARIANTS_ZH.md) explains the source-level
conditions and remaining assumptions; it is a human argument, not a machine proof.

## Combination sequence and monitoring observations

Root integrated the formatted V3 patch with the phase 4b optimization, then
updated current-source mappings, inventory and the sole development plan.
The final combined pass reported above is a separate execution against those
exact combined inputs; it is not inferred from two separately passing trees.

The subsequent explicitly authorized format-only job
`1a25e1e7d42-10ced-b22` applied the exact phase 4b and late-sealed-test increments
to the same isolated V3 worktree. All 13 source files matched root's combined
identity before formatting, and native `cargo fmt --all` changed **zero files**.
Its [terminal receipt](native-combined-format-terminal.json),
[before/after manifests](combined-format/result.json) and
[complete archive](native-combined-format.tar.gz) are retained. It ran no tests.
The pure source-combination patch SHA-256 is
`482c32ad05bd8083c45c5c8de260614edb8269ec217c476049368260d8539881`;
root's [final inventory/current-source/plan increment](root-final-extra-source.patch)
was then applied and verified against the 1,886-input manifest before the full
gate. The increment SHA-256 is
`d31edc74c1de62905bbd17680098410ecfd9a374faea69c33fd68e9e9de248ed`.

Read-only monitoring and postprocessing errors are retained in
[FAILURE_LOG.json](FAILURE_LOG.json), including a non-JSON status response,
temporary transport unavailability and one archive-chunk read retry. Recovery
queried the original job and original durable output. No native job was restarted,
no source mutation was replayed, and no test rerun was used to turn an unknown
monitoring state into a pass. The first parser error's complete original response
was not preserved; that absence is explicit. Private route addresses remain in
the local diagnostic record and are omitted from the publication summary.
Root's first independent postprocessing attempt also read a numeric `files` count
as a mapping and raised `TypeError`; the corrected read-only verification passed
without changing source or executing tests.

## Remaining boundaries

The component accepts already-prepared snapshots. It does not own their
preparation/global memory/FD quotas, execute Hepta, resolve undeclared runtime
dependencies, query live CURRENT/withdrawal authority or grant FinalUse. Logical
scan reservations do not measure physical SQLite I/O, CPU or RSS. Long-term
72-hour/three-domain availability, provider independence, durable cross-owner
admission, real model utility, whole-chain post-quantum security and the 13 joint
consensus obligations remain separate open gates.
