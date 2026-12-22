# Complete Worker Markdown consumer — 2026-12-22

The actual ordinary audit export now calls three existing HIA kernels for table
tokens, escaped cell fragments and numeric reputation fragments. All 18 columns
retain their original order. The caller still creates the file, materializes the
complete string, performs one `write_all`, and then writes the index. Chunking
introduces no new cell or complete-report limit.

## Executed acceptance

| Check | Actual result |
| --- | --- |
| Default complete Worker | 407 unit + 10 integration tests PASS |
| Selected complete Worker | 420 unit + 10 integration tests PASS |
| Total actual Rust test executions | 847 across six unfiltered suites |
| Retained tests removed | 0 |
| Original-source recovery and mutation guards | 60 PASS |
| Native and original oracle suites | 12 PASS |
| Strict Clippy and workspace rustfmt | Both profiles and workspace formatting PASS |
| Actual build-script configuration checks | 10 PASS |
| Actual audit CLI | 16 invocations; full input, exports and indexes match |
| ELF role and executable mapping refusals | 23 PASS |
| Qualified source files matched to staged Git objects | 587 |
| Migration inventory | 1,100 HIA files; 558 source units; 242 foundations; 26 original packages accounted for |

The archive contains fourteen native decision objects. Ordinary Worker artifacts
require thirteen production entries; the unit-test image also requires the
retained scalar retry policy. Any policy retained in an ordinary image still
receives complete-code and executable-mapping inspection. Both separately bound
clock entries remain checked. The original eleven decision code regions are
unchanged. Native generation records retain `EMITTED_NOT_EXECUTED`; execution
acceptance comes from the complete Worker qualifier and actual CLI observations.

The two new Rust tests compare 597 typed rows, every byte-sized reputation value,
signed and unsigned edge cases, missing and empty cells, and escaping with
Unicode and NUL. A separate cell exceeds one MiB before escaping and two MiB
after escaping; UTF-8 scalars and CR/LF cross fragment seams. Actual CLI fixtures
also include oversized request IDs, excluded records and a small intervening
record. Full JSONL, Markdown and both index files match the original mode.

Table-token and full-composition oracle suites run Direct and pinned Selfhost.
Cell and numeric fragment ABI suites use pinned Selfhost. All original test
bodies and historical hashes remain unchanged; exact named integration inverses
recover the original audit source and renderer.

## Complete evidence

- [report.json](report.json) records the scoped outcome and archive identity.
- [qualification.json](qualification.json) retains the full formal v5 result.
- [profiles.json](profiles.json) retains the ten actual configuration observations.
- [validation.json](validation.json) retains source guards, native/original tests and inventory checks.
- [entry-role-controls.json](entry-role-controls.json) retains all exact refusal diagnostics and byte edits.
- [source-index-binding.json](source-index-binding.json) binds all 587 inputs to their staged Git blobs.
- [prequalification-staging.json](prequalification-staging.json) records the reviewed source-pin and publication updates.
- [migration.json](migration.json) gives the unchanged whole-chain gate status.
- [evidence.tar.xz](evidence.tar.xz) retains every listed source snapshot, native object, actual executable, command stream and CLI file.
- [evidence-manifest.json](evidence-manifest.json) identifies every regular archive member, including nested manifests.

The archive includes all twelve original runtime-job observations: ten succeeded
and two failed. One early source-sync canonical-format assertion stopped before
writes. After all ten configuration checks passed, the outer summary helper
read `cases` instead of the actual `refusals` field and failed; the corrected
summary reused the completed results without repeating tests. Both failures,
the successful correction, and the entire prior publication record are retained.
The outer archive manifest excludes only itself. Only each evidence tree's
root-level ephemeral `tmp` directory is omitted; no nested manifest is dropped.

## Reproduction and next integration

Use [the component commands](../../platform/worker_decisions/README.md), the
retained Hepta commit f33d8da316de8fdf27b504371f1a5310997ff548, Selfhost compiler
SHA-256 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54,
Rust/Cargo 1.95.0, the original lockfile and process-local `umask 077`.
Cargo target directories were reused; all six complete suites and all actual
artifact inspections ran. Qualified source snapshots preserve their bytes and
owner execute permission; the source-index record also retains exact Git modes.

This batch closes the active Markdown consumer integration. All nine global
gates remain OPEN and no original package retirement is accepted. The next
batch executes current decisions, task state and clock together in the actual
Worker, with independent full-roster and original CLI comparisons.
