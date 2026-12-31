//! Source-qualified HIA decisions in the original typed-admission callback order.
//!
//! Each call contains only observations already requested by its caller. Body
//! equality borrows bounded stack copies; it never allocates a second body.
#![deny(unsafe_op_in_unsafe_fn)]

use crate::{AdmissionReject, CanonicalSignerId, CanonicalTxDigest, ResourceLimits};

const CHUNK: usize = 256;
const MAX_FRAME: usize = 24 + 2 * CHUNK;
const GUARD: usize = 16;
const MARK: u8 = 0xa5;

unsafe extern "C" {
    fn trnm_mempool_typed_phase_hia_v2(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}

fn header<const N: usize>(operation: u64) -> [u8; N] {
    let mut frame = [0; N];
    frame[..8].copy_from_slice(b"TMPH0002");
    frame[8..16].copy_from_slice(&operation.to_le_bytes());
    frame
}

fn word(frame: &mut [u8], offset: usize, value: u64) {
    frame[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn invoke(frame: &[u8]) -> Result<(), AdmissionReject> {
    assert!(frame.len() <= MAX_FRAME, "M05_TYPED_NATIVE_GEOMETRY");
    let mut input = [MARK; MAX_FRAME + 2 * GUARD];
    input[GUARD..GUARD + frame.len()].copy_from_slice(frame);
    let original = input;
    let mut output = [MARK; 1 + 2 * GUARD];
    let mut scratch = [MARK; 1 + 2 * GUARD];
    // Synchronous pinned borrowed entry; all three spans are live, disjoint,
    // and bounded. The phase source has no output or scratch write effects.
    let packed = unsafe {
        trnm_mempool_typed_phase_hia_v2(
            input[GUARD..].as_ptr(),
            frame.len(),
            output[GUARD..].as_mut_ptr(),
            1,
            scratch[GUARD..].as_mut_ptr(),
            1,
        )
    };
    assert_eq!(input, original, "M05_TYPED_NATIVE_INPUT_CHANGED");
    assert_eq!(
        output,
        [MARK; 1 + 2 * GUARD],
        "M05_TYPED_NATIVE_OUTPUT_CHANGED"
    );
    assert_eq!(
        scratch,
        [MARK; 1 + 2 * GUARD],
        "M05_TYPED_NATIVE_SCRATCH_CHANGED"
    );
    assert_eq!(packed >> 32, 0, "M05_TYPED_NATIVE_ABI_REFUSAL");
    match packed as u32 {
        0 => Ok(()),
        4 => Err(AdmissionReject::CanonicalValidationFailed),
        5 => Err(AdmissionReject::CanonicalDigestChanged),
        6 => Err(AdmissionReject::ZeroDigest),
        9 => Err(AdmissionReject::EmptyBody),
        10 => Err(AdmissionReject::BodyTooLarge),
        11 => Err(AdmissionReject::InvalidNonce),
        12 => Err(AdmissionReject::InvalidResourceLimits),
        13 => Err(AdmissionReject::ResourceLimitExceeded),
        _ => panic!("M05_TYPED_NATIVE_CONTRACT"),
    }
}

pub(crate) fn digest(
    current: CanonicalTxDigest,
    probed: CanonicalTxDigest,
) -> Result<(), AdmissionReject> {
    let mut frame = header::<80>(1);
    frame[16..48].copy_from_slice(&current.as_bytes());
    frame[48..80].copy_from_slice(&probed.as_bytes());
    invoke(&frame)
}

pub(crate) fn queued_identity(
    current_digest: CanonicalTxDigest,
    current_signer: CanonicalSignerId,
    queued_digest: CanonicalTxDigest,
    queued_signer: CanonicalSignerId,
) -> Result<(), AdmissionReject> {
    let mut frame = header::<144>(2);
    frame[16..48].copy_from_slice(&current_digest.as_bytes());
    frame[48..80].copy_from_slice(&current_signer.as_bytes());
    frame[80..112].copy_from_slice(&queued_digest.as_bytes());
    frame[112..144].copy_from_slice(&queued_signer.as_bytes());
    invoke(&frame)
}

pub(crate) fn body_policy(length: u64, maximum: u64) -> Result<(), AdmissionReject> {
    let mut frame = header::<32>(3);
    word(&mut frame, 16, length);
    word(&mut frame, 24, maximum);
    invoke(&frame)
}

pub(crate) fn nonce(value: u64) -> Result<(), AdmissionReject> {
    let mut frame = header::<24>(4);
    word(&mut frame, 16, value);
    invoke(&frame)
}

pub(crate) fn resources(
    limits: ResourceLimits,
    body_len: u64,
    configured: u64,
) -> Result<(), AdmissionReject> {
    let mut frame = header::<48>(5);
    for (index, value) in [body_len, configured, limits.max_gas, limits.max_bytes]
        .into_iter()
        .enumerate()
    {
        word(&mut frame, 16 + index * 8, value);
    }
    invoke(&frame)
}

fn equal_word(left: u64, right: u64) -> Result<(), AdmissionReject> {
    let mut frame = header::<32>(6);
    word(&mut frame, 16, left);
    word(&mut frame, 24, right);
    invoke(&frame)
}

pub(crate) fn duplicate_body_nonce(
    body: &[u8],
    nonce: u64,
    queued_body: &[u8],
    queued_nonce: u64,
) -> Result<(), AdmissionReject> {
    equal_word(body.len() as u64, queued_body.len() as u64)?;
    let mut frame = header::<MAX_FRAME>(7);
    for (current, queued) in body.chunks(CHUNK).zip(queued_body.chunks(CHUNK)) {
        let count = current.len();
        word(&mut frame, 16, count as u64);
        frame[24..24 + count].copy_from_slice(current);
        frame[24 + count..24 + 2 * count].copy_from_slice(queued);
        invoke(&frame[..24 + 2 * count])?;
    }
    equal_word(nonce, queued_nonce)
}

pub(crate) fn duplicate_fee_resources(
    fee: u128,
    limits: ResourceLimits,
    queued_fee: u128,
    queued_limits: ResourceLimits,
) -> Result<(), AdmissionReject> {
    let mut frame = header::<80>(8);
    frame[16..32].copy_from_slice(&fee.to_le_bytes());
    word(&mut frame, 32, limits.max_gas);
    word(&mut frame, 40, limits.max_bytes);
    frame[48..64].copy_from_slice(&queued_fee.to_le_bytes());
    word(&mut frame, 64, queued_limits.max_gas);
    word(&mut frame, 72, queued_limits.max_bytes);
    invoke(&frame)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn actual_static_phase_entry_preserves_full_width_and_chunk_boundaries() {
        assert_eq!(body_policy(0, 0), Err(AdmissionReject::EmptyBody));
        assert_eq!(body_policy(u64::MAX, u64::MAX), Ok(()));
        assert_eq!(nonce(u64::MAX), Ok(()));
        let limits = ResourceLimits {
            max_gas: u64::MAX,
            max_bytes: u64::MAX,
        };
        assert_eq!(resources(limits, u64::MAX, u64::MAX), Ok(()));
        for length in [0, 1, 255, 256, 257, 512, 513, 4096] {
            let body = vec![0x37; length];
            assert_eq!(
                duplicate_body_nonce(&body, u64::MAX, &body, u64::MAX),
                Ok(())
            );
            for index in [0, 255, 256, length.saturating_sub(1)] {
                if index < length {
                    let mut changed = body.clone();
                    changed[index] ^= 1;
                    assert_eq!(
                        duplicate_body_nonce(&changed, 1, &body, 1),
                        Err(AdmissionReject::CanonicalValidationFailed)
                    );
                }
            }
        }
        assert_eq!(
            duplicate_fee_resources(u128::MAX, limits, u128::MAX, limits),
            Ok(())
        );
        assert_eq!(
            duplicate_fee_resources(u128::MAX, limits, 0, limits),
            Err(AdmissionReject::CanonicalValidationFailed)
        );
    }
}
