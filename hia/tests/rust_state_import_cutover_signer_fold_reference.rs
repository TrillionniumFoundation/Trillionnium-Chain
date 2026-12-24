// Disposable weights, no signature authority. Invoke the actual public verifier.
use std::io::{self, Read, Write};
use trnm_state_import::{
    CutoverAttestationV0, CutoverSignatureVerifierV0, Digest32V0, MigrationErrorV0,
    MigrationHostErrorV0, MigrationProjectionV0, verify_cutover_agreement_v0,
};

struct FixtureWeights;
impl CutoverSignatureVerifierV0 for FixtureWeights {
    type Error = io::Error;
    fn verify_attestation(&self, item: &CutoverAttestationV0) -> Result<u64, Self::Error> {
        Ok(u64::from_be_bytes(item.signature_digest.0[..8].try_into().unwrap()))
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut output = io::BufWriter::new(io::stdout().lock());
    let commitment = Digest32V0([9; 32]);
    let projection = MigrationProjectionV0 {
        plan_digest: commitment, source_export_root: commitment,
        source_ordered_rows_digest: commitment, target_row_count: 0,
        target_rows_digest: commitment, target_state_root: commitment,
        target_genesis_id: commitment, rows: Vec::new(),
    };
    let mut cursor = input.as_slice();
    while !cursor.is_empty() {
        let (length, rest) = cursor.split_at_checked(8).ok_or("missing message span")?;
        let width = usize::try_from(u64::from_le_bytes(length.try_into()?))?;
        let (cells, remaining) = rest.split_at_checked(width).ok_or("missing message bytes")?;
        if !cells.len().is_multiple_of(40) {
            return Err("partial signer".into());
        }
        let rows: Vec<_> = cells.chunks_exact(40).map(|item| {
            let mut fixture_weight = [0u8; 32];
            fixture_weight[..8].copy_from_slice(&item[32..]);
            fixture_weight[31] = 1; // Let the actual callback return zero weight.
            CutoverAttestationV0 {
                signer_id: Digest32V0(item[..32].try_into().unwrap()),
                plan_digest: commitment, target_state_root: commitment,
                target_genesis_id: commitment, signature_digest: Digest32V0(fixture_weight),
            }
        }).collect();
        let mut result = [0; 44];
        let status: u32 = match verify_cutover_agreement_v0(&FixtureWeights, &projection, 1, &rows) {
            Ok(agreement) => {
                result[4..12].copy_from_slice(&agreement.signed_weight.to_le_bytes());
                result[12..].copy_from_slice(&agreement.signer_set_digest.0);
                0
            }
            Err(MigrationHostErrorV0::Protocol(MigrationErrorV0::InvalidCutoverAgreement)) => 100,
            Err(MigrationHostErrorV0::Protocol(MigrationErrorV0::WeightOverflow)) => 108,
            Err(other) => return Err(other.into()),
        };
        result[..4].copy_from_slice(&status.to_le_bytes());
        output.write_all(&result)?;
        cursor = remaining;
    }
    output.flush()?;
    Ok(())
}
