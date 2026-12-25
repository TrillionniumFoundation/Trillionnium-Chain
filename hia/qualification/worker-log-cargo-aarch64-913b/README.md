# AArch64 Log Cargo integration and retained x64 compatibility

This increment adds explicit AArch64 Log selection to the ordinary Worker Cargo
build at published parent `02b71a0b98d5b0600b30108201cd1c7c27145034`.
The complete qualification and publication source maps contain 10,849 files and
are identical in bytes and physical modes. The ARM and retained x64 executions
also used the same complete source map. All 36 changed product paths, including
seven new paths, were fixed before qualification. There is no postqualification
code, metadata, formatting, or source-coordinate projection.

## Actual qualification

The AArch64 run completed three configurations and all three original Worker
suites in each configuration: nine suites and 1,371 test executions. All three
strict Clippy runs covered the original three crates. The default and
feature-only paths retain the original Rust implementation; the selected path
links 46 unique native objects. The two Log objects share the six Ack objects and
the same Reader/cache and sole linker script. The two shared clock objects are
counted only once. The original seven Log and nine Ack tests are retained.

The retained x64 run completed two configurations, six full Worker suites,
942 test executions, two strict Clippy runs, and 154 commands with their exact
expected exits. All eight original x64 archives remain byte-identical after the
real original producers refreshed their source metadata. Both architectures
retain the ordinary CLI, clock comparison, boundary, Log comparison and
canonical format checks recorded in their complete reports.

A separate run exercised the actual compiled build-script executables.
All 147 controls passed their exact expected outcomes: 27 positives and
120 refusals. This includes the original 50 controls, 42 Ack controls, and
55 additional Log controls. It checks explicit selection, complete source and
archive bindings, metadata, existing staged objects, shared ownership and the
original link-script contract. It does not rerun or substitute the Cargo suites.

## Scope

This qualifies the stated Log Cargo configurations and retained x64
compatibility. Task-lock and ingress owners still use the original Rust paths
in this configuration. Whole Log, whole Worker and whole-chain qualification
remain open. No production activation, GitHub-hosted CI success or package
retirement is claimed. All nine global migration gates and 26 legacy packages
remain accounted for. The original product deadlines and test assertions remain
unchanged. Other independently published foundations are not implicitly combined
or treated as qualified by this increment.

## Complete original evidence

The frozen Mac evidence inventory contains 3,276 files, and its finite current
reference census contains 7,943 entries. The separately reconstructed x64
inventory preserves all 4,272 originals and all 1,226 current input references.
The final artifact manifest records the complete combined counts, including
publication controls, native tool originals and later runtime records.

Every retained whole file is bound by byte count, SHA-256, physical mode and its
complete object identity. Equal whole files are compared byte-for-byte before
deduplication. Deterministic gzip is only a reversible storage encoding.
Object chunks are at most 8 MiB and every new Git evidence file is at most
16 MiB. Original success, failure, request, launch, witness and stream records
are retained without relabelling failures. The missing fixed-image attempt,
its exact-ID recovery, the first incomplete tool inventory and subsequent
collector variable error remain available.

The four official supplemental Rust tools are checked against their original
complete archive members; rustdoc is retained from the same immutable image
and matches the actual qualification identity. Native and host mode observations
are preserved separately. Diagnostics about the environment do not claim that
private global settings were qualification inputs or that their contents were
published. Transitive historical ancestor input materialization is not claimed.

Verify every retained object without restoring files:

```sh
python3 -B reconstruct_originals.py
```

Restore regular originals into a new directory:

```sh
python3 -B reconstruct_originals.py --output /absolute/new/originals-directory
```

`report.json` records the actual scope.
`source-qualification-binding.json` binds the source identity and exact
published-parent delta. `current-input-resolution.json` resolves each current
reference to a complete retained original. Reconstruction does not rerun
qualification or activate a deployment.
