# Linux AArch64 Worker process I/O, clock and decisions

This increment qualifies the existing ordinary Worker with six explicitly selected native profiles. The selected AArch64 executable contains eight process-I/O objects, two clock objects and thirty decisions objects. Its default and feature-only configurations retain their original implementations. The existing x86-64 selfhost implementations remain independently qualified.

The parent is `57c29b66ab14d73fd86d348751b66be158fc6e8b`. The complete qualified snapshot contains 10,780 files. Its source-map SHA-256 is `3b651357784a51ad304be88eb714028768d2ecedea77f29dfa4336572e256b55`.

## Actual complete Worker execution

Each row includes the complete Worker unit suite and both original integration suites, with the original 240-second suite deadline and one test thread.

| Native target | Configuration | Unit tests | Integration tests | Total | Strict Clippy |
| --- | --- | ---: | ---: | ---: | --- |
| Linux AArch64 | Default | 419 | 5 + 5 | 429 | Pass |
| Linux AArch64 | Candidate features without profiles | 419 | 5 + 5 | 429 | Pass |
| Linux AArch64 | Six direct profiles selected | 494 | 5 + 5 | 504 | Pass |
| Linux x86-64 | Default | 419 | 5 + 5 | 429 | Pass |
| Linux x86-64 | Six existing selfhost profiles selected | 494 | 5 + 5 | 504 | Pass |

The AArch64 runs therefore execute nine complete suites and 1,362 tests; the x86-64 runs execute six complete suites and 933 tests. Every row includes a real ordinary Worker build and strict Clippy across Worker, its boundary crate and types with warnings denied. Original workspace formatting passes on both targets.

The retained observations include all fifteen paired Log branch comparisons, fifty-two clock-vector pairs, four ordinary CLI pairs, complete boundary-library execution, selected RX object-body binding, and unselected symbol absence. These are actual executions of the recorded binaries.

## Explicit selection and actual slice lengths

The AArch64 selection uses the existing clock, decisions, group-signal, pidfd, pipe-drain and waitid candidate features. Each corresponding TRNM_WORKER_*_PROFILE variable is explicitly set to aarch64-direct. The captured Cargo commands, environment and locked dependency graph are preserved in the evidence.

The thirty decisions entry wrappers use the actual borrowed Rust slice lengths. The original verified program Core, every non-entry helper and its relocation targets are preserved alongside the original 1 MiB bounded-reference objects. The fixed shared direct-target API is unchanged. Native guards exercise 630 refusals, eighteen valid calls, five original bounded-reference refusals, hardware address-overflow cases, guard pages, read-only input and large inputs above the former fixed extent.

The final ELF checks reject dynamic definitions and references for all thirty decisions names, including the optional retry policy. They also bind each actual allowed import, CALL26 destination, private function and complete text image. Real native fixtures cover twelve dynamic-symbol refusals and eight object/import refusals.

## Fifty actual compiled build-script checks

The already qualified Cargo build-script executables run fifty fresh cases against an isolated exact source fixture: ten successful invocations and forty refusals. The refusal count comprises twenty-seven configuration cases, eleven source-integrity cases and two existing-output archive refusals.

The original Worker always emits the test-context cfg worker_log_consumer_tests. The checks preserve the exact ordered seven-cfg selected output and the exact one-cfg inactive output. This test-context flag does not select a native owner. The boundary crate retains its separate exact cfg lists.

Clock and decisions reject damaged pre-existing output archives. The existing process-I/O writer instead rewrites its own OUT_DIR archive after verifying every input, and then reads it back. The final case preserves the damaged input and proves that the real writer restores the complete original 61,066-byte archive. Input-integrity checks remain in effect.

## Source identity and retained failures

The source history preserves the full original bounded objects and receipts, exact source inverses, nine canonical formatter-only changes, fresh original x86-64 source collectors, and the four changed generated compatibility files. All six original x86-64 archives remain byte-identical.

The qualified source snapshot remains frozen. Publication appends this result to the sole plan, updates seven existing source-object pointers in the original corpus, and adds this evidence directory. The sole plan, corpus and evidence directory are outside all nine actual native/compatibility input domains. The publication source gate checks those domains again and records the complete post-qualification document changes separately.

Earlier failures remain failures: the first ARM run exposed the fixed slice extent and a noexec temporary-directory problem; a later outer controller used the wrong guard-report field/count. The first x86-64 run exposed an empty-list interface assumption, and the second reached the inherited workspace-format failure. Build-script controls also retain the omitted test-context cfg and incorrect process-I/O staging expectation. Final successful runs and the exact corrective source/control layers are separate records.

## Evidence

[qualification-summary.json](qualification-summary.json) gives the actual counts, original report identities, source bindings, runtime references and limits. [evidence-index.json](evidence-index.json) identifies every package and the exact reports inside it. [qualified-source-map.json.gz](qualified-source-map.json.gz) contains the original full qualified source map. [peer-reviews.json.gz](peer-reviews.json.gz) preserves the finite independent reviews and their stated limits.

The four packages retain original record bytes and POSIX file modes. Their embedded evidence-index.json maps every archived record to its original path, byte length and SHA-256. Archive owner/time metadata is normalized; original record contents are preserved. Explicit Cargo working-directory and linked-binary exclusions are recorded in the package inventories. The original qualified binaries remain identified in the full reports.

- [arm64-qualification-originals.tar.gz](arm64-qualification-originals.tar.gz)
- [x64-qualification-originals.tar.gz](x64-qualification-originals.tar.gz)
- [source-history-and-runtime-originals.tar.gz](source-history-and-runtime-originals.tar.gz)
- [retained-failures-originals.tar.gz](retained-failures-originals.tar.gz)

## Remaining whole-project work

This is a qualified incremental integration. TaskLock, Ack, Log and Ingress owners are outside this increment and retain the implementations selected by the parent source. The whole Worker 9/27/36 matrix, its full service budgets, whole-chain qualification, package retirement and production activation are not claimed. The original migration inventory retains nine open global gates and zero retired packages.
