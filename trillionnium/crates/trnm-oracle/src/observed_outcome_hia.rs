//! Decode the finite HIA observation result; error text stays with its Rust value.
use crate::{OracleError, OracleValidationObservation};

extern "C" {
    fn trnm_oracle_observed_outcome_v1(
        tag: u64,
        revision: u64,
        reserved0: u64,
        reserved1: u64,
    ) -> u64;
}

#[cfg(test)]
static NATIVE_CALLS: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);

fn call(tag: u64, revision: u64, reserved0: u64, reserved1: u64) -> u64 {
    #[cfg(test)]
    NATIVE_CALLS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    // Four scalar words, no pointers, memory, callbacks, or retained state.
    unsafe { trnm_oracle_observed_outcome_v1(tag, revision, reserved0, reserved1) }
}

fn error_tag(result: &Result<(), OracleError>) -> u64 {
    match result {
        Ok(()) => 0,
        Err(OracleError::EmptySourceId) => 1,
        Err(OracleError::NonCanonicalSourceId { .. }) => 2,
        Err(OracleError::EmptyFeedId) => 3,
        Err(OracleError::NonCanonicalFeedId { .. }) => 4,
        Err(OracleError::InvalidWindow { .. }) => 5,
        Err(OracleError::InvalidWindowTimestamp { .. }) => 6,
        Err(OracleError::DuplicateSources) => 7,
        Err(OracleError::NonCanonicalSourceOrdering { .. }) => 8,
        Err(OracleError::EmptySnapshotHash) => 9,
        Err(OracleError::NonCanonicalSnapshotHash { .. }) => 10,
        Err(OracleError::SnapshotHashMismatch { .. }) => 11,
        Err(OracleError::InvalidSnapshotHashFormat { .. }) => 12,
        Err(OracleError::InvalidPolicy(_)) => 13,
        Err(OracleError::InvalidSampleCount) => 14,
        Err(OracleError::FutureSnapshot { .. }) => 15,
        Err(OracleError::StaleSnapshot { .. }) => 16,
        Err(OracleError::InsufficientSources { .. }) => 17,
        Err(OracleError::DeviationExceeded { .. }) => 18,
        Err(OracleError::InconsistentSampleCount { .. }) => 19,
        Err(OracleError::UpdateRateExceeded { .. }) => 20,
    }
}

fn decode(
    word: u64,
    result: &Result<(), OracleError>,
) -> (OracleValidationObservation, Option<String>) {
    assert!(
        matches!(word, 8 | 257 | 514 | 772 | 1024 | 1026 | 1280),
        "invalid HIA Oracle observation result"
    );
    assert_eq!(
        word == 8,
        result.is_ok(),
        "HIA Oracle observation result disagrees with validation success"
    );
    let error = match word >> 8 {
        0 => None,
        1 => Some("stale".to_string()),
        2 => Some("quorum".to_string()),
        3 => Some("drift".to_string()),
        4 => Some(
            result
                .as_ref()
                .expect_err("HIA verbatim error requires an original error")
                .to_string(),
        ),
        5 => Some("rate".to_string()),
        _ => unreachable!("finite HIA observation output domain"),
    };
    (
        OracleValidationObservation {
            stale_reject_total: (word & 1) as u32,
            quorum_reject_total: ((word >> 1) & 1) as u32,
            drift_reject_total: ((word >> 2) & 1) as u32,
            accepted_total: ((word >> 3) & 1) as u32,
        },
        error,
    )
}

