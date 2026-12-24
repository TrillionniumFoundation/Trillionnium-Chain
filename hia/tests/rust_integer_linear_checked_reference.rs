//! Original private checked updates are constructed only by the original verifier.
use std::io::{self, Read, Write};
use trnm_verification_profiles::exact_integer_linear_v1::{
    CheckedIntegerLinearUpdateV1, IntegerLinearContextV1, IntegerLinearErrorV1,
    verify_integer_linear_v1,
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

fn verify(raw: &[u8]) -> Result<CheckedIntegerLinearUpdateV1, u32> {
    if raw.len() < 88 || &raw[..4] != b"ILV1" || raw[4..8] != [0; 4] || raw[73..80] != [0; 7] {
        return Err(100);
    }
    let context = IntegerLinearContextV1::new(
        raw[8..40].try_into().unwrap(),
        raw[40..72].try_into().unwrap(),
        raw[72],
    )
    .map_err(error)?;
    let budget = u64::from_le_bytes(raw[80..88].try_into().unwrap()) as usize;
    verify_integer_linear_v1(&context, &raw[88..], budget).map_err(error)
}

fn main() -> io::Result<()> {
    let mut raw = Vec::new();
    io::stdin().read_to_end(&mut raw)?;
    if raw.len() < 16 || &raw[..8] != b"ILPAIR1\0" {
        std::process::exit(64);
    }
    let left = u32::from_le_bytes(raw[8..12].try_into().unwrap()) as usize;
    let right = u32::from_le_bytes(raw[12..16].try_into().unwrap()) as usize;
    if left > 32856 || right > 32856 || raw.len() != 16 + left + right {
        std::process::exit(64);
    }
    let (left_status, right_status, same, completed) = match verify(&raw[16..16 + left]) {
        Err(status) => (status, u32::MAX, 2_u64, 0_u64),
        Ok(a) => match verify(&raw[16 + left..]) {
            Err(status) => (0, status, 2, 1),
            Ok(b) => (0, 0, u64::from(a.same_declared_update(&b)), 2),
        },
    };
    let mut out = io::stdout().lock();
    out.write_all(b"ILPC1\0\0\0")?;
    out.write_all(&left_status.to_le_bytes())?;
    out.write_all(&right_status.to_le_bytes())?;
    out.write_all(&same.to_le_bytes())?;
    out.write_all(&completed.to_le_bytes())?;
    Ok(())
}
