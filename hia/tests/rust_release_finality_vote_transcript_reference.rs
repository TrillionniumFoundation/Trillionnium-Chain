// Test-only adapter body appended to the unchanged retained release reader.

fn rfv_phase(tag: u8) -> &'static str {
    match tag {
        0 => "availability",
        1 => "commit",
        _ => panic!("Expected typed release-finality phase"),
    }
}

fn rfv_expected(raw: &[u8]) -> Result<Vec<u8>> {
    assert_eq!(&raw[..8], b"RLFV0001");
    assert_eq!(&raw[10..16], &[0; 6]);
    assert_eq!(raw.len(), 152);
    let actual = serde_json::json!({
        "context": hex::encode(&raw[24..56]),
        "phase": rfv_phase(raw[8]),
        "value": hex::encode(&raw[56..88]),
        "view": u64::from_le_bytes(raw[16..24].try_into().unwrap())
    });
    body(
        &actual,
        rfv_phase(raw[9]),
        raw[88..120].try_into().unwrap(),
        raw[120..152].try_into().unwrap(),
    )?;
    let mut out = PREFIX.to_vec();
    out.extend(canonical(&actual)?);
    Ok(out)
}

fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    let mut args = std::env::args().skip(1);
    if let Some(bundle_path) = args.next() {
        let bundle = load(&std::fs::read(bundle_path)?).expect("Retained signed bundle");
        let expected = ["availability", "commit"];
        let stdin = std::io::stdin();
        let observations: Vec<_> = stdin.lock().lines().collect::<std::io::Result<_>>()?;
        assert_eq!(observations.len(), expected.len());
        for (phase, observed) in expected.into_iter().zip(observations) {
            let vote = &bundle[phase]["votes"][0];
            let message = hex::decode(observed).expect("Emitted HIA transcript");
            verify_hex_strict(
                vote["signer"].as_str().unwrap(),
                &message,
                vote["signature"].as_str().unwrap(),
            )
            .expect("Original strict signature must accept native transcript");
            println!("OK {phase}");
        }
        return Ok(());
    }

    for line in std::io::stdin().lock().lines() {
        let raw = hex::decode(line?).expect("Typed vote fixture");
        match rfv_expected(&raw) {
            Ok(value) => println!("0 {}", hex::encode(value)),
            Err(VerificationError::Integer) => println!("16"),
            Err(VerificationError::Certificate) => println!("17"),
            other => panic!("Unreachable typed vote result: {other:?}"),
        }
    }
    Ok(())
}
