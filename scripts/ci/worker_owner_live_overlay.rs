// Appended only to a disposable, checked copy of the original test binary.
#[cfg(test)]
fn hia_test_worker_pick(tag: &str, text: &str) -> Option<String> {
    use std::io::{BufRead, Read};
    let Ok(mode) = std::env::var("TRNM_WORKER_LIVE_TEST") else { return parse_tx_hash(text); };
    assert!(mode == "capture" || mode == "replay" || mode == "lockstep");
    let fingerprint = hex::encode(Sha256::digest(text.as_bytes()));
    let input = if text.len() <= 8192 { hex::encode(text.as_bytes()) } else { String::new() };
    let value = if mode == "capture" || text.len() > 8192 {
        parse_tx_hash(text)
    } else if mode == "lockstep" {
        use std::io::Write;
        use std::sync::atomic::{AtomicU32, Ordering};
        static SEQUENCE: AtomicU32 = AtomicU32::new(0);
        let id = SEQUENCE.fetch_add(1, Ordering::Relaxed);
        assert!(id < 16, "too many Worker native requests");
        {
            let mut out = std::io::stdout().lock();
            writeln!(out, "HIA_WORKER_REQUEST {id}:{tag}:{}:{fingerprint}:{input}", text.len()).unwrap();
            out.flush().unwrap();
        }
        let mut line = String::new();
        std::io::stdin().lock().take(240).read_line(&mut line).unwrap();
        let echo = format!("{id}:{tag}:{fingerprint}:");
        let value = line.strip_suffix('\n').unwrap().strip_prefix(&echo).unwrap();
        if value.is_empty() {
            None
        } else {
            assert!((8..=128).contains(&value.len()));
            assert!(value.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)));
            Some(value.to_owned())
        }
    } else {
        assert_eq!(mode, "replay");
        let mut line = String::new();
        std::io::stdin().lock().take(16530).read_line(&mut line).unwrap();
        let fields: Vec<_> = line.strip_suffix('\n').unwrap().split(':').collect();
        assert_eq!(fields.len(), 3);
        assert_eq!(fields[0], tag);
        assert_eq!(fields[1], input);
        let value = fields[2];
        if value.is_empty() {
            None
        } else {
            assert!((8..=128).contains(&value.len()));
            assert!(value.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)));
            Some(value.to_owned())
        }
    };
    println!("HIA_WORKER_LIVE {tag}:{}:{fingerprint}:{input}:{}", text.len(),
             value.as_deref().unwrap_or_default());
    value
}

#[cfg(all(test, unix))]
#[test]
fn hia_worker_live_lossy_boundary_control() {
    use std::os::unix::process::ExitStatusExt;
    use std::process::{ExitStatus, Output};

    // One invalid raw byte becomes the three UTF-8 bytes of U+FFFD.
    for (extent, has_receipt) in [(8192, true), (8193, true), (8193, false)] {
        let mut stdout = vec![b'x'; extent - 2];
        stdout[0] = 0xff;
        if has_receipt {
            let tail = b" tx_hash=0xABCD1234";
            let start = stdout.len() - tail.len();
            stdout[start..].copy_from_slice(tail);
        }
        assert_eq!(String::from_utf8_lossy(&stdout).len(), extent);
        let mut output = Some(Output {
            status: ExitStatus::from_raw(0),
            stdout,
            stderr: b"tx_hash=0xBEEF5678".to_vec(),
        });
        let result = run_adapter_with_retry_inner(0, 0, || Ok(output.take().unwrap()),
                                                   |_| panic!("unexpected retry")).unwrap();
        assert!(output.is_none() && result.ok && result.terminal);
        assert_eq!(result.rc, RC_OK);
        assert_eq!(result.tx_hash.as_deref(), Some(if has_receipt { "abcd1234" } else { "beef5678" }));
    }
}
