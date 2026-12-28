# Ordered batch standalone qualification

`r4-report.json` is the final standalone source-bound execution record. It passed
all 6 test methods with no failures, errors or skips, including 923 original Rust
comparison cases on each native backend, 142 atomic-refusal cases per backend,
full retained capacity, real C and typed Rust static consumers, four negative
original-source integrity controls, and ten fresh-output boundary controls.

`r4-static-manifest.json` identifies the separately retained static archive.
Its object and archive identities match the archive executed by the full suite.
`r4-strict-job.json` preserves the exact remote command, authoritative successful
exit status, preflight output, format check, strict Clippy execution, four typed
Rust tests, and qualification output. The command uses Rust 1.95 and the pinned
HIA toolchain supplied through the job environment.

Earlier observations remain separate: r1 predates the corrected Selfhost u32
declaration and bounded typed input admission; r2 includes those corrections but
its additional strict Clippy run found a type-complexity warning, retained in
`r2-clippy-failure.log`. The named borrowed-input alias fixed that warning, with
strict Clippy and execution passing in r3. The subsequent independent review
found a symlink-parent/dotdot output-path guard gap. R4 closes that gap in both
build and qualification and verifies refusal before any output creation.

These records qualify the standalone source and static boundary. They do not
claim the ordinary Node has switched callers, SQLite ownership has moved, or
the full chain is native. The parent integration must execute its own exact
source and Cargo graph gates after changing the caller.
