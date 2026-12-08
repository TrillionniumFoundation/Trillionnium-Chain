// Actual public verifier oracle with one disposable untrusted fixture weight.
use std::io::{self, Read, Write};
use trnm_state_import::{
    CutoverAttestationV0, CutoverSignatureVerifierV0, Digest32V0, MigrationErrorV0,
    MigrationHostErrorV0, MigrationProjectionV0, verify_cutover_agreement_v0,
};

struct FixtureWeight(u64);
impl CutoverSignatureVerifierV0 for FixtureWeight {
    type Error = io::Error;
    fn verify_attestation(&self, _: &CutoverAttestationV0) -> Result<u64, Self::Error> {
        Ok(self.0)
    }
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    if !input.len().is_multiple_of(144) {
        return Err("partial original fixture".into());
    }
    let mut output = io::BufWriter::new(io::stdout().lock());
    let zero = Digest32V0([0; 32]);
    for row in input.chunks_exact(144) {
        let mut answer = [0u8; 97];
        let plan = Digest32V0(row[..32].try_into()?);
        let root = Digest32V0(row[32..64].try_into()?);
        let genesis = Digest32V0(row[64..96].try_into()?);
        let signed = u64::from_be_bytes(row[96..104].try_into()?);
        let required = u64::from_be_bytes(row[104..112].try_into()?);
        let projection = MigrationProjectionV0 {
            plan_digest: plan, target_state_root: root, target_genesis_id: genesis,
            source_export_root: zero, source_ordered_rows_digest: zero, target_row_count: 0,
            target_rows_digest: zero, rows: Vec::new(),
        };
        let attestation = CutoverAttestationV0 {
            signer_id: Digest32V0(row[112..144].try_into()?),
            plan_digest: plan, target_state_root: root, target_genesis_id: genesis,
            signature_digest: Digest32V0([0x7f; 32]),
        };
        answer[0] = match verify_cutover_agreement_v0(
            &FixtureWeight(signed), &projection, required, &[attestation],
        ) {
            Ok(value) => {
                answer[1..33].copy_from_slice(&value.signer_set_digest.0);
                answer[33..65].copy_from_slice(&value.agreement_digest.0);
                answer[65..].copy_from_slice(&value.canonical_digest().0);
                0
            }
            Err(MigrationHostErrorV0::Protocol(MigrationErrorV0::InvalidCutoverAgreement)) => 100,
            Err(MigrationHostErrorV0::Protocol(MigrationErrorV0::InsufficientCutoverWeight)) => 106,
            Err(other) => return Err(other.into()),
        };
        output.write_all(&answer)?;
    }
    output.flush()?;
    Ok(())
}
