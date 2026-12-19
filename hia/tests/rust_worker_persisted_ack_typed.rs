// Bounded test-only construction; the original owns all error and I/O paths.
#[cfg(test)]
fn hia_ack_typed_string(wire: &[u8], at: &mut usize) -> Option<String> {
    let start = *at;
    let count = u16::from_le_bytes(wire[start+1..start+3].try_into().unwrap()) as usize;
    *at = start.checked_add(3+count).unwrap();
    let text=wire.get(start+3..*at).unwrap();
    match wire[start] {
        0 => { assert!(text.is_empty()); None }
        1 => Some(std::str::from_utf8(text).unwrap().to_owned()),
        _ => panic!("invalid bounded native ACK field tag"),
    }
}

#[cfg(test)]
fn hia_ack_typed_row(line: &str, mode: &str) -> anyhow::Result<AckRecord> {
    use anyhow::Context;
    // Only the test candidate returns the native object; Rust Serde remains
    // independently authoritative for capture and complete fallback.
    let result = if mode == "ondemand" && line.len() <= 2048 {
        let response=hia_ack_live_request("T",line.as_bytes());
        if response.as_slice()==[1] {
            serde_json::from_str(line).context("invalid worker journal record")
        } else {
            assert_eq!(response[0],0);
            let wire=&response[1..];
            assert!(wire.len()>=35 && &wire[..4]==b"ACK1");
            let ts_unix_ms=u64::from_le_bytes(wire[4..12].try_into().unwrap()) as u128;
            let task_id=u64::from_le_bytes(wire[12..20].try_into().unwrap());
            let mut at=20;
            let status=hia_ack_typed_string(wire,&mut at).unwrap();
            let commit_tx_hash=hia_ack_typed_string(wire,&mut at);
            let reveal_tx_hash=hia_ack_typed_string(wire,&mut at);
            let reason_code=hia_ack_typed_string(wire,&mut at);
            let run_id=hia_ack_typed_string(wire,&mut at);
            assert_eq!(at,wire.len());
            Ok(AckRecord { ts_unix_ms, task_id, status, commit_tx_hash,
                           reveal_tx_hash, reason_code, run_id })
        }
    } else {
        serde_json::from_str(line).context("invalid worker journal record")
    };
    match &result {
        Ok(row) => println!("HIA_ACK_TYPE {}:{}",hex::encode(line.as_bytes()),
                            hex::encode(serde_json::to_vec(row).unwrap())),
        Err(err) => println!("HIA_ACK_TYPE {}:!{}",hex::encode(line.as_bytes()),
                             hex::encode(err.to_string().as_bytes())),
    }
    result
}

#[cfg(test)]
#[test]
fn hia_worker_original_ack_typed_profiles() {
    let dir=tempfile::tempdir().unwrap();
    let cases=[
        (r#"{"ts_unix_ms":17,"task_id":18446744073709551615,"status":"plain \u03bb","commit_tx_hash":"","reveal_tx_hash":"\uD83E\uDE90","reason_code":null,"run_id":"a\tb"}"#,true),
        (r#"{"task_id":7,"ts_unix_ms":18,"status":"old"}"#,true),
        (r#"{"ts_unix_ms":18446744073709551616,"task_id":7,"status":"wide","commit_tx_hash":null,"reveal_tx_hash":null,"reason_code":null,"run_id":null}"#,true),
        (r#"{"ts_unix_ms":17,"task_id":7,"status":"unknown","extra":"kept by old admission"}"#,true),
        (r#"{"ts_unix_ms":17,"task_id":7,"status":"a","status":"b"}"#,false),
        (r#"{"timestamp":17,"status":"missing task field"}"#,false),
    ];
    for (i,(raw,accepted)) in cases.into_iter().enumerate() {
        let path=dir.path().join(format!("ordinary-{i}.jsonl"));
        worker_journal::append(&path,raw).unwrap();
        let value=load_ack_records(&path);
        assert_eq!(value.is_ok(),accepted);
        if i==0 {
            let rows=value.unwrap();
            assert_eq!(rows[0].status,"plain λ");
            assert_eq!(rows[0].commit_tx_hash.as_deref(),Some(""));
            assert_eq!(rows[0].reveal_tx_hash.as_deref(),Some("🪐"));
            assert_eq!(rows[0].reason_code,None);
            assert_eq!(rows[0].run_id.as_deref(),Some("a\tb"));
        }
    }
}
