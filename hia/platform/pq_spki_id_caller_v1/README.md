# Public SPKI key-ID selected caller (development only)

The existing Rust `trnm-cell pq-key-public` command remains Rust by default.
The additional feature `hia-pq-public-key-id-native` and explicit
`--key-id-profile selfhost-linux-x64-v1` select the existing HIA
`pq_frame` operation zero. The private seed is always read and derived in
the original zeroizing Rust key constructor; only the resulting public
SPKI enters HIA. The original Rust key-ID function must succeed and match
the native result exactly before the unchanged create-new public DER
write. Unknown or unavailable profiles, native errors, malformed ABI,
canary changes and mismatch all refuse without fallback. No signing,
signature verification, peer TLS, owner activation or consensus authority
is delegated.

The original DER extent is 1974 bytes. Its exact 22-byte outer SPKI
prefix includes the ML-DSA-65 OID 2.16.840.1.101.3.4.3.18. ID derivation
is SHA-256 of the exact original domain bytes `TRNM/PoN/PQKey/v1\0` and
the full DER; structural validation is not verification of a key's
private possession or signature.

On the frozen parent recorded in qualification.json, both actual
direct and selfhost native objects matched the original locked Rust
protocol function on all 5899 fixed public cases (279 accepted, 5620
rejected, eight alignment residues); each refused ten invalid ABI
descriptors with no writes. The selected static caller additionally
exercised original ML-DSA public SPKI construction for five fixed
test-only seed vectors and observed exact original output bytes,
duplicate-output protection, seed refusal, disabled profile refusal,
strict scope, and deliberate mismatch refusal. Four locked Cargo
configurations passed respectively 3, 4, 5 and 6 tests; strict selected
Clippy and focused formatting passed. Full workspace formatting was
not qualified (unrelated pre-existing formatting and missing sparse
fixture). Exact unchanged Cargo.lock, original functions and native
source graph are bound in the qualification. Both new SPKI and prior
manifest static artifacts re-emitted byte identically, while the
prior manifest's changed source pins are explicitly versioned in
manifest-source-rebinding-v2.json; prior evidence is not rewritten.

Reproduction: set HIA_TOOLCHAIN_ROOT to the pinned Hepta toolchain in
hia/toolchain.lock.json; use the pinned compiler hash in build_static.py.
Run the builder with --compiler and a new external --output path.
For differential verification, build the original Rust protocol
library with locked Cargo and compile
hia/tests/rust_pq_public_spki_id_reference.rs against that actual rlib
with rustc --edition=2021 -L dependency=TARGET/debug/deps
--extern trnm_protocol=EXACT_RLIB. Execute
hia/tests/test_pq_public_spki_id_differential.py with --original
ORACLE, --direct DIRECT_SHARED, --selfhost SELFHOST_SHARED and
--output NEW_JSON. The shared objects are native pq_frame f0 outputs
from the pinned toolchain; the direct diagnostic link requires libc
(abort/memset), whereas the static selected selfhost object has no
undefined symbol and exports only the renamed borrowed entry.

For the actual CLI tests, in trillionnium run cargo test --locked
--offline -p trnm-data-availability --bin trnm-cell
--test cell_manifest_hash32_cli --test cell_pq_public_key_id_cli
with no features, with each feature alone, and with both feature names
comma separated. See qualification.json for exact observed identities.

This is a public observation qualification only. It does not close
the full cryptography gate, physical PQ signatures/secure key custody,
TLS/identity integration, QROM/release proof, or whole native Chain.