pub(super) fn classify(
    result: &Result<(), OracleError>,
) -> (OracleValidationObservation, Option<String>) {
    decode(call(error_tag(result), 1, 0, 0), result)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        canonical_source_cardinality, OraclePolicy, OracleSnapshot, OracleSourceId,
        OracleValidationMetrics, OracleValidationReport,
    };
    use std::sync::atomic::Ordering;

    include!("observed_outcome_reference_result.rs");
    include!("observed_outcome_reference_method.rs");

    fn counted(body: impl FnOnce()) {
        let before = NATIVE_CALLS.load(Ordering::Relaxed);
        body();
        let calls = NATIVE_CALLS.load(Ordering::Relaxed) - before;
        assert!(calls > 0);
        eprintln!("native_calls={calls}");
    }

    fn all_errors(text: &str, value: u64, policy: &'static str) -> Vec<OracleError> {
        let narrow = value as u32;
        vec![
            OracleError::EmptySourceId,
            OracleError::NonCanonicalSourceId {
                raw: text.to_string(),
                canonical: format!("canonical:{text}"),
            },
            OracleError::EmptyFeedId,
            OracleError::NonCanonicalFeedId {
                raw: text.to_string(),
                canonical: format!("canonical:{text}"),
            },
            OracleError::InvalidWindow {
                start_ms: value,
                end_ms: !value,
            },
            OracleError::InvalidWindowTimestamp {
                window_end_ms: value,
                snapshot_ts_ms: !value,
            },
            OracleError::DuplicateSources,
            OracleError::NonCanonicalSourceOrdering {
                previous: text.to_string(),
                current: format!("next:{text}"),
            },
            OracleError::EmptySnapshotHash,
            OracleError::NonCanonicalSnapshotHash {
                raw: text.to_string(),
                canonical: format!("canonical:{text}"),
            },
            OracleError::SnapshotHashMismatch {
                expected: text.to_string(),
                actual: format!("actual:{text}"),
            },
            OracleError::InvalidSnapshotHashFormat {
                raw: text.to_string(),
            },
            OracleError::InvalidPolicy(policy),
            OracleError::InvalidSampleCount,
            OracleError::FutureSnapshot {
                snapshot_ts_ms: value,
                now_ts_ms: !value,
            },
            OracleError::StaleSnapshot {
                snapshot_ts_ms: value,
                now_ts_ms: !value,
                max_staleness_ms: value.rotate_left(17),
            },
            OracleError::InsufficientSources {
                min_sources: narrow,
                actual_sources: !narrow,
                sample_count: narrow.rotate_left(7),
            },
            OracleError::DeviationExceeded {
                deviation_bps: narrow,
                max_deviation_bps: !narrow,
            },
            OracleError::InconsistentSampleCount {
                actual_sources: narrow,
                sample_count: !narrow,
            },
            OracleError::UpdateRateExceeded {
                sample_count: narrow,
                max_update_rate_per_window: !narrow,
            },
        ]
    }

    #[test]
    fn original_result_match_covers_every_current_error_variant() {
        counted(|| {
            let large = "x".repeat(4096);
            for text in ["", "raw\tUPPER\n", "Ωß🙂\0text", large.as_str()] {
                for value in [0, 1, u64::from(u32::MAX), 1u64 << 32, u64::MAX] {
                    for policy in ["", "min_sources must be > 0", "policy Ω\0payload"] {
                        assert_eq!(classify(&Ok(())), reference_result_classification(&Ok(())));
                        let errors = all_errors(text, value, policy);
                        assert_eq!(errors.len(), 20);
                        for (index, error) in errors.into_iter().enumerate() {
                            let result = Err(error);
                            assert_eq!(error_tag(&result), index as u64 + 1);
                            assert_eq!(classify(&result), reference_result_classification(&result));
                        }
                    }
                }
            }
        });
    }

    #[test]
    fn raw_abi_rejects_foreign_tags_versions_and_reserved_words() {
        counted(|| {
            for tag in 0..=255 {
                for revision in [0, 1, 2, u64::MAX] {
                    for (reserved0, reserved1) in [
                        (0, 0),
                        (1, 0),
                        (0, 1),
                        (u64::MAX, u64::MAX),
                        (1u64 << 63, 0),
                        (0, 1u64 << 32),
                    ] {
                        let word = call(tag, revision, reserved0, reserved1);
                        if tag <= 20 && revision == 1 && reserved0 == 0 && reserved1 == 0 {
                            let result = if tag == 0 {
                                Ok(())
                            } else {
                                Err(all_errors("payload", 17, "policy").remove(tag as usize - 1))
                            };
                            assert_eq!(
                                decode(word, &result),
                                reference_result_classification(&result)
                            );
                        } else {
                            assert_eq!(word, 100);
                        }
                    }
                }
            }
            for tag in [256, u64::from(u32::MAX), 1u64 << 32, 1u64 << 63, u64::MAX] {
                assert_eq!(call(tag, 1, 0, 0), 100);
            }
        });
    }

    #[test]
    fn original_report_order_payload_and_full_timestamp_width_are_retained() {
        counted(|| {
            let normal = OraclePolicy {
                min_sources: 2,
                max_staleness_ms: 100,
                max_deviation_bps: 100,
                max_update_rate_per_window: 3,
            };
            let mut policies = vec![normal.clone()];
            for field in 0..5 {
                let mut policy = normal.clone();
                match field {
                    0 => policy.min_sources = 0,
                    1 => policy.max_staleness_ms = 0,
                    2 => policy.max_deviation_bps = 10001,
                    3 => policy.max_update_rate_per_window = 0,
                    4 => policy.min_sources = 4,
                    _ => unreachable!(),
                }
                policies.push(policy);
            }
            for now in [
                0,
                1,
                99,
                100,
                101,
                u64::from(u32::MAX),
                1u64 << 32,
                u64::MAX,
            ] {
                for mutation in 0..21 {
                    let mut snapshot = OracleSnapshot {
                        feed_id: "btc/usd".to_string(),
                        value: 100,
                        sources: vec![OracleSourceId("alice".into()), OracleSourceId("bob".into())],
                        sample_count: 2,
                        median: Some(100),
                        mad: None,
                        window_start_ms: now.saturating_sub(1),
                        window_end_ms: now,
                        snapshot_ts_ms: now,
                        snapshot_hash: String::new(),
                    };
                    match mutation {
                        0 => (),
                        1 => snapshot.feed_id.clear(),
                        2 => snapshot.feed_id = " BTC/USD ".into(),
                        3 => snapshot.sources[0] = OracleSourceId("".into()),
                        4 => snapshot.sources[0] = OracleSourceId(" ALICE ".into()),
                        5 => snapshot.window_start_ms = u64::MAX,
                        6 => snapshot.snapshot_ts_ms = now.saturating_sub(2),
                        7 => snapshot.sources[1] = snapshot.sources[0].clone(),
                        8 => snapshot.sources.reverse(),
                        9..=12 => (),
                        13 => snapshot.sample_count = 0,
                        14 => snapshot.snapshot_ts_ms = now.saturating_add(1),
                        15 => {
                            snapshot.snapshot_ts_ms = 0;
                            snapshot.window_start_ms = 0;
                            snapshot.window_end_ms = 0;
                        }
                        16 => {
                            let _ = snapshot.sources.pop();
                        }
                        17 => snapshot.value = i128::MAX,
                        18 => snapshot.sample_count = 1,
                        19 => snapshot.sample_count = 4,
                        20 => {
                            snapshot.snapshot_ts_ms = u64::MAX;
                            snapshot.sources.clear();
                            snapshot.value = i128::MIN;
                            snapshot.sample_count = u32::MAX;
                        }
                        _ => unreachable!(),
                    }
                    snapshot.snapshot_hash = snapshot.compute_hash();
                    match mutation {
                        9 => snapshot.snapshot_hash.clear(),
                        10 => snapshot.snapshot_hash = format!(" {} ", snapshot.snapshot_hash),
                        11 => snapshot.snapshot_hash = "0".repeat(64),
                        12 => snapshot.snapshot_hash = "g".repeat(64),
                        _ => (),
                    }
                    for policy in &policies {
                        let before = NATIVE_CALLS.load(Ordering::Relaxed);
                        let actual = crate::validate_snapshot_observed(policy, &snapshot, now);
                        assert_eq!(NATIVE_CALLS.load(Ordering::Relaxed) - before, 1);
                        assert_eq!(
                            actual,
                            reference_validate_snapshot_observed(policy, &snapshot, now)
                        );
                    }
                }
            }
        });
    }

    #[test]
    fn adapter_rejects_foreign_outputs_without_falling_back() {
        counted(|| {
            assert_eq!(classify(&Ok(())).0.accepted_total, 1);
            for word in [0, 1, 2, 4, 100, 256, 512, 1025, 2048, u64::MAX] {
                assert!(std::panic::catch_unwind(|| decode(word, &Ok(()))).is_err());
            }
            assert!(
                std::panic::catch_unwind(|| decode(8, &Err(OracleError::EmptyFeedId))).is_err()
            );
            assert!(std::panic::catch_unwind(|| decode(257, &Ok(()))).is_err());
        });
    }
}
