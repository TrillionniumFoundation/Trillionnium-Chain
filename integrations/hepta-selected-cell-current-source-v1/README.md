# Current-source profile for the V1 selected Cell bridge

This independent Cargo dependency profile was introduced for Chain
`9f53ce833268a0734a0e22df1f3e412f5a357bb2` and Hepta
`5ae7312e0f586ed186b3dae0d42c1e53ce4d30a7`. The initial observations below used
the unchanged [V1 library](../hepta-selected-cell-source-v1/src/lib.rs) and test
sources at that pair. The target paths still compile V1 directly; later source
deltas require their own observations, including the portability follow-up below.
There is no copied implementation, new wire protocol, changed signature domain,
permission grant, or replacement CURRENT reader.

The library target retains the original Rust crate name, so existing test crate
references need no renaming. The Cargo package name, manifest, lockfile, source pair,
and execution evidence belong to this new profile. The original V1 manifest,
lockfile and 22-test historical record remain separate and unchanged.

## Dependency change

The old profile points to Hepta's former vendored curve25519 4.1.3 directory,
which does not exist in the 5ae Git tree. Current Hepta inherits Ed25519 3.0.0
from its actual workspace. This profile uses that current implementation and
aligns the fixture's Ed25519 alias with it. It preserves the reachable upstream
`getrandom 0.2.17` path patch; Cargo does not inherit a dependency workspace's
root patches. The remaining upstream patch entries must be checked against the
actual resolved graph, rather than imported as unrelated source dependencies.

The resolved lock contains 144 package records, including seven path packages.
The Linux target-filtered Cargo metadata contains 97 packages. Its only package
name intersection with Hepta's 23 root patch entries is `getrandom`. Applying
that patch also changes Chain DA's `getrandom 0.2.17` dependency from the registry
to the pinned Hepta path source; the combined graph is a new resolved graph.

Hepta must be staged as the sibling `hepta-private-ci` beside the Chain checkout,
with its unchanged workspace manifest, learning-artifacts and types crates,
toolchain declaration, and the exact reachable getrandom source. These are
source inputs, not replacement or stub crates. The source metadata in Cargo.toml
documents the reviewed source pair; it does not authenticate arbitrary files a
caller places at those paths.

## Validation scope

This profile has the bounded source-bound result below. It does not inherit the
original V1 run's 22-test result. Use the current Hepta
Rust 1.96.0 toolchain and this manifest, without modifying either upstream
workspace:

```sh
cargo +1.96.0 check --locked --manifest-path integrations/hepta-selected-cell-current-source-v1/Cargo.toml --lib
cargo +1.96.0 test --locked --manifest-path integrations/hepta-selected-cell-current-source-v1/Cargo.toml --test source_root_current nine_real_tcp_members_reach_complete_readback_and_exact_sealed_fds -- --exact --test-threads=1
cargo +1.96.0 clippy --locked --manifest-path integrations/hepta-selected-cell-current-source-v1/Cargo.toml --all-targets -- -D warnings
cargo +1.96.0 fmt --manifest-path integrations/hepta-selected-cell-current-source-v1/Cargo.toml -- --check
```

The selected positive case is Linux-only. It uses real signed CURRENT and
selection, nine local TCP member transfers into an empty Cell cache, complete
readback, and exact sealed model/environment file-descriptor reads. A non-Linux
run that filters out this test is not a successful execution of the case.

## Observed current-source result

The [Linux result](validation/linux-positive-result-v1.json) and
[original step logs](validation/linux-positive-logs-v1.tar.gz) record a Kaggle
CPU run on 2026-12-12 with Rust 1.96.0. The test target compiled and listed
22 cases. Exactly one case executed and passed; 21 were filtered out. Strict
Clippy with `-D warnings` and formatting both passed. The selected case took
3.46 seconds; that duration is a small fixture test measurement, not a model
throughput result.

This case opens nine loopback listeners on one host. One worker serves nine
members sequentially from the same source database; the receiver selects one
peer per member and retrieves members sequentially. It checks signed CURRENT,
selection, complete readback and exact sealed model/environment file-descriptor
bytes. It does not perform model inference, training, nine-machine execution,
independent failure-domain validation, parallel WAN transfer or peer discovery.

