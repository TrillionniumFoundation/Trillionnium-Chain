# Task-lock and Log Cargo integration on AArch64 and x64

This increment integrates the published wide-input TaskExecutionLock owner with
the qualified Log, Ack, Decisions, clock and process-I/O Cargo paths at parent
`bc52cc732def54b2232ebc21377bb587f4646fc4`. The 10,883-file ARM, x64 and
publication source maps are identical in complete bytes and physical modes.
All 66 product changes, including 34 new paths, were fixed before qualification.
There is no postqualification product-code, metadata or formatting projection.

## Actual qualification

Each architecture completed three configurations and all three original Worker
suites in each configuration: nine suites and 1,376 test executions per
architecture. Each also completed three strict Clippy runs covering the original
three crates. Default and feature-only configurations retain their original Rust
paths. Explicit selected configurations bind 47 unique native objects. The two
Log objects share the six Ack objects, the Reader/cache and the sole linker
script; the shared clock objects are counted once. The original five Task-lock,
nine Ack and seven Log tests remain present.

The ARM matrix retained all 284 commands and both complete streams for every
command. Its two expected configuration failures remain expected failures.
The x64 matrix retained all 175 commands and 350 streams, including eight
expected refusal outcomes. All nine original x64 component archives remain
byte-identical after their real producers refreshed the source metadata.
Both architectures retain the ordinary CLI, clock comparisons, boundary tests,
Log comparisons, original service budgets and canonical formatting checks.

Separate actual controls exercised the compiled build scripts. All 147 original,
Ack and Log controls passed their exact outcomes: 27 positives and 120 refusals,
comprising 50 original controls, 42 Ack controls and 55 Log controls. The original
six Task configuration/source refusals also passed, together with their two
toolchain observations. These controls retain explicit selection, source,
archive, metadata, staging and shared-linker ownership checks. They do not replace
the complete Cargo suites.

The Task package retains its actual slice extent entry, complete original Core
and non-entry functions, its bounded reference, the original native guard
observations and its actual C/C++ and full-image binding evidence. The fixed
shared compiler API and previously frozen component objects remain unchanged.

## Scope

This qualifies the stated Task-lock and Log Cargo configurations and retained
x64 compatibility. The Ingress owner still follows the original Rust path in
this combination. Whole Log, whole Worker and whole-chain qualification remain
open. No activation, GitHub-hosted CI success or package retirement is claimed.
All nine global migration gates and all 26 legacy packages remain accounted for.
The original deadlines, test assertions and failure records remain unchanged.
Other published foundations are not implicitly included in this combination.

## Complete original evidence

The frozen Mac evidence inventory contains 4,217 files and its finite current
reference census contains 12,569 entries. The independently reconstructed x64
inventory preserves 7,011 originals and all 1,884 current references. The final
artifact manifest records the exact combined counts, including publication
controls, native tool originals and later runtime records.

Every retained whole file is bound by byte count, SHA-256, physical mode and its
complete object identity. Equal files are compared byte-for-byte before
deduplication. Deterministic gzip is a reversible storage encoding. Object chunks
are at most 8 MiB, and every new Git evidence file is at most 16 MiB. The existing
artifact storage schema and reconstruction program are retained unchanged.

The complete original current-reference JSON is independently preserved as the
`publication-admission/complete-current-reference-closure.json` artifact.
If its readable public view exceeds the per-file bound, that view uses compact
JSON while preserving the complete ordered data. The exact original and public
identities, encoding and retained-original label are recorded in
`current-input-resolution-view.json`. This affects evidence presentation only.

Original successes, failures, requests, launches, terminal witnesses and streams
are retained without changing failed outcomes. This includes earlier source and
metadata admissions, exact Git-index observations, the incorrectly bound
read-only observation and incomplete original-input collection. The missing
qualified linker was captured from the same immutable ARM image and matched its
complete qualification identity. Its first strict image-inspection comparison
failure is retained alongside the complete inverse for the observed omission of
17 empty metadata fields. Neither that capture nor evidence assembly reruns the
product qualification.

Native and host mode observations remain distinct. All actually used official
tool originals are preserved by their exact qualified identities. Diagnostic
environment observations do not imply that private global settings were product
inputs or that their contents were published. Complete materialization of every
transitive historical ancestor reference is not claimed.

Verify every retained object without restoring files:

```sh
python3 -B reconstruct_originals.py
```

Restore regular originals into a new directory:

```sh
python3 -B reconstruct_originals.py --output /absolute/new/originals-directory
```

`report.json` records the actual scope. `source-qualification-binding.json`
binds the whole source identity and exact published-parent delta.
`current-input-resolution.json` resolves every current reference to a complete
retained original. Reconstruction does not run qualification or activate a
deployment.
