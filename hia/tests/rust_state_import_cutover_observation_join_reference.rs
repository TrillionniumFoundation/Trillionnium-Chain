// Run the actual verifier. Fixture observations never authenticate signatures.
use std::{
    cell::Cell,
    io::{self, Read, Write},
};
use trnm_state_import::{
    CutoverAttestationV0, CutoverSignatureVerifierV0, Digest32V0, MigrationErrorV0,
    MigrationHostErrorV0, MigrationProjectionV0, verify_cutover_agreement_v0,
};

const REFUSED: &str = "private fixture explicitly refuses observed callback";

struct Fixture<'a> {
    records: &'a [(CutoverAttestationV0, u64, u64)],
    consumed: Cell<u32>,
}
impl CutoverSignatureVerifierV0 for Fixture<'_> {
    type Error = io::Error;

    fn verify_attestation(&self, item: &CutoverAttestationV0) -> Result<u64, Self::Error> {
        self.consumed.set(self.consumed.get() + 1);
        match self.records.iter().find(|(original, _, _)| original == item) {
            Some((_, 1, weight)) => Ok(*weight),
            Some((_, 2, _)) => Err(io::Error::new(io::ErrorKind::PermissionDenied, REFUSED)),
            _ => Err(io::Error::other("unexpected fixture callback or tag")),
        }
    }
}
fn digest(value: &[u8]) -> Digest32V0 {
    Digest32V0(value.try_into().unwrap())
}
fn le(value: &[u8]) -> u64 {
    u64::from_le_bytes(value.try_into().unwrap())
}
fn be(value: &[u8]) -> u64 {
    u64::from_be_bytes(value.try_into().unwrap())
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut raw = Vec::new();
    io::stdin().read_to_end(&mut raw)?;
    let mut input = raw.as_slice();
    let mut output = io::BufWriter::new(io::stdout().lock());
    while !input.is_empty() {
        let (length, remaining) = input.split_at_checked(8).ok_or("missing extent")?;
        let (row, remaining) = remaining.split_at_checked(usize::try_from(le(length))?)
            .ok_or("incomplete frame")?;
        let (projection_bytes, records) = row.split_at_checked(104).ok_or("short projection")?;
        if !records.len().is_multiple_of(176) {
            return Err("partial fixture record".into());
        }
        let zero = Digest32V0([0; 32]);
        let projection = MigrationProjectionV0 {
            plan_digest: digest(&projection_bytes[..32]),
            target_state_root: digest(&projection_bytes[32..64]),
            target_genesis_id: digest(&projection_bytes[64..96]),
            source_export_root: zero, source_ordered_rows_digest: zero, target_row_count: 0,
            target_rows_digest: zero, rows: Vec::new(),
        };
        let required = be(&projection_bytes[96..104]);
        let fixtures: Vec<_> = records.chunks_exact(176).map(|r| {
            (CutoverAttestationV0 {
                signer_id: digest(&r[..32]), plan_digest: digest(&r[32..64]),
                target_state_root: digest(&r[64..96]), target_genesis_id: digest(&r[96..128]),
                signature_digest: digest(&r[128..160]),
            }, le(&r[160..168]), be(&r[168..176]))
        }).collect();
        let attestations: Vec<_> = fixtures.iter().map(|v| v.0).collect();
        let verifier = Fixture { records: &fixtures, consumed: Cell::new(0) };
        let mut result = [0; 80];
        let status: u32 = match verify_cutover_agreement_v0(&verifier, &projection, required, &attestations) {
            Ok(agreement) => {
                result[8..16].copy_from_slice(&agreement.signed_weight.to_be_bytes());
                result[16..48].copy_from_slice(&agreement.signer_set_digest.0);
                result[48..].copy_from_slice(&agreement.agreement_digest.0);
                0
            }
            Err(MigrationHostErrorV0::CutoverSignature(error))
                if error.kind() == io::ErrorKind::PermissionDenied && error.to_string() == REFUSED => 104,
            Err(MigrationHostErrorV0::Protocol(MigrationErrorV0::InvalidCutoverAgreement)) => 100,
            Err(MigrationHostErrorV0::Protocol(MigrationErrorV0::InsufficientCutoverWeight)) => 106,
            Err(MigrationHostErrorV0::Protocol(MigrationErrorV0::WeightOverflow)) => 108,
            Err(other) => return Err(other.into()),
        };
        result[..4].copy_from_slice(&status.to_le_bytes());
        result[4..8].copy_from_slice(&verifier.consumed.get().to_le_bytes());
        output.write_all(&result)?;
        input = remaining;
    }
    output.flush()?;
    Ok(())
}
