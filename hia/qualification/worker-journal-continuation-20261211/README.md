# Worker journal read and streaming admission continuation

Date: 2026-12-11. This record covers finite Worker components. Whole-chain replacement, original Rust retirement and production activation remain unaccepted.

## Delivered scope

The genuine HIA kernel in `hia/src/worker_agent/journal_stream_validate.hepta` retains UTF-8 and nonblank-record state across actual native calls of at most 1 MiB. Tests execute the full 64 MiB extent and 100,000-record boundary. Original refusal order remains actual byte extent, final LF, UTF-8, then record count. Its 96-byte private checkpoint is not an authenticated persisted checkpoint.

The recovered `hia/platform/worker_journal_read` owner supplies raw, locked and borrowed-FD reads, immutable result ownership, chunk copies and release. This continuation adds complete producer/readback qualification, ordinary protocols, C11/C++17 consumers and source ownership. Its 20,480-byte image has SHA-256 `55440d0834b035a0de8f989318909520afec890b6a562d67f7180590a70c1d04`.

These are separate components in this batch. The reader's syscall, UTF-8 and counting semantics remain reviewed emitted ISA. The HIA Core proof of its byte emitter does not prove those ISA semantics, and the genuine HIA streaming kernel has not yet replaced them.

## Actual executions

| Observation | Terminal result | Scope |
| --- | --- | --- |
| `stream-tests-v1` | PASS, 5 methods, 9.924 s | Rust 1.95 projection; Direct and Selfhost; full byte/record limits, split UTF-8 and whitespace, private state |
| `read-qualification-v1` | FAIL, 54.736 s | All 84 pairs, 15 ordinary protocols and both C callers passed; independent receipt reader then rejected composition-hash expectation |
| `read-qualification-v2` | PASS, 4 methods, 118.408 s | Fresh native/original builds; 84 pairs / 168 observations; 15 protocols; C11/C++17; 25 evidence refusals; independent replay |
| `root-checks-v1` | FAIL | All 14 controls and source capture passed; restored checkout lacked tracked historical archive index |
| `root-checks-v2` | PASS | 14 controls, preflight, complete migration inventory, actual 26-package retirement refusal, diff check |
| `worker-prereqs-v1` | PASS, build 22.553 s | Unchanged CI policy build, pinned Rust 1.95, offline locked dependencies; 4,504 sources unchanged |

The passing read report SHA-256 is `e6a7291dcfca5eaf72904386ce28489b0fa612f5450ec4be93d5035a9d7b2330`; its evidence-control report is `a7eb72e8c4bd243f8df238c8ce817ffc246080164eeb588ac40fae4571b7ec8d`. It retains 82 source inputs and 1,569 files. The final root receipt SHA-256 is `db86d155a88c3384f961e611a2befc59278bf26a344aeb72faf214b7f888a79d`.

## Preserved failures and source binding

The first read run found a qualification-reader error: the raw emitter contains trailing blank lines, while the fixed composer uses `raw.rstrip() + LF`. The reader now derives composition independently from retained bytes and refuses unexpected includes. Core, wire, object, producer invocation and original-source checks remain intact. v1 stays failed; v2 rebuilt and reran the full source-matched qualification.

The five older growth, shrink, EINTR and ENOENT notifier cases pass in the fresh run. Active-notifier cases explicitly record the omitted incompatible fork write-protection probe; other successful cases retain their actual permission checks.

Missing historical evidence files were restored from exact HEAD. An interrupted missing-file hydration had also created an empty honest-rate script; that observation was retained before restoring the exact 5,157-byte HEAD blob under an unchanged-empty precondition. These repairs do not alter original implementation or relax a gate.

The source map now binds all 19 headers below `hia/platform` and `hia/storage`, preserving all 4,487 inputs captured by the earlier implementation in this same candidate. Sixteen headers and the streaming contract document are added: 4,504 inputs remain unchanged across the final checks.

Both new test modules retain `general-worker` ownership. `HIA_WORKER_JOURNAL_READ_EVIDENCE` points beneath the always-retained observations directory. The 37-group partition and 20-minute CI job limit are unchanged.

## Complete Worker group on the current host

The complete `general-worker-v1` execution is **FAIL**: 116 methods ran in 451.366 seconds, with two setup errors, zero ordinary test failures and zero skips. The qualifier took 453.778 seconds; the wrapper took 454.440 seconds. All 4,504 captured sources and all five independent Rust oracle binaries remained unchanged. All nine new read/stream methods passed within that larger run.

The two setup errors concern the existing `worker_child_snapshot` and `worker_subreaper_install` failed-opendir cleanup cases. Current Ubuntu 26.04.1 / glibc 2.43 returns primary EACCES (13), while the admitted glibc 2.39 behavior and native image expose cleanup EIO (5). The retained prior platform comparison executes identical original binaries and input filters under both runtimes and records this same difference. Original Rust declarations, driver hashes and pinned compiler versions match the current run. The intentionally admitted semantics have not been patched to hide a runtime-profile mismatch.

