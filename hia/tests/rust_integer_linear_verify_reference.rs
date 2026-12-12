//! Test adapter: execute the unchanged complete Cargo-built original library.
use std::io::{self, Read, Write};
use trnm_verification_profiles::exact_integer_linear_v1::{
    IntegerLinearContextV1, IntegerLinearErrorV1, verify_integer_linear_v1,
};

fn error(value: IntegerLinearErrorV1) -> u32 {
    use IntegerLinearErrorV1::*;
    match value {
        Length => 1,
        CanonicalEncoding => 2,
        Context => 3,
        Family => 4,
        Slot => 5,
        Rank => 6,
        Shape => 7,
        FactorBound => 8,
        DeltaBound => 9,
        IntegerRange => 10,
        ArithmeticOverflow => 11,
        WorkBudget => 12,
    }
}

fn execute(raw: &[u8]) -> Result<Vec<u8>, u32> {
    if raw.len() < 88 || &raw[..4] != b"ILV1" || raw[4..8] != [0; 4] || raw[73..80] != [0; 7] {
        return Err(100);
    }
    let context = IntegerLinearContextV1::new(
        raw[8..40].try_into().unwrap(),
        raw[40..72].try_into().unwrap(),
        raw[72],
    )
    .map_err(error)?;
    let budget = u64::from_le_bytes(raw[80..88].try_into().unwrap());
    let update = verify_integer_linear_v1(&context, &raw[88..], budget as usize).map_err(error)?;
    let mut result = Vec::new();
    result.extend_from_slice(b"ILV1OUT\0");
    result.extend_from_slice(&(update.rank() as u64).to_le_bytes());
    result.extend_from_slice(&(update.factor_coefficients() as u64).to_le_bytes());
    result.extend_from_slice(&(update.product_multiplications() as u64).to_le_bytes());
    result.extend_from_slice(&update.context().family());
    result.extend_from_slice(&update.context().parent_artifact());
    result.extend_from_slice(&u64::from(update.context().slot()).to_le_bytes());
    result.extend_from_slice(&update.context().contract_id());
    result.extend_from_slice(&update.artifact());
    result.extend_from_slice(&update.function_fingerprint());
    for row in update.delta() {
        for value in row {
            result.extend_from_slice(&value.to_le_bytes());
        }
    }
    let normal = update.normal_bytes();
    result.extend_from_slice(&(normal.len() as u32).to_le_bytes());
    result.extend_from_slice(&normal);
    Ok(result)
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut remaining = input.as_slice();
    let mut output = io::stdout().lock();
    while !remaining.is_empty() {
        assert!(remaining.len() >= 4);
        let size = u32::from_le_bytes(remaining[..4].try_into().unwrap()) as usize;
        assert!(remaining.len() >= size + 4);
        let response = execute(&remaining[4..4 + size]);
        let (status, bytes) = match response {
            Ok(bytes) => (0, bytes),
            Err(status) => (status, Vec::new()),
        };
        output.write_all(&status.to_le_bytes())?;
        output.write_all(&(bytes.len() as u32).to_le_bytes())?;
        output.write_all(&bytes)?;
        remaining = &remaining[4 + size..];
    }
    Ok(())
}
