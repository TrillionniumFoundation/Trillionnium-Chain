# Current RISC Zero W1 migration experiment, v3

This isolated crate runs the **original complete W1 v2 relation** with the
RISC Zero 3.2.0 proof family. It has no chain-admission authority. Existing
profiles, lockfiles, receipts and qualification owners remain historical
inputs; this crate does not approve or relabel them.

The profile is `trnm-w1-risc0-3.2.0-poseidon2-join-v3`. Its verifier permits only
the selected succinct receipt, Poseidon2 suite, exact final recursion control
ID, control root and verifier-parameter digest. It checks the full successful
guest claim, the original fixed ImageID, the original complete public journal
and independently supplied header/model/input commitments. Development-mode
receipts are disabled at build time. An old proof is an explicit refusal test,
not an input from which a new proof is manufactured.

## Preserved statement and guest

`src/main.rs` imports the original `w1_zkvm/relation` crate, original fixed v2
image and original bounded receipt decoder. The original input, guest, header
and expected-artifact bytes are checked against their existing SHA-256 pins.
The guest is the retained 375,928-byte `R0BF` program. **This experiment does
not rebuild that guest.** SDK image calculation and a fresh normal proof are
separate evidence from reproducing or reviewing the historical guest build.

The original statement concerns W1's fixed arithmetic relation. It does not
establish useful neural training, learning gain, consensus security,
post-quantum soundness, quantum work, distributed availability or production
acceptance.

## Normal build and execution

Use a recorded host compiler, the committed lockfile, and a separately
verified official `r0vm 3.2.0` binary. The selected release and upstream archive
hash are in
[`w1-risc0-migration-current-v3.json`](../../../config/pon/w1-risc0-migration-current-v3.json).

```sh
cargo test --locked --manifest-path formal/pon-nakamoto-v1/w1_current_v3/Cargo.toml
cargo test --locked --manifest-path formal/pon-nakamoto-v1/w1_current_v3/Cargo.toml \
  -p trnm-w1-zk-relation --lib
cargo build --release --locked \
  --manifest-path formal/pon-nakamoto-v1/w1_current_v3/Cargo.toml
```

The binary supports four operations:

```text
w1-current-v3 --profile
w1-current-v3 --native-once INPUT HEADER EXPECTED_ARTIFACTS
w1-current-v3 --prove R0VM R0VM_SHA256 INPUT GUEST HEADER EXPECTED_ARTIFACTS NEW_OUTPUT_DIRECTORY
w1-current-v3 --verify RECEIPT HEADER EXPECTED_ARTIFACTS
```

`--prove` checks the supplied backend bytes and reported version, executes the
complete native relation, checks the retained guest with the new SDK, and
requests a fresh succinct proof from that explicit backend. It verifies the
actual receipt and rereads the durable receipt. A **separate** `--verify`
process is still required: same-process readback is not reported as independent
process verification. Each proving output directory must be new.

For each experiment retain the exact source and resolved feature graph, full
command stdout/stderr and exit status, compiler/backend identities, resource
limits, execution interval, native result, actual receipt and independent
verification result. Record backend and verifier bytes before and after the
interval. Those observations are not immutable-execution attestation.

All printed qualification fields remain false, including when normal proof
verification succeeds. Consumer migration and the original qualification
owner's review are separate work. See the
[migration observation](../../../docs/security/RISC0_MIGRATION_CURRENT_V3_20261218.md)
for actual progress and unresolved conditions.
