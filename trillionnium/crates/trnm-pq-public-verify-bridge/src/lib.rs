#![deny(unsafe_code)]
#![deny(unsafe_op_in_unsafe_fn)]
//! Optional exact public-only borrowed ML-DSA-65 verification ABI.
//! No key construction, signing, ownership, or authorization transitions.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum VerifyFailure {
    Unavailable,
    Input,
    Refused,
    Contract,
}

#[cfg(feature = "selfhost-linux-x64-v1")]
#[allow(unsafe_code)]
mod ffi {
    unsafe extern "C" {
        fn trnm_pq_public_signature_verify_hia_v1(
            input: *const u8,
            input_len: usize,
            output: *mut u8,
            output_len: usize,
            scratch: *mut u8,
            scratch_len: usize,
        ) -> u32;
    }

    pub(super) fn invoke(input: &[u8], output: &mut [u8], scratch: &mut [u8]) -> u32 {
        // SAFETY: the build pins one exact synchronous borrowed ABI. The three
        // slices are disjoint live bounds, and contain only public data.
        unsafe {
            trnm_pq_public_signature_verify_hia_v1(
                input.as_ptr(),
                input.len(),
                output.as_mut_ptr(),
                output.len(),
                scratch.as_mut_ptr(),
                scratch.len(),
            )
        }
    }
}

#[cfg(feature = "selfhost-linux-x64-v1")]
fn check_reply(status: u32, output: &[u8], scratch: &[u8]) -> Result<(), VerifyFailure> {
    if status != 24
        || output.len() != 64
        || scratch.len() != 32768
        || output[8..24].iter().any(|&b| b != 0)
        || output[24..].iter().any(|&b| b != 0xa5)
        || scratch.iter().any(|&b| b != 0)
    {
        return Err(VerifyFailure::Contract);
    }
    let code = u64::from_le_bytes(
        output[..8]
            .try_into()
            .map_err(|_| VerifyFailure::Contract)?,
    );
    match code {
        0 => Ok(()),
        2 | 5 => Err(VerifyFailure::Refused),
        _ => Err(VerifyFailure::Contract),
    }
}

/// This is a public mathematical observation, not a key pin or authorization.
/// The caller must independently run the original canonical verifier.
/// Pure ML-DSA-65 with empty context only; there is no raw-mu or prehash mode.
#[cfg(feature = "selfhost-linux-x64-v1")]
pub fn verify_public(
    public_key: &[u8],
    message: &[u8],
    signature: &[u8],
) -> Result<(), VerifyFailure> {
    if public_key.len() != 1952 || signature.len() != 3309 || message.len() > 65536 {
        return Err(VerifyFailure::Input);
    }
    const GUARD: usize = 16;
    const OUT: usize = 64;
    const WORK: usize = 32768;
    let n = 64 + public_key.len() + signature.len() + message.len();
    let mut input = vec![0xa5; GUARD + n + GUARD];
    let frame = &mut input[GUARD..GUARD + n];
    frame[..64].fill(0);
    frame[..8].copy_from_slice(b"TRNMPQV1");
    frame[16..24].copy_from_slice(&(public_key.len() as u64).to_le_bytes());
    frame[24..32].copy_from_slice(&(signature.len() as u64).to_le_bytes());
    frame[32..40].copy_from_slice(&(message.len() as u64).to_le_bytes());
    let start = 64 + public_key.len();
    let msg_start = start + signature.len();
    frame[64..start].copy_from_slice(public_key);
    frame[start..msg_start].copy_from_slice(signature);
    frame[msg_start..].copy_from_slice(message);
    let before = input.clone();
    let mut output = [0xa5; GUARD + OUT + GUARD];
    let mut scratch = vec![0xa5; GUARD + WORK + GUARD];
    let status = ffi::invoke(
        &input[GUARD..GUARD + n],
        &mut output[GUARD..GUARD + OUT],
        &mut scratch[GUARD..GUARD + WORK],
    );
    if input != before
        || output[..GUARD]
            .iter()
            .chain(&output[GUARD + OUT..])
            .any(|&b| b != 0xa5)
        || scratch[..GUARD]
            .iter()
            .chain(&scratch[GUARD + WORK..])
            .any(|&b| b != 0xa5)
    {
        return Err(VerifyFailure::Contract);
    }
    check_reply(
        status,
        &output[GUARD..GUARD + OUT],
        &scratch[GUARD..GUARD + WORK],
    )
}

#[cfg(not(feature = "selfhost-linux-x64-v1"))]
pub fn verify_public(_: &[u8], _: &[u8], _: &[u8]) -> Result<(), VerifyFailure> {
    Err(VerifyFailure::Unavailable)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    #[cfg(not(feature = "selfhost-linux-x64-v1"))]
    fn default_bridge_is_unavailable() {
        assert_eq!(
            verify_public(&[0; 1952], b"test", &[0; 3309]),
            Err(VerifyFailure::Unavailable)
        );
    }
    #[test]
    #[cfg(feature = "selfhost-linux-x64-v1")]
    fn selected_contract_rejects_wrong_shape_and_malformed_reply() {
        assert_eq!(verify_public(&[], b"test", &[]), Err(VerifyFailure::Input));
        let mut output = [0xa5; 64];
        output[..24].fill(0);
        let mut scratch = vec![0; 32768];
        assert_eq!(check_reply(24, &output, &scratch), Ok(()));
        assert_eq!(
            check_reply(0, &output, &scratch),
            Err(VerifyFailure::Contract)
        );
        output[0] = 5;
        assert_eq!(
            check_reply(24, &output, &scratch),
            Err(VerifyFailure::Refused)
        );
        output[0] = 9;
        assert_eq!(
            check_reply(24, &output, &scratch),
            Err(VerifyFailure::Contract)
        );
        output[0] = 0;
        scratch[0] = 1;
        assert_eq!(
            check_reply(24, &output, &scratch),
            Err(VerifyFailure::Contract)
        );
    }
}
