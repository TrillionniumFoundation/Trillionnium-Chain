//! Qualification adapter: invoke the unchanged original public Rust methods.
//! This adapter implements no cryptography and changes no production source.
use serde_json::{json, Value};
use std::io::{self, BufRead};
use std::time::Instant;
use trnm_crypto_primitives::pq_auth::{PqNativeSigningKey, PqNativeVerifier};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use zeroize::Zeroizing;

fn main() {
    for line in io::stdin().lock().lines() {
        let input: Value =
            serde_json::from_str(&line.expect("qualification input")).expect("qualification JSON");
        let seed: [u8; 32] = hex::decode(input["seed"].as_str().expect("seed hex"))
            .expect("seed bytes")
            .try_into()
            .expect("seed width");
        let message =
            hex::decode(input["message"].as_str().expect("message hex")).expect("message bytes");
        let owned_seed = Zeroizing::new(seed);
        let spki = PqNativeSigningKey::public_spki_from_seed(&owned_seed);
        let key_id = ml_dsa_65_key_id_from_spki(&spki).expect("actual original public identity");
        let key = PqNativeSigningKey::from_owned_seed(owned_seed, key_id)
            .expect("actual original signing owner");
        let verifier =
            PqNativeVerifier::from_pinned_spki(&spki, key_id).expect("actual original verifier");
        let began = Instant::now();
        let signature = key
            .sign_exact_message(&message)
            .expect("actual original signing");
        let sign_and_selfverify_ns = began.elapsed().as_nanos();
        verifier
            .verify_exact_message(&message, &signature)
            .expect("independent actual original verification");
        let mut bad_signature = signature;
        bad_signature[0] ^= 1;
        let mut wrong_message = message.clone();
        wrong_message.push(0);
        assert!(verifier
            .verify_exact_message(&message, &bad_signature)
            .is_err());
        assert!(verifier
            .verify_exact_message(&wrong_message, &signature)
            .is_err());
        assert_eq!(key.public_spki(), &spki);
        assert_eq!(key.public_key_id(), key_id);
        println!(
            "{}",
            json!({
                "code": 0,
                "spki": hex::encode(spki),
                "key_id": hex::encode(key_id),
                "signature": hex::encode(signature),
                "actual_sign_and_selfverify_ns": sign_and_selfverify_ns,
                "bad_signature_rejected": true,
                "wrong_message_rejected": true
            })
        );
    }
}
