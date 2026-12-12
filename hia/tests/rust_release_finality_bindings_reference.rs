// Test-only adapter appended to the unchanged retained finality reader.

fn rfb_word(data: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(data[at..at + 8].try_into().unwrap())
}

fn rfb_context(data: &[u8], at: usize, profile: u8) -> Value {
    serde_json::json!({
        "genesis": hex::encode(&data[at..at + 32]),
        "committee": hex::encode(&data[at + 32..at + 64]),
        "parent": hex::encode(&data[at + 64..at + 96]),
        "parent_model": hex::encode(&data[at + 96..at + 128]),
        "epoch": rfb_word(data, at + 128),
        "height": rfb_word(data, at + 136),
        "profile": match profile { 0 => "not-release-finality-v2", 1 => "trnm-release-finality-v2", _ => panic!("Unsupported fixture profile") },
    })
}

fn rfb_original(raw: &[u8], fixture_committee: &Value) -> Result<(Hash, Hash)> {
    assert_eq!(&raw[..8], b"RLFB0001");
    assert_eq!(&raw[11..16], &[0; 5]);
    assert_eq!(raw.len(), 576);
    let mut committee = fixture_committee.clone();
    committee["genesis"] = serde_json::json!(hex::encode(&raw[16..48]));
    committee["epoch"] = serde_json::json!(rfb_word(raw, 80));
    assert_eq!(identity(&committee).unwrap(), raw[48..80]);
    let trusted = rfb_context(raw, 88, raw[8]);
    let presented = rfb_context(raw, 232, raw[9]);
    let statement = serde_json::json!({
        "context": hex::encode(&raw[376..408]),
        "model": hex::encode(&raw[408..440]),
        "evaluation": hex::encode(&raw[440..472]),
        "availability": hex::encode(&raw[472..504]),
        "retention_height": rfb_word(raw, 504),
        "state_root": hex::encode(&raw[512..544]),
        "next_committee": match raw[10] {
            0 => Value::Null,
            1 => serde_json::json!(hex::encode(&raw[544..576])),
            _ => panic!("Unknown typed optional field tag"),
        },
    });
    // Typed objects above always have the exact shape. The null phase bodies
    // stop the original verifier after the preceding native target boundaries.
    let envelope = serde_json::json!({
        "context": presented,
        "statement": statement.clone(),
        "availability": Value::Null,
        "commit": Value::Null,
    });
    match verify_certificate(
        &canonical(&envelope)?,
        &canonical(&committee)?,
        &canonical(&trusted)?,
    ) {
        Err(VerificationError::Shape) => Ok((identity(&trusted)?, identity(&statement)?)),
        Err(other) => Err(other),
        Ok(_) => panic!("The intentionally absent phase certificates must not be accepted"),
    }
}

fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    let path = std::env::args()
        .nth(1)
        .expect("Retained canonical committee");
    let original_committee = load(&std::fs::read(path)?).expect("Canonical test committee");
    for line in std::io::stdin().lock().lines() {
        let input = hex::decode(line?).expect("Typed release binding fixture");
        match rfb_original(&input, &original_committee) {
            Ok((context, statement)) => {
                println!("0 {}{}", hex::encode(context), hex::encode(statement))
            }
            Err(VerificationError::Integer) => println!("16"),
            Err(VerificationError::Context) => println!("17"),
            Err(VerificationError::Statement) => println!("18"),
            other => {
                panic!("Unexpected typed binding result from retained verification: {other:?}")
            }
        }
    }
    Ok(())
}
