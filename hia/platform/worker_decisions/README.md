# Ordinary Worker HIA decisions

This component connects two complete HIA value decisions to the ordinary
`trnm-worker-agent` executable through an explicitly selected Selfhost archive.
The actual `StandardProofAdapter::verify` and `assigned_skip_reason` callers
select the native functions. TEE and ZK receipt adapters retain their existing
receipt handling and reach the selected standard output classifier.

| Decision | Native entry | Preserved behavior |
| --- | --- | --- |
| Model output | `trnm_worker_model_output_hia_v1` | Original Unicode trim, empty-output precedence, control/filler exclusions, scalar limit, acceptance and reason strings |
| Assigned eligibility | `trnm_worker_assigned_eligibility_hia_v1` | Canonical RequestStatus parsing, status-first priority, absent versus empty assignment, exact worker bytes |

The output classifier borrows the existing UTF-8 string without copying it.
The eligibility boundary constructs one checked frame containing the three
strings. That frame has no policy length ceiling, but it adds an allocation
whose performance and allocation-failure parity require separate measurement.
Both HIA objects are import-free and own no filesystem, process or network state.

## Build selection

The ordinary default build retains the original Rust behavior. Native selection
requires both the Cargo feature and the build profile:

```sh
bash scripts/project-preflight.sh
TRNM_WORKER_DECISIONS_PROFILE=selfhost cargo build \
  --locked --offline --manifest-path trillionnium/Cargo.toml \
  -p trnm-worker-agent --features worker-decisions-candidate
```

The qualified host and target are `x86_64-unknown-linux-gnu`. The build scripts
reject unknown profiles, missing feature selection, a different target, missing
verified dependency metadata, changed bound sources or changed archive bytes.
A malformed native result is an explicit contract error in the selected caller.

The archive contains two independently emitted objects from the repository's
pinned Selfhost compiler. Only their public `f0` symbols are renamed; the build
compares the complete original and renamed `.text` sections byte for byte.
The source manifest binds each actual composition dependency, the component
registry, toolchain lock, emitter tooling, and ordinary Rust caller/boundary.

## Reproduction

Set `HIA_TOOLCHAIN_ROOT` to a clean checkout of the commit in
`hia/toolchain.lock.json`, and set `HIA_NATIVE_COMPILER` and
`HIA_NATIVE_COMPILER_SHA256` to the retained qualified compiler. Rust 1.95 and
the retained Cargo lockfile are used for the original implementation and
ordinary Worker comparisons.

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_worker_model_output_verify -v
python3 -B -m unittest hia.tests.test_worker_assigned_eligibility -v
TRNM_HIA_ASSIGNED_BACKEND=direct python3 -B -m unittest \
  hia.tests.test_worker_assigned_eligibility -v
python3 -B -m hia.platform.worker_decisions.static_build \
  --output /tmp/trnm-worker-decisions-rebuild
```

The build directory must be new and outside the source checkout. Reproduction
emits `worker_decisions_source.json`, `worker_decisions_binding.rs`, and
`worker_decisions_selfhost.hex` for comparison with the retained files under
`trillionnium/crates/trnm-worker-task-state-boundary/native/`. The optional
`--install` mode is create-only and is intended for the first publication of
those files.

The ordinary consumer qualification runs complete default and selected Worker
tests, compares their exact test rosters, checks the three additional native
paired tests, and inspects both the executable and unit-test ELF. It verifies
the complete emitted HIA text, including internal helpers, rather than only a
symbol name. Raw command output and exit codes remain in the qualification
directory together with source snapshots and structured results.

```sh
python3 -B -m hia.platform.worker_decisions.qualify \
  --output /tmp/trnm-worker-decisions-consumer \
  --target-dir /tmp/trnm-worker-decisions-default-target \
  --selected-target /tmp/trnm-worker-decisions-selected-target \
  --native /tmp/trnm-worker-decisions-rebuild
```

Set `TRNM_HIA_RUSTC` to the pinned toolchain's actual `bin/rustc`, rather than
the rustup shim. `check_profiles.py` accepts the completed selected Cargo JSON
stream and the selected target directory. It executes that actual compiled
boundary build script in seven separate source copies, covering successful
selection, feature-only behavior, and five configuration/source/archive
refusals before native staging.

## Original behavior and tests

Model-output tests extract the exact retained Rust declarations and their
complete original regression test from unchanged Worker source. Assigned-task
tests build a copy of the complete current Rust workspace and append only an
observer. The observer verifies the retained original function body, strips
native-profile variables, disables default features, and rejects accidental
native selection at compile time. Source bytes are checked before and after
observation.

Both kernels execute against Direct and Selfhost. Their tests cover malformed
UTF-8, frame/configuration truncation, full-width limits, result-capacity
priority, unchanged caller buffers, Unicode boundary cases and large strings.
Selfhost tests exercise actual spans above one MiB; the Direct foreign-buffer
test wrapper retains its existing one-MiB extent limit. The eligibility suite
declares that one Direct fixture limitation explicitly.

## Qualified results — 2026-12-19

| Check | Actual result |
| --- | --- |
| Model-output original differential and ABI suite | 5 tests passed; 5,640 native calls across Direct and Selfhost |
| Assigned eligibility | Selfhost 8 passed; Direct 7 passed with the one declared fixture-extent skip |
| Genuine active original assigned decision | 4,091 cases matched; retained original regression passed |
| Default ordinary Worker | 390 unit tests and 10 integration tests passed |
| Selected ordinary Worker | 393 unit tests and 10 integration tests passed |
| Exact complete test roster | Three named native paired tests added; no retained test removed |
| Strict Clippy and workspace rustfmt | Both Clippy modes and workspace format check passed |
| Native build selection | All seven isolated actual build-script checks passed |
| Source and branch integrity tests | 28 boundary tests and 43 source-integrity tests passed |

The complete emitted output-verifier text is 15,678 bytes; the eligibility text
is 35,601 bytes. Both complete code regions matched in the ordinary dev Worker,
test-profile Worker and unit-test ELF, each inside a read-only executable load
segment. Default artifacts contained neither selected native entry.

The retained qualification records include the first profile-tool failure
(missing pinned-toolchain initialization), its correction, and the successful
subsequent run. Inventory-reference and sparse-checkout setup failures are also
retained with their corrections. Successful later results do not replace those
earlier observations.

The migration inventory registers both additions without accepting any original
Rust package retirement. Whole-chain default activation, package retirement,
cross-target equivalence and composition with the older independently bound
Worker profiles retain their existing qualification requirements.
