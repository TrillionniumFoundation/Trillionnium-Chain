// Appended only to an independent locked original test binary.
#[cfg(all(test, unix))]
#[test]
fn hia_worker_original_transaction_attempt_matrix() {
    use std::cell::{Cell, RefCell};
    use std::os::unix::process::ExitStatusExt;
    use std::process::ExitStatus;

    let status = |raw| ExitStatus::from_raw(raw);
    let signal = 15;
    let prior_hash = b"tx_hash=0xABCD1234";
    let current_hash = b"tx_hash=0xBEEF5678";
    for attempt in [0u32, 1, 63, 64, 65] {
        for raw in [0, 1 << 8, 8 << 8, 9 << 8, 10 << 8, 11 << 8, 12 << 8, 255 << 8, signal] {
            let result_status = status(raw);
            for current in [false, true] {
                for prior in [false, true] {
                    if prior && attempt == 0 { continue; }
                    for extra in [0u32, 1] {
                        let limit = attempt + extra;
                        for base in [0u64, 1, 2, 3, u64::MAX] {
                            let calls = Cell::new(0u32);
                            let split = Cell::new(0);
                            let sleeps = RefCell::new(Vec::new());
                            let observed = run_adapter_with_retry_inner(limit, base, || {
                                let call = calls.get();
                                calls.set(call + 1);
                                if call == attempt {
                                    split.set(sleeps.borrow().len());
                                }
                                let (chosen, bytes): (_, &[u8]) = if call < attempt {
                                    (status(1 << 8), if prior && call == 0 { prior_hash } else { b"" })
                                } else if call == attempt {
                                    (result_status, if current { current_hash } else { b"" })
                                } else {
                                    (status(0), b"")
                                };
                                Ok(Output { status: chosen, stdout: bytes.to_vec(), stderr: Vec::new() })
                            }, |d| sleeps.borrow_mut().push(d.as_millis() as u64)).unwrap();
                            let continued = calls.get() == attempt + 2;
                            assert!(continued || calls.get() == attempt + 1);
                            let action = if continued { 3 } else if observed.ok { 0 }
                                         else if observed.terminal { 1 } else { 2 };
                            let receipt = match observed.tx_hash.as_deref() {
                                None => 0, Some("abcd1234") => 1, Some("beef5678") => 2,
                                other => panic!("unexpected exact original receipt {other:?}"),
                            };
                            let elapsed = sleeps.borrow();
                            let at = &elapsed[split.get()..];
                            assert!(at.len() <= 1);
                            let delay = at.first().copied().unwrap_or(0);
                            let rc = result_status.code().unwrap_or(1);
                            if continued { assert!(observed.ok && observed.rc == RC_OK && observed.terminal); }
                            else { assert_eq!(observed.rc, if observed.ok { RC_OK } else { rc }); }
                            let mut frame = vec![result_status.success() as u8, current as u8, prior as u8];
                            frame.extend(rc.to_le_bytes());
                            frame.extend(attempt.to_le_bytes());
                            frame.extend(limit.to_le_bytes());
                            frame.extend(base.to_le_bytes());
                            let mut decision = vec![action, receipt];
                            decision.extend(delay.to_le_bytes());
                            println!("HIA_WORKER_ATTEMPT_MATRIX {} {}",hex::encode(frame),hex::encode(decision));
                        }
                    }
                }
            }
        }
    }

    let invoked = Cell::new(0);
    let rejected = run_adapter_with_retry_inner(3, 7, || {
        invoked.set(invoked.get()+1);
        Err(anyhow::anyhow!("fixture original collection stopped before attempt verdict"))
    }, |_| panic!("collector error must not call sleeper")).unwrap_err();
    assert_eq!(invoked.get(), 1);
    assert_eq!(rejected.to_string(), "fixture original collection stopped before attempt verdict");
    println!("HIA_WORKER_ATTEMPT_COLLECTION_ERR");
}
