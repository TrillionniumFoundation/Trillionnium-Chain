# Retained-host current-source lock reconciliation (research only)

The original W1 prover workspace is isolated from the normal Chain workspace.
This change adds a **separate current-source host lock** for the expressly selected
`retained-v2-guest` research build against the current Chain path
dependencies. It does not approve the older RISC Zero 3.0.3 proof family for
current proof use, alter the proven statement, update the historical guest
toolchain, rebuild the guest, produce a new proof or authorize consensus or
production activation.

The [previous historical host lock](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7ed7968f4e2e594fee33c9e8b389751ade6bd144/formal/pon-nakamoto-v1/w1_zkvm/Cargo.lock)
(Git blob `9cb18cf7dec99a1ae25900261129784a0d2b0424`) is retained byte-for-byte at the existing repository path and at
its original commit (SHA-256
`ed6ea70f20cbe45bf0bdef7f841adbdaa7c3b2a9838ffdfed64fa88f129b707a`). The independently authored
[retained-host repair](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/7a2e1e8a1f3ffcd6dcd339a015210e6d6a29b422)
and its [donor lock](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/333100a43639326f7156956f85d10717521e1aec/formal/pon-nakamoto-v1/w1_zkvm/Cargo.lock)
(Git blob `63c1e23a50334006714d281eab1748db0ded94db`) restored
Ed25519 Dalek 3.0.0 and curve25519-dalek 5.1.0 for the then-current native
crypto modules. Both that donor lock and the older current lock actually
failed current-source Cargo --locked metadata resolution. Their historical
identities remain separate; neither is relabeled as the current tested lock.

Starting from the authored donor and resolving only the changed current
path dependency requirements updates ML-DSA 0.1.1 to 0.1.3 and
module-lattice 0.2.4 to 0.2.7, drops the stale duplicate thiserror 1.0.69
and thiserror-impl 1.0.69, and retains the derived zeroize edges. The
11 RISC Zero-family package versions and archive checksums are identical
in the donor, previous historical lock and this new lock; their complete
package records are identical to the donor. The new parallel lock `Cargo.current-retained-host.lock` contains
306 records. Its Git blob is `4a5c274eabdf22ff67b12e316ce6d23f0f863076`;
SHA-256 is
`ae63ffe283d6edd6fe3210b249ca8cb8b40ccf3a7a25d41bdde6267259675529`.

This independently locked historical-host research graph intentionally
preserves donor Serde 1.0.229 (and matching core/derive) and serde_json
1.0.154. The ordinary Chain workspace has separately reviewed Serde
1.0.230/serde_json 1.0.157. The retained host manifests do not require
those exact newer versions; the locked graph and native tests below
succeed with the donor versions. Updating unrelated dependencies just to
make their version strings match would create a different research graph
and is not part of this minimal repair. This is a compatibility observation,
not a new advisory or production-security clearance.

The old v1 guest lock (Git `828d317c2ca5907239cd358edd40b9525a8d0785`)
and the old v2 guest lock (Git `79c0652b73163740e6114be1e02c02bb441271d5`)
remain byte-exact and unchanged. Reproduce a previously measured proof or
guest from its own recorded historical source/lock/archive; do not use this
new host lock as a substitute for that measured executable identity.

## Preserve the existing historical gates

The existing repository path `w1_zkvm/Cargo.lock` remains unchanged:
the cross-branch corpus configuration pins its exact Git blob and the
W1 QROM implementation current-v2 configuration pins its exact byte
length and SHA-256. No checker or source owner has been rebound.
The parallel current lock is never used as a substitute for either
historically pinned input. Its scope is a separate source-only
retained-host compatibility study.

For a fresh reproduction, select the exact research candidate or aggregate
Git commit and use a new isolated checkout with just the needed source,
configuration and original retained guest. For example, in an authorized
working directory, set `commit` to that full observed commit SHA:

