# W1 primitive observer: Desktop build provenance

This directory preserves the complete [Desktop build packet](desktop-build-provenance.tgz) for the fixed W1 primitive observer. It provides a compiled input for a later Colab observation. No observer execution or Colab measurement is recorded by this build step.

The separate [completed Colab CPU observation](COLAB_RESULT.md) now preserves all 32 measured samples and 2 warmups, together with the original output packet. This page and its build-only flags describe the historical compilation step; the execution has its own source-bound record and limited claim.

## Fixed build and retained evidence

- Source baseline: `358568c4b1c409bb6aea861235f0a465dca8cc5d` ([workspace manifest](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/Cargo.toml)).
- Host: Desktop, Linux x86_64; Rust and Cargo 1.95.0.
- Invocation: `cargo build --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --example pon_w1_primitive_cost_audit_v1`.
- This is the original release invocation, without extra feature or profile arguments. The builder rejects its listed compiler/profile environment overrides.
- The before/after tracked-source maps contain the same 2,915 entries. The retained original Cargo.lock and resolved graph cover 29 workspace members and 186 packages / resolve nodes.
- The observer is an additional recorded example in an isolated build checkout. The tracked production sources remain unchanged; the observer is not represented as part of the baseline commit.
- Recorded build time: 366.8244553087279 seconds. This is compilation time.

All 52 original archive members are retained. The 51 content files were checked against artifact-manifest.json, and the complete compressed packet is bound by its SHA256. It contains the observer, builder, raw command output, source maps, resolved Cargo metadata, original lockfile, ELF and gzip copy, environment record, and build result. No member was removed or regenerated for this copy. The source members are public Chain observer/build code; private Hepta source is not included.

| Artifact | SHA256 |
|---|---|
| desktop-build-provenance.tgz (2,786,365 bytes) | `09c7bf9620cc4d42b310db319c2f3f957a96ffe195e2261c7a8d1874e2af58e4` |
| ELF observer (1,828,536 bytes) | `0f8bc5d263e535c88da54d89bd9b828f8d8bd19503a1f33972b9c864e288dbf6` |
| observer.rs (9,287 bytes) | `b3106560aad777073d01b06a78f6c45bd7008eb1c649104e7f95ed9b0292b0e9` |
| builder.py (7,213 bytes) | `27adea315f446368f50cd2a194c32fe73700269880d8f1f206be1dce1a8c0e46` |
| Cargo.lock | `994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87` |

The compressed packet is below the source reader's 4 MiB file limit. Expanded metadata members can be larger. The ELF is Linux x86_64 with recorded libc/libgcc dependencies, including GLIBC_2.34; a later run must check its actual host and this exact ELF digest.

## Planned measurement

The fixed selector `--fixed-audit-v1` configures **32 measured samples plus 2 warmups**, deterministic synthetic dense input, and 64-operation packet-codec batches. These counts describe the observer configuration; the measurements have not been produced by this build. A later Colab run must retain its own runtime identity, raw stdout/stderr, completion record, all samples and warmups, and this packet/ELF identity.

Material generation, task identity, header challenge, generic full proof generation, production full verification, and packet codecs have separate timers. Calling-thread CPU time excludes other threads and is not total process CPU. The local maximum target does not measure nonce-search cost. The synthetic material carries no training-quality claim. A codec batch total has a 64-operation denominator.

## Qualification boundary

```text
build_complete = true
build_host = desktop
colab_compilation = false
native_measurement_run = false
colab_measurement_completed = false
node_admission = false
network_benchmark = false
gpu_kernel_used = false
consensus_credit_added = 0
hardness_accepted = false
post_quantum_security_accepted = false
production_qualified = false
```

This package supplies build provenance for local primitive-cost research. It establishes no network TPS, useful-training throughput, node-admission throughput, PoW hardness, post-quantum qualification, or production-release qualification. The original result and every original member remain inside the archive.
