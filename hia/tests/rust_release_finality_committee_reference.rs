// Test-only adapter appended to the complete unchanged retained reader.
// It only reconstructs typed input and selects the original admission path.
fn rfm_word(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
}

fn rfm_original(raw: &[u8]) -> Result<Vec<u8>> {
    assert!(raw.len() >= 72 && (raw.len() - 72).is_multiple_of(32));
    assert_eq!(&raw[..8], b"RLFM0001");
    let members: Vec<Value> = raw[72..]
        .chunks_exact(32)
        .map(|key| serde_json::json!(hex::encode(key)))
        .collect();
    let epoch = rfm_word(raw, 48);
    let quorum = rfm_word(raw, 64);
    let committee = serde_json::json!({
        "schema": match rfm_word(raw, 8) {
            0 => "not-release-committee-v2",
            1 => "trnm-release-committee-v2",
            _ => panic!("Unknown typed committee profile"),
        },
        "genesis": hex::encode(&raw[16..48]),
        "epoch": epoch,
        "fault_bound": rfm_word(raw, 56),
        "quorum": quorum,
        "members": members,
    });
    // Exact shapes above cannot produce Shape within committee admission.
    // Empty trusted context stops the unchanged original at its next check.
    match verify_certificate(b"{}", &canonical(&committee)?, b"{}") {
        Err(VerificationError::Shape) => {
            let mut result = raw[16..48].to_vec();
            result.extend_from_slice(&identity(&committee)?);
            result.extend_from_slice(&epoch.to_le_bytes());
            result.extend_from_slice(&quorum.to_le_bytes());
            result.extend_from_slice(&((raw.len() as u64 - 72) / 32).to_le_bytes());
            Ok(result)
        }
        Err(other) => Err(other),
        Ok(_) => panic!("Empty trusted context and bundle cannot produce finality"),
    }
}

fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    if std::env::args().nth(1).as_deref() == Some("--keys") {
        for i in 1..=33 {
            let seed = format!("{i:064x}");
            let key = trnm_crypto_primitives::signing_key_from_hex(&seed).unwrap();
            println!("{}", trnm_crypto_primitives::public_key_hex(&key));
        }
        return Ok(());
    }
    for line in std::io::stdin().lock().lines() {
        let input = hex::decode(line?).expect("Typed committee test input");
        match rfm_original(&input) {
            Ok(output) => println!("0 {}", hex::encode(output)),
            Err(VerificationError::Integer) => println!("16"),
            Err(VerificationError::Committee) => println!("17"),
            other => panic!("Unexpected original committee result: {other:?}"),
        }
    }
    Ok(())
}
