// Test-only typed adapter appended after the unchanged retained release reader.
// Marshaling cannot replace any original admission, identity, or signature check.

fn rfu_word(data: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(data[at..at + 8].try_into().unwrap())
}

fn rfu_context(data: &[u8], tag: u8) -> Value {
    assert_eq!(data.len(), 144);
    serde_json::json!({
        "profile": match tag {
            0 => "incorrect-release-finality-profile",
            1 => "trnm-release-finality-v2",
            _ => panic!("Unknown local context tag"),
        },
        "genesis": hex::encode(&data[..32]),
        "committee": hex::encode(&data[32..64]),
        "parent": hex::encode(&data[64..96]),
        "parent_model": hex::encode(&data[96..128]),
        "epoch": rfu_word(data, 128),
        "height": rfu_word(data, 136),
    })
}

fn rfu_body(data: &[u8]) -> Value {
    assert_eq!(data.len(), 80);
    serde_json::json!({
        "phase": match rfu_word(data, 0) {
            0 => "availability",
            1 => "commit",
            _ => panic!("Unknown local phase tag"),
        },
        "view": rfu_word(data, 8),
        "context": hex::encode(&data[16..48]),
        "value": hex::encode(&data[48..80]),
    })
}

fn rfu_certificate(data: &[u8]) -> Value {
    assert_eq!((data.len() - 80) % 176, 0);
    let body = rfu_body(&data[..80]);
    let votes: Vec<_> = data[80..]
        .chunks_exact(176)
        .map(|row| {
            serde_json::json!({
                "body": rfu_body(&row[..80]),
                "signer": hex::encode(&row[80..112]),
                "signature": hex::encode(&row[112..176]),
            })
        })
        .collect();
    serde_json::json!({"body": body, "votes": votes})
}

fn rfu_original(data: &[u8]) -> Result<VerifiedReleaseStatementV2> {
    assert_eq!(&data[..8], b"RLFU0001");
    let m_len = usize::try_from(rfu_word(data, 8)).unwrap();
    let a_count = usize::try_from(rfu_word(data, 16)).unwrap();
    let c_count = usize::try_from(rfu_word(data, 24)).unwrap();
    assert_eq!(&data[35..48], &[0; 13]);
    assert_eq!(data.len(), 696 + m_len + 176 * (a_count + c_count));
    let m = &data[48..48 + m_len];
    assert_eq!(&m[..8], b"RLFM0001");
    let members: Vec<_> = m[72..].chunks_exact(32).map(hex::encode).collect();
    let committee = serde_json::json!({
        "schema": match rfu_word(m, 8) {
            0 => "incorrect-release-committee-schema",
            1 => "trnm-release-committee-v2",
            _ => panic!("Unknown local committee tag"),
        },
        "genesis": hex::encode(&m[16..48]),
        "epoch": rfu_word(m, 48),
        "fault_bound": rfu_word(m, 56),
        "quorum": rfu_word(m, 64),
        "members": members,
    });
    let context_at = 48 + m_len;
    let trusted = rfu_context(&data[context_at..context_at + 144], data[32]);
    let presented = rfu_context(&data[context_at + 144..context_at + 288], data[33]);
    let s = &data[context_at + 288..context_at + 488];
    let statement = serde_json::json!({
        "context": hex::encode(&s[..32]),
        "model": hex::encode(&s[32..64]),
        "evaluation": hex::encode(&s[64..96]),
        "availability": hex::encode(&s[96..128]),
        "retention_height": rfu_word(s, 128),
        "state_root": hex::encode(&s[136..168]),
        "next_committee": match data[34] {
            0 => Value::Null,
            1 => serde_json::json!(hex::encode(&s[168..200])),
            _ => panic!("Unknown local optional digest tag"),
        },
    });
    let a_at = context_at + 488;
    let c_at = a_at + 80 + 176 * a_count;
    let bundle = serde_json::json!({
        "context": presented,
        "statement": statement,
        "availability": rfu_certificate(&data[a_at..c_at]),
        "commit": rfu_certificate(&data[c_at..]),
    });
    verify_certificate(
        &canonical(&bundle)?,
        &canonical(&committee)?,
        &canonical(&trusted)?,
    )
}

