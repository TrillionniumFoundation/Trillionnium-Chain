// Raw envelope transport only. The unchanged reader supplies both the isolated
// three-load sequence and the public verifier's independent error observation.
fn rlo_code(error: Option<VerificationError>) -> u32 {
    match error {
        None => 0,
        Some(VerificationError::Integer) => 16,
        Some(VerificationError::Committee) => 17,
        Some(VerificationError::Context) => 18,
        Some(VerificationError::Statement) => 19,
        Some(VerificationError::Certificate) => 20,
        Some(VerificationError::Vote) => 21,
        Some(VerificationError::Signature) => 22,
        Some(VerificationError::Size) => 23,
        Some(VerificationError::Canonical) => 24,
        Some(VerificationError::Shape) => 25,
        Some(VerificationError::Digest) => 26,
    }
}

fn rlo_loads(b: &[u8], m: &[u8], c: &[u8]) -> Result<()> {
    load(b)?;
    load(m)?;
    load(c)?;
    Ok(())
}

fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    for line in std::io::stdin().lock().lines() {
        let raw = hex::decode(line?).expect("Three original raw documents");
        assert_eq!(&raw[..8], b"RLFL0001");
        let word =
            |at| usize::try_from(u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())).unwrap();
        let (b, m, c) = (word(8), word(16), word(24));
        assert_eq!(raw.len(), 32 + b + m + c);
        let bundle = &raw[32..32 + b];
        let committee = &raw[32 + b..32 + b + m];
        let context = &raw[32 + b + m..];
        let prefix = rlo_code(rlo_loads(bundle, committee, context).err());
        let public = rlo_code(verify_certificate(bundle, committee, context).err());
        if prefix != 0 {
            assert_eq!(prefix, public);
        }
        println!("{prefix} {public}");
    }
    Ok(())
}
