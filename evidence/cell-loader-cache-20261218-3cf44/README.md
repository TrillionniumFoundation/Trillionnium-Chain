# Fixed-source audit and Cell loader metadata reuse — 2026-12-18

Baseline: `a5ddf8550c82248b027ba2ab20128adf86131e28` plus the four exact source files
listed in [the native validation result](RESULT.md). This evidence is limited to
that source/content identity and its recorded execution, not later commits or
full product qualification. The repository's sole plan links this increment.

## Actual native result

Official isolated Rust/Cargo 1.95.0, original default dev/test configuration,
--locked dependencies and CARGO_BUILD_JOBS=2: formatting PASS after a retained
first formatting failure; two added tests PASS; the complete release module
passes fifteen distinct tests, including those two; default-feature all-targets
strict Clippy PASS. The original normal release observer completes six cases and
twelve cold/warm phases, retaining its 120-second case deadline. All warm phases
use zero new network bytes. The other 988 package tests were not run.

The final 16 MiB case takes 48.001017 seconds cold and 68.218408 seconds warm.
This slow observation remains included. Metadata-only timing demonstrates the
removed repeated metadata work; it does not measure network TPS, model efficacy,
training throughput or a paired whole-pipeline speedup. See all samples in
[metadata timing](metadata-timing-summary.json) and
[normal observer results](normal-observer-summary.json).

## Original evidence

[The byte-identical native archive](cell-loader-native-validation-a5ddf855.tar.gz)
contains 50 files: original stdout/stderr, before/after source and Cargo identities,
actual tool output, command timing/exit status, source snapshots, ELF hashes and
the initial formatting failure. SHA-256:
`75fa51aed77144c91d8281a1509d5ca605d9d10d737559e4a0c34da6a404b9bd`.

The 28 original project-boundary source-control tests passed. The first full PQ
source-control invocation was terminated by its outer 240-second harness cap;
it is not a completed suite or PASS. Its captured prefix and exact outcome are
retained under [source-controls-first-attempt](source-controls-first-attempt/results.json).
This harness cap is distinct from the unchanged native observer deadline.
A later full-suite result must be recorded separately and must not replace this
failed observation.

## Scope and design artifacts

[The system audit](../../docs/development/specs/pon/system-audit-20261218-3cf44/audit.zh-CN.md)
separates current implementations, historical evidence, actual new executions,
conditional derivations and unresolved obligations. The companion Cell receiver
contract and JSON Schema are DRAFT_NOT_IMPLEMENTED. Schema syntax validity does
not validate signatures, causal links, actual model consumption or deployments.

The current CI snapshot and static source inventory are retained as evidence,
not relabelled as repaired CI. No frozen historical manifest, deployment,
activation flag, trust root, key or service is changed by this increment.
[Document provenance](final_document_provenance.json) records only the final
reference-link spacing correction and byte-identical schema copy; the original
agent design evidence retains its original file identities.

## Completed source-control validation

[The complete source-control archive](pq-source-integrity-candidate-119-a5ddf855.tar.gz)
contains 37 files, 92,054 bytes; SHA-256
`390bf112069f99c9c8d675173beb49089949a671c62d4346518b929c67e8b369`.
The [structured summary](source-integrity-summary.json) records all attempts:
original 117/117 PASS; candidate first attempt stopped by the workspace capacity
monitor after 42 completed tests, exit -15; unchanged candidate full rerun
119/119 PASS, zero skipped, exit 0, unittest 1003.209 seconds. The first 240-second
outer harness timeout is also retained. The final invocation uses the same
repository cwd, complete command and seven unchanged Python source dependencies;
only supervision logs and the capacity monitor use the actual fixture tmpfs.
The outer 3600-second cap and all original protocol/test semantics remain.

The new required scope has 29 explicit paths and two independent literal-roster
controls. An earlier focused run passed eight controls, including those two;
it is a subset observation, not eight additional unique full-suite tests.
These are source-integrity unit results. Actual full-corpus file reading, Git
publication, cryptographic acceptance and product qualification remain distinct.
## Concurrent V47 review and source-routing repair

The [dependency identity review](concurrent-da-dependency-identity-5be21c02.json)
binds the unchanged DA inputs across a5ddf855 and 5be21c02, both with the exact
same four-file cache patch. The original native executions retain their original
source identity; no new M12, platform or feature qualification is inferred.

The [source-routing evidence package](inventory-source-gate-evidence.tar.gz)
retains 40 files and all three original CI observations, candidate workflow
bytes, exact-event/YAML checks and V47 comparison. Its SHA-256 is
`794d75c8b8ce983aebe44b88f44f3ea677f99fd4d22010abe2285a539f4f6bb6`.
Two workflows now route frozen checks through the unchanged genuine-donor
carrier, and retain their original native lanes and deadlines. The prior
carrier success is historical at a5ddf855; merged-commit CI must still execute.

## Merged workspace formatting

The [merged formatting summary](merged-workspace-fmt-summary.json) records the
original all-workspace check with Rust 1.95.0: exit 0, 35.046737 seconds,
1,907 materialized Rust/format input identities unchanged. The separate list of
798 unmaterialized historical/non-workspace entries is retained without claiming
they were checked. No package was explicitly omitted, no source was formatted,
and no native build/test was run by this gate. The
[compact raw evidence](merged-workspace-fmt-evidence.tar.gz) has SHA-256
`3443efbfb19c1c9caf3649ab3f2ed82b602d590776967d8517fda97362f224ae`.