See [actual group summary](general-worker-host-run.json) and [runtime profile review](worker-runtime-profile-review.json). The review records the upstream source locations supporting this diagnosis. The successful current-source qualification in the admitted Ubuntu 24.04 runtime is recorded separately below; this host failure does not establish glibc 2.43 parity.

## Complete Worker group on the admitted runtime

The fresh `general-worker-ubuntu2404-v3` execution is **PASS**: all 123 tests ran, with zero errors, failures or skips. The complete campaign, including a fresh locked original-Rust policy build, took 711.806 seconds; the outer receipt took 712.376 seconds. The fixed total budget remained 1,200 seconds. All 4,504 source hashes and HEAD `85798d234ea2c2e7a75d38ea3e0d848a4d0499d4` remained unchanged throughout.

The actual runtime was Ubuntu 24.04 / glibc 2.39, Rust 1.95.0 and Python 3.12.3, UID 1000, in cached image `sha256:f1939517f8e52e8c0ae9dc8506a4a5334fe4ccd1305f2864543c2fb866c6b593`. The environment guard passed without an external `RUSTC` override. The original seven snapshot/install methods that errored during setup on glibc 2.43 all ran successfully here.

See the [actual report](ubuntu-general-worker-report.json), [outer receipt](ubuntu-general-worker-receipt.json), [all Ubuntu attempts](ubuntu-general-worker-runs.json) and [complete archive](ubuntu-general-worker-complete-evidence.manifest.json). The successful report SHA-256 is `ac919be05f2a6bc0748896504a3aac6e8f13c2f8b41647f1377d1afc4462044b`; the outer receipt SHA-256 is `a7c9a2c26af533aa3fbdf1f44cadef3a7e7ddbfafc0bde01ea6be11df1706bea`.

Two earlier Ubuntu attempts remain distinct. v1 was cancelled as **INVALID_CANDIDATE_STAGING**: an evidence-packaging source copy had briefly been created below the repository's HIA tree, so the unchanged all-HIA source capture correctly included 948 extra HIA files. Packaging cleanup removed that temporary copy before cancellation; no successful move is claimed. The [incident receipt](staging-incident-packaging-receipt.json) and [source reconciliation](staging-source-reconciliation.json) confirm that the canonical 4,504-input / 948-HIA candidate was restored byte-for-byte. v2 is **FAIL**: the seven snapshot/install methods passed, but four other component setups refused the externally set `RUSTC` environment variable. v3 removed only that launch override and reran the complete campaign; its compiler remained pinned by PATH.

The admitted-runtime PASS does not change the preserved host glibc 2.43 FAIL, establish glibc 2.43 parity, execute a new cold compiler bootstrap, or certify a GitHub-hosted CI run.

## Original-source and repository checks

The additional retained-Rust checks pass: workspace formatting, the complete offline locked Cargo graph, source-integrity refusal controls, project-boundary controls, all targets/features of the original Worker package, and strict workspace Clippy across all targets/features with warnings denied. All 1,715 tracked inputs under `trillionnium/` remain unchanged. See [the exact commands and receipt](rust-contract-checks/receipt.json). The full Rust runtime shard matrix was not rerun by this scoped check.

The separate whole-repository/Markdown check in `first-batch-final-checks-v1` remains **FAIL** in this partial checkout: the first missing historical link target is `evidence/pon-v1/README.md`. Its 58-test repository-control run has 57 passes and one setup/source error from that same absent target. The [failed checks](final-repository-checks-v1/receipt.json) and [link-availability audit](checkout-link-availability.json) remain retained. The attempted broad materialization was cancelled during partial-clone object lookup, before checkout writes; [its record](checkout-materialization-attempt.json) does not claim success. These observations do not invalidate the unchanged 4,504-input Worker campaign, and they do not establish a complete repository-truth PASS.

The reviewed emitter keeps its pinned raw final blank line; its local Git attribute exempts only the final blank-line style check. Raw command streams retain their original whitespace and are marked as exact evidence. No source or observation bytes were normalized to satisfy Git formatting.

## Retained evidence

- [Read run receipts](read-run-receipts.json)
- [Read source manifest](read-source-manifest.json)
- [Complete read archive manifest](read-complete-evidence.manifest.json)
- [Complete checks archive manifest](checks-complete-evidence.manifest.json)
- [Complete host failure archive manifest](general-worker-failed-evidence.manifest.json)
- [Complete admitted-runtime archive manifest](ubuntu-general-worker-complete-evidence.manifest.json)
- [Independent readback of the initial three archives](complete-archives-independent-readback.json)

Each manifest records ordered part sizes and SHA-256 digests. Concatenate parts in manifest order, verify the complete digest, then extract the xz-compressed tar. Failed and passing runs retain separate names. The checks archive also retains the actual new streaming object, producer receipt and symbol/disassembly evidence.

## Remaining scope

The inventory accounts for 538 kernels, 171 foundations and 948 HIA source files. All 26 original packages remain retained, with no accepted retirement. Nine project gates stay open: system I/O, persistent Node, cryptography, Node integration, service budget, cross-target support, model loop, consensus research and retirement. Ownership counts are not completion percentages.

This local record does not claim a hosted GitHub Actions run, new cold compiler qualification or complete end-to-end Node execution.
