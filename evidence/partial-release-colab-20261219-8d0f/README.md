# Partial-release observer: Desktop build provenance

This directory retains the complete [build packet](desktop-build-provenance.tar.xz) for the original partial-release observer and its [representation record](representation.json). It supplies a compiled input for a later Colab observation. This package records a build and source checks; it contains no observer run or Colab measurement.

The separate [completed Colab CPU observation](COLAB_RESULT.md) preserves all six cases and twelve phases, raw output and whole-process resource observations. This page and its unchanged build-only flags retain the historical compilation scope.

## Original build

- Baseline: `358568c4b1c409bb6aea861235f0a465dca8cc5d`.
- Original program: [partial_release_observer.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-data-availability/examples/partial_release_observer.rs), with its original source helper and tensor fixture.
- Host: Desktop Linux x86_64; Rust and Cargo 1.95.0.
- Invocation: `cargo build --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --example partial_release_observer`.
- The original release profile, lockfile and source were retained. No feature or compiler/profile flag override was introduced. The builder checks its listed override variables and reuses the recorded earlier Cargo target cache.
- Build command time: 68.80839674919844 seconds. This is compilation with cache reuse, not an execution-time or clean-build benchmark.
- The before/after monitored-source maps have the same 2,915 entries. The recorded Cargo graph contains 29 workspace members, 186 packages and 186 resolve nodes.

The archive retains all 49 original regular members: original observer/helper/fixture, builder, raw command output, source maps, Cargo metadata and lockfile, environment, result, ELF and its gzip copy, and the original artifact manifest. The 48 content members were checked against that manifest; the archive digest also binds the manifest itself. No member was removed, edited or regenerated. No private Hepta source is included.

## Complete XZ representation

The original gzip packet is 5,015,186 bytes. Its complete uncompressed tar stream was compressed as one XZ file, with no splitting or change to any tar byte. The resulting 3,846,336-byte file fits the existing 4 MiB regular-source reader limit. The original gzip packet remains historical evidence. Expanded archive members can exceed that per-source-file limit; later extraction must retain the runner's original archive and member budgets.

| Retained identity | Bytes | SHA256 |
|---|---:|---|
| Public `desktop-build-provenance.tar.xz` | 3,846,336 | `bb4b82a0db3ce7dad3531bd6785677ba6521e0d1dd08bbb0108163ef34facd0f` |
| Original gzip packet | 5,015,186 | `102a78ab7fdc90f62efd3e00ed690343d2dffd3358fc33a6703fb1dbc9e25963` |
| Identical uncompressed tar stream | 18,595,840 | `ee2e0709318f273fd5ca66179bfe837ba5c782a65396e40db1b9e58446e5464a` |
| ELF observer | 4,090,064 | `a2ad4ec3cf4ac721dddc531c061b38c41d7cdca76348b23cf8c6870378251220` |
| Original observer source | 18,195 | `e0193018f3db7c2af875d6f7b4197b36b907c7819c6fe1410b55a433fe83f031` |
| Builder | 8,733 | `06d070f6a6143ab602185a6e72c25789bedfc572bd88bafb6f0014d464a0cd8e` |

The executable is ELF64 Linux x86_64. Its recorded dynamic dependencies include GLIBC_2.34. A later host must check the actual platform, this exact ELF identity and its original runtime budgets before running it. Archive representation does not change the executable or supply a performance result.

## Prepared observation and its limits

The unchanged program uses complementary real CAS files and requires two loopback suppliers for the tensor member. Its fixed matrix prepares complete fixture releases with tensor payloads of 8 MiB + 252 bytes and 16 MiB + 252 bytes across three cohorts: six cases and twelve phases. Each case starts with an empty consumer CAS and then uses the warm consumer CAS; source pages were warmed by fixture creation, so the first phase is not a cold physical-disk experiment. Its local computation checks every loaded F32 element against an independent integer reference for `2 * input + 1`. These describe the prepared program; they are not observations produced by this build package.

A later run must preserve its actual host identity, complete raw output, original deadlines, per-case payload and wire counters, and the distinction between cache admission, transfer, reconstruction and computation. It must not turn fixture completion into a claim of a loaded ordinary Hepta model, independent failure domains, network-scale availability, training throughput, or node/consensus throughput.

```text
build_complete = true
build_host = desktop
colab_compilation = false
observer_execution_recorded_in_this_package = false
colab_measurement_recorded_in_this_package = false
independent_failure_domain_experiment = false
ordinary_hepta_model_consumer_qualified = false
network_tps_qualified = false
production_qualified = false
```
