fn rfu_signed_bundle(values: &[u64]) -> Value {
    use trnm_crypto_primitives::{public_key_hex, sign_hex, signing_key_from_hex};
    assert_eq!(values.len(), 9);
    let (n, q, f, epoch, height, view, a_votes, c_votes, next) = (
        values[0], values[1], values[2], values[3], values[4],
        values[5], values[6], values[7], values[8],
    );
    assert!((1..=32).contains(&n) && a_votes <= n && c_votes <= n && next <= 1);
    // Public deterministic test seeds; no production keys or custody involved.
    let mut keys: Vec<_> = (1..=n).map(|i| {
        let key = signing_key_from_hex(&format!("{i:064x}")).unwrap();
        (public_key_hex(&key), key)
    }).collect();
    keys.sort_unstable_by(|a, b| a.0.cmp(&b.0));
    let members: Vec<_> = keys.iter().map(|(id, _)| id.as_str()).collect();
    let committee = serde_json::json!({
        "schema": "trnm-release-committee-v2", "genesis": "10".repeat(32),
        "epoch": epoch, "fault_bound": f, "quorum": q, "members": members,
    });
    let context = serde_json::json!({
        "profile": "trnm-release-finality-v2", "genesis": committee["genesis"],
        "epoch": epoch, "committee": hex::encode(identity(&committee).unwrap()),
        "height": height, "parent": "20".repeat(32), "parent_model": "30".repeat(32),
    });
    let context_id = hex::encode(identity(&context).unwrap());
    let statement = serde_json::json!({
        "context": context_id, "model": "40".repeat(32), "evaluation": "50".repeat(32),
        "availability": "60".repeat(32), "retention_height": height,
        "state_root": "70".repeat(32),
        "next_committee": if next == 0 { Value::Null } else { Value::String("80".repeat(32)) },
    });
    let value = hex::encode(identity(&statement).unwrap());
    let phase = |name: &str, body_view: u64, count: u64| {
        let body = serde_json::json!({
            "context": context_id, "value": value, "phase": name, "view": body_view,
        });
        let mut message = PREFIX.to_vec();
        message.extend(canonical(&body).unwrap());
        let votes: Vec<_> = keys.iter().take(usize::try_from(count).unwrap())
            .map(|(id, key)| serde_json::json!({
                "body": body, "signer": id, "signature": sign_hex(key, &message),
            })).collect();
        serde_json::json!({"body": body, "votes": votes})
    };
    let bundle = serde_json::json!({
        "context": context, "statement": statement,
        "availability": phase("availability", 0, a_votes),
        "commit": phase("commit", view, c_votes),
    });
    serde_json::json!({"committee": committee, "context": context, "bundle": bundle})
}

