# Fixed hash32: selected original manifest consumer

This is a development-only caller extension for the existing
[trnm-cell manifest command](../../../trillionnium/crates/trnm-data-availability/src/bin/trnm-cell.rs).
The command selects a manifest through `CellStoreV1::open_read_only`, and then
writes the unchanged exact encoded manifest through a create-new output.
The default decoder is the original
[`cell::parse_digest`](../../../trillionnium/crates/trnm-data-availability/src/cell.rs).
The feature and profile must both be selected to invoke the HIA decoder:

* Cargo feature: `hia-manifest-hash32-native`.
* Explicit CLI option (only manifest): `--hash32-profile selfhost-linux-x64-v1`.
* Without the feature this profile refuses; without the profile Rust is selected.
* No selection affects fetch, sign, verify, release authentication, public/private
  key decoding, PQ, CURRENT or model authority. No silent native-to-Rust fallback.

The [native hash32 source](../../src/crypto/fixed_hash32_text.hepta) is
the previously observed portable text decoder, not a new cryptographic hash or
signature operation. Its statuses 1–3 map to the original manifest parser's
single `Invalid("canonical digest")` error. Incorrect ABI, guard or scratch
results are separate fail-closed development contract errors.

The [build script](../../../trillionnium/crates/trnm-data-availability/build.rs)
pins exact caller, source, compiler tooling and archive bytes and only links
the one `trnm-cell` binary on Linux x86-64. The retained library and other
consumers are not native-selected. The archived object has exactly one defined
external symbol and no undefined symbols. Reproduce it with this directory's
[static builder](build_static.py), the clean pinned HIA upstream revision
and the specified compiler SHA-256. The archive source is
[canonical hexadecimal](../../../trillionnium/crates/trnm-data-availability/native/manifest_hash32_selfhost.hex).
Run the actual original Rust/selected CLI tests with Rust 1.95:

    cd trillionnium
    cargo test --locked -p trnm-data-availability --bin trnm-cell --test cell_manifest_hash32_cli
    cargo test --locked -p trnm-data-availability --bin trnm-cell --test cell_manifest_hash32_cli --features hia-manifest-hash32-native

The [integration tests](../../../trillionnium/crates/trnm-data-availability/tests/cell_manifest_hash32_cli.rs)
create a private fixture store, pack original content, and compare exact
manifest bytes and refusal behavior. The native unit test compares 8,845
valid UTF-8 cases against the original Rust `parse_digest`, including every
ASCII substitution at every position, all tested width/case combinations,
byte-value round trips, mixed malformed/uppercase, and non-ASCII UTF-8.

The existing crypto library's `decode_hash32` is **not** changed: all
non-test direct call sites in the 1,245-file Rust source census were the
public/private Ed25519 key text parsers, which must remain original.
Historical archive identities and source-bound PQ corpus observations must
not be relabeled as evidence for this development profile. The current-source
pin roster for the two modified files and newly introduced source closure
must be reviewed/rebound before publication. No cryptography, cross-target,
production, consensus or whole-chain qualification is claimed.
