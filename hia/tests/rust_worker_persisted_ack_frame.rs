// This test-only leaf sees only the owned snapshot already returned by Rust I/O.
#[cfg(test)]
fn hia_ack_u32(raw: &[u8], at: usize) -> usize {
    u32::from_le_bytes(raw[at..at+4].try_into().unwrap()) as usize
}

#[cfg(test)]
fn hia_ack_observe_frame(bytes: &[u8], frame: &[u8]) {
    println!("HIA_ACK_FRAME {}:{}",hex::encode(bytes),hex::encode(frame));
}

#[cfg(test)]
fn hia_ack_original_frame(bytes: &[u8]) -> anyhow::Result<Vec<u8>> {
    let text = std::str::from_utf8(bytes)?;
    let mut frame = b"WJF1".to_vec();
    let spans: Vec<_> = text.lines().filter(|line| !line.trim().is_empty()).collect();
    frame.extend((spans.len() as u32).to_le_bytes());
    for (ordinal, line) in spans.into_iter().enumerate() {
        frame.extend((ordinal as u32).to_le_bytes());
        let start = line.as_ptr() as usize - text.as_ptr() as usize;
        frame.extend((start as u32).to_le_bytes());
        frame.extend((line.len() as u32).to_le_bytes());
    }
    Ok(frame)
}

#[cfg(test)]
fn hia_ack_decode_owned_snapshot(bytes: &[u8], mode: &str) -> anyhow::Result<Vec<AckRecord>> {
    use anyhow::Context;
    let typed = std::env::var_os("TRNM_TEST_ACK_TYPED").is_some();
    if bytes.len() > 8192 {
        println!("HIA_ACK_FRAME_FALLBACK {}",bytes.len());
        return worker_journal::decode(bytes);
    }
    if mode == "capture" {
        let frame = hia_ack_original_frame(bytes)?;
        if hia_ack_u32(&frame,4) > 64 {
            println!("HIA_ACK_FRAME_FALLBACK {}",bytes.len());
        } else {
            hia_ack_observe_frame(bytes,&frame);
        }
        if typed {
            return std::str::from_utf8(bytes)?.lines().filter(|line| !line.trim().is_empty())
                .map(|line| hia_ack_typed_row(line,mode)).collect();
        }
        return worker_journal::decode(bytes);
    }
    let wire = hia_ack_live_request("F",bytes);
    if wire.as_slice() == [1] {
        println!("HIA_ACK_FRAME_FALLBACK {}",bytes.len());
        return worker_journal::decode(bytes);
    }
    assert_eq!(wire[0],0);
    let frame = &wire[1..];
    assert!(frame.len() >= 8 && &frame[..4] == b"WJF1");
    let count = hia_ack_u32(frame,4);
    assert!(count <= 64 && frame.len() == 8+12*count);
    let text = std::str::from_utf8(bytes)?;
    hia_ack_observe_frame(bytes,frame);
    let mut previous = 0;
    // Do not reconstruct, reframe or filter the snapshot. Consume all ordered
    // unchanged-source spans using the exact retained Serde parser and error.
    (0..count).map(|i| {
        let at=8+12*i;
        assert_eq!(hia_ack_u32(frame,at),i);
        let start=hia_ack_u32(frame,at+4);
        let length=hia_ack_u32(frame,at+8);
        let end=start.checked_add(length).unwrap();
        assert!(start>=previous && length>0);
        previous=end;
        let line=text.get(start..end).unwrap();
        if typed { hia_ack_typed_row(line,mode) }
        else { serde_json::from_str(line).context("invalid worker journal record") }
    }).collect()
}

#[cfg(test)]
#[test]
fn hia_worker_original_ack_snapshot_live_cap() {
    let dir=tempfile::tempdir().unwrap();
    let old=AckRecord { ts_unix_ms: 1, task_id: 42, status: "failed".to_string(),
        commit_tx_hash: Some("old-opaque".to_string()), reveal_tx_hash: None,
        reason_code: None, run_id: None };
    let line=serde_json::to_string(&old).unwrap();
    // Write legitimate complete JSON with outer spaces through original ownership.
    for n in [8192usize,8193] {
        let path=dir.path().join(format!("cap-{n}.jsonl"));
        let padding=n-line.len()-1;
        worker_journal::append(&path,&format!("{}{}"," ".repeat(padding),line)).unwrap();
        assert_eq!(std::fs::metadata(&path).unwrap().len(),n as u64);
        let rows=load_ack_records(&path).unwrap();
        assert_eq!(rows.len(),1);
        assert_eq!(rows[0].task_id,42);
        assert_eq!(rows[0].commit_tx_hash.as_deref(),Some("old-opaque"));
    }
}
