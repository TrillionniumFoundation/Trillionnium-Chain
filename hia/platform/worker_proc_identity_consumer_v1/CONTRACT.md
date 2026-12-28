# Ordinary Worker proc identity consumer

This opt-in consumer connects the existing owned-process scanner to the retained
HIA proc parser. It preserves the bounded reader, process ownership, pidfd/wait
handling, complete-scan retry classifier and deadlines. It does not replace the
complete Worker or import the separate V59 owned-process route.

## Selection and ABI

The `worker-proc-identity-candidate` feature and
`TRNM_WORKER_PROC_IDENTITY_PROFILE=selfhost` must both be present. Missing,
unsupported or noncanonical profiles refuse selection. Both host and target must
be `x86_64-unknown-linux-gnu`. The default route remains the original Rust parser.

The caller reuses [the callable binding](../worker_proc_identity_callable_v1/binding.rs).
`trnm_worker_proc_identity_hia_v1` takes three borrowed pointer/length pairs and
returns an exact `u32` status. Success provides three `u32` fields and the complete
`u64` start time in 20 little-endian bytes. Existing scratch/output guards remain
active. Success copies these fields without calling the Rust parser. Unknown
status or corrupt native output produces the existing integrity error.

The adapter unboxes `Utf8Error` and `ParseIntError` before creating `anyhow::Error`,
preserving concrete downcasts through additional context. Directly boxing their
trait object would break the retained numeric retry classifier. Only native
refusals reconstruct standard error metadata. Original diagnostics, first-error
order and declaration hash
`c29444c4fa8e101bb34b7fd1bd9fd0c6de65443a1d4468218823b49f14cb3ba1` remain bound.

## Native publication

[publish.py](publish.py) invokes the unchanged
[callable producer](../worker_proc_identity_callable_v1/static_build.py) for a new
Selfhost emission. It requires sealed compiler SHA-256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`
and clean toolchain commit `f33d8da316de8fdf27b504371f1a5310997ff548`.
It independently inspects the GNU archive long-name table, the single exported
symbol, and the import-free, relocation-free ELF code.

| Worker `native/` file | Encoding |
| --- | --- |
| `worker_proc_identity_selfhost.manifest` | UTF-8, LF only, exactly one final LF |
| `worker_proc_identity_selfhost.hex` | Lowercase hex, no whitespace or newline |

The manifest has header `trnm-worker-proc-identity-selfhost-v1`, a compiler row,
an archive row, then `source <bytes> <sha256> <path>` rows in the exact order of
the loader's 31 sorted literal inputs. The publisher independently requires the
same complete roster, including the original callable, ordinary caller/tests,
producer/qualifier, Cargo documents and CI workflow. Outputs never bind themselves.
The archive is exactly 21,710 bytes with SHA-256
`f886ac1792b80bdeb60d5cec836a8534c45812c777b29e07601867b4921ea24e`.

Source, mode and tool identities must remain unchanged through emission and
readback. Installation stages only the two named outputs, refuses concurrent
destination changes and restores its own earlier replacement after failure.
The Rust loader validates every source and the fixed archive identity before
writing its single `OUT_DIR` archive or selecting the native cfg.

```bash
bash scripts/project-preflight.sh
python3 -B -m hia.platform.worker_proc_identity_consumer_v1.publish \
  --output "$PROC_PUBLICATION_OUTPUT" --install
python3 -B -m unittest -v hia.tests.test_worker_proc_identity_consumer
```

`HIA_NATIVE_COMPILER` and `HIA_TOOLCHAIN_ROOT` identify the actual pinned tools.
Outputs must be fresh, canonical and outside the checkout. Publication alone
does not qualify ordinary Worker execution.

## Ordinary qualification

[qualify.py](qualify.py) runs default and selected `--all-targets` tests and strict
Clippy with actual Rust/Cargo 1.95.0. It verifies the locked `anyhow` 1.0.103
archive and every cached source file, then binds the Cargo artifact to that
source. Both profiles must execute all eight ordinary proc tests; selection also
requires the concrete-error conversion test. Cases include numeric whole-scan
retry, the expired original deadline, nonretryable UTF-8/shape errors, live owned
processes, an unreaped zombie and a real invalid-UTF-8 child command name.

Rust tests run with `RUST_TEST_THREADS=1`. Run one Worker qualification at a time
for the same UID: the genuine malformed child proc record must not overlap
another suite's ownership scan. The qualifier does not suppress errors or skip
the original complete-scan tests.

Actual Cargo CLI executables are inspected. Selection requires the exact
20,846-byte native text at its exported symbol; default must contain neither the
symbol nor that complete text. Both observed text sections and full executable
identities are retained. Only the exact complementary Cargo hardlink names are
accepted for the CLI/build script. Production sources remain singly linked.

The actual selected Cargo build-script ELF runs against isolated exact inputs:
one acceptance and 13 refusals cover source bytes, encoding, self-consistent
archive/manifest replacement, aliases, missing inputs, extra rows and wrong
host/target. Every refusal must leave its fresh output directory empty. Four
further real Cargo invocations reject invalid feature/profile pairs. All commands
retain argv, working directory, raw streams, exit code and timing. Source,
compiler/driver and actual `anyhow` identities are rechecked afterwards.

```bash
python3 -B -m hia.platform.worker_proc_identity_consumer_v1.qualify \
  --output "$PROC_QUALIFICATION_OUTPUT" \
  --target-dir "$PROC_CARGO_TARGET" --extended
```

The default includes all eight retained standalone callable tests. CI can pass
`--skip-standalone` while still executing ordinary consumers, selection and
refusal controls; the report records this distinction. `--extended` exercises
proc with each existing collector, pipe, pidfd, waitid and group-signal profile,
then with all five together and combined strict Clippy. Their original source
guards stay active; genuinely regenerated current publications are prerequisites.

These candidate consumer/composition gates do not establish physical ARM64
execution, complete-Worker retirement, whole-chain completion or production
activation. Exact committed-source and Cargo graph gates remain separate.
