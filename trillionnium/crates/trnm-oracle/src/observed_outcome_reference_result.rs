// The original result match is retained byte for byte for native differential tests.
fn reference_result_classification(
    result: &Result<(), OracleError>,
) -> (OracleValidationObservation, Option<String>) {
    let mut observation = OracleValidationObservation {
        stale_reject_total: 0,
        quorum_reject_total: 0,
        drift_reject_total: 0,
        accepted_total: 0,
    };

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
    (observation, error)
}
