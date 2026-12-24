#![forbid(unsafe_code)]
//! Portable hashes and strict signatures; no block/finality verifier.
use anyhow::{anyhow, ensure, Result};
use ed25519_dalek::{Signature, Signer, SigningKey, VerifyingKey};
use sha2::{Digest, Sha256};

pub type Hash32 = [u8; 32];
pub mod owned_ed25519;
pub mod pon_grouped_fresh_seal_v0;
pub mod pon_routed_int257_grouped;

pub fn hash_domain(domain: &str, parts: &[&[u8]]) -> Hash32 {
    let mut hasher = Sha256::new();
    hasher.update(b"trnm.domain.hash.v1");
    put_len_prefixed(&mut hasher, domain.as_bytes());
    for part in parts {
        put_len_prefixed(&mut hasher, part);
    }
    hasher.finalize().into()
}

fn put_len_prefixed(hasher: &mut Sha256, value: &[u8]) {
    hasher.update((value.len() as u64).to_be_bytes());
    hasher.update(value);
}

pub fn put_bytes(out: &mut Vec<u8>, value: &[u8]) {
    out.extend_from_slice(&(value.len() as u64).to_be_bytes());
    out.extend_from_slice(value);
}

pub fn put_str(out: &mut Vec<u8>, value: &str) {
    put_bytes(out, value.as_bytes());
}

pub fn put_u64(out: &mut Vec<u8>, value: u64) {
    out.extend_from_slice(&value.to_be_bytes());
}

// Decode a fixed-width canonical value without an input-sized temporary allocation.
// Wrong-width text keeps the historical malformed-hex-before-length error order;
// scanning that text is still linear work, but does not allocate decoded bytes.
fn decode_fixed_hex<const N: usize>(label: &str, value: &str) -> Result<[u8; N]> {
    if value.len() != N * 2 {
        ensure!(
            value.len().is_multiple_of(2) && value.bytes().all(|byte| byte.is_ascii_hexdigit()),
            "{label} must be lowercase hex"
        );
        return Err(anyhow!("{label} must encode exactly {N} bytes"));
    }
    let mut out = [0u8; N];
    hex::decode_to_slice(value, &mut out).map_err(|_| anyhow!("{label} must be lowercase hex"))?;
    ensure!(
        !value.bytes().any(|byte| byte.is_ascii_uppercase()),
        "{label} must use canonical lowercase hex"
    );
    Ok(out)
}

pub fn decode_hash32(label: &str, value: &str) -> Result<Hash32> {
    decode_fixed_hex(label, value)
}

// RFC8032 section5.1.3: y is canonical and negative zero is not an encoding.
// Point membership and small-order rejection remain the cryptographic library's job.
fn canonical_ed25519_point(bytes: &[u8; 32]) -> bool {
    let sign = bytes[31] >> 7;
    let mut y = *bytes;
    y[31] &= 127;
    let mut p = [255_u8; 32];
    p[0] = 237;
    p[31] = 127;
    if y.iter().rev().cmp(p.iter().rev()).is_ge() {
        return false;
    }
    let mut one = [0_u8; 32];
    one[0] = 1;
    let mut minus_one = p;
    minus_one[0] -= 1;
    !(sign == 1 && (y == one || y == minus_one))
}

pub fn decode_signature(label: &str, value: &str) -> Result<Signature> {
    let out: [u8; 64] = decode_fixed_hex(label, value)?;
    let r: [u8; 32] = out[..32].try_into().expect("fixed signature R");
    ensure!(canonical_ed25519_point(&r), "signature R is not canonical");
    Ok(Signature::from_bytes(&out))
}

/// A distinct rejection reason from the existing strict public-key parser.
#[derive(Debug)]
pub struct WeakEd25519Key;

impl std::fmt::Display for WeakEd25519Key {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("public_key_hex is a weak Ed25519 key")
    }
}

impl std::error::Error for WeakEd25519Key {}

pub fn verifying_key_from_hex(value: &str) -> Result<VerifyingKey> {
    let bytes = decode_hash32("public_key_hex", value)?;
    ensure!(
        canonical_ed25519_point(&bytes),
        "public key is not canonical"
    );
    let key = VerifyingKey::from_bytes(&bytes)
        .map_err(|_| anyhow!("public_key_hex is not a valid Ed25519 key"))?;
    ensure!(!key.is_weak(), WeakEd25519Key);
    Ok(key)
}

