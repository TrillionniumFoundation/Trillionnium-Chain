# TaskExecutionLock: explicit ARM64 static Cargo integration and retained x64 compatibility

This qualification publishes an opt-in Linux AArch64 static TaskExecutionLock profile and verifies the retained x86-64 selfhost profile on the same complete 10,811-file source graph. The preceding callable File, JournalLock and TaskExecutionLock foundations remain in the parent commit, 4686142cd6e482d9d397927aa21db425a922deb7.

The current source and original artifacts are bound by the [publication report](report.json), [original source gates](source-publication-gates-original.json), [ARM matrix](arm-cargo-qualification-original.json), and [x64 matrix](x64-cargo-qualification-original.json).

## Actual complete Worker test matrices

Each architecture ran fresh ordinary builds, complete test builds and all three original Worker suites in each configuration. The selected configuration adds the original five TaskExecutionLock tests. No test filter or reduced test roster was used.

| Architecture | Configuration | Actual passed tests | Full suites | Strict Clippy |
| --- | --- | ---: | ---: | --- |
| AArch64 Linux | default | 429 | 3 | passed |
| AArch64 Linux | feature enabled, profile unselected | 429 | 3 | passed |
| AArch64 Linux | selected aarch64-direct | 434 | 3 | passed |
| x86-64 Linux | default | 429 | 3 | passed |
| x86-64 Linux | feature enabled, profile unselected | 429 | 3 | passed |
| x86-64 Linux | selected selfhost | 434 | 3 | passed |

That is 1,292 actual test executions per architecture, 18 complete suite executions across the two architectures, and six strict Clippy runs across the three original crates. The original full workspace formatting gate, handwritten-helper formatting gate, Log observation comparisons, ordinary programs before and after test builds, and all six configuration/binding refusal controls passed on each architecture. The original 240-second suite deadline, single test thread and product timing budgets were preserved. Empty boundary-crate test rosters are recorded separately and do not count as functional test coverage.

The actual ordinary, unit, integration and build-script ELF files are retained. The independent library observers preserved every one of the 20 recorded local Rust library artifact events on each architecture, with no missing originals. Native mode and link-count observations remain separate from portable evidence-file modes.

## Product source and explicit original x64 source closure

The ARM static package retains its complete 43-input native source closure, four generated Cargo artifacts, original four C11/C++17 consumer executions and 18 native binding refusals. The Cargo selector is explicit: the Worker feature is worker-task-lock-candidate and the AArch64 profile is TRNM_WORKER_TASK_LOCK_PROFILE=aarch64-direct. Default and feature-only builds retain the original Rust behavior. The retained x64 profile uses the existing selfhost selector.

The new public compatibility module reuses the original Task v5 producer and validators. Its source set contains all 385 original inputs and 41 additional explicit inputs, for 426 complete physical identities. The additional set closes the current ARM selectors, generated metadata and the compatibility entry itself. It does not replace physical source names or relax the original source assertions. The old literal manifest's real stale-source rejection is retained, along with the positive explicit interface and all 33 negative interface cases. Temporary source-collector adaptation is restored both normally and on exceptions.

The original x64 archive and linker script remain byte-identical. The actual original producer and its four static consumers passed; only the original generated source manifest and binding needed identity refresh.

## Exact qualification-to-publication mapping

The publication adds ten product files and changes thirteen existing product files. All 23 code and generated-product files are byte-identical to the files used by the final ARM and x64 qualifications. Nine inherited Rust files were previously normalized by the actual canonical formatter; their exact original and formatted bytes are retained, and both final full matrices use the formatted source.

The parent already contains the three published File, JournalLock and TaskExecutionLock foundation ownership rows. Those ownership metadata bytes are inherited unchanged. The existing source-identity corpus changes only six already-present blob tokens to register the actual qualified formatted files. No other corpus bytes, historical records, parameters or assertions change. This mechanical registration is the twenty-fourth product path. The original development plan remains unchanged.

The complete [qualified source map](qualified-source-map.json), [publication core source map](publication-core-source-map.json), [full materialized publication source map](publication-source-map.json), and [exact metadata/source identity inverse](exact-source-identity-projection.json) distinguish these states. All 3,911 inherited foundation evidence paths remain unchanged.

## Complete original evidence

The [artifact manifest](artifact-manifest.json) records every retained original, including controls, inputs, original runtime responses, complete stdout/stderr, source intervals and inverses, actual executables, archives, local Rust libraries, and the original test bodies. Failed attempts remain failed records. These include the earlier workspace-format failure, the x64 admission failure concerning the declared optional boundary dependency, and the two Mac source-transition failures caused by the host Python and Linux-tool interfaces. Their later corrected controls and fresh executions are distinct records.

Objects are deduplicated only after full byte equality checks. Compression is lossless, object chunks are at most 8 MiB, and every new Git file is at most 16 MiB. [Reference coverage](artifact-references.json) maps native artifact references to retained bytes, including exact inherited originals and portable desktop copies. Build caches may be omitted only with the actual referenced executable/library originals independently retained.

Run the following command from this directory to verify every original without writing reconstructed files:

    python3 -B reconstruct_originals.py

To reconstruct the retained regular originals, use a new destination:

    python3 -B reconstruct_originals.py --output /absolute/path/to/new-directory

Deliberately malformed filesystem fixture topology remains in its own archived form. [The independent reconstruction result](reconstruction-verification.json) records the complete verification performed before publication.

## Scope

The ARM static TaskExecutionLock path owner remains bounded by its declared 1,048,576-byte capacity and the qualified Linux ABI/page assumptions. This evidence does not establish unbounded-path equivalence, complete Worker native ownership, complete-chain equivalence, self-hosted AArch64 compiler completion, or production activation.

The original migration checker still accounts for 26 legacy packages, zero retired packages and nine open global gates. The publication uses the original source, staged, hook and exact-commit-link gates, ordinary non-forced Git transport, and Git plus GitHub readback. It does not claim a GitHub-hosted CI run.
