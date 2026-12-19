// This leaf is appended to the exact original archive only for this test.
#[cfg(test)]
fn hia_attempt_frame(success: bool, rc: i32, attempt: u32, limit: u32, base: u64,
                     current: bool, prior: bool) -> [u8; 23] {
    let mut frame = [0; 23];
    frame[..3].copy_from_slice(&[success as u8, current as u8, prior as u8]);
    frame[3..7].copy_from_slice(&rc.to_le_bytes());
    frame[7..11].copy_from_slice(&attempt.to_le_bytes());
    frame[11..15].copy_from_slice(&limit.to_le_bytes());
    frame[15..].copy_from_slice(&base.to_le_bytes());
    frame
}

#[cfg(test)]
fn hia_attempt_observe(mode: &str, frame: &[u8; 23], action: u8, receipt: u8, delay: u64) {
    if mode != "capture" && mode != "native" { return; }
    let mut decision = [action, receipt].to_vec();
    decision.extend_from_slice(&delay.to_le_bytes());
    println!("HIA_ATTEMPT_OBS {}:{}", hex::encode(frame), hex::encode(decision));
}

#[cfg(test)]
fn hia_attempt_native(frame: &[u8; 23]) -> (u8, u8, u64) {
    use std::io::{BufRead, Read, Write};
    use std::sync::atomic::{AtomicU32, Ordering};
    static ORDINAL: AtomicU32 = AtomicU32::new(0);
    let ordinal = ORDINAL.fetch_add(1, Ordering::Relaxed);
    assert!(ordinal < 16);
    let digest = hex::encode(Sha256::digest(frame));
    {
        let mut stdout = std::io::stdout().lock();
        writeln!(stdout, "HIA_ATTEMPT_REQ {ordinal}:{digest}:{}", hex::encode(frame)).unwrap();
        stdout.flush().unwrap();
    }
    let mut text = String::new();
    std::io::stdin().lock().take(110).read_line(&mut text).unwrap();
    let echo = format!("{ordinal}:{digest}:");
    let wire = text.strip_suffix('\n').unwrap().strip_prefix(&echo).unwrap();
    let data: [u8; 10] = hex::decode(wire).unwrap().try_into().unwrap();
    assert_eq!(wire, hex::encode(data));
    let [action, receipt, ..] = data;
    let delay = u64::from_le_bytes(data[2..].try_into().unwrap());
    assert!(action <= 3 && receipt <= 2 && (action == 3 || delay == 0));
    (action, receipt, delay)
}

#[cfg(all(test, unix))]
#[test]
fn hia_worker_live_attempt_injected_original_control() {
    use std::os::unix::process::ExitStatusExt;
    use std::process::{ExitStatus, Output};
    let mut calls = 0;
    let mut sleeps = Vec::new();
    let result = run_adapter_with_retry_inner(3, 7, || {
        calls += 1;
        let (rc, stdout): (_, &[u8]) = match calls {
            1 => (1, b"tx_hash=0xABCD1234"),
            2 => (1, b""),
            3 => (0, b""),
            _ => panic!("unexpected original retry"),
        };
        Ok(Output { status: ExitStatus::from_raw(rc << 8), stdout: stdout.to_vec(), stderr: Vec::new() })
    }, |d| sleeps.push(d.as_millis())).unwrap();
    assert_eq!((calls, sleeps), (3, vec![7,14]));
    assert!(result.ok && result.terminal);
    assert_eq!(result.tx_hash.as_deref(),Some("abcd1234"));
    let mut errors = 0;
    let result = run_adapter_with_retry_inner(3, 7, || {
        errors += 1;
        Err(anyhow::anyhow!("original injected collector error"))
    }, |_| panic!("no sleep after collector error")).unwrap_err();
    assert_eq!(errors,1);
    assert_eq!(result.to_string(),"original injected collector error");
    println!("HIA_ATTEMPT_ORIGINAL_INJECTED_COLLECTION_ERR");
}
