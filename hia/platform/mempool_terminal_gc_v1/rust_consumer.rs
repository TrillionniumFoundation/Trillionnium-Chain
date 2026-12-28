#[path = "bridge.rs"]
mod bridge;
use bridge::{decide, decide_into, Decision, Error, Group, NonceObservation, Request, Row};

#[test]
fn typed_order_and_failure_preserve_destination() {
    let a = [Row {
        raw_bytes: 199,
        expiry: 10,
        nonce: u64::MAX,
        state_nonce: NonceObservation::Value(u64::MAX),
    }];
    let b = [Row {
        raw_bytes: 201,
        expiry: 10,
        nonce: 1 << 63,
        state_nonce: NonceObservation::Value((1 << 63) - 1),
    }];
    let groups = [Group { state: 1, rows: &a }, Group { state: 2, rows: &b }];
    let request = Request {
        height: 10,
        new_records: 1,
        new_bytes: 300,
        max_records: 2,
        max_bytes: 600,
        groups: &groups,
    };
    assert_eq!(
        decide(&request),
        Ok(Decision {
            kept_records: 1,
            kept_bytes: 201,
            eviction_indices: vec![0]
        })
    );
    let bad = [Row {
        state_nonce: NonceObservation::StateNonceError,
        ..a[0]
    }];
    let bad_groups = [
        Group {
            state: 1,
            rows: &bad,
        },
        groups[1],
    ];
    let bad_request = Request {
        groups: &bad_groups,
        ..request
    };
    let mut destination = Decision {
        kept_records: 99,
        kept_bytes: 123,
        eviction_indices: vec![17, 23],
    };
    let before = destination.clone();
    assert_eq!(
        decide_into(&bad_request, &mut destination),
        Err(Error::StateNonce)
    );
    assert_eq!(destination, before);
    assert_eq!(
        decide(&Request {
            height: 11,
            ..bad_request
        }),
        Ok(Decision {
            kept_records: 1,
            kept_bytes: 201,
            eviction_indices: vec![0]
        })
    );
}

#[test]
fn full_ordered_output_and_invalid_encoder() {
    let row = [Row {
        raw_bytes: 1,
        expiry: 1,
        nonce: 0,
        state_nonce: NonceObservation::StateNonceError,
    }];
    let groups = vec![
        Group {
            state: 2,
            rows: &row
        };
        256
    ];
    let request = Request {
        height: 2,
        new_records: 16,
        new_bytes: 32768,
        max_records: 256,
        max_bytes: 32768,
        groups: &groups,
    };
    let answer = decide(&request).unwrap();
    assert_eq!(
        answer,
        Decision {
            kept_records: 0,
            kept_bytes: 0,
            eviction_indices: (0..256).collect()
        }
    );
    let invalid = vec![
        Group {
            state: 2,
            rows: &row
        };
        257
    ];
    assert_eq!(
        decide(&Request {
            groups: &invalid,
            ..request
        }),
        Err(Error::InvalidFrame)
    );
}
