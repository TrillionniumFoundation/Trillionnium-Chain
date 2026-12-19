// Test-only envelope decoder appended to the unchanged retained reader.
// The three original JSON documents are passed byte-for-byte to its public API.
fn rfx_word(data: &[u8], at: usize) -> usize {
    usize::try_from(u64::from_le_bytes(data[at..at + 8].try_into().unwrap())).unwrap()
}

fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    for line in std::io::stdin().lock().lines() {
        let data = hex::decode(line?).expect("Raw three-document envelope");
        assert_eq!(&data[..8], b"RLFW0001");
        let m = rfx_word(&data, 8);
        let c = rfx_word(&data, 16);
        let b = rfx_word(&data, 24);
        assert_eq!(data.len(), 32 + m + c + b);
        let committee = &data[32..32 + m];
        let context = &data[32 + m..32 + m + c];
        let bundle = &data[32 + m + c..];
        match verify_certificate(bundle, committee, context) {
            Ok(value) => {
                assert!(value.finality_certificate_valid());
                assert!(
                    !value.model_quality_accepted() && !value.long_term_availability_accepted()
                );
                assert!(!value.hepta_final_use() && !value.production_activation());
                let (a, c) = value.signer_counts();
                let mut output = value.context().committee.to_vec();
                output.extend(value.statement().context);
                output.extend(value.value());
                output.extend(value.commit_view().to_le_bytes());
                output.extend((a as u64).to_le_bytes());
                output.extend((c as u64).to_le_bytes());
                println!("0 {}", hex::encode(output));
            }
            Err(VerificationError::Integer) => println!("16"),
            Err(VerificationError::Committee) => println!("17"),
            Err(VerificationError::Context) => println!("18"),
            Err(VerificationError::Statement) => println!("19"),
            Err(VerificationError::Certificate) => println!("20"),
            Err(VerificationError::Vote) => println!("21"),
            Err(VerificationError::Signature) => println!("22"),
            Err(VerificationError::Size) => println!("23"),
            Err(VerificationError::Canonical) => println!("24"),
            Err(VerificationError::Shape) => println!("25"),
            Err(VerificationError::Digest) => println!("26"),
        }
    }
    Ok(())
}
