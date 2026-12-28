#![cfg(feature = "pq-native-openssl")]
//! TPQ1 v1 frame interoperability only. All six purposes share the disposable
//! key and generic payload of the original pq_openssl_native EVP fixture.

use openssl::pkey::{KeyType, PKey};
use openssl::sign::{Signer, Verifier};
use trnm_crypto_primitives::pq_auth::{PqNativeSigningKey, PqNativeVerifier};
use trnm_protocol::pq_frame::{
    ml_dsa_65_key_id_from_spki, payload_commitment, preflight_unverified_with_spki,
    PqFrameExpectation, ML_DSA_65_SIGNATURE_BYTES, TPQ1_SIGNED_BYTES, TPQ1_UNSIGNED_BYTES,
};
use zeroize::Zeroizing;

fn interoperate(purpose: u8) {
    let seed = Zeroizing::new([12; 32]);
    let owned = PKey::private_key_from_seed(None, KeyType::ML_DSA_65, None, &seed[..]).unwrap();
    let spki = owned.public_key_to_der().unwrap();
    let public = PKey::public_key_from_der(&spki).unwrap();
    let pin = ml_dsa_65_key_id_from_spki(&spki).unwrap();
    let expected = PqFrameExpectation {
        purpose,
        network: [1; 32],
        owner_context: [2; 32],
        signer_key_id: pin,
        owner_generation: 7,
        operation_sequence: 19,
        expires_at: 4000,
        now: 3999,
        payload: b"public Cell release manifest hash and consent",
    };
    // Assemble the original fixed fields in wire order. Both consumers
    // receive the same message. Signature bytes may differ between signers.
    let message = [
        b"TPQ1\x01\x65".as_slice(),
        &[purpose, 0],
        &expected.network,
        &expected.owner_context,
        &pin,
        &expected.owner_generation.to_be_bytes(),
        &expected.operation_sequence.to_be_bytes(),
        &expected.expires_at.to_be_bytes(),
        &payload_commitment(expected.payload).unwrap(),
    ]
    .concat();
    assert_eq!(message.len(), TPQ1_UNSIGNED_BYTES);

    let signature = Signer::new_without_digest(&owned)
        .unwrap()
        .sign_oneshot_to_vec(&message)
        .unwrap();
    assert_eq!(signature.len(), ML_DSA_65_SIGNATURE_BYTES);
    let mut incoming = message.clone();
    incoming.extend_from_slice(&(ML_DSA_65_SIGNATURE_BYTES as u16).to_be_bytes());
    incoming.extend_from_slice(&signature);
    assert_eq!(incoming.len(), TPQ1_SIGNED_BYTES);
    let native = PqNativeVerifier::from_pinned_spki(&spki, pin).unwrap();
    let observed = native.verify(&incoming, &expected).unwrap();
    assert_eq!(observed.authenticated_statement(), message.as_slice());
    assert_eq!(*observed.signer_key_id(), pin);

    // Keep the existing OpenSSL adapter direction and also exercise a
    // RustCrypto-produced signature with the independent EVP public key.
    let adapter = PqNativeSigningKey::from_owned_key(owned, pin).unwrap();
    let rust = PqNativeSigningKey::from_owned_seed(seed, pin).unwrap();
    for signer in [&adapter, &rust] {
        assert_eq!(signer.public_spki().as_slice(), spki.as_slice());
        let frame = signer.sign_statement(&message, &expected).unwrap();
        let parsed = preflight_unverified_with_spki(&frame, &expected, &spki).unwrap();
        assert_eq!(parsed.unsigned_statement(), message.as_slice());
        let mut direct = Verifier::new_without_digest(&public).unwrap();
        assert!(direct
            .verify_oneshot(parsed.unverified_signature(), &message)
            .unwrap());
    }
}

// config/pon/post-quantum-transition-v1.json, reference_signature.purpose_ids.
#[test]
fn transaction() {
    interoperate(1);
}

#[test]
fn artifact_publication() {
    interoperate(2);
}

#[test]
fn evaluation_receipt() {
    interoperate(3);
}

#[test]
fn model_release() {
    interoperate(4);
}

#[test]
fn data_custody() {
    interoperate(5);
}

#[test]
fn peer_identity() {
    interoperate(6);
}