fn resign(cert: &mut Value) {
    use trnm_crypto_primitives::{public_key_hex, sign_hex, signing_key_from_hex};
    for vote in cert["votes"].as_array_mut().unwrap() {
        let public = vote["signer"].as_str().unwrap().to_string();
        let key = (1..=4).map(|i| signing_key_from_hex(&format!("{i:064x}")).unwrap())
            .find(|key| public_key_hex(key) == public).unwrap();
        let mut message = PREFIX.to_vec();
        message.extend(canonical(&vote["body"]).unwrap());
        vote["signature"] = serde_json::json!(sign_hex(&key, &message));
    }
}
fn code(result: Result<VerifiedReleaseStatementV2>) -> (u32, String) {
    match result {
        Ok(value) => {
            let (a,c)=value.signer_counts();
            let mut output=value.context().committee.to_vec();
            output.extend(value.statement().context);
            output.extend(value.value());
            output.extend(value.commit_view().to_le_bytes());
            output.extend((a as u64).to_le_bytes());
            output.extend((c as u64).to_le_bytes());
            (0,hex::encode(output))
        }
        Err(VerificationError::Integer)=>(16,String::new()),
        Err(VerificationError::Committee)=>(17,String::new()),
        Err(VerificationError::Context)=>(18,String::new()),
        Err(VerificationError::Statement)=>(19,String::new()),
        Err(VerificationError::Certificate)=>(20,String::new()),
        Err(VerificationError::Vote)=>(21,String::new()),
        Err(VerificationError::Signature)=>(22,String::new()),
        Err(VerificationError::Size)=>(23,String::new()),
        Err(VerificationError::Canonical)=>(24,String::new()),
        Err(VerificationError::Shape)=>(25,String::new()),
        Err(VerificationError::Digest)=>(26,String::new()),
    }
}
fn main() {
    let base=rfu_signed_bundle(&[4,3,1,4,20,99,4,4,1]);
    for label in ["valid", "swap_whole_phases", "enclosing_phase_alias", "nested_phase_alias",
                  "enclosing_wrong_resigned", "nested_wrong_resigned", "independent_commit",
                  "replacement_valid_committee", "invalid_outer_shape", "invalid_availability_shape",
                  "invalid_presented_context", "invalid_statement_shape", "invalid_commit_signature_shape",
                  "committee_borrows_context_tail", "context_borrows_bundle_tail"] {
        let mut value=base.clone();
        match label {
            "swap_whole_phases" => {
                let saved=value["bundle"]["availability"].clone();
                value["bundle"]["availability"]=value["bundle"]["commit"].clone();
                value["bundle"]["commit"]=saved;
            }
            "enclosing_phase_alias" => value["bundle"]["availability"]["body"]["phase"]=serde_json::json!("commit"),
            "nested_phase_alias" => value["bundle"]["availability"]["votes"][0]["body"]["phase"]=serde_json::json!("commit"),
            "enclosing_wrong_resigned" => {
                value["bundle"]["availability"]["body"]["phase"]=serde_json::json!("commit");
                value["bundle"]["availability"]["body"]["view"]=serde_json::json!(99);
                let wrong=value["bundle"]["availability"]["body"].clone();
                for vote in value["bundle"]["availability"]["votes"].as_array_mut().unwrap() { vote["body"]=wrong.clone(); }
                resign(&mut value["bundle"]["availability"]);
            }
            "nested_wrong_resigned" => {
                value["bundle"]["availability"]["votes"][0]["body"]["phase"]=serde_json::json!("commit");
                value["bundle"]["availability"]["votes"][0]["body"]["view"]=serde_json::json!(99);
                resign(&mut value["bundle"]["availability"]);
            }
            "invalid_outer_shape" => value["bundle"]["extra"]=serde_json::json!(0),
            "invalid_availability_shape" => value["bundle"]["availability"]["extra"]=serde_json::json!(0),
            "invalid_presented_context" => value["bundle"]["context"]["profile"]=serde_json::json!("wrong"),
            "invalid_statement_shape" => value["bundle"]["statement"]["extra"]=serde_json::json!(0),
            "invalid_commit_signature_shape" => value["bundle"]["commit"]["votes"][0]["signature"]=serde_json::json!("00"),
            "independent_commit" => value["bundle"]["commit"]=rfu_signed_bundle(&[4,3,1,4,21,100,4,4,1])["bundle"]["commit"].clone(),
            "replacement_valid_committee" => value["committee"]=rfu_signed_bundle(&[1,1,0,4,20,99,1,1,1])["committee"].clone(),
            _ => {}
        }
        let mut m=canonical(&value["committee"]).unwrap();
        let mut c=canonical(&value["context"]).unwrap();
        let mut b=canonical(&value["bundle"]).unwrap();
        if label=="committee_borrows_context_tail" { c.insert(0,m.pop().unwrap()); }
        if label=="context_borrows_bundle_tail" { b.insert(0,c.pop().unwrap()); }
        let (status,output)=code(verify_certificate(&b,&m,&c));
        println!("{}",serde_json::json!({"label":label,"committee_hex":hex::encode(&m),
            "context_hex":hex::encode(&c),"bundle_hex":hex::encode(&b),
            "original_status":status,"original_output_hex":output}));
    }
}
