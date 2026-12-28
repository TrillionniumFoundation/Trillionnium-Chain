# W1 current native-cost and V2 verifier host locks (research only)

These are two separately retained **host compatibility** lockfiles for the
current ordinary source closure. They are not replacements for historical
`Cargo.lock` paths, historical evidence source manifests, guest image IDs,
proof identities, work admission, consensus activation, production performance
or release authority. No guest was rebuilt and no new proof was generated.

## Scope and identity

Parent source: Chain `6b9de63e890dee32e15f284adfe3bd02fa6da7b0`,
tree `73147106b7c04c7a7ae156a638d8e8eed5dce8b3`. The compatible native source
closure of workspace manifest, crypto primitives, protocol and relation was
materialized from exact matching trees already present locally; no source
implementation, proof fixture, manifest or dependency feature was changed.

| Profile | Original current `Cargo.lock` Git blob (preserved) | Separate current host lock Git blob | SHA-256 of separate lock |
|---|---|---|---|
| `w1_native_cost` | `97b3158d54c2984522ad623713d3c85bcdc9b04b` | `054753f10b1f1547d6cb40d8c175e949bcd79bd9` | `877d8d133c427c8c5103dee5c403ee78ee03d05ce2bb3a57eeaee4061876584d` |
| `w1_v2_verifier` | `7cdfb0225d37ec8140fb6672a57851854371030c` | `852092ffa28e0fafa3c88bde4eeb457b2af4fe3e` | `495d522e0740c08e384ee7c6ac893c994edf64150698be917df520131109a29f` |

The frozen work-cost contract's original source pins are separate:
`91e93fe1667cb9fc4c58eca0c4e42bd0973bf917` and
`661994ef71dccb88a8b175621f5304a3450307cc`.
They remain unchanged. An existing current lock is not, and has not been
represented as, either of those frozen historical identities.

Both original current lockfiles returned exit 101 under Rust 1.95
offline locked metadata (a lock update was required). The separate locks
result from resolving the existing exact manifests against the available
current crate graph on a disposable source copy. Native-cost retained its
direct `serde_json = 1.0.149` pin; V2 retained its direct RISC0 `3.0.6`
SDK constraint and original image ID. In particular, the new locks retain
the actual selected dependency versions rather than implying workspace lock
identity. Native-cost all-target metadata resolved offline. For V2 initial
all-platform offline metadata lacked `block 0.1.6`; Linux offline metadata
initially lacked `risc0-zkvm 3.0.6`. The latter exact public registry package
was fetched under the new lock; Linux locked metadata and Linux offline
native tests then passed. No all-platform V2 metadata success is claimed.

## Reproduce in a disposable copy

Use a separate complete source checkout at the parent or an independently
reviewed descendant with the same dependency closure and original retained
public test fixtures. **Do not substitute these locks in the original
working tree, frozen source bundle, release evidence, or guest build graph.**
In the disposable checkout, after verifying the two alternate lock hashes,
copy each alternate over the corresponding disposable local `Cargo.lock`
only. These files are deliberately not auto-selected by Cargo; this avoids
silent changes to historical proof/run identity.

```sh
# Run only inside the disposable copy.
cd /path/to/disposable-source-copy
r=formal/pon-nakamoto-v1
for p in w1_native_cost w1_v2_verifier; do
  cp "$r/$p/Cargo.current-host.lock" "$r/$p/Cargo.lock"
  cargo +1.95.0 metadata --locked --filter-platform x86_64-unknown-linux-gnu \
    --manifest-path "$r/$p/Cargo.toml" --format-version 1
  CARGO_BUILD_JOBS=2 cargo +1.95.0 test --release --locked --offline \
    --manifest-path "$r/$p/Cargo.toml" --all-targets
  CARGO_BUILD_JOBS=2 cargo +1.95.0 clippy --release --locked --offline \
    --manifest-path "$r/$p/Cargo.toml" --all-targets -- -D warnings
done
```

The observed optimized physical run used Rust 1.95, two CPU quota,
8 GiB memory limit and no swap, separate target, and
`CARGO_PROFILE_RELEASE_DEBUG=0 CARGO_PROFILE_RELEASE_LTO=false
CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16`.

## Actual qualification receipt

Pocket4 durable run `1a2b03de86b-d253-2b6e5` completed exit 0 with
no timeout/cancellation/retry. Native-cost complete relation tests 10/10,
V2 original tests 3/3 (saved full V2 receipt independently bound to input
and artifacts cryptographically verified; old receipt/relabel refusal
and exact artifact boundary verified), no failures, ignores or filtered
tests. Strict all-target Clippy passed on both. Native-cost binary target
compiled and had no unit tests. These are re-verifications of existing
retained historical proofs, **not** new independent proof generation.

| Log | SHA-256 |
|---|---|
| Native-cost metadata | `0fef5560e5689af306f1be939157e1853c7112315190b09a2220899371665169` |
| V2 Linux metadata | `10c17551d406a00165e4f0e011d380048b37196f25cbe4d259c684b4f98ba5ad` |
| Native-cost tests | `33d4b0b43afecc754fd3ae3a2d9ada35131e71e9e66023f25eace7b618d7b09a` |
| Native-cost strict Clippy | `fd75f8fa5141cad5868d56fd5c74b90b49f97cbb8a4f572e8bc43c77bc9de4c7` |
| V2 tests | `7b6346b3b37c781a3a1aa6453850eb022e3c749283cc45f66dfe396481e05793` |
| V2 strict Clippy | `9b2fce36cb859532524c080bcd61f0587ca06ed61310370fd7cdd9f04e34e646` |

The first disposable compile failed because its materialization omitted
`config/pon/work-profile-v1.json`. That exact existing source blob
`54e43139d3691b62f76f9e8976e1d2a974e8524b` and existing original public
proof test fixtures were supplied without modifications. Earlier negative
outputs were retained; the successful run used the same alternate lock
bytes. No historical receipt or source file is added or regenerated here.
