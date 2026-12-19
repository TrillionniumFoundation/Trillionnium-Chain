// The unchanged original module is prepended by build_original. This adapter
// observes its prefix and separately calls its complete public entry point.
fn rct_stage(b: &[u8], m: &[u8], c: &[u8]) -> Result<Vec<u8>> {
    load(b)?;
    let m = load(m)?;
    let c = load(c)?;
    shape(&m, "schema genesis epoch members fault_bound quorum")?;
    require(
        m["schema"] == "trnm-release-committee-v2",
        VerificationError::Committee,
    )?;
    let genesis = hash(&m["genesis"])?;
    let epoch = number(&m["epoch"], 0)?;
    let fault = number(&m["fault_bound"], 0)?;
    let quorum = number(&m["quorum"], 1)?;
    let ids = m["members"]
        .as_array()
        .ok_or(VerificationError::Committee)?;
    require((1..=32).contains(&ids.len()), VerificationError::Committee)?;
    let mut members = Vec::with_capacity(ids.len());
    for id in ids {
        hash(id)?;
        let text = id.as_str().ok_or(VerificationError::Committee)?;
        let key = verifying_key_from_hex(text).map_err(|_| VerificationError::Committee)?;
        require(
            !key.is_weak() && members.last().is_none_or(|last| *last < text),
            VerificationError::Committee,
        )?;
        members.push(text);
    }
    let n = members.len() as u128;
    let f = u128::from(fault);
    let wide_q = u128::from(quorum);
    require(
        n > 3 * f && 2 * wide_q > n + f && wide_q <= n - f,
        VerificationError::Committee,
    )?;
    shape(
        &c,
        "profile genesis epoch committee height parent parent_model",
    )?;
    let committee = identity(&m)?;
    require(
        c["profile"] == "trnm-release-finality-v2"
            && hash(&c["genesis"])? == genesis
            && number(&c["epoch"], 0)? == epoch
            && hash(&c["committee"])? == committee,
        VerificationError::Context,
    )?;
    let height = number(&c["height"], 1)?;
    let parent = hash(&c["parent"])?;
    let parent_model = hash(&c["parent_model"])?;
    let mut out = genesis.to_vec();
    out.extend(epoch.to_le_bytes());
    out.extend(fault.to_le_bytes());
    out.extend(quorum.to_le_bytes());
    out.extend((members.len() as u64).to_le_bytes());
    out.extend(committee);
    out.extend(height.to_le_bytes());
    out.extend(parent);
    out.extend(parent_model);
    Ok(out)
}

fn rct_code(error: Option<VerificationError>) -> u32 {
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
    if std::env::args().nth(1).as_deref() == Some("--keys") {
        for i in 1..=33 {
            let key = trnm_crypto_primitives::signing_key_from_hex(&format!("{i:064x}")).unwrap();
            println!("{}", trnm_crypto_primitives::public_key_hex(&key));
        }
        return Ok(());
    }
    for line in std::io::stdin().lock().lines() {
        let raw = hex::decode(line?).expect("Three original raw documents");
        assert_eq!(&raw[..8], b"RLFL0001");
        let word =
            |at| usize::try_from(u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())).unwrap();
        let (nb, nm, nc) = (word(8), word(16), word(24));
        assert_eq!(raw.len(), 32 + nb + nm + nc);
        let (b, m, c) = (&raw[32..32 + nb], &raw[32 + nb..32 + nb + nm], &raw[32 + nb + nm..]);
        let public = rct_code(verify_certificate(b, m, c).err());
        match rct_stage(b, m, c) {
            Ok(facts) => println!("0 {public} {}", hex::encode(facts)),
            Err(error) => {
                let code = rct_code(Some(error));
                assert_eq!(code, public);
                println!("{code} {public} -");
            }
        }
    }
    Ok(())
}
