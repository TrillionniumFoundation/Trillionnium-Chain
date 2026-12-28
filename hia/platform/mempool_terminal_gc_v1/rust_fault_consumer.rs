#[path = "bridge.rs"]
mod bridge;
use bridge::{decide_into, Decision, Error, Group, NonceObservation, Request, Row};

extern "C" {
    fn trnm_tgc_fault_config(result: u64, fault: u32);
}

#[test]
fn foreign_status_and_span_faults_preserve_destination() {
    let rows = [Row {
        raw_bytes: 199,
        expiry: 10,
        nonce: 1,
        state_nonce: NonceObservation::Value(1),
    }];
    let _error_observation = NonceObservation::StateNonceError;
    let groups = [Group {
        state: 1,
        rows: &rows,
    }];
    let request = Request {
        height: 10,
        new_records: 1,
        new_bytes: 199,
        max_records: 2,
        max_bytes: 999,
        groups: &groups,
    };
    let statuses = [
        (0, None),
        (2, Some(Error::StateNonce)),
        (3, Some(Error::RecordLimit)),
        (4, Some(Error::ByteLimit)),
        (u32::MAX as u64, Some(Error::InvalidFrame)),
        ((u32::MAX - 1) as u64, Some(Error::InsufficientOutput)),
        (1, Some(Error::NativeProtocol)),
        (5, Some(Error::NativeProtocol)),
        (12345, Some(Error::NativeProtocol)),
        #[cfg(trnm_tgc_direct_test_abi)]
        (1u64 << 32, Some(Error::NativeAbi(1))),
    ];
    let mut checked = 0;
    for (status, mapped) in statuses {
        for fault in 0..=4 {
            let mut destination = Decision {
                kept_records: 99,
                kept_bytes: 123,
                eviction_indices: vec![17, 23],
            };
            let before = destination.clone();
            unsafe {
                trnm_tgc_fault_config(status, fault);
            }
            let expected = if fault == 0 {
                mapped
            } else {
                Some(Error::NativeProtocol)
            };
            assert_eq!(
                decide_into(&request, &mut destination),
                expected.map_or(Ok(()), Err)
            );
            if expected.is_some() {
                assert_eq!(destination, before);
            } else {
                assert_eq!(
                    destination,
                    Decision {
                        kept_records: 1,
                        kept_bytes: 199,
                        eviction_indices: vec![],
                    }
                );
            }
            checked += 1;
        }
    }
    println!("PASS_RUST_TYPED_TERMINAL_GC_FAULTS cases={checked}");
}
