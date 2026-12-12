// The unchanged original module is prepended by build_original. This adapter
// observes its prefix and separately calls its complete public entry point.
fn rch_stage(b: &[u8], m: &[u8], c: &[u8]) -> Result<Vec<u8>> {
    load(b)?;
    let m = load(m)?;
    load(c)?;
    shape(&m, "schema genesis epoch members fault_bound quorum")?;
    require(
        m["schema"] == "trnm-release-committee-v2",
        VerificationError::Committee,
    )?;
    let genesis = hash(&m["genesis"])?;
    let epoch = number(&m["epoch"], 0)?;
    let fault = number(&m["fault_bound"], 0)?;
    let quorum = number(&m["quorum"], 1)?;
    let mut out = genesis.to_vec();
    out.extend(epoch.to_le_bytes());
    out.extend(fault.to_le_bytes());
    out.extend(quorum.to_le_bytes());
    Ok(out)
}

fn rch_code(error: Option<VerificationError>) -> u32 {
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

fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    for line in std::io::stdin().lock().lines() {
        let raw = hex::decode(line?).expect("Three original raw documents");
        assert_eq!(&raw[..8], b"RLFL0001");
        let word =
            |at| usize::try_from(u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())).unwrap();
        let (nb, nm, nc) = (word(8), word(16), word(24));
        assert_eq!(raw.len(), 32 + nb + nm + nc);
        let (b, m, c) = (&raw[32..32 + nb], &raw[32 + nb..32 + nb + nm], &raw[32 + nb + nm..]);
        let public = rch_code(verify_certificate(b, m, c).err());
        match rch_stage(b, m, c) {
            Ok(header) => println!("0 {public} {}", hex::encode(header)),
            Err(error) => {
                let code = rch_code(Some(error));
                assert_eq!(code, public);
                println!("{code} {public} -");
            }
        }
    }
    Ok(())
}
