//! Actual linked static native leaf, including invalid signatures independently
//! sent through that boundary. The ordinary selected helper still requires Rust.
#![cfg(feature = "hia-pq-public-verify-native")]

use sha2::{Digest, Sha256};
use trnm_crypto_primitives::pq_auth::PqNativeVerifier;
use trnm_crypto_primitives::pq_public_verify_observation::verify_exact_message;
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;

#[test]
fn static_public_verifier_matches_the_original_application_on_all_pinned_cases() {
    let raw = include_bytes!("fixtures/wycheproof/mldsa_65_verify_test.json");
    assert_eq!(
        hex::encode(Sha256::digest(raw)),
        "1ca235f61928421a173a171780beb00264ae9155dc33c52a11e1766cc7979034"
    );
    let vectors: serde_json::Value = serde_json::from_slice(raw).unwrap();
    let mut accepted = 0;
    let mut refused = 0;
    for group in vectors["testGroups"].as_array().unwrap() {
        let spki = hex::decode(group["publicKeyDer"].as_str().unwrap()).unwrap();
        let verifier = ml_dsa_65_key_id_from_spki(&spki)
            .ok()
            .and_then(|id| PqNativeVerifier::from_pinned_spki(&spki, id).ok());
        for item in group["tests"].as_array().unwrap() {
            let signature = hex::decode(item["sig"].as_str().unwrap()).unwrap();
            let message = hex::decode(item["msg"].as_str().unwrap()).unwrap();
            let context = hex::decode(item["ctx"].as_str().unwrap_or("")).unwrap();
            let expected = item["result"] == "valid" && context.is_empty();
            let rust = verifier
                .as_ref()
                .is_some_and(|v| v.verify_exact_message(&message, &signature).is_ok());
            assert_eq!(rust, expected, "original {}", item["tcId"]);
            let native = trnm_pq_public_verify_bridge::verify_public(
                spki.get(22..).unwrap_or_default(),
                &message,
                &signature,
            );
            assert_eq!(native.is_ok(), rust, "native {}", item["tcId"]);
            let selected = verifier
                .as_ref()
                .is_some_and(|v| verify_exact_message(v, &message, &signature).is_ok());
            assert_eq!(selected, rust, "selected {}", item["tcId"]);
            if rust {
                accepted += 1;
            } else {
                refused += 1;
            }
        }
    }
    assert_eq!(accepted + refused, 210);
    assert_eq!((accepted, refused), (77, 133));
}
