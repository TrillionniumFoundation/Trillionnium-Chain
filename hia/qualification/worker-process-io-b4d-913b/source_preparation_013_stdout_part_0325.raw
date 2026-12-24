# Explicit offline public ML-DSA-65 verifier leaf

This is the existing DA release owner verification path, with one explicitly
selected development-only signature observation. With
`hia-pq-public-verify-native`, a caller can choose
`CellPqReleaseAuthorizationV2::verify_at_with_hia_public_observation`.
The canonical `verify_at` and retained `verify_at_with_pins` methods are
still original Rust, even in a feature-enabled build. The offline selected
method checks the same independently pinned key, original release,
network/parameters/context, sequence, lifetime and withdrawal. It invokes
the actual unchanged Rust `PqNativeVerifier::verify_exact_message` first,
then the HIA public-only mathematical verifier, and refuses if either
fails. The opaque observation is still created only by the Rust owner.
No native rejection can retry with a different context, turn into Rust
success, or create an authorization capability. No private seed, signing,
verifier constructor, transport, consensus or deadline is delegated.

Both original cryptography and DA libraries retain
`#![forbid(unsafe_code)]`. The new optional internal bridge has a
lexically restricted borrowed FFI module, an exact target/source/archive
build guard, and no active native link by default. It exports only public
observation with fixed key/signature widths and bounded message length.
The bridge frame is the existing `TRNMPQV1` operation: raw public key
1952 bytes, signature 3309 bytes, pure ML-DSA-65 with an empty context,
message at most 65536 bytes. The pinned selfhost object has no undefined
symbol and exposes just the renamed borrowed entry. The result header,
guard bytes, unchanged input, unused output tail and zeroized scratch
are checked before accepting its observation. The existing low-level
HIA code maps md_verify's exact return domain 0/6/7/9 to success,
signature encoding error, signature rejection or contract failure.

The differential test reuses the **unchanged** tracked
`hia/tests/rust_pq_auth_reference.rs` and the actual original Cargo-built
crypto crate. It compares both native direct and selfhost code against
the original low-level Rust function on 5787 cases: all 210 original
pinned Wycheproof cases with their intended context and all 210 with
empty context, five original Rust-generated boundary messages, every
byte of one valid signature (3309), every public-key byte (1952), every
message byte (38), three context boundaries and 60 combined length/error
precedence negatives. Both matched every typed verdict (161 accepted,
5626 refused) and refused 12 malformed ABI descriptors, covering all
eight alignment residues plus checked input/guard/scratch/output. The actual linked static Rust bridge additionally exercises all 210
original pinned empty-context cases directly (77 accepted, 133 refused),
including the malformed DER groups under original strict pin refusal.
This does not prove an independently qualified ML-DSA implementation or
side-channel resistance. The link is deliberately not selected in DA
network/admission/cached verifier paths, and measured native wall times
are diagnostic only, not timing or resource qualification.

The original static manifest artifact is byte-identical on re-emission.
The changed DA Cargo binding is explicitly versioned in
manifest-source-rebinding.json. The separate new bridge adds one
workspace member and only two internal dependency entries to the
lockfile (no registry version changes). Any later composition that
changes source or lock identities must rebind and requalify selected
builds rather than repurposing this historical qualification.

## Reproduction

Use pinned Hepta toolchain and E3 compiler as recorded by
`build_static.py`; emit to a new external --output location.
The direct and selfhost native shared objects for differential tests
are the existing pq_auth_verify f0 objects (direct diagnostic link
needs libc; selected selfhost object does not). The unchanged Rust
reference includes optional OpenSSL error variants, so compile the exact
original crypto library with locked Cargo and feature pq-native-openssl,
then compile the tracked Rust reference against that rlib and exact
matching protocol/serde_json/hex/zeroize rlibs. The verifier exercised
by the reference is still RustCrypto. Run
`hia/tests/test_pq_public_signature_leaf_differential.py` with
--original, --direct, --selfhost and --output.

In trillionnium run locked/offline focused tests of
trnm-pq-public-verify-bridge (default and feature selfhost-linux-x64-v1),
trnm-crypto-primitives (pq_auth default and selected
pq_public_verify_observation plus selected integration test
pq_public_verify_static), and trnm-data-availability
(cell::pq::tests default and feature hia-pq-public-verify-native).
The source rebind also requires the existing manifest feature
test and exact artifact reproduction. The report binds actual
observations and limitations; no production/whole-native/PQ release
gate is inferred.
