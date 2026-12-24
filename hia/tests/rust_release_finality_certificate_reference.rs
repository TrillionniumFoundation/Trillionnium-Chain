// Test-only adapter appended after the complete unchanged retained release reader.

fn rfc_phase(tag: u8) -> &'static str {
    match tag {
        0 => "availability",
        1 => "commit",
        _ => panic!("Typed phase tag"),
    }
}

fn rfc_word(data: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(data[at..at + 8].try_into().unwrap())
}

fn rfc_body(tag: u8, data: &[u8]) -> Value {
    serde_json::json!({
        "phase": rfc_phase(tag),
        "view": rfc_word(data, 0),
        "context": hex::encode(&data[8..40]),
        "value": hex::encode(&data[40..72]),
    })
}

fn rfc_original(data: &[u8]) -> Result<(u64, usize)> {
    assert_eq!(&data[..8], b"RLFC0001");
    assert_eq!(&data[10..16], &[0; 6]);
    let quorum = rfc_word(data, 152);
    let n = usize::try_from(rfc_word(data, 160)).unwrap();
    let vote_count = usize::try_from(rfc_word(data, 168)).unwrap();
    let vote_start = 176 + 32 * n;
    assert_eq!(data.len(), vote_start + 176 * vote_count);
    let roster: Vec<_> = data[176..vote_start]
        .chunks_exact(32)
        .map(hex::encode)
        .collect();
    assert!(roster.windows(2).all(|pair| pair[0] < pair[1]));
    let members: Vec<_> = roster.iter().map(|key| key.as_str()).collect();
    let body = rfc_body(data[8], &data[16..88]);
    let votes: Vec<_> = data[vote_start..]
        .chunks_exact(176)
        .map(|row| {
            assert_eq!(row[1..8], [0; 7]);
            serde_json::json!({
                "body": rfc_body(row[0], &row[8..80]),
                "signer": hex::encode(&row[80..112]),
                "signature": hex::encode(&row[112..176]),
            })
        })
        .collect();
    certificate(
        &serde_json::json!({"body": body, "votes": votes}),
        rfc_phase(data[9]),
        data[88..120].try_into().unwrap(),
        data[120..152].try_into().unwrap(),
        &members,
        quorum,
    )
}

fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    let synth = std::env::args().nth(1).as_deref() == Some("--signed-test-roster");
    for line in std::io::stdin().lock().lines() {
        let data = hex::decode(line?).expect("Typed release certificate fixture");
        if synth {
            use trnm_crypto_primitives::{public_key_hex, sign_hex, signing_key_from_hex};
            assert_eq!(data.len(), 73);
            let body = rfc_body(data[0], &data[1..]);
            let mut message = PREFIX.to_vec();
            message.extend(canonical(&body).expect("Typed synthetic release vote"));
            for i in 1..=32 {
                let seed = format!("{i:064x}");
                let key = signing_key_from_hex(&seed).expect("Only fixed test key");
                println!("{} {}", public_key_hex(&key), sign_hex(&key, &message));
            }
            continue;
        }
        match rfc_original(&data) {
            Ok((view, count)) => println!("0 {view} {count}"),
            Err(VerificationError::Integer) => println!("16"),
            Err(VerificationError::Certificate) => println!("17"),
            Err(VerificationError::Vote) => println!("18"),
            Err(VerificationError::Signature) => println!("19"),
            other => panic!("Unexpected original phase-certificate result: {other:?}"),
        }
    }
    Ok(())
}