pub fn signing_key_from_hex(value: &str) -> Result<SigningKey> {
    let bytes = decode_hash32("private_key_hex", value)?;
    Ok(SigningKey::from_bytes(&bytes))
}

pub fn public_key_hex(signing_key: &SigningKey) -> String {
    hex::encode(signing_key.verifying_key().to_bytes())
}

pub fn sign_hex(signing_key: &SigningKey, message: &[u8]) -> String {
    hex::encode(signing_key.sign(message).to_bytes())
}

pub fn verify_hex(public_key_hex: &str, message: &[u8], signature_hex: &str) -> Result<()> {
    let key = verifying_key_from_hex(public_key_hex)?;
    let signature = decode_signature("signature_hex", signature_hex)?;
    key.verify_strict(message, &signature)
        .map_err(|_| anyhow!("Ed25519 signature verification failed"))
}

pub fn verify_hex_strict(public_key_hex: &str, message: &[u8], signature_hex: &str) -> Result<()> {
    let key = verifying_key_from_hex(public_key_hex)?;
    let signature = decode_signature("signature_hex", signature_hex)?;
    key.verify_strict(message, &signature)
        .map_err(|_| anyhow!("strict Ed25519 signature verification failed"))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn original_hash_decoder(value: &str) -> Result<Hash32> {
        let bytes = hex::decode(value).map_err(|_| anyhow!("test must be lowercase hex"))?;
        ensure!(bytes.len() == 32, "test must encode exactly 32 bytes");
        ensure!(
            hex::encode(&bytes) == value,
            "test must use canonical lowercase hex"
        );
        let mut out = [0; 32];
        out.copy_from_slice(&bytes);
        Ok(out)
    }

    fn assert_same_hash_decode(value: &str) {
        let expected = original_hash_decoder(value).map_err(|error| error.to_string());
        let actual = decode_hash32("test", value).map_err(|error| error.to_string());
        assert_eq!(actual, expected, "input: {value:?}");
    }

    #[test]
    fn fixed_hash_text_preserves_all_ascii_substitutions_and_error_precedence() {
        for position in 0..64 {
            for byte in 0..=127u8 {
                let mut value = [b'0'; 64];
                value[position] = byte;
                assert_same_hash_decode(core::str::from_utf8(&value).unwrap());
            }
        }
        for length in 0..=130 {
            for pattern in ["0", "A", "g"] {
                assert_same_hash_decode(&pattern.repeat(length));
            }
        }
        for value in [
            "é".repeat(32),
            "𐀀".repeat(16),
            format!("A{}g", "0".repeat(62)),
        ] {
            assert_same_hash_decode(&value);
        }
    }

    #[test]
    fn fixed_hash_text_reproduces_every_byte_value_without_normalization() {
        for byte in 0..=255u8 {
            let value = [byte; 32];
            let encoded = hex::encode(value);
            assert_eq!(decode_hash32("test", &encoded).unwrap(), value);
            assert_same_hash_decode(&encoded.to_ascii_uppercase());
        }
    }

    fn original_signature_decoder(value: &str) -> Result<Signature> {
        let bytes = hex::decode(value).map_err(|_| anyhow!("test must be lowercase hex"))?;
        ensure!(bytes.len() == 64, "test must encode exactly 64 bytes");
        ensure!(
            hex::encode(&bytes) == value,
            "test must use canonical lowercase hex"
        );
        let mut out = [0; 64];
        out.copy_from_slice(&bytes);
        let r: [u8; 32] = out[..32].try_into().unwrap();
        ensure!(canonical_ed25519_point(&r), "signature R is not canonical");
        Ok(Signature::from_bytes(&out))
    }

    fn assert_same_signature_decode(value: &str) {
        let expected = original_signature_decoder(value)
            .map(|signature| signature.to_bytes())
            .map_err(|error| error.to_string());
        let actual = decode_signature("test", value)
            .map(|signature| signature.to_bytes())
            .map_err(|error| error.to_string());
        assert_eq!(actual, expected, "input: {value:?}");
    }

    #[test]
    fn fixed_signature_text_preserves_ascii_and_error_precedence() {
        for position in 0..128 {
            for byte in 0..=127u8 {
                let mut value = [b'0'; 128];
                value[position] = byte;
                assert_same_signature_decode(core::str::from_utf8(&value).unwrap());
            }
        }
        for length in 0..=258 {
            for pattern in ["0", "A", "g"] {
                assert_same_signature_decode(&pattern.repeat(length));
            }
        }
        for value in [
            "é".repeat(64),
            "𐀀".repeat(32),
            format!("A{}g", "0".repeat(126)),
        ] {
            assert_same_signature_decode(&value);
        }
        for byte in 0..=255u8 {
            let encoded = hex::encode([byte; 64]);
            assert_same_signature_decode(&encoded);
            assert_same_signature_decode(&encoded.to_ascii_uppercase());
        }
    }

    #[test]
    fn oversized_fixed_hex_preserves_rejection_precedence() {
        for pattern in ["0", "A", "g", "é"] {
            let value = pattern.repeat(32 * 1024);
            assert_same_hash_decode(&value);
            assert_same_signature_decode(&value);
        }
        for suffix in ["g", "00", "0é"] {
            let value = format!("{}{}", "0".repeat(64 * 1024 - 1), suffix);
            assert_same_hash_decode(&value);
            assert_same_signature_decode(&value);
        }
    }

    #[test]
    fn domain_hash_is_framed_and_domain_separated() {
        assert_ne!(hash_domain("a", &[b"bc"]), hash_domain("a", &[b"b", b"c"]));
        assert_ne!(hash_domain("a", &[b"x"]), hash_domain("b", &[b"x"]));
    }

    #[test]
    fn verifying_key_errors_preserve_typed_weakness_and_canonical_order() {
        let mut identity = [0_u8; 32];
        identity[0] = 1;
        let error = verifying_key_from_hex(&hex::encode(identity)).unwrap_err();
        assert!(error.is::<WeakEd25519Key>());
        assert_eq!(error.to_string(), "public_key_hex is a weak Ed25519 key");

        let mut negative_zero = identity;
        negative_zero[31] = 128;
        let mut field_modulus = [255_u8; 32];
        field_modulus[0] = 237;
        field_modulus[31] = 127;
        for value in [
            String::new(),
            "00".repeat(31),
            "gg".repeat(32),
            hex::encode(negative_zero),
            hex::encode(field_modulus),
        ] {
            let error = verifying_key_from_hex(&value).unwrap_err();
            assert!(!error.is::<WeakEd25519Key>(), "input: {value}");
        }

        let signing_key = SigningKey::from_bytes(&[7_u8; 32]);
        let public = public_key_hex(&signing_key);
        assert_eq!(
            verifying_key_from_hex(&public).unwrap().to_bytes(),
            signing_key.verifying_key().to_bytes()
        );
        let uppercase = public.to_ascii_uppercase();
        assert_ne!(uppercase, public);
        assert!(!verifying_key_from_hex(&uppercase)
            .unwrap_err()
            .is::<WeakEd25519Key>());
    }

    #[test]
    fn strict_signatures_reject_small_order_and_noncanonical_points() {
        let mut identity = [0_u8; 32];
        identity[0] = 1;
        let mut signature = [0_u8; 64];
        signature[..32].copy_from_slice(&identity);
        assert!(
            verify_hex_strict(&hex::encode(identity), b"message", &hex::encode(signature)).is_err()
        );
        let mut p = [255_u8; 32];
        p[0] = 237;
        p[31] = 127;
        assert!(verifying_key_from_hex(&hex::encode(p)).is_err());
        identity[31] = 128;
        assert!(verifying_key_from_hex(&hex::encode(identity)).is_err());
    }

    #[test]
    fn ed25519_roundtrip_rejects_tamper() {
        let key = SigningKey::from_bytes(&[7u8; 32]);
        let signature = sign_hex(&key, b"payload");
        verify_hex(&public_key_hex(&key), b"payload", &signature).unwrap();
        verify_hex_strict(&public_key_hex(&key), b"payload", &signature).unwrap();
        assert!(verify_hex(&public_key_hex(&key), b"tampered", &signature).is_err());
        assert!(verify_hex_strict(&public_key_hex(&key), b"tampered", &signature).is_err());
    }
}

pub mod pon_work;

pub mod qualified_work_task;

pub mod pq_auth;
pub mod pq_candidate;
pub mod pq_content_auth;
pub mod pq_profile_auth;
#[cfg(feature = "hia-pq-public-verify-native")]
pub mod pq_public_verify_observation;
pub mod pq_root_v3;
