// Test-only child of complete unchanged pq_auth::tuf; original canonicalization.
use super::*;
use serde_json::json;
use std::io::{BufRead, Write};
fn take<'a>(input: &'a [u8], cursor: &mut usize, n: usize) -> &'a [u8] {
    let end = cursor.checked_add(n).unwrap();
    let value = input.get(*cursor..end).expect("truncated JVT1 fixture");
    *cursor = end;
    value
}
fn u32_at(input: &[u8], cursor: &mut usize) -> usize {
    u32::from_le_bytes(take(input, cursor, 4).try_into().unwrap()) as usize
}
fn decode_node(input: &[u8], cursor: &mut usize) -> Value {
    let tag = take(input, cursor, 1)[0];
    let n = u32_at(input, cursor);
    let end = cursor.checked_add(n).unwrap();
    let value = match tag {
        0 => {
            assert_eq!(n, 0);
            Value::Null
        }
        1 | 2 => {
            assert_eq!(n, 0);
            Value::Bool(tag == 2)
        }
        3 => {
            assert_eq!(n, 8);
            Value::from(u64::from_le_bytes(
                take(input, cursor, 8).try_into().unwrap(),
            ))
        }
        4 => {
            assert_eq!(n, 8);
            Value::from(i64::from_le_bytes(
                take(input, cursor, 8).try_into().unwrap(),
            ))
        }
        5 => {
            assert_eq!(n, 8);
            Value::Number(
                serde_json::Number::from_f64(f64::from_le_bytes(
                    take(input, cursor, 8).try_into().unwrap(),
                ))
                .expect("nonfinite fixture"),
            )
        }
        6 => Value::String(
            std::str::from_utf8(take(input, cursor, n))
                .unwrap()
                .to_owned(),
        ),
        7 => {
            let n = u32_at(input, cursor);
            let mut rows = Vec::with_capacity(n);
            for _ in 0..n {
                rows.push(decode_node(input, cursor));
            }
            Value::Array(rows)
        }
        8 => {
            let n = u32_at(input, cursor);
            let mut rows = serde_json::Map::new();
            for _ in 0..n {
                let k = u32_at(input, cursor);
                let key = std::str::from_utf8(take(input, cursor, k))
                    .unwrap()
                    .to_owned();
                let v = decode_node(input, cursor);
                rows.insert(key, v);
            }
            Value::Object(rows)
        }
        _ => panic!("invalid fixture tag"),
    };
    assert_eq!(*cursor, end, "JVT1 node extent");
    value
}
fn status(e: TufMldsa65ErrorV1) -> u32 {
    match e {
        TufMldsa65ErrorV1::Scheme => 1,
        TufMldsa65ErrorV1::MetadataObject => 2,
        TufMldsa65ErrorV1::Integer => 3,
        TufMldsa65ErrorV1::Limit => 4,
        TufMldsa65ErrorV1::Crypto(e) => panic!("presigning called crypto: {e}"),
    }
}
#[test]
fn emit_presigning_observations() {
    let path = std::env::var("TRNM_HIA_TUF_CORPUS").expect("required typed TUF corpus");
    let reader = std::io::BufReader::new(std::fs::File::open(path).unwrap());
    let mut count = 0;
    for line in reader.lines() {
        let row: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let raw = hex::decode(row["request_hex"].as_str().unwrap()).unwrap();
        let mut cursor = 0;
        let n = u64::from_le_bytes(take(&raw, &mut cursor, 8).try_into().unwrap());
        let scheme =
            std::str::from_utf8(take(&raw, &mut cursor, usize::try_from(n).unwrap())).unwrap();
        assert_eq!(take(&raw, &mut cursor, 4), b"JVT1");
        let value = decode_node(&raw, &mut cursor);
        assert_eq!(cursor, raw.len());
        let before = value.clone();
        let (code, message) = match presigning_message(scheme, &value) {
            Ok(m) => (0, m.to_vec()),
            Err(e) => (status(e), Vec::new()),
        };
        assert_eq!(before, value);
        let mut public = false;
        if row["public_crosscheck"].as_bool().unwrap() {
            assert_eq!(code, 0);
            let seed = zeroize::Zeroizing::new([177; 32]);
            let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
            let id = trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki(&spki).unwrap();
            let key = PqNativeSigningKey::from_owned_seed(seed, id).unwrap();
            let verifier = PqNativeVerifier::from_pinned_spki(&spki, id).unwrap();
            let sig = sign_tuf_mldsa65_v1(&key, scheme, &value).unwrap();
            verifier.verify_exact_message(&message, &sig).unwrap();
            let actual = verify_tuf_mldsa65_v1(&verifier, scheme, &value, &sig).unwrap();
            assert!(std::ptr::eq(actual.signed_value(), &value));
            assert_eq!(actual.signer_key_id(), id);
            let mut wrong = message.clone();
            wrong[3] ^= 1;
            assert!(verifier.verify_exact_message(&wrong, &sig).is_err());
            public = true;
        }
        println!("TUF_ORIGINAL:{}",serde_json::to_string(&json!({"name":row["name"],"status":code,"message_hex":hex::encode(message),"original_borrowed_value_unchanged":true,"public_sign_verify_crosschecked":public})).unwrap());
        std::io::stdout().flush().unwrap();
        count += 1;
    }
    assert!(count > 0);
}
