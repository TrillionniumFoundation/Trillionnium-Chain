// The original complete report method is retained with only its local name changed.
fn reference_validate_snapshot_observed(
    policy: &OraclePolicy,
    snapshot: &OracleSnapshot,
    now_ts_ms: u64,
) -> OracleValidationReport {
    let mut observation = OracleValidationObservation {
        stale_reject_total: 0,
        quorum_reject_total: 0,
        drift_reject_total: 0,
        accepted_total: 0,
    };

    let result = policy.validate_snapshot(snapshot, now_ts_ms);
    let error = match &result {
        Ok(()) => {
            observation.accepted_total = 1;
            None
        }
        Err(OracleError::StaleSnapshot { .. })
        | Err(OracleError::FutureSnapshot { .. })
        | Err(OracleError::InvalidWindow { .. })
        | Err(OracleError::InvalidWindowTimestamp { .. }) => {
            observation.stale_reject_total = 1;
            Some("stale".to_string())
        }
        Err(OracleError::EmptyFeedId)
        | Err(OracleError::NonCanonicalFeedId { .. })
        | Err(OracleError::EmptySourceId)
        | Err(OracleError::NonCanonicalSourceId { .. })
        | Err(OracleError::InsufficientSources { .. })
        | Err(OracleError::InconsistentSampleCount { .. })
        | Err(OracleError::InvalidSampleCount)
        | Err(OracleError::DuplicateSources)
        | Err(OracleError::NonCanonicalSourceOrdering { .. })
        | Err(OracleError::EmptySnapshotHash)
        | Err(OracleError::NonCanonicalSnapshotHash { .. })
        | Err(OracleError::InvalidSnapshotHashFormat { .. }) => {
            observation.quorum_reject_total = 1;
            Some("quorum".to_string())
        }
        Err(err @ OracleError::SnapshotHashMismatch { .. }) => {
            observation.quorum_reject_total = 1;
            Some(err.to_string())
        }
        Err(OracleError::DeviationExceeded { .. }) => {
            observation.drift_reject_total = 1;
            Some("drift".to_string())
        }
        Err(OracleError::UpdateRateExceeded { .. }) => Some("rate".to_string()),
        Err(err) => Some(err.to_string()),
    };

    OracleValidationReport {
        ok: result.is_ok(),
        now_ts_ms,
        metrics: OracleValidationMetrics {
            oracle_stale_reject_total: observation.stale_reject_total,
            oracle_quorum_reject_total: observation.quorum_reject_total,
            oracle_drift_reject_total: observation.drift_reject_total,
            oracle_source_cardinality: canonical_source_cardinality(snapshot),
            accepted_total: observation.accepted_total,
            sample_count: 1,
        },
        observation,
        error,
    }
}
