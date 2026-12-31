//! Typed access to the source-bound HIA signed 128-bit deviation operations.
#![deny(unsafe_op_in_unsafe_fn)]
use super::MAX_DEVIATION_BPS_CAP;

unsafe extern "C" {
    fn trnm_oracle_deviation_v1(operation: u64, a: u64, b: u64, c: u64, d: u64) -> u64;
}

#[cfg(test)]
thread_local! {
    static CALLS: std::cell::Cell<[usize; 2]> = const { std::cell::Cell::new([0, 0]) };
}

fn call(operation: u64, a: u64, b: u64, c: u64, d: u64) -> u64 {
    #[cfg(test)]
    if operation < 2 {
        CALLS.with(|calls| {
            let mut counts = calls.get();
            counts[operation as usize] += 1;
            calls.set(counts);
        });
    }
    // SAFETY: the pinned System V entry accepts five initialized scalar words.
    // It has no pointers, imports or retained state.
    unsafe { trnm_oracle_deviation_v1(operation, a, b, c, d) }
}

fn decode_deviation(value: u64) -> u32 {
    if value <= u64::from(MAX_DEVIATION_BPS_CAP) {
        value as u32
    } else {
        panic!("native Oracle deviation returned an out-of-contract value: {value}")
    }
}

fn decode_boundary(value: u64) -> bool {
    match value {
        0 => false,
        1 => true,
        _ => panic!("native Oracle deviation boundary returned an out-of-contract value: {value}"),
    }
}

pub(super) fn deviation_bps(value: i128, baseline: i128) -> u32 {
    let value = value as u128;
    let baseline = baseline as u128;
    decode_deviation(call(
        0,
        value as u64,
        (value >> 64) as u64,
        baseline as u64,
        (baseline >> 64) as u64,
    ))
}

pub(super) fn deviation_reaches_boundary(deviation: u32, maximum: u32) -> bool {
    decode_boundary(call(1, u64::from(deviation), u64::from(maximum), 0, 0))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        validate_snapshot_observed, OracleError, OraclePolicy, OracleSnapshot, OracleSourceId,
    };

    fn calls() -> [usize; 2] {
        CALLS.with(std::cell::Cell::get)
    }

    fn reset() {
        CALLS.with(|calls| calls.set([0, 0]));
    }

    fn valid() -> (OraclePolicy, OracleSnapshot) {
        let sources = vec![
            OracleSourceId::parse("source-a").unwrap(),
            OracleSourceId::parse("source-b").unwrap(),
        ];
        let snapshot =
            OracleSnapshot::new("price", 100, sources, 2, Some(100), None, 10, 20, 30).unwrap();
        let policy = OraclePolicy {
            min_sources: 2,
            max_staleness_ms: 10,
            max_deviation_bps: 100,
            max_update_rate_per_window: 4,
        };
        (policy, snapshot)
    }

    #[test]
    fn typed_halves_preserve_signed_extremes_and_saturation_order() {
        for (value, baseline, expected) in [
            (i128::MIN, i128::MAX, 2),
            (i128::MAX, i128::MIN, 1),
            (i128::MIN, i128::MIN, 0),
            (i128::MAX, i128::MAX, 0),
            (0, 0, 0),
            (1, 0, 10000),
            (-1, 0, 10000),
            (101, 100, 100),
            (-101, -100, 100),
            (10001, 10000, 1),
        ] {
            assert_eq!(deviation_bps(value, baseline), expected);
        }
        for (deviation, maximum, expected) in [
            (0, 0, false),
            (1, 0, true),
            (99, 100, false),
            (100, 100, true),
            (101, 100, true),
            (u32::MAX, u32::MAX, true),
        ] {
            assert_eq!(deviation_reaches_boundary(deviation, maximum), expected);
        }
    }

    #[test]
    fn ordinary_snapshot_and_observation_reach_both_native_operations() {
        let (policy, snapshot) = valid();
        reset();
        policy.validate_snapshot(&snapshot, 30).unwrap();
        assert_eq!(calls(), [1, 1]);
        let report = validate_snapshot_observed(&policy, &snapshot, 30);
        assert!(report.ok);
        assert_eq!(report.observation.accepted_total, 1);
        assert_eq!(report.observation.drift_reject_total, 0);
        assert_eq!(calls(), [2, 2]);
    }

    #[test]
    fn original_error_order_and_inclusive_positive_boundary_are_preserved() {
        let (mut policy, snapshot) = valid();
        policy.min_sources = 0;
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::InvalidPolicy(_))
        ));
        assert_eq!(calls(), [0, 0]);

        let (policy, mut snapshot) = valid();
        snapshot.snapshot_hash = "0".repeat(64);
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::SnapshotHashMismatch { .. })
        ));
        assert_eq!(calls(), [0, 0]);

        let (policy, snapshot) = valid();
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 41),
            Err(OracleError::StaleSnapshot { .. })
        ));
        assert_eq!(calls(), [0, 0]);

        let (policy, mut snapshot) = valid();
        snapshot.value = 101;
        snapshot.snapshot_hash = snapshot.compute_hash();
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::DeviationExceeded {
                deviation_bps: 100,
                max_deviation_bps: 100
            })
        ));
        assert_eq!(calls(), [1, 1]);

        let (mut policy, snapshot) = valid();
        policy.max_deviation_bps = 0;
        reset();
        policy.validate_snapshot(&snapshot, 30).unwrap();
        assert_eq!(calls(), [1, 1]);
    }

    #[test]
    fn foreign_words_and_out_of_contract_native_outputs_are_rejected() {
        for word in [u64::from(u32::MAX) + 1, 1u64 << 63, u64::MAX] {
            assert_eq!(call(1, word, 0, 0, 0), 100000);
            assert_eq!(call(1, 0, word, 0, 0), 100000);
        }
        for word in [1, 1u64 << 32, u64::MAX] {
            assert_eq!(call(1, 0, 0, word, 0), 100000);
            assert_eq!(call(1, 0, 0, 0, word), 100000);
        }
        assert_eq!(call(2, 0, 0, 0, 0), 100000);
        for value in [10001, 100000, u64::MAX] {
            assert!(std::panic::catch_unwind(|| decode_deviation(value)).is_err());
        }
        for value in [2, 100000, u64::MAX] {
            assert!(std::panic::catch_unwind(|| decode_boundary(value)).is_err());
        }
    }
}
