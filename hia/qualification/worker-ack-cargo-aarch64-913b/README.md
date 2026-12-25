# AArch64 Ack Cargo and retained x64 qualification

This publication adds the explicit AArch64 Ack Cargo selection to the qualified Worker component set. The product changes are based on the published native Ack commit 74e9f0dbff721f79921ff39d0626f43d0eeb0ecf. The ARM qualification source checkout retains its independently observed cec8cf560a2c4e4f3b90593f84a82670e425f4ab parent.

## Actual executed coverage

The ARM run completed three configurations, three complete Worker suites per configuration, three ordinary builds, three test builds and three strict three-crate Clippy runs. The selected configuration binds 44 unique native objects, including the six Ack members with two clock members shared with the existing clock component. All nine original Ack tests remain in the selected roster. The default, feature-unselected and selected rosters contain 429, 429 and 513 tests respectively.

The retained x64 run completed two configurations, six complete Worker suites, two ordinary builds and two strict three-crate Clippy runs. Its complete source map has 10,833 entries. The ARM layout successor has 10,834 entries; these whole maps are not represented as identical. Every declared input of all seven retained x64 manifests is checked against both actual source maps.

The 92 actual compiled build-script invocations include the original 50 and 42 Ack additions: 17 positive cases and 75 expected refusals. Original command outputs, produced ELF files, complete dependency references, failures and durable runtime records are retained.

## Source identity and metadata

All executable source files match the ARM-qualified bytes. Two publication metadata files have explicit complete inverses: the migration ownership row classifies six Cargo build/generated inputs under cargo_integration_sources while retaining the original HIA callers and adding the layout helper; the current corpus ownership blob registration records that exact row. The unchanged original migration checker passes. The complete qualified source map and the publication map are therefore distinct.

The 8,765 inherited native Ack evidence files are preserved from the published parent. The new evidence namespace is independent.

## Reconstructing original evidence

Run python3 reconstruct_originals.py to verify every complete retained original. Use --output with a new directory to restore the regular original files, or --select with an exact logical label. Chunk identities, complete encoded bytes and complete reconstructed original identities are checked. Original source and copied-file permission observations remain separately recorded.

The current finite qualification reference set is complete. One historical native-publication binary Git index was originally recorded only by identity and was not found in the independently checked preservation scope. The historical-identity-only.json file states that limitation. Logical staged-path output is never represented as the missing binary index.

## Remaining scope

This is a component Cargo integration and compatibility result. TaskLock, Log and Ingress ownership in this Worker configuration remains on its original Rust routes. Whole Ack, whole Worker and whole chain qualification are not claimed. The remaining native Ack limitations include actual flush wiring, allocation-failure equivalence, panic source-location equivalence and ordinary Reader stdin coverage. All nine global migration gates remain open, 26 legacy packages remain accounted for and zero packages are retired. No deployment, canonical/main update or hosted CI result is claimed.
