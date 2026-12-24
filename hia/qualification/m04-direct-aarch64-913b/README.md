# M04 TCP frame component: native AArch64 Cargo integration

The `hia-tcp-frame-native` feature accepts the explicit
`TRNM_TCP_FRAME_PROFILE=aarch64-direct` profile on native Linux AArch64.
The ordinary `trnm-transport` Cargo build links the freshly emitted HIA
frame state machine and the three Linux syscall entries. The existing
`selfhost` profile remains available on native Linux x86-64.

The AArch64 build script verifies the exact manifest, archive, and all
28 producer source identities and modes before linking. A selected profile
requires matching native host and target, 64-bit little-endian geometry,
and explicit profile selection. Staged archives use exclusive creation or
an exact comparison with an existing regular file.

## Actual qualification

| Native configuration | Original library tests | Public TCP tests | Ordinary example | Clippy |
| --- | ---: | ---: | --- | --- |
| AArch64 default | 13 | 0 | passed | passed |
| AArch64 aarch64-direct | 13 | 8 | passed | passed |
| x86-64 default | 13 | 0 | passed | passed |
| x86-64 selfhost | 13 | 8 | passed | passed |

Both architectures built every crate target. The two example test
executables have empty test rosters; their counts remain zero.
The `tcp_frame_profile` ordinary example was separately built and executed
under each configuration.

AArch64 also executed the unchanged ten-test standalone suite, including
actual EINTR handling, slow input, frame limits, large raw transfers and
raw OS errors. Ten actual invocations of the Cargo-produced build script
rejected missing, unknown or incompatible profiles, wrong host or target,
changed producer bytes or modes, changed metadata, changed archive content,
and an inconsistent pre-existing staged archive. Initial and repeated
valid staging both passed.

The selected public-test and ordinary-example executables each contain
both complete native RX objects. Every HIA CALL26 relocation is bound to
its actual destination, including the abort PLT route. The default
executables omit all four selected native symbols. The original x86-64
archive was regenerated with the unchanged producer and remains
byte-identical; only its generated source manifest changed.

The AArch64 qualification checked 10,757 source files throughout the run.
The independent x86-64 run checked 2,977 files. The seven shared changed
Rust/build/manifest files were independently compared against both
qualified source cohorts. A previous x86-64 fixture omitted two unchanged
repository include files and stopped during compilation before test
execution. That failure remains recorded; the complete fixture passed
the original suites.

## Reproduction

With the locked dependencies present, run from `trillionnium` on native
Linux AArch64:

```sh
TRNM_TCP_FRAME_PROFILE=aarch64-direct cargo test --locked --offline -p trnm-transport --no-default-features --features hia-tcp-frame-native --all-targets
TRNM_TCP_FRAME_PROFILE=aarch64-direct cargo run --locked --offline -p trnm-transport --no-default-features --features hia-tcp-frame-native --example tcp_frame_profile
TRNM_TCP_FRAME_PROFILE=aarch64-direct cargo clippy --locked --offline -p trnm-transport --no-default-features --features hia-tcp-frame-native --all-targets -- -D warnings
```

Use `TRNM_TCP_FRAME_PROFILE=selfhost` for the retained native x86-64
configuration. The producer contract and archive regeneration commands
are in `../../platform/tcp_frame_aarch64_v1/CONTRACT.md`.

## Evidence and scope

`report.json` records the component result and original migration gate.
`arm64-qualified-report.json` and `x64-qualified-report.json` retain the
complete actual command journals, test rosters, binary identities and
loaded-code observations. Host-coordinate substitutions are listed in
`projection-manifest.json`; each was checked against an exact inverse.
Runtime terminal responses are retained in `runtime-terminals.json`.

`artifacts.tar.xz` contains the unchanged raw HIA object, Core document,
renamed step object, syscall object, static archive, source manifests,
AArch64 command streams and their identities. The producer receipt changes
only its output coordinate. Original Rust executables, unprojected reports,
failure records and process logs remain in the qualification workspace
under their recorded identities.

This increment qualifies the TCP frame component and ordinary Cargo
integration. The original migration checker reports nine open global
gates, 26 accounted legacy packages, and zero retired packages.
Full Node, full Worker, whole-chain native execution, and an AArch64
self-hosted compiler require their own complete qualification.
