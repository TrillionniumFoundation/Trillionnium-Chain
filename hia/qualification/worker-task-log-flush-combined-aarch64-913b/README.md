# Task-lock, Log and Flush Cargo integration on AArch64 and x64

This increment integrates the published wide-input TaskExecutionLock owner with
the qualified Log, Ack, Decisions, clock, process-I/O and Flush mutation Cargo paths at parent
`65fffd6dcb332e5c0a4d522a2d8d6a73e6e5d1b7`. The 10,931-file ARM, x64 and
publication source maps are identical in complete bytes and physical modes.
All 77 product changes, including 40 new paths, were fixed before qualification.
There is no postqualification product-code, metadata or formatting projection.

## Actual qualification

Each architecture completed three configurations and all three original Worker
suites in each configuration: nine suites and 1,382 test executions per
architecture. Each also completed three strict Clippy runs covering the original
three crates. Default and feature-only configurations retain their original Rust
paths. Explicit selected configurations bind 48 unique native objects. The two
Log objects share the six Ack objects, the Reader/cache and the sole linker
script; the shared clock objects are counted once. The original five Task-lock,
nine Ack, seven Log and six Flush mutation tests remain present.

The ARM matrix retained all 284 commands and both complete streams for every
command. Its two expected configuration failures remain expected failures.
The x64 matrix retained all 175 commands and 350 streams, including eight
expected refusal outcomes. All ten original x64 component archives remain
byte-identical after their real producers refreshed the source metadata.
Both architectures retain the ordinary CLI, clock comparisons, boundary tests,
Log comparisons, original service budgets and canonical formatting checks.

Separate actual controls exercised the compiled build scripts. All 204 original,
Ack, Log and Flush controls passed their exact outcomes: 33 positives and 171
refusals. The prior controls remain intact and the Flush cases are explicit. The original
six Task configuration/source refusals also passed, together with their two
toolchain observations. These controls retain explicit selection, source,
archive, metadata, staging and shared-linker ownership checks. They do not replace
the complete Cargo suites.

The Task package retains its actual slice extent entry, complete original Core
and non-entry functions, its bounded reference, the original native guard
observations and its actual C/C++ and full-image binding evidence. The fixed
shared compiler API and previously frozen component objects remain unchanged.

## Scope

This qualifies the stated Task-lock, Log and Flush Cargo configurations and retained
x64 compatibility. The Ingress owner still follows the original Rust path in
this combination. Whole Log, whole Worker and whole-chain qualification remain
open. No activation, GitHub-hosted CI success or package retirement is claimed.
All nine global migration gates and all 26 legacy packages remain accounted for.
The original deadlines, test assertions and failure records remain unchanged.
Other published foundations are not implicitly included in this combination.

## Complete original evidence

The frozen Mac evidence inventory contains 38,766 files and its finite current
reference census contains 35,872 entries. The independently reconstructed x64
inventory preserves 2,858 originals and all 1,058 current references. The final
artifact manifest records the exact combined counts, including publication
controls, native tool originals and later runtime records.

Every retained whole file is bound by byte count, SHA-256, physical mode and its
complete object identity. Equal files are compared byte-for-byte before
deduplication. Deterministic gzip is a reversible storage encoding. Object chunks
are at most 8 MiB, and every new Git evidence file is at most 16 MiB. The existing
artifact storage schema and reconstruction program are retained unchanged.

The complete original current-reference JSON is independently preserved as the
`publication-admission/complete-current-reference-closure.json` artifact.
If its readable public view exceeds the per-file bound, compact JSON is used.
When the complete compact form also exceeds that bound, its bytes are split into
ordered parts of at most 8 MiB. In that case, `current-input-resolution.json`
is a descriptor containing every part identity and byte offset. Concatenating
the parts reproduces the entire compact JSON exactly, including array order.
The complete original JSON remains independently reconstructable with its
original physical mode. The original, public and reassembled identities,
encoding, parts and retained-original label are recorded in
`current-input-resolution-view.json`. This changes evidence storage only.

Original successes, failures, requests, launches, terminal witnesses and streams
are retained without changing failed outcomes. This includes earlier source and
metadata admissions, exact Git-index observations, the incorrectly bound
read-only observation and incomplete original-input collection. Both incomplete current-closure attempts remain
retained: one rejected a duplicated evidence label; the other reported 39 old
x64 IO command originals. Those 39 files were subsequently captured from their
actual historical paths with exact identities, original modes and durable runtime. The missing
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
`current-input-resolution.json` contains the complete current-reference data or
its ordered-part descriptor; every entry resolves to a complete retained original. Reconstruction does not run qualification or activate a
deployment.
