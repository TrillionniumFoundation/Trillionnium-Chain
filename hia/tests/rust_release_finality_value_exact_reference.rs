// Test-only raw transport and successful-value observation. The retained
// load, shape, number and hash functions above remain byte-for-byte unchanged.
fn rjp_fields(kind: usize) -> &'static str {
    [
        "schema genesis epoch members fault_bound quorum",
        "profile genesis epoch committee height parent parent_model",
        "context statement availability commit",
        "context model evaluation availability retention_height state_root next_committee",
        "context view phase value",
        "body votes",
        "body signer signature",
    ][kind]
}

fn rjp_observe(raw: &[u8], operation: u64, minimum: u64) -> Result<Vec<u8>> {
    let value = load(raw)?;
    match operation {
        0..=6 => {
            let fields = rjp_fields(operation as usize);
            shape(&value, fields)?;
            let mut keys: Vec<_> = fields.split_whitespace().collect();
            keys.sort_unstable();
            let mut out = (keys.len() as u64).to_le_bytes().to_vec();
            let mut at = 1;
            for key in keys {
                let key_bytes = canonical(&Value::String(key.to_owned()))?;
                let encoded = canonical(&value[key])?;
                let start = at + key_bytes.len() + 1;
                assert_eq!(&raw[at..at + key_bytes.len()], key_bytes);
                assert_eq!(&raw[start..start + encoded.len()], encoded);
                out.extend((start as u64).to_le_bytes());
                out.extend((encoded.len() as u64).to_le_bytes());
                at = start + encoded.len() + 1;
            }
            assert_eq!(at, raw.len());
            Ok(out)
        }
        7 => Ok(number(&value, minimum)?.to_le_bytes().to_vec()),
        8 => Ok(hash(&value)?.to_vec()),
        _ => panic!("Unknown primitive operation"),
    }
}

fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    for line in std::io::stdin().lock().lines() {
        let frame = hex::decode(line?).expect("Raw primitive frame");
        assert_eq!(&frame[..8], b"RLFJ0001");
        let word = |at| u64::from_le_bytes(frame[at..at + 8].try_into().unwrap());
        match rjp_observe(&frame[24..], word(8), word(16)) {
            Ok(value) => println!("0 {}", hex::encode(value)),
            Err(VerificationError::Integer) => println!("16"),
            Err(VerificationError::Size) => println!("23"),
            Err(VerificationError::Canonical) => println!("24"),
            Err(VerificationError::Shape) => println!("25"),
            Err(VerificationError::Digest) => println!("26"),
            Err(other) => panic!("Unexpected primitive error: {other:?}"),
        }
    }
    Ok(())
}