```sh
set -eu
scratch=$(mktemp -d)
git init -q "$scratch/repo"
git -C "$scratch/repo" remote add origin https://github.com/TrillionniumFoundation/Trillionnium-Chain.git
git -C "$scratch/repo" fetch --no-tags --depth=1 --filter=blob:none origin "$commit"
git -C "$scratch/repo" sparse-checkout init --no-cone
git -C "$scratch/repo" sparse-checkout set --no-cone \
  '/trillionnium/' '/config/' '/formal/pon-nakamoto-v1/w1_zkvm/' \
  '/evidence/pon-w1-full-v2-20261105/guest.bin' '/rust-toolchain.toml' '/.cargo/'
git -C "$scratch/repo" checkout --detach FETCH_HEAD
cd "$scratch/repo"
test "$(git rev-parse HEAD)" = "$commit"
test -z "$(git status --porcelain)"
P=formal/pon-nakamoto-v1/w1_zkvm
test "$(git hash-object "$P/Cargo.lock")" = 9cb18cf7dec99a1ae25900261129784a0d2b0424
test "$(git hash-object "$P/Cargo.current-retained-host.lock")" = 4a5c274eabdf22ff67b12e316ce6d23f0f863076
# Only the isolated scratch checkout is modified; neither main's lock nor either guest lock changes.
cp "$P/Cargo.current-retained-host.lock" "$P/Cargo.lock"
test "$(git hash-object "$P/Cargo.lock")" = 4a5c274eabdf22ff67b12e316ce6d23f0f863076
test "$(git diff --name-only)" = "$P/Cargo.lock"
export CARGO_TARGET_DIR="$scratch/target" CARGO_BUILD_JOBS=2
cargo +1.95.0 metadata --locked --offline --format-version 1 --filter-platform x86_64-unknown-linux-gnu --manifest-path "$P/Cargo.toml"
cargo +1.95.0 test --locked --offline --manifest-path "$P/Cargo.toml" -p trnm-w1-zk-host-v2 --bin w1-staged-prover-v2 --features retained-v2-guest -- --test-threads=1
cargo +1.95.0 test --locked --offline --manifest-path "$P/Cargo.toml" -p trnm-w1-zk-relation --lib -- --test-threads=1
cargo +1.95.0 clippy --locked --offline --manifest-path "$P/Cargo.toml" -p trnm-w1-zk-host-v2 --bin w1-staged-prover-v2 --features retained-v2-guest -- -D warnings
```

Populate missing locked archives normally beforehand if needed. Run with
an external CPU/memory supervisor and no proof-selection override or
`RISC0_SKIP_BUILD`. This scratch overlay is not a historical-corpus or
QROM qualification checkout: do not run their locked identity gates against
the overlay or claim those gates passed. The original source checkout
remains pristine.

## Current-source local native observations

On Linux x86-64, Rust 1.95.0, a 2-CPU cgroup and 8-GiB memory limit,
current locked offline metadata actually passed. The retained-host original
staged prover binary was compiled and all 22 original tests passed with
the real `retained-v2-guest` feature. All 10 original relation tests
passed. Both suites had zero failures, ignored tests or filtered tests;
strict scoped Clippy passed.

The build script independently verified the already-retained
375,928-byte original R0BF guest, SHA-256
`25718312ec3c6f5219d832e3516adfb5f82983156f669c5e7daa15bd22d1798f`,
and original SDK ImageID. Actual retained-guest provenance SHA-256
`21664dd0ea0e0a247824063c7a2d5a12f4256fc4b918917ef731768ed56cfac5`
records `sdk_image_checked=true` and `guest_compilation_performed=false`.
Staged host test log SHA-256
`01829bf1a4e73a28adbfefd78dd284c2295ae14f06fc1ff176d14991aee033fd`;
relation log
`53fbe8f725e6b0fab3ba8a5f4a0b143585d508c11b847857655b4fd850c6d92e`;
strict Clippy log
`ba42655331b2af052aafd81e340d1b1a805915380c769da09e48762ed3f5899c`.

These tests concern only current-source compatibility and original
negative/identity/scheduling controls in the retained-host research mode.
No new proof was generated or verified. The current-source W1 v3 migration
experiment and old proof/advisory boundaries remain independently scoped.
