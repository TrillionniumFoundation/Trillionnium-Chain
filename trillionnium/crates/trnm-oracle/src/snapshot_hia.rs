//! Typed Oracle snapshot guards selected only by the validated native profile.
#![deny(unsafe_op_in_unsafe_fn)]
use super::OracleError;

unsafe extern "C" {
    fn trnm_oracle_snapshot_guards_v1(operation: u64, a: u64, b: u64, c: u64) -> u64;
}

#[cfg(test)]
thread_local! {
    static CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

fn call(operation: u64, a: u64, b: u64, c: u64) -> u64 {
    #[cfg(test)]
    CALLS.with(|calls| calls.set(calls.get() + 1));
    // SAFETY: the exact source-bound scalar System V entry has no pointers,
    // imports or retained state, and all four argument words are initialized.
    unsafe { trnm_oracle_snapshot_guards_v1(operation, a, b, c) }
}

fn unexpected(operation: &str, status: u64) -> ! {
    panic!("native Oracle snapshot {operation} returned an out-of-contract status: {status}")
}

pub(super) fn window(start_ms: u64, end_ms: u64, snapshot_ts_ms: u64) -> Result<(), OracleError> {
    match call(0, start_ms, end_ms, snapshot_ts_ms) {
        0 => Ok(()),
        1 => Err(OracleError::InvalidWindow { start_ms, end_ms }),
        2 => Err(OracleError::InvalidWindowTimestamp {
            window_end_ms: end_ms,
            snapshot_ts_ms,
        }),
        status => unexpected("window", status),
    }
}

pub(super) fn freshness(
    snapshot_ts_ms: u64,
    now_ts_ms: u64,
    max_staleness_ms: u64,
) -> Result<(), OracleError> {
    match call(1, snapshot_ts_ms, now_ts_ms, max_staleness_ms) {
        0 => Ok(()),
        3 => Err(OracleError::FutureSnapshot {
            snapshot_ts_ms,
            now_ts_ms,
        }),
        4 => Err(OracleError::StaleSnapshot {
            snapshot_ts_ms,
            now_ts_ms,
            max_staleness_ms,
        }),
        status => unexpected("freshness", status),
    }
}

pub(super) fn sample_count(sample_count: u32, actual_sources: u32) -> Result<(), OracleError> {
    match call(2, u64::from(sample_count), u64::from(actual_sources), 0) {
        0 => Ok(()),
        5 => Err(OracleError::InvalidSampleCount),
        6 => Err(OracleError::InconsistentSampleCount {
            actual_sources,
            sample_count,
        }),
        status => unexpected("sample count", status),
    }
}

pub(super) fn quorum(
    min_sources: u32,
    actual_sources: usize,
    sample_count: u32,
) -> Result<(), OracleError> {
    match call(
        3,
        u64::from(min_sources),
        u64::try_from(actual_sources)
            .expect("Oracle source count exceeds the selected native width"),
        u64::from(sample_count),
    ) {
        0 => Ok(()),
        7 => Err(OracleError::InsufficientSources {
            min_sources,
            actual_sources: actual_sources as u32,
            sample_count,
        }),
        status => unexpected("quorum", status),
    }
}

pub(super) fn rate(sample_count: u32, max_update_rate_per_window: u32) -> Result<(), OracleError> {
    match call(
        4,
        u64::from(sample_count),
        u64::from(max_update_rate_per_window),
        0,
    ) {
        0 => Ok(()),
        8 => Err(OracleError::UpdateRateExceeded {
            sample_count,
            max_update_rate_per_window,
        }),
        status => unexpected("update rate", status),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{OraclePolicy, OracleSnapshot, OracleSourceId};

    fn calls() -> usize {
        CALLS.with(std::cell::Cell::get)
    }

    fn reset() {
        CALLS.with(|calls| calls.set(0));
    }

    fn valid() -> (OraclePolicy, OracleSnapshot) {
        let sources = vec![
            OracleSourceId::parse("source-a").unwrap(),
            OracleSourceId::parse("source-b").unwrap(),
        ];
        let snapshot =
            OracleSnapshot::new("price", 100, sources, 2, None, None, 10, 20, 30).unwrap();
        let policy = OraclePolicy {
            min_sources: 2,
            max_staleness_ms: 10,
            max_deviation_bps: 100,
            max_update_rate_per_window: 4,
        };
        (policy, snapshot)
    }

    #[test]
    fn typed_status_preserves_all_original_error_payloads() {
        assert!(matches!(
            window(2, 1, 0),
            Err(OracleError::InvalidWindow {
                start_ms: 2,
                end_ms: 1
            })
        ));
        assert!(matches!(
            window(0, 2, 1),
            Err(OracleError::InvalidWindowTimestamp {
                window_end_ms: 2,
                snapshot_ts_ms: 1
            })
        ));
        assert!(matches!(
            freshness(u64::MAX, 0, 0),
            Err(OracleError::FutureSnapshot {
                snapshot_ts_ms: u64::MAX,
                now_ts_ms: 0
            })
        ));
        assert!(matches!(
            freshness(0, u64::MAX, u64::MAX - 1),
            Err(OracleError::StaleSnapshot {
                snapshot_ts_ms: 0,
                now_ts_ms: u64::MAX,
                max_staleness_ms
            }) if max_staleness_ms == u64::MAX - 1
        ));
        assert!(matches!(
            sample_count(0, 1),
            Err(OracleError::InvalidSampleCount)
        ));
        assert!(matches!(
            sample_count(1, 2),
            Err(OracleError::InconsistentSampleCount {
                actual_sources: 2,
                sample_count: 1
            })
        ));
        assert!(matches!(
            quorum(2, 1, 2),
            Err(OracleError::InsufficientSources {
                min_sources: 2,
                actual_sources: 1,
                sample_count: 2
            })
        ));
        assert!(matches!(
            rate(3, 2),
            Err(OracleError::UpdateRateExceeded {
                sample_count: 3,
                max_update_rate_per_window: 2
            })
        ));
        assert!(window(u64::MAX, u64::MAX, u64::MAX).is_ok());
        assert!(freshness(0, u64::MAX, u64::MAX).is_ok());
        assert!(sample_count(u32::MAX, u32::MAX).is_ok());
        assert!(quorum(u32::MAX, usize::MAX, u32::MAX).is_ok());
        assert!(rate(u32::MAX, u32::MAX).is_ok());
    }

    #[test]
    fn ordinary_constructor_and_policy_reach_native_guards() {
        reset();
        let (policy, snapshot) = valid();
        assert_eq!(calls(), 2);
        reset();
        policy.validate_snapshot(&snapshot, 30).unwrap();
        assert_eq!(calls(), 5);
    }

    #[test]
    fn ordinary_error_order_stops_before_later_guards() {
        let (mut policy, snapshot) = valid();
        policy.min_sources = 0;
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::InvalidPolicy(_))
        ));
        assert_eq!(calls(), 0);

        let (policy, mut snapshot) = valid();
        snapshot.feed_id = "PRICE".into();
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::NonCanonicalFeedId { .. })
        ));
        assert_eq!(calls(), 0);

        let (policy, mut snapshot) = valid();
        snapshot.window_start_ms = 21;
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::InvalidWindow { .. })
        ));
        assert_eq!(calls(), 1);

        let (policy, mut snapshot) = valid();
        snapshot.sources[1] = snapshot.sources[0].clone();
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::DuplicateSources)
        ));
        assert_eq!(calls(), 1);

        let (policy, mut snapshot) = valid();
        snapshot.snapshot_hash = "0".repeat(64);
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::SnapshotHashMismatch { .. })
        ));
        assert_eq!(calls(), 1);

        let (policy, mut snapshot) = valid();
        snapshot.snapshot_ts_ms = 31;
        snapshot.snapshot_hash = snapshot.compute_hash();
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::FutureSnapshot { .. })
        ));
        assert_eq!(calls(), 2);

        let (policy, snapshot) = valid();
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 41),
            Err(OracleError::StaleSnapshot { .. })
        ));
        assert_eq!(calls(), 2);

        let (policy, mut snapshot) = valid();
        snapshot.sample_count = 0;
        snapshot.snapshot_hash = snapshot.compute_hash();
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::InvalidSampleCount)
        ));
        assert_eq!(calls(), 3);

        let (mut policy, snapshot) = valid();
        policy.min_sources = 3;
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::InsufficientSources { .. })
        ));
        assert_eq!(calls(), 4);

        let (policy, mut snapshot) = valid();
        snapshot.sample_count = 5;
        snapshot.snapshot_hash = snapshot.compute_hash();
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::UpdateRateExceeded { .. })
        ));
        assert_eq!(calls(), 5);

        let (policy, mut snapshot) = valid();
        snapshot.median = Some(1);
        snapshot.snapshot_hash = snapshot.compute_hash();
        reset();
        assert!(matches!(
            policy.validate_snapshot(&snapshot, 30),
            Err(OracleError::DeviationExceeded { .. })
        ));
        assert_eq!(calls(), 5);
    }

    #[test]
    fn quorum_keeps_full_source_width_and_foreign_words_are_rejected() {
        for bit in 32..64 {
            let sources = 1_u64 << bit;
            assert_eq!(call(3, 1, sources, 1), 0);
            assert_eq!(call(3, sources, 1, 1), 100);
            assert_eq!(call(3, 1, sources, sources), 100);
        }
        assert_eq!(call(2, 1, 1, 1), 100);
        assert_eq!(call(4, 1, 1, 1), 100);
        assert_eq!(call(u64::MAX, 0, 0, 0), 100);
    }
}
