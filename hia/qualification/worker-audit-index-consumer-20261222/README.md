# Complete Worker audit index consumer — 2026-12-22

This checkpoint connects complete native audit-index grouping and pretty-JSON
serialization to the actual ordinary Worker's selected `export-audit` path.
It follows the published display-consumer commit
`745ff985e0e3fd6205407ddb09856693f99a9492`.

## Behavior and preserved ordering

The selected path receives the original canonical selected export rows.
HIA constructs all eight maps, including lexical decimal task keys and
ordered duplicate hits. The new WIG2 entry owns leaf partitioning, grouping,
global ordinal rebasing and every merge. Rust checks complete WIX1 shape,
UTF-8, ordering, ordinal ranges and coverage without sorting or repairing
the result. The original native WIX1 serializer owns field order, indentation,
escaping and decimal formatting.

The actual order remains:

1. Decode and validate the complete ingress journal; select and project rows.
2. Finish writing the primary JSONL or Markdown file.
3. Build and strictly decode the complete native index.
4. Perform the retained first-task query.
5. Measure exact native JSON length, allocate, and emit the retained wire.
6. Write the index with the existing file operation.

The primary eighteen-field export, generic Rust index helpers, query behavior,
old tests and prior selected branches are retained. The original 64-row
grouping component and existing WIX1 serializer are unchanged. The selected
consumer has no host grouping, sorting, merging or JSON fallback. The default
branch remains the complete retained Rust behavior.

## Executed evidence

| Check | Result |
|---|---:|
| Default Worker unit tests | 407 |
| Selected Worker unit tests | 432 |
| Integration tests in each profile | 5 flush + 5 private submit |
| Complete formal Rust executions | 859 |
| Complete unfiltered formal suites | 6 |
| Strict Clippy and formatting | PASS in both profiles / PASS |
| Exact ELF integrity refusals | 38 |
| Existing actual audit CLI | 16 processes |
| Exact clock observations | 104 across both profiles |
| Additional actual index exports | 48 processes |
| Additional actual index queries | 30 processes |
| Build profiles | 1 selected, 1 unselected, 8 exact refusals |
| Source guards | 82 |
| Native/index CLI oracle tests | 27 |
| Independent Rust ABI tests | 10 |
| Separate high-cardinality Rust ABI test | 1 |
| Complete source union | 620: 618 formal + profile helper + migration registration |
| Native decision archive objects | 19 |
| Required ordinary / unit-test objects | 18 / 19 |

Independent ABI tests are separate from the 859 formal executions. Native
build receipts retain their original `EMITTED_NOT_EXECUTED` status; the later
formal and ABI reports provide the actual execution evidence.

The actual CLI uses the byte-identical ordinary test-profile executables from
the final formal run. Twelve complete fixture families cover empty and
excluded journals, all eight maps, duplicate ordering, 63/64/65 and
127/128/129 merge seams, 1,025 distinct groups, 100,000 selected rows and
67,104,768 bytes of original journal input. Each original `source.raw` and
`ingress.jsonl` copy, full output, index, query receipt and raw stream is
included. The near-limit case retains a 67,049,449-byte non-indexed text field;
it is not reduced to a fixture-sized input.

The separate high-cardinality ABI executes 100,000 distinct maximum-width
keys: 35,399,995 input bytes, 41,200,179 WIX1 bytes and 52,311,580 pretty-JSON
bytes. All eight maps and complete output bytes match the original oracle.
The original ten ABI tests are not rerun or relabelled as this extra case.
Complete full-domain Direct/Selfhost helper and isolated native observations
are also retained in the original design evidence.

## Source and artifact identity

All 620 source files agree byte-for-byte with the final qualification snapshot,
the independent index worktree and the main Git index. This includes the
reviewed migration registration and profile helper. The appended component
README is documentation outside that qualified union. The 28 reviewed source
changes remain frozen during packaging and are checked again against the
exact committed blobs after the original commit hook runs.

The previous sixteen decision objects remain unchanged. The selected archive
adds global WIG2 grouping, exact WIX1 measurement and the existing WIX1 emitter.
Both original clock objects and the separate clock archive remain unchanged.
The pinned Selfhost compiler and toolchain identities are preserved in every
native build receipt.

## Complete archive and honest failures

- [report.json](report.json) records scope, counts and preserved behavior.
- [qualification.json](qualification.json) is the unchanged final v8 report.
- [cli.json](cli.json) retains all 48 export and 30 query observations.
- [cli-formal-binding.json](cli-formal-binding.json) binds actual CLI workers and source bytes to the formal result.
- [source-index-binding.json](source-index-binding.json) retains the original 620-source integration binding.
- [integrity-controls.json](integrity-controls.json) retains all 38 ELF refusal controls.
- [profiles.json](profiles.json) and [profiles-formal-binding.json](profiles-formal-binding.json) preserve all ten actual configurations.
- [migration.json](migration.json) preserves the global migration state.
- [prevalidation.json](prevalidation.json) preserves the 82 source guards and 27 native/CLI oracle tests.
- [evidence-manifest.json](evidence-manifest.json) lists every archive member and its complete byte identity.
- [evidence.tar.xz](evidence.tar.xz) contains all original input trees, complete source snapshots, commands, receipts, raw streams, actual native objects and ELF files, complete large inputs/outputs, and the preceding publication history.

The fixed precommit history has 71 closed actual jobs: 55 succeeded and 16
failed. All original failures remain failures with their raw output and
metadata. The first complete formal attempt failed while compiling two
newly added fixture expressions; the next ran the suites but failed strict
Clippy on four new fixture conditions. The final pinned source passes the
complete qualification. Installation, source-registration, fixture syntax,
reader-pin and prevalidation failures and their explicit corrections remain
in separate unmodified evidence directories. They are not overwritten by
the successful final reports.

The runtime archive preserves all 497 original metadata files, including
actual request environments and exit witnesses, and 142 exact stdout/stderr
streams. It contains 364,539 stdout bytes and 9,648 stderr bytes. API JSON
representations are explicitly reserialized; metadata and stream bytes are
exact. Its seal operations are excluded from the fixed 71 qualification jobs.
The complete 207-file sixth publication evidence is included, retaining its
failed HTTP 408 push and later independently verified successful publication.

The outer archive covers every nested manifest and excludes its own manifest.
Every file is actually copied, hashed, compressed, unpacked and read back.
No already-qualified full suite, ABI test, CLI scenario or build-profile
qualification is rerun during packaging. Commit, exact committed-link gate,
bundle and remote-push receipts are sealed separately after publication.

## Remaining scope

This checkpoint qualifies the selected audit-index boundary and its actual
consumer. It does not retire the Worker or any legacy package. The original
64 MiB / 100,000-row journal limits, eight internal workers and 500 ms journal
lock deadline are unchanged. The 93,027,440-byte full-domain scratch bound
excludes other process allocations and does not close the service-budget gate.

Migration records 1,102 HIA source files, 558 native source units, 244 native
foundations, 26 accounted legacy packages and zero retirements. All nine global
gates remain OPEN: system I/O, persistent node, cryptography, node integration,
service budget, cross target, model loop, consensus research and retirement.
Whole Worker completion, whole-chain completion, production activation,
retirement acceptance and removal of the old stack remain false.
