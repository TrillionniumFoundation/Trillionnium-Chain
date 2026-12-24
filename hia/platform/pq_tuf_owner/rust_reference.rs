// Qualification-only caller of the unchanged original public TUF and PQ APIs.
use serde_json::{json, Value};
use std::io::{BufRead, Write};
use trnm_crypto_primitives::pq_auth::tuf::{
    sign_tuf_mldsa65_v1, verify_tuf_mldsa65_v1, TufMldsa65ErrorV1,
};
use trnm_crypto_primitives::pq_auth::{PqNativeError, PqNativeSigningKey, PqNativeVerifier};
use zeroize::Zeroizing;

fn take<'a>(raw: &'a [u8], pos: &mut usize, n: usize) -> &'a [u8] {
    let end = pos.checked_add(n).unwrap();
    let result = raw.get(*pos..end).expect("truncated typed fixture");
    *pos = end;
    result
}
fn u32_at(raw: &[u8], pos: &mut usize) -> usize {
    u32::from_le_bytes(take(raw, pos, 4).try_into().unwrap()) as usize
}
fn decode(raw: &[u8], pos: &mut usize) -> Value {
    let tag = take(raw, pos, 1)[0];
    let size = u32_at(raw, pos);
    let end = pos.checked_add(size).unwrap();
    let v = match tag {
        0 => {
            assert_eq!(size, 0);
            Value::Null
        }
        1 | 2 => {
            assert_eq!(size, 0);
            Value::Bool(tag == 2)
        }
        3 => {
            assert_eq!(size, 8);
            Value::from(u64::from_le_bytes(take(raw, pos, 8).try_into().unwrap()))
        }
        4 => {
            assert_eq!(size, 8);
            Value::from(i64::from_le_bytes(take(raw, pos, 8).try_into().unwrap()))
        }
        5 => {
            assert_eq!(size, 8);
            Value::Number(
                serde_json::Number::from_f64(f64::from_le_bytes(
                    take(raw, pos, 8).try_into().unwrap(),
                ))
                .expect("nonfinite fixture"),
            )
        }
        6 => Value::String(
            std::str::from_utf8(take(raw, pos, size))
                .unwrap()
                .to_owned(),
        ),
        7 => {
            let count = u32_at(raw, pos);
            let mut a = Vec::with_capacity(count);
            for _ in 0..count {
                a.push(decode(raw, pos));
            }
            Value::Array(a)
        }
        8 => {
            let count = u32_at(raw, pos);
            let mut m = serde_json::Map::new();
            for _ in 0..count {
                let n = u32_at(raw, pos);
                let k = std::str::from_utf8(take(raw, pos, n)).unwrap().to_owned();
                m.insert(k, decode(raw, pos));
            }
            Value::Object(m)
        }
        _ => panic!("invalid typed fixture tag"),
    };
    assert_eq!(*pos, end);
    v
}
fn encode(v: &Value, out: &mut Vec<u8>) {
    let start = out.len();
    out.extend([0; 5]);
    let tag = match v {
        Value::Null => 0,
        Value::Bool(false) => 1,
        Value::Bool(true) => 2,
        Value::Number(n) => {
            if let Some(u) = n.as_u64() {
                out.extend(u.to_le_bytes());
                3
            } else if let Some(i) = n.as_i64() {
                out.extend(i.to_le_bytes());
                4
            } else {
                out.extend(n.as_f64().unwrap().to_le_bytes());
                5
            }
        }
        Value::String(s) => {
            out.extend(s.as_bytes());
            6
        }
        Value::Array(a) => {
            out.extend(u32::try_from(a.len()).unwrap().to_le_bytes());
            for v in a {
                encode(v, out);
            }
            7
        }
        Value::Object(m) => {
            out.extend(u32::try_from(m.len()).unwrap().to_le_bytes());
            let mut keys: Vec<_> = m.keys().collect();
            keys.sort_unstable();
            for k in keys {
                out.extend(u32::try_from(k.len()).unwrap().to_le_bytes());
                out.extend(k.as_bytes());
                encode(&m[k], out);
            }
            8
        }
    };
    out[start] = tag;
    let n = u32::try_from(out.len() - start - 5).unwrap();
    out[start + 1..start + 5].copy_from_slice(&n.to_le_bytes());
}
fn failure(e: TufMldsa65ErrorV1) -> Value {
    let code = match &e {
        TufMldsa65ErrorV1::Scheme => 1,
        TufMldsa65ErrorV1::MetadataObject => 2,
        TufMldsa65ErrorV1::Integer => 3,
        TufMldsa65ErrorV1::Limit => 4,
        TufMldsa65ErrorV1::Crypto(_) => 5,
    };
    let crypto = match &e {
        TufMldsa65ErrorV1::Crypto(PqNativeError::SignatureRejected) => json!([4, 0, 0]),
        TufMldsa65ErrorV1::Crypto(other) => panic!("unexpected real crypto variant: {other:?}"),
        _ => Value::Null,
    };
    json!({"status":code,"display":e.to_string(),"crypto":crypto})
}
fn verify(v: &PqNativeVerifier, scheme: &str, value: &Value, sig: &[u8]) -> Value {
    match verify_tuf_mldsa65_v1(v, scheme, value, sig) {
        Ok(o) => json!({"status":0,"signer_key_id":hex::encode(o.signer_key_id()),
            "same_value_pointer":std::ptr::eq(o.signed_value(),value),"signed_value_matches_input":o.signed_value()==value}),
        Err(e) => failure(e),
    }
}
fn make_key(seed: u8) -> (PqNativeSigningKey, PqNativeVerifier) {
    let seed = Zeroizing::new([seed; 32]);
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let id = trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki(&spki).unwrap();
    (
        PqNativeSigningKey::from_owned_seed(seed, id).unwrap(),
        PqNativeVerifier::from_pinned_spki(&spki, id).unwrap(),
    )
}
fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 3);
    let input = std::io::BufReader::new(std::fs::File::open(&args[1]).unwrap());
    let file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&args[2])
        .unwrap();
    let mut output = std::io::BufWriter::new(file);
    let (key, verifier) = make_key(177);
    let (other_key, other_verifier) = make_key(178);
    let mut cases = 0;
    for line in input.lines() {
        let row: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let raw = hex::decode(row["request_hex"].as_str().unwrap()).unwrap();
        let mut pos = 0;
        let n = u64::from_le_bytes(take(&raw, &mut pos, 8).try_into().unwrap());
        let scheme =
            std::str::from_utf8(take(&raw, &mut pos, usize::try_from(n).unwrap())).unwrap();
        assert_eq!(take(&raw, &mut pos, 4), b"JVT1");
        let value = decode(&raw, &mut pos);
        assert_eq!(pos, raw.len());
        let before = value.clone();
        let mut normalized = b"JVT1".to_vec();
        encode(&value, &mut normalized);
        let (sign, signature) = match sign_tuf_mldsa65_v1(&key, scheme, &value) {
            Ok(s) => (
                json!({"status":0,"signature_hex":hex::encode(s)}),
                s.to_vec(),
            ),
            Err(e) => (failure(e), Vec::new()),
        };
        let mut variants = Vec::new();
        for mode in row["variants"].as_array().unwrap() {
            let mode = mode.as_str().unwrap();
            let mut sig = signature.clone();
            let mut v = &verifier;
            let altered = json!({"different":true});
            let mut selected = &value;
            match mode {
                "good" => {}
                "empty" => sig.clear(),
                "short" => {
                    sig.pop();
                }
                "long" => sig.push(0),
                "flip" => {
                    if sig.is_empty() {
                        sig.push(1)
                    } else {
                        sig[3] ^= 1;
                    }
                }
                "zero" => sig = vec![0; 3309],
                "wrong-key" => v = &other_verifier,
                "wrong-value" => selected = &altered,
                "raw-message" => {
                    sig = key
                        .sign_exact_message(b"arbitrary non-TUF message")
                        .unwrap()
                        .to_vec()
                }
                _ => panic!("unknown variant"),
            }
            let clone = selected.clone();
            assert!(!std::ptr::eq(&clone, selected));
            let mut cloned = verify(v, scheme, &clone, &sig);
            if cloned["status"] == 0 {
                assert_eq!(cloned["same_value_pointer"], true);
                cloned.as_object_mut().unwrap().remove("same_value_pointer");
                cloned["independent_clone"] = json!(true);
            }
            variants.push(
                json!({"mode":mode,"borrowed":verify(v,scheme,selected,&sig),"cloned":cloned}),
            );
        }
        assert_eq!(before, value);
        let result = json!({"name":row["name"],"normalized_hex":hex::encode(normalized),"sign":sign,
            "variants":variants,"input_unchanged":true,
            "key_id":hex::encode(key.public_key_id()),"other_key_id":hex::encode(other_key.public_key_id())});
        serde_json::to_writer(&mut output, &result).unwrap();
        output.write_all(b"\n").unwrap();
        output.flush().unwrap();
        cases += 1;
    }
    println!("original_public_cases={cases}");
}