The [input inventory](validation/source-inputs-v1.json) fixes the source pair,
139 original Hepta files, ten original V1 bridge files and the three new build
inputs. These bytes were checked before and after the Linux run. Both upstream
tracked diffs were empty. The selected executable's SHA256 was checked before
and after execution. The original V1 manifest, lock and historical evidence were
not edited or requalified.

The [retained Linux runner](validation/run_linux_positive.py) is the exact
bounded validation script used for this observation. It fetches the two public
repositories at the fixed commits, verifies the source inventory, installs the
official toolchain into a temporary directory, and runs this single positive
case with a 550-second internal budget and two Cargo build jobs. It writes
`result.json` and `logs.tar.gz` to its working directory. It is an independent
validation runner, not an automatically invoked build hook or production gate.

The earlier [macOS attempt](validation/macos-attempt-v1.json) is retained as a
failure. Normal resolution, library checking and test-target compilation passed,
but strict Clippy rejected the original V1 `owner` field as unused on Darwin.
No test case executed in that attempt, and formatting was not reached. The
frozen V1 source and lint settings were not changed to hide this limitation.

### Subsequent portability follow-up

A later candidate retains the private per-owner `Arc<()>` identity on every
target and renames its field to `_owner_identity`. The Linux sealed-readback
path still checks the same pointer identity and observation in the same order.
Imports used only by the existing Linux test/helper bodies now have matching
Linux conditions. Test functions, assertions and ownership lifetimes are retained;
no new lint allowance, wire change or permission change is introduced.

On macOS with the same 144-record lock (95 packages in the target-filtered graph),
strict all-target Clippy and formatting passed. The existing ordinary generations
case ran once: one passed, 18 filtered, with 0.38 seconds inside the test harness.
The 16 existing project-boundary controls also passed. These observations retain
the earlier macOS failure above and the intermediate import-warning failure.
They do not inherit the initial Linux execution or qualify a Linux-only case by
filtering it out on macOS. Further source-bound observations keep separate input,
execution and result identities; the initial stored receipts are unchanged.

The [dependency scan](validation/dependency-scan-v1.json) used cargo-audit 0.23.0
and RustSec snapshot `9af89d8dc6de67777f9d58b78106c8add835ea2b`. It matched zero
advisories in this exact lock, with no ignore list or platform filtering. The
offline scan explicitly omitted yanked-release checks. It does not audit the
seven path-package implementations, including the `getrandom` fork, and does
not certify the whole repository or other lockfiles.

Retained raw artifact SHA256 values:

| Artifact | SHA256 |
| --- | --- |
| Current lock | `baa964f07952ac52caff08fd6d2d16dc08c03919ca9d126fd6b45c8182e184ff` |
| Linux result | `36c038e28f93e18cb78f7af20a6856cc9fe7d710ac07c6580408e877f65a6895` |
| Linux logs | `76723342381064198c7fc1ee92dd0628fa906f1db4754802bfc8ee9c2fd99b4b` |
| Linux runner | `9bc51675b8da1260ae43726dcdadb4b7f6bdb634ff25b129c210ce6221b175c4` |
| Executed test binary | `1f72ff26407669569fba9da9cf77d14c11f31a0649716fce4b032d580e49b40a` |

## Authority and lifecycle limits

The original V1 trust, selection, per-owner identity, deadline, cancellation,
budget, complete-byte and pre/post-CURRENT checks remain unchanged. The result
records successful read-only source and Cell checks at the observed head. It
does not authorize inference, effects, publication, model activation or any
`runtime.codex.turn_start` action.

This profile does not implement Revoke-to-durable-signed-CURRENT, durable source
withdrawal-frontier restart, or ordering with a recipient's FinalUse fence. Those
upstream protocol obligations remain open. A successful build or positive case
does not establish those properties, distributed consensus safety, model
efficacy, post-quantum source authority, or a complete autonomous evolution loop.
