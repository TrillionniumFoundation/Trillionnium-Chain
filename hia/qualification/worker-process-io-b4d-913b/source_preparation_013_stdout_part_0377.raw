//! Explicit offline second observation. The original canonical Rust verifier
//! runs first and produces the only opaque signature observation.
use crate::pq_auth::{PqMessageObservation, PqNativeError, PqNativeVerifier};
use trnm_protocol::pq_frame::{ML_DSA_65_PUBLIC_KEY_BYTES, ML_DSA_65_SPKI_BYTES};

pub fn verify_exact_message<'a>(
    pinned: &PqNativeVerifier,
    message: &'a [u8],
    signature: &[u8],
) -> Result<PqMessageObservation<'a>, PqNativeError> {
    let original = pinned.verify_exact_message(message, signature)?;
    let raw_public = &pinned.public_spki()[ML_DSA_65_SPKI_BYTES - ML_DSA_65_PUBLIC_KEY_BYTES..];
    trnm_pq_public_verify_bridge::verify_public(raw_public, message, signature)
        .map_err(|_| PqNativeError::SignatureRejected)?;
    Ok(original)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::pq_auth::PqNativeSigningKey;
    use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
    use zeroize::Zeroizing;

    #[test]
    fn original_owner_and_selected_public_observation_must_both_pass() {
        for byte in [0, 7, 42, 255] {
            let seed = Zeroizing::new([byte; 32]);
            let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
            let id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
            let signer = PqNativeSigningKey::from_owned_seed(seed, id).unwrap();
            let verifier = PqNativeVerifier::from_pinned_spki(&spki, id).unwrap();
            for m in [
                b"".as_slice(),
                b"TRNM/Exact/PublicVerifier/v1\0message".as_slice(),
                &vec![byte; 65536],
            ] {
                let signature = signer.sign_exact_message(m).unwrap();
                let expected = verifier.verify_exact_message(m, &signature).unwrap();
                let selected = verify_exact_message(&verifier, m, &signature).unwrap();
                assert_eq!(
                    selected.authenticated_message(),
                    expected.authenticated_message()
                );
                assert_eq!(selected.signer_key_id(), expected.signer_key_id());
                assert!(verify_exact_message(&verifier, b"changed", &signature).is_err());
                let mut changed = signature;
                changed[0] ^= 1;
                assert!(verify_exact_message(&verifier, m, &changed).is_err());
            }
        }
    }
}
