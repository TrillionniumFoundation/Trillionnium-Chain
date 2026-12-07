// Test-only raw-wire adapter appended to the complete unchanged release reader.
// A well-shaped but deliberately incorrect context profile distinguishes
// successful committee admission from a malformed committee's Shape error.
fn rfw_original(raw: &[u8]) -> Result<Vec<u8>> {
    let zero = "00".repeat(32);
    let stop = serde_json::json!({
        "committee": zero,
        "epoch": 0,
        "genesis": zero,
        "height": 1,
        "parent": zero,
        "parent_model": zero,
        "profile": "intentional-stop-after-committee",
    });
    match verify_certificate(b"{}", raw, &canonical(&stop)?) {
        Err(VerificationError::Context) => {
            // Only read fields and compute identity after the real public
            // verifier has admitted the complete raw committee.
            let committee = load(raw)?;
            let mut out = hash(&committee["genesis"])?.to_vec();
            out.extend_from_slice(&identity(&committee)?);
            out.extend_from_slice(&number(&committee["epoch"], 0)?.to_le_bytes());
            out.extend_from_slice(&number(&committee["quorum"], 1)?.to_le_bytes());
            out.extend_from_slice(
                &(committee["members"].as_array().unwrap().len() as u64).to_le_bytes(),
            );
            Ok(out)
        }
        Err(other) => Err(other),
        Ok(_) => panic!("Deliberately invalid trusted context must halt before certificates"),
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
        let raw = hex::decode(line?).expect("Hex encoding of original raw committee input");
        match rfw_original(&raw) {
            Ok(out) => println!("0 {}", hex::encode(out)),
            Err(error) => println!("reject {error:?}"),
        }
    }
    Ok(())
}
