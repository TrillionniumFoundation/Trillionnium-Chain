//! Explicit development observation of an already-derived public ML-DSA SPKI.
//! The original Rust key constructor and key-ID owner remain mandatory.
use trnm_data_availability::cell::{CellErrorV1, CellResultV1};

const GUARD: usize = 16;
const HEADER: usize = 64;
const OUT: usize = 4096;
const WORK: usize = 131_328;
const INPUT_MAX: usize = 1 << 20;
const CANARY: u8 = 0xa5;
const WIDTH: usize = 32;
const INVALID_CONTRACT: CellErrorV1 = CellErrorV1::Invalid("PQ public key-id native contract");

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum NativeError {
    PublicKeyDer,
    Contract,
}

unsafe extern "C" {
    fn trnm_pq_public_spki_id_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn observe(spki: &[u8]) -> std::result::Result<[u8; WIDTH], NativeError> {
    // The original rejects every wrong SPKI extent before hashing. Bound the
    // private descriptor without allocating or copying an over-limit body.
    if spki.len() > INPUT_MAX - HEADER {
        return Err(NativeError::PublicKeyDer);
    }
    let n = HEADER + spki.len();
    let mut input = vec![CANARY; GUARD + n + GUARD];
    let request = &mut input[GUARD..GUARD + n];
    request[..HEADER].fill(0);
    request[..8].copy_from_slice(b"TRNMPQF1");
    // Operation zero is strictly the existing native public key-ID value,
    // never a signature, verifier construction, signing or owner operation.
    request[16..24].copy_from_slice(&(spki.len() as u64).to_le_bytes());
    request[HEADER..].copy_from_slice(spki);
    let input_before = input.clone();
    let mut output = vec![CANARY; GUARD + OUT + GUARD];
    let mut scratch = vec![CANARY; GUARD + WORK + GUARD];
    // SAFETY: the exact fixed self-hosted HIA pq_frame f0 object is pinned
    // by build.rs. All spans are distinct live bounded allocations. The
    // operation is synchronous, borrows only public input and uses op0 only.
    // The source contract requires a 4096-byte output and 131328-byte work
    // extent; guard and unused output bytes are checked after every return.
    let status = unsafe {
        trnm_pq_public_spki_id_hia_v1(
            input[GUARD..GUARD + n].as_ptr(),
            n,
            output[GUARD..GUARD + OUT].as_mut_ptr(),
            OUT,
            scratch[GUARD..GUARD + WORK].as_mut_ptr(),
            WORK,
        )
    };
    if input != input_before
        || output[..GUARD].iter().any(|&x| x != CANARY)
        || output[GUARD + OUT..].iter().any(|&x| x != CANARY)
        || scratch[..GUARD].iter().any(|&x| x != CANARY)
        || scratch[GUARD + WORK..].iter().any(|&x| x != CANARY)
        || scratch[GUARD..GUARD + WORK].iter().any(|&x| x != 0)
    {
        return Err(NativeError::Contract);
    }
    let reply = &output[GUARD..GUARD + OUT];
    let word = |at: usize| -> std::result::Result<u64, NativeError> {
        Ok(u64::from_le_bytes(
            reply[at..at + 8]
                .try_into()
                .map_err(|_| NativeError::Contract)?,
        ))
    };
    match (status, word(0)?, word(8)?, word(16)?) {
        (56, 0, 32, 0) if reply[56..].iter().all(|&x| x == CANARY) => {
            reply[24..56].try_into().map_err(|_| NativeError::Contract)
        }
        (24, 10, 0, 0) if reply[24..].iter().all(|&x| x == CANARY) => {
            Err(NativeError::PublicKeyDer)
        }
        _ => Err(NativeError::Contract),
    }
}

/// Return the actual HIA-observed public identity only on exact agreement
/// with the already successful original Rust owner. No fallback is allowed.
pub(super) fn observe_and_match(spki: &[u8], original: [u8; WIDTH]) -> CellResultV1<[u8; WIDTH]> {
    let native = observe(spki).map_err(|_| INVALID_CONTRACT)?;
    if native != original {
        return Err(INVALID_CONTRACT);
    }
    Ok(native)
}

#[cfg(test)]
mod tests {
    use super::*;
    use sha2::{Digest, Sha256};
    use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
    use trnm_protocol::pq_frame::{ml_dsa_65_key_id_from_spki, PqFrameError};

    const PREFIX: [u8; 22] = [
        0x30, 0x82, 0x07, 0xb2, 0x30, 0x0b, 0x06, 0x09, 0x60, 0x86, 0x48, 0x01, 0x65, 0x03, 0x04,
        0x03, 0x12, 0x03, 0x82, 0x07, 0xa1, 0x00,
    ];

    fn raw(fill: u8) -> Vec<u8> {
        let mut out = vec![fill; 1974];
        out[..PREFIX.len()].copy_from_slice(&PREFIX);
        out
    }

    fn equal(value: &[u8]) {
        let original = ml_dsa_65_key_id_from_spki(value).map_err(|error| {
            assert_eq!(error, PqFrameError::PublicKeyDer);
            NativeError::PublicKeyDer
        });
        assert_eq!(observe(value), original, "SPKI extent {}", value.len());
    }

    #[test]
    fn original_prefix_every_byte_and_length_boundaries() {
        for at in 0..PREFIX.len() {
            for byte in 0..=255u8 {
                let mut value = raw(19);
                value[at] = byte;
                equal(&value);
            }
        }
        for n in [
            0,
            1,
            21,
            22,
            23,
            1952,
            1973,
            1974,
            1975,
            4096,
            INPUT_MAX - HEADER,
            INPUT_MAX - HEADER + 1,
        ] {
            let mut value = raw(0);
            value.resize(n, 0);
            equal(&value);
        }
        for byte in 0..=255u8 {
            equal(&raw(byte));
        }
    }

    #[test]
    fn actual_original_public_keys_and_domain_bytes() {
        for byte in [0, 1, 7, 42, 255] {
            // Fixed public test vectors only; never provision an identity.
            let public =
                PqNativeSigningKey::public_spki_from_seed(&zeroize::Zeroizing::new([byte; 32]));
            equal(&public);
            let original = ml_dsa_65_key_id_from_spki(&public).unwrap();
            let mut independent = Sha256::new();
            independent.update(b"TRNM/PoN/PQKey/v1\0");
            independent.update(public);
            assert_eq!(original, <[u8; WIDTH]>::from(independent.finalize()));
            assert_ne!(original, <[u8; WIDTH]>::from(Sha256::digest(public)));
            assert_eq!(observe_and_match(&public, original).unwrap(), original);
            let mut wrong = original;
            wrong[0] ^= 1;
            assert!(observe_and_match(&public, wrong).is_err());
        }
    }
}
