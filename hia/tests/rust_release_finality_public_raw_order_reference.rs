// build_original prepends the unchanged retained module. The adapter merely
// formats its actual public result and generates deterministic signed inputs.
fn rpv_facts(v: VerifiedReleaseStatementV2) -> Vec<u8> {
    assert!(v.finality_certificate_valid());
    assert!(!v.model_quality_accepted());
    assert!(!v.long_term_availability_accepted());
    assert!(!v.hepta_final_use());
    assert!(!v.production_activation());
    let c = v.context();
    let s = v.statement();
    let (av, commit) = v.signer_counts();
    let mut out=v.value().to_vec();
    for n in [v.commit_view(), av as u64, commit as u64] {
        out.extend(n.to_le_bytes());
    }
    out.push(1);
    for id in [c.genesis,c.committee,c.parent,c.parent_model] { out.extend(id); }
    out.extend(c.epoch.to_le_bytes());
    out.extend(c.height.to_le_bytes());
    out.push(u8::from(s.next_committee.is_some()));
    for id in [s.context,s.model,s.evaluation,s.availability] { out.extend(id); }
    out.extend(s.retention_height.to_le_bytes());
    out.extend(s.state_root);
    out.extend(s.next_committee.unwrap_or([0;32]));
    out
}

fn rpv_code(error: Option<VerificationError>) -> u32 {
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
    if let Some(option) = std::env::args().nth(1) {
        assert!(option == "--generated" || option == "--generated-upper");
        let upper = option == "--generated-upper";
        use serde_json::json;
        use trnm_crypto_primitives::{public_key_hex, sign_hex, signing_key_from_hex};
        let mut keys = (1..=32)
            .map(|i| signing_key_from_hex(&format!("{i:064x}")).unwrap())
            .map(|key| (public_key_hex(&key), key)).collect::<Vec<_>>();
        keys.sort_by(|a, b| a.0.cmp(&b.0));
        let members = keys.iter().map(|(id, _)| id.as_str()).collect::<Vec<_>>();
        let h = |n| format!("{n:064x}");
        let m = json!({"schema":"trnm-release-committee-v2","genesis":h(1),"epoch":3,
                       "members":members,"fault_bound":10,"quorum":22});
        let c = json!({"profile":"trnm-release-finality-v2","genesis":h(1),"epoch":3,
                       "committee":hex::encode(identity(&m).unwrap()),"height":15,
                       "parent":h(2),"parent_model":h(3)});
        let cid = hex::encode(identity(&c).unwrap());
        let next = upper.then(|| h(8));
        let s = json!({"context":cid,"model":h(4),"evaluation":h(5),"availability":h(6),
                      "retention_height":if upper { (1u64 << 63)-1 } else { 15 },
                      "state_root":h(7),"next_committee":next});
        let sid = hex::encode(identity(&s).unwrap());
        let cert = |phase: &str, view: u64| {
            let body = json!({"context":cid,"phase":phase,"value":sid,"view":view});
            let mut msg = PREFIX.to_vec();
            msg.extend(canonical(&body).unwrap());
            let votes = keys.iter().map(|(id,key)| {
                json!({"body":body,"signer":id,"signature":sign_hex(key,&msg)})
            }).collect::<Vec<_>>();
            json!({"body":body,"votes":votes})
        };
        let b = json!({"context":c,"statement":s,"availability":cert("availability",0),
                       "commit":cert("commit",if upper { (1u64 << 63)-1 } else { 1 })});
        for v in [b,m,c] {
            println!("{}", hex::encode(canonical(&v).unwrap()));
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
        match verify_certificate(b, m, c) {
            Ok(verified) => println!("0 {}", hex::encode(rpv_facts(verified))),
            Err(error) => println!("{} -", rpv_code(Some(error))),
        }
    }
    Ok(())
}
