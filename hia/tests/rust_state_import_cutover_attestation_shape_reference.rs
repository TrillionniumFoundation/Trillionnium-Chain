// Original public verifier oracle: deliberately reject every actual callback.
use std::{
    cell::Cell,
    io::{self, Read, Write},
};
use trnm_state_import::{
    CutoverAttestationV0, CutoverSignatureVerifierV0, Digest32V0, MigrationErrorV0,
    MigrationHostErrorV0, MigrationProjectionV0, verify_cutover_agreement_v0,
};

const EXTERNAL_REFUSAL: &str = "private oracle reached external signature owner";

struct AlwaysRefuse(Cell<u8>);
impl CutoverSignatureVerifierV0 for AlwaysRefuse {
    type Error = io::Error;
    fn verify_attestation(&self, _: &CutoverAttestationV0) -> Result<u64, Self::Error> {
        self.0.set(self.0.get().checked_add(1).unwrap());
        Err(io::Error::new(io::ErrorKind::PermissionDenied, EXTERNAL_REFUSAL))
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    if !input.len().is_multiple_of(256) {
        return Err("incomplete fixture row".into());
    }
    let zero = Digest32V0([0; 32]);
    let mut output = io::BufWriter::new(io::stdout().lock());
    for row in input.chunks_exact(256) {
        let field = |n: usize| Digest32V0(row[n * 32..(n + 1) * 32].try_into().unwrap());
        let projection = MigrationProjectionV0 {
            plan_digest: field(0), target_state_root: field(1), target_genesis_id: field(2),
            source_export_root: zero, source_ordered_rows_digest: zero, target_row_count: 0,
            target_rows_digest: zero, rows: Vec::new(),
        };
        let item = CutoverAttestationV0 {
            signer_id: field(3), plan_digest: field(4), target_state_root: field(5),
            target_genesis_id: field(6), signature_digest: field(7),
        };
        let verifier = AlwaysRefuse(Cell::new(0));
        let status = match verify_cutover_agreement_v0(&verifier, &projection, 1, &[item]) {
            Err(MigrationHostErrorV0::CutoverSignature(err))
                if err.kind() == io::ErrorKind::PermissionDenied
                    && err.to_string() == EXTERNAL_REFUSAL && verifier.0.get() == 1 => 0,
            Err(MigrationHostErrorV0::Protocol(MigrationErrorV0::InvalidCutoverAgreement))
                if verifier.0.get() == 0 => 100,
            other => return Err(format!("unexpected original outcome: {other:?}").into()),
        };
        output.write_all(&[status, verifier.0.get()])?;
    }
    output.flush()?;
    Ok(())
}
