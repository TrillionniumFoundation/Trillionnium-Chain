// Test adapter appended after the complete unchanged retained release reader.

fn rfs_phase(tag: u8) -> &'static str {
    match tag {
        0 => "availability",
        1 => "commit",
        _ => panic!("Unexpected typed release-finality phase"),
    }
}

fn rfs_int(data: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(data[offset..offset + 8].try_into().unwrap())
}

fn rfs_body(phase: u8, view: u64, context: &[u8], value: &[u8]) -> Value {
    serde_json::json!({
        "context": hex::encode(context),
        "phase": rfs_phase(phase),
        "value": hex::encode(value),
        "view": view,
    })
}

fn rfs_certificate(raw: &[u8]) -> Result<(u64, usize)> {
    assert_eq!(&raw[..8], b"RLFS0001");
    assert_eq!(&raw[11..16], &[0; 5]);
    let phase = raw[9];
    let expected = rfs_body(phase, rfs_int(raw, 152), &raw[88..120], &raw[120..152]);
    let actual = rfs_body(raw[8], rfs_int(raw, 16), &raw[24..56], &raw[56..88]);
    let mut votes = Vec::new();
    let end = match raw[10] {
        0 => raw.len(),
        1 => {
            let end = raw.len() - 64;
            votes.push(serde_json::json!({
                "body": expected.clone(),
                "signer": hex::encode(&raw[192..224]),
                "signature": hex::encode(&raw[end..])
            }));
            end
        }
        _ => panic!("Unexpected previous-vote fixture tag"),
    };
    votes.push(serde_json::json!({
        "body": actual,
        "signer": hex::encode(&raw[160..192]),
        "signature": hex::encode(&raw[224..288])
    }));
    let rows = raw[288..end].chunks_exact(32);
    assert!(rows.remainder().is_empty());
    let keys: Vec<_> = rows.map(hex::encode).collect();
    assert!(keys.windows(2).all(|pair| pair[0] < pair[1]));
    let members: Vec<_> = keys.iter().map(String::as_str).collect();
    certificate(
        &serde_json::json!({"body": expected, "votes": votes}),
        rfs_phase(phase),
        raw[88..120].try_into().unwrap(),
        raw[120..152].try_into().unwrap(),
        &members,
        1,
    )
}

fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    let mode = std::env::args().nth(1);
    for line in std::io::stdin().lock().lines() {
        let raw = hex::decode(line?).expect("Typed release vote fixture");
        if mode.as_deref() == Some("--sign-local-test-fixtures") {
            use trnm_crypto_primitives::{public_key_hex, sign_hex, signing_key_from_hex};
            assert_eq!(raw.len(), 73);
            let key = signing_key_from_hex(&"39".repeat(32)).expect("Only fixed test seed");
            let value = rfs_body(raw[0], rfs_int(&raw, 1), &raw[9..41], &raw[41..73]);
            let mut message = PREFIX.to_vec();
            message.extend(canonical(&value).expect("Typed synthetic fixture"));
            println!("{} {}", public_key_hex(&key), sign_hex(&key, &message));
            continue;
        }
        let status = match rfs_certificate(&raw) {
            Ok(_) => 0,
            Err(VerificationError::Integer) => 16,
            Err(VerificationError::Certificate) => 17,
            Err(VerificationError::Vote) => 18,
            Err(VerificationError::Signature) => 19,
            other => panic!("Unexpected typed certificate result: {other:?}"),
        };
        println!("{status}");
    }
    Ok(())
}