fn rfu_signed_bundle(values: &[u64]) -> Value {
    use trnm_crypto_primitives::{public_key_hex, sign_hex, signing_key_from_hex};
    assert_eq!(values.len(), 9);
    let (n, q, f, epoch, height, view, a_votes, c_votes, next) = (
        values[0], values[1], values[2], values[3], values[4], values[5], values[6], values[7],
        values[8],
    );
    assert!((1..=32).contains(&n) && a_votes <= n && c_votes <= n && next <= 1);
    // Public deterministic test seeds; no production keys or custody involved.
    let mut keys: Vec<_> = (1..=n)
        .map(|i| {
            let key = signing_key_from_hex(&format!("{i:064x}")).unwrap();
            (public_key_hex(&key), key)
        })
        .collect();
    keys.sort_unstable_by(|a, b| a.0.cmp(&b.0));
    let members: Vec<_> = keys.iter().map(|(id, _)| id.as_str()).collect();
    let committee = serde_json::json!({
        "schema": "trnm-release-committee-v2", "genesis": "10".repeat(32),
        "epoch": epoch, "fault_bound": f, "quorum": q, "members": members,
    });
    let context = serde_json::json!({
        "profile": "trnm-release-finality-v2", "genesis": committee["genesis"],
        "epoch": epoch, "committee": hex::encode(identity(&committee).unwrap()),
        "height": height, "parent": "20".repeat(32), "parent_model": "30".repeat(32),
    });
    let context_id = hex::encode(identity(&context).unwrap());
    let statement = serde_json::json!({
        "context": context_id, "model": "40".repeat(32), "evaluation": "50".repeat(32),
        "availability": "60".repeat(32), "retention_height": height,
        "state_root": "70".repeat(32),
        "next_committee": if next == 0 { Value::Null } else { Value::String("80".repeat(32)) },
    });
    let value = hex::encode(identity(&statement).unwrap());
    let phase = |name: &str, body_view: u64, count: u64| {
        let body = serde_json::json!({
            "context": context_id, "value": value, "phase": name, "view": body_view,
        });
        let mut message = PREFIX.to_vec();
        message.extend(canonical(&body).unwrap());
        let votes: Vec<_> = keys
            .iter()
            .take(usize::try_from(count).unwrap())
            .map(|(id, key)| {
                serde_json::json!({
                    "body": body, "signer": id, "signature": sign_hex(key, &message),
                })
            })
            .collect();
        serde_json::json!({"body": body, "votes": votes})
    };
    let bundle = serde_json::json!({
        "context": context, "statement": statement,
        "availability": phase("availability", 0, a_votes),
        "commit": phase("commit", view, c_votes),
    });
    serde_json::json!({"committee": committee, "context": context, "bundle": bundle})
}

fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    let synthesize = std::env::args().nth(1).as_deref() == Some("--signed-bundle");
    for line in std::io::stdin().lock().lines() {
        let line = line?;
        if synthesize {
            let values: Vec<_> = line
                .split_whitespace()
                .map(|x| x.parse::<u64>().unwrap())
                .collect();
            println!(
                "{}",
                String::from_utf8(canonical(&rfu_signed_bundle(&values)).unwrap()).unwrap()
            );
            continue;
        }
        let data = hex::decode(line).expect("Typed bundle fixture");
        match rfu_original(&data) {
            Ok(value) => {
                assert!(value.finality_certificate_valid());
                assert!(
                    !value.model_quality_accepted() && !value.long_term_availability_accepted()
                );
                assert!(!value.hepta_final_use() && !value.production_activation());
                let (a, c) = value.signer_counts();
                let mut result = value.context().committee.to_vec();
                result.extend(value.statement().context);
                result.extend(value.value());
                result.extend(value.commit_view().to_le_bytes());
                result.extend((a as u64).to_le_bytes());
                result.extend((c as u64).to_le_bytes());
                assert_eq!(result.len(), 120);
                println!("0 {}", hex::encode(result));
            }
            Err(VerificationError::Integer) => println!("16"),
            Err(VerificationError::Committee) => println!("17"),
            Err(VerificationError::Context) => println!("18"),
            Err(VerificationError::Statement) => println!("19"),
            Err(VerificationError::Certificate) => println!("20"),
            Err(VerificationError::Vote) => println!("21"),
            Err(VerificationError::Signature) => println!("22"),
            other => panic!("Unexpected retained typed bundle result: {other:?}"),
        }
    }
    Ok(())
}
