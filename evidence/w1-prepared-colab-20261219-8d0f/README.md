# Existing W1 prepared paths: Desktop build provenance

The [complete Desktop build packet](desktop-build-provenance.tgz) supplies a fixed executable input for a later Colab CPU comparison of three existing public W1 producer APIs. It preserves all 40 original members, including original source maps, Cargo.lock, resolved metadata, observer, builder, raw commands, ELF and compressed ELF. **This build packet contains no native measurement.**

A later [completed Colab observation](COLAB_RESULT.md) retains the real four-cohort comparison and its complete original output packet. The original build-only flags in this provenance remain unchanged; the later execution has its own source-bound record.

## Fixed source and build

- Production source: `358568c4b1c409bb6aea861235f0a465dca8cc5d`, tree `a24bc47085ff48e91d5d3ba107245a9053210aab`.
- Source APIs: [generic and PreparedTask](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs) and [existing legal FullLimb](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-crypto-primitives/src/pon_work/legal_attempt.rs).
- Desktop Linux x86_64; Rust/Cargo 1.95.0; original release profile and original lockfile, without extra feature or profile flags.
- Command: `cargo build --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --example pon_w1_prepared_path_audit_v1`.
- Recorded build duration: 2.5223326589912176 seconds, with the existing isolated build cache reused. This is compilation time, not an observed proof-generation time.
- The 2,915 tracked-source hashes before and after are equal. The original resolved graph has 29 workspace members and 186 packages / resolve nodes. The added observer is recorded separately and is not claimed to be part of the baseline commit.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Complete `desktop-build-provenance.tgz` | 1,918,257 | `56ebf23b19be5279ba0860cdbea51fcc3f62b02e89e634ab74b1ae5563e63954` |
| Original tar stream | 13,649,920 | `9ac2830903322981865138862bf221bada6d6ea803a2c4181acab088eafcacfd` |
| Observer | 11,218 | `7863b9a90518fa3207ef264e580660258f1de0a15604ce5234ce4fbc7b4278de` |
| ELF | 766,704 | `95ce6afb23777d345755451a9f94649355f24193533a45ea528df8c67803cf3f` |
| Original member manifest | See archive | `6dabeac186045aa3e80292ac8a34e7078ab9a68e67d79778aa44744dd01eb95c` |
| Builder | See archive | `1c7b1b780d8d8442b002f5e01ce673a592c53cec78e2982b1df8f1b778d7aa4a` |

All 39 payload members were checked against the original manifest. The uncompressed ELF and gzip copy are identical after decompression. The ELF is Linux x86_64; retained dynamic dependency/version records include libc, libgcc and GLIBC_2.34. A later runner must validate the actual runtime and exact ELF digest. This packet naturally fits the unchanged 4 MiB source-reader limit; expanded metadata members can be larger.

## Preregistered finite comparison

The selector is `--fixed-valid-paths-v1`. There are **four measured cohorts plus one warmup cohort, each with eight predetermined distinct Header encodings**. Each cohort uses one fixed public A/B pair. Each Header produces one proof through generic `prove`, one through `PreparedTask::prove`, and one through the existing legal FullLimb `EveryAttempt` path. Three-arm order rotates through the three cyclic permutations; setup order alternates between cohorts.

The observer requires exact three-way proof-byte equality before one original production full verification and a legal-ticket binding check. The planned total is 40 three-proof sets, including eight warmup sets, with 120 generation calls and 40 original full verifications. These are configuration counts until a complete runtime record confirms them.

Material generation, task identity, Header construction, Header challenge, each prepared setup, each proof-generation API, each proof release, the returned `VerifiedWork` release, both cached-object teardowns and the shared A/B teardown have explicit timings. Calling-thread CPU and wall-clock nanoseconds are separately recorded. JSON/reporting work remains observation overhead outside these API intervals.

For a prepared arm, a finite eight-call reuse budget can include setup, eight generation/release pairs and cached-object teardown, divided by eight. Shared input/Header/verifier work must remain separately visible. The generic API does its own internal preparation during each call. The legal arm additionally computes ticket and target comparison and selects a different existing arithmetic kernel; a difference cannot be attributed solely to caching.

The four measured A/B cohorts are the setup-level units. Their 32 nested calls are not 32 independent setups. Three cyclic orders do not eliminate all carryover, allocator, cache or frequency effects. All cached objects coexist during the comparison; this is not an isolated single-arm peak-memory experiment. Results from different allocations or observer versions must not be used as a causal speedup comparison.

## Scope and pending execution

The target is all FF bytes, with eager complete-proof materialization and zero nonce search. The fixed relation and public material support valid-path observation; they do not measure training, prove matrix hardness or establish a lower bound over all algorithms. No production implementation, acceptance flag, profile or lockfile was changed.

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

Any later result must retain its exact input/ELF, all cohorts including warmup, raw stdout/stderr, complete terminal record, every timing field and failures. This packet provides a real compiled input for that experiment and does not supply its outcome.
