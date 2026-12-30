# Ordinary Oracle source and feed ID selection

## Call path

The explicit oracle-id-candidate Cargo feature, together with
TRNM_ORACLE_ID_PROFILE=selfhost, selects the source-bound HIA callable on
native x86_64-unknown-linux-gnu. The public OracleSourceId parser and ordinary
OracleSnapshot constructor reach the same source and feed validation
functions. The adapter calls the native ABI once per validation and maps its
canonical, empty and noncanonical outcomes to the existing OracleError
variants, retaining the original raw and canonical strings.

The original Rust crate is recoverable byte for byte by reversing the one
module-selection block and three declaration guards. Its original 137,263
bytes, validation order, public API and tests are checked by the publisher.
The selected adapter has its own complete source identity. An invalid native
ABI result fails immediately; no Rust normalization fallback is selected.

## Publication and build

The publisher emits the actual selfhost object using the pinned f33d compiler
and includes the original complete callable source roster. Its archive has one
oracle_id.o member and the trnm_oracle_id_hia_v1 symbol. The independent object
reader verifies the entire code, symbol table, absence of imported symbols and
relocations. Symbol renaming preserves every instruction byte.

The qualified archive is 33,998 bytes with SHA256
e7bf3cd1ebe6ef98d9ab4bc82c2ff96d5d3d06d03793fa8e6d8c3db3c8d27502.
The compiler is 673,903 bytes with SHA256
87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54.
The loader binds exactly thirty-one source files, the fixed compiler identity
and the fixed archive identity through a canonical text manifest. The archive
hex is lowercase, exact length and contains no whitespace. Publication staging
uses private owned files, readback and guarded rollback. The native directory
is created only below the canonical existing Oracle crate. Existing outputs
must have mode 0644. Complete source, mode and publication verification runs
inside the installation transaction; its refusal restores prior output bytes
and modes and removes a newly created empty native directory.

The default package retains its original validator path. The selected path
requires the exact profile, host and target. Missing or unsupported selection
inputs are rejected before native archive installation. The optional SHA256
build dependency resolves to the existing established sha2 implementation and
is used solely for source/archive identity verification.

## Qualification

The qualifier invokes the original locked offline Cargo all-targets test
suite in checked and release modes, both default and selected. Each default
run must pass all 118 original tests; each selected run must pass those exact
names plus the four ordinary-call adapter tests. Failed, ignored, measured or
filtered cases cannot satisfy the gate. All four strict Clippy profiles run.

The actual Cargo test executables are inspected independently. The complete
33,246-byte HIA instruction stream must begin at the exported native symbol in
both selected executables and be absent from both default executables. The
actual selected Cargo build-script executable runs one accepted publication
and thirteen refusal cases, including modified source, aliases, malformed
manifests, archive co-mutation and wrong host or target. Each refusal must
leave its output directory empty. Four actual Cargo selection refusals verify
the profile contract.

All command arguments, complete stdout/stderr streams, original test names,
compiler identities, source identities and before/after observations are
retained. The twelve Python controls separately exercise source preservation,
archive identity and installation transactions.

## Scope

The qualification covers ordinary source and feed ID validation. Price
aggregation, snapshot hashing, feed configuration, storage, network transport,
ARM64 execution and whole-package retirement retain their own obligations.
The ordinary ID gate does not activate production or retire trnm-oracle.
