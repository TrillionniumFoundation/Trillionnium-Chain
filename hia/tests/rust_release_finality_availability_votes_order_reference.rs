// The unchanged original module is prepended by build_original. This adapter
// observes its prefix and separately calls its complete public entry point.
fn raa_stage(b: &[u8], m: &[u8], c: &[u8]) -> Result<Vec<u8>> {
    let b = load(b)?;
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
    shape(&b, "context statement availability commit")?;
    require(
        canonical(&b["context"])? == canonical(&c)?,
        VerificationError::Context,
    )?;
    let context_id = identity(&c)?;
    let s = &b["statement"];
    shape(
        s,
        "context model evaluation availability retention_height state_root next_committee",
    )?;
    require(hash(&s["context"])? == context_id, VerificationError::Statement)?;
    let model = hash(&s["model"])?;
    let evaluation = hash(&s["evaluation"])?;
    let availability = hash(&s["availability"])?;
    let retention = number(&s["retention_height"], height)?;
    let state_root = hash(&s["state_root"])?;
    let next_committee = if s["next_committee"].is_null() {
        None
    } else {
        Some(hash(&s["next_committee"])?)
    };
    let value = identity(s)?;
    let cert = &b["availability"];
    let (view, count) = certificate(cert, "availability", context_id, value, &members, quorum)?;
    let votes = cert["votes"].as_array().unwrap();
    let mut out = genesis.to_vec();
    out.extend(epoch.to_le_bytes());
    out.extend(fault.to_le_bytes());
    out.extend(quorum.to_le_bytes());
    out.extend((members.len() as u64).to_le_bytes());
    out.extend(committee);
    out.extend(height.to_le_bytes());
    out.extend(parent);
    out.extend(parent_model);
    out.extend(context_id);
    out.extend(model);
    out.extend(evaluation);
    out.extend(availability);
    out.extend(retention.to_le_bytes());
    out.extend(state_root);
    out.extend(u64::from(next_committee.is_some()).to_le_bytes());
    out.extend(next_committee.unwrap_or([0;32]));
    out.extend(value);
    out.extend(view.to_le_bytes());
    out.extend((count as u64).to_le_bytes());
    out.extend(hash(&votes.last().unwrap()["signer"])?);
    Ok(out)
}

fn raa_code(error: Option<VerificationError>) -> u32 {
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
    if std::env::args().nth(1).as_deref() == Some("--generated") {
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
        let s = json!({"context":cid,"model":h(4),"evaluation":h(5),"availability":h(6),
                      "retention_height":15,"state_root":h(7),"next_committee":null});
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
                       "commit":cert("commit",1)});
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
        let public = raa_code(verify_certificate(b, m, c).err());
        match raa_stage(b, m, c) {
            Ok(facts) => println!("0 {public} {}", hex::encode(facts)),
            Err(error) => {
                let code = raa_code(Some(error));
                assert_eq!(code, public);
                println!("{code} {public} -");
            }
        }
    }
    Ok(())
}
