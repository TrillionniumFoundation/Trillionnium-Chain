# Original-reference toolchain and model qualification repairs

The five authoring repairs preserve the original Rust and native HIA product
implementations. The final source is based on 8bd9d146e536c571defbb7252f342af9ac5322fd. All 4,462 qualified
input bytes match the completed final local executions. The sole-plan entry
and its only PQ corpus blob pin are unchanged from the source frozen before
those executions.

## Changes and concrete defects

| File | Repair |
| --- | --- |
| hia/platform/execution_state/rust_oracle.py | Copy and bind the exact root Rust 1.95.0 declaration in isolated reference workspaces. A hosted reference had otherwise selected Rust 1.100.1. |
| hia/platform/model_state_owner/build.py | Initialize the validated pinned toolchain import root before the standalone compiler-module import. |
| hia/tools/qualify_settings_original.py | Include the root toolchain declaration in the isolated Settings reference input closure. |
| hia/tests/oracles/settings_original_sources.json | Correct one stale Node-manifest pin to the unchanged current original, preserve the other fourteen existing pins, and bind the toolchain declaration. |
| .github/workflows/hia-native-migration.yml | Create the evidence-admission parent directory before its fresh qualification output. |

The [actual diff](source-repair.diff), [seven final identities](candidate-sources.json)
and [complete qualified input map](qualified-source-map.json.xz) bind these bytes.

## Completed local executions

| Execution | Actual outcome |
| --- | --- |
| Complete General B workflow test step | 395 passed; zero failures, errors or skips; 791.808 seconds including recorded preparation, inside the unchanged 1,200-second campaign limit. |
| Standalone model State integrity | Eight tests passed in the same final General B preparation. |
| Complete model-node-values step | 25 passed; zero failures, errors or skips; 807.557 seconds. |
| Original Settings qualification | 30 actual controls passed in 410.528 seconds. |
| Complete PeerLease module diagnostic | 13 tests passed; the complete original suite kept its 600-second stage budget. |
| Project boundary and workflow bootstrap | 28 and 27 tests passed, followed by a clean diff check. |
| Locked all-feature Cargo graph, whole-workspace format and strict Clippy | Passed with fixed Rust 1.95.0 after the original pinned OpenSSL 3.5.9 build/smoke and exact input completion; the final attempt rechecks provider bytes and uses a private copy of the earlier Cargo cache. |

Each final execution captured the same 4,462 inputs before and after.
Read [General B](reports/general-b-v6.json), [model values](reports/model-values-v3.json),
[Settings](reports/settings-v2.json), [PeerLease](reports/peer-lease-private-tmp-v1.json),
[boundary/bootstrap](reports/boundary-bootstrap-v2.json), and
[original Rust quality](reports/rust-quality-v3.json).

The runtime is the identified Ubuntu 24.04 image with actual glibc 2.39,
the unchanged Rust 1.95.0 pin and the existing pinned HIA compiler.
General B executes its actual assigned workflow step, reference policies,
exact locked fetch and M06/M09 preparation. Its short temporary directory
is a private executable disk bind with mode 0700. The default Cargo target
is separately writable, with no global target override or longer original
test deadline.

Rust quality is a separate compile-only observation with a local
2,700-second budget. The hosted retained Rust shard has a 180-minute
envelope and additional tests and supply-chain checks; this observation
does not claim to execute that entire shard.

## Failed observations remain failures

Early General B ran 369 tests with 19 errors, one failure and seven skips
after incomplete local preparation. The noexec/default-target attempt
ran 330 tests with 118 errors and five failures. The next 395-test attempt
had one failed aggregate PeerLease gate: multiple original Rust cases
rejected the group/world-writable temporary-root ancestry. A private 0700
temporary root resolves that preparation defect without changing original
code, the test domain or its budget.

The first model-values failure had a missing frozen fuzz-lock input;
the noexec attempt also remains failed. All failed preparations, raw streams,
commands and source observations are retained. See
[early General B](reports/general-b-v3-failed.json),
[noexec General B](reports/general-b-v4-failed.json),
[PeerLease ancestry](reports/general-b-v5-failed.json),
[first model-values failure](reports/model-values-v1-failed.json), and
[second model-values failure](reports/model-values-v2-failed.json).

The first strict Clippy attempt passed metadata and formatting but failed
to compile the PQ TLS tests after this local preparation omitted the
repository's pinned provider step. The [first failed run](reports/rust-quality-v1-failed.json)
is preserved. The second run executes the original preparation script from
the exact OpenSSL 3.5.9 archive, builds in a fresh private directory and
performs the real existing signing/verification controls. It then finds a
missing compile-time Cell fixture and remains
[failed](reports/rust-quality-v2-failed.json). A literal include scan identifies
nine unmaterialized data inputs. Their [exact current Git blob identities](rust-include-input-completion.json)
are verified before materialization in both private source trees; all 4,462
watched inputs and all seven repair pins remain unchanged.

The final quality run independently rechecks the prepared provider's exact
CLI, header and static-library bytes, copies the earlier Cargo cache into a
new private target, and reruns the unchanged all-target, all-feature Clippy
command with warnings denied. It is a warm-cache compile observation, not
a fresh provider build in that last attempt. System OpenSSL and original
Rust source remain unchanged. Fresh provider test keys and generated build
caches are excluded from publication.

## Exact inputs and source limits

Original Rust tree: 738781c06b435f19267409b39bbda6eefcc90ca3.
Cargo.lock SHA-256: 6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f.
The actual Cargo workspace has 28 members; the migration inventory
separately retains its 26 original packages, with zero retirements.

Missing frozen lock, formal-vector, configuration and hook objects needed
by the selected commands were restored from exact Git blobs into isolated
metadata. The [parent record](parent.json) makes no complete-checkout claim.
Unselected historical objects and unmaterialized paths remain outside this
selected preparation. Complete-source hosted admission remains separate.

## Evidence scope and byte verification

The Git publication retains selected execution records, raw streams, source
snapshots and ordinary input bytes from 29 completed preparation/test
directories. The [scope record](archive-scope.json) lists omitted Cargo caches
and each separately retained compiled ELF/ar payload. The
[archive receipt](archive.json) records 76,746
logical members and their actual readback. The
[member manifest](raw-evidence-manifest.json.xz) and
[ordered parts](publication-parts.json) bind the published bytes.

The [complete raw archive bindings](retained-full-archive-bindings.json)
identify the separately sealed original and final archives, actual hashes,
manifests, exact operator-host locators and omitted compiled identities.
Those binary payloads are outside this Git selected package. Retrieval
requires the connected operator host; a hash alone is not a public
download or proof of future availability.

The selected package does not independently reconstruct the complete
qualification tree or claim another production-reader replay. Test passes
refer to actual original execution directories. Verify the selected bytes
without extracting members:

    python3 hia/qualification/ci-reference-repairs-20261210/verify-published-observations.py

The [verifier](verify-published-observations.py) checks ordered parts,
the full compressed digest, the embedded manifest, every ordinary member,
metadata and backward hardlink. Separately retained
[prior](retained-full-archives/prior-manifest.json.xz) and
[final](retained-full-archives/final-manifest.json.xz) manifests retain the
complete archived member identities for retrieval and review.

## Remaining project limits

This is not a hosted execution, cold compiler bootstrap, full 37-group
campaign, complete repository admission, production activation,
Rust retirement or whole-chain completion. The 537 kernel / 170 foundation /
946 HIA-file inventory and all nine open project gates remain unchanged.
