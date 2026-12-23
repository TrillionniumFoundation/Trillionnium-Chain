//! Dataset-bound operator admission.
//!
//! The compatibility APIs accept caller-supplied dataset digests. New
//! qualification code should first bind the exact training rows to a
//! self-verifying `DatasetSnapshotReceiptV3`, then fit only the resulting
//! opaque verified input.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_learning_ledger::DatasetReceiptError;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::verify_dataset_snapshot_receipt_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::JointWorldModelV1;
use crate::StrictLearnedOperatorError;
use crate::TabularOperatorArtifactV1;
use crate::TabularOperatorPlanV1;
use crate::TabularWorldModelV1;
use crate::WorldModelError;
use crate::WorldModelSampleV1;
use crate::fit_joint_transition_model;
use crate::fit_tabular_operator_strict_v2;
use crate::fit_transition_model;

/// Opaque proof that a tabular plan names the exact frozen dataset and exact
/// source-record evidence admitted by `learning.ledger`; every training row
/// must name one record in that frozen set.
#[derive(Clone, Debug)]
pub struct VerifiedTabularOperatorPlanV2 {
    plan: TabularOperatorPlanV1,
}

/// Opaque proof that world-model rows are exactly the frozen dataset rows.
#[derive(Clone, Debug)]
pub struct VerifiedWorldModelDatasetV2 {
    model_id: StableId,
    dataset_digest: Digest32,
    samples: Vec<WorldModelSampleV1>,
}

pub fn verify_tabular_operator_plan_v2(
    plan: TabularOperatorPlanV1,
    receipt: &DatasetSnapshotReceiptV3,
    now: u64,
) -> Result<VerifiedTabularOperatorPlanV2, OperatorDatasetBindingError> {
    if plan.samples.is_empty() || plan.samples.len() > crate::learned::MAX_COMPATIBILITY_SAMPLES {
        return Err(OperatorDatasetBindingError::Learned(
            crate::LearnedOperatorError::SampleLimit.into(),
        ));
    }
    verify_dataset_snapshot_receipt_v3(receipt, now)?;
    if plan.dataset_digest != receipt.snapshot.dataset_digest {
        return Err(OperatorDatasetBindingError::DatasetDigestMismatch);
    }
    if plan.objective_digest != receipt.snapshot.objective_digest {
        return Err(OperatorDatasetBindingError::ObjectiveDigestMismatch);
    }
    verify_evidence_membership(
        &receipt.snapshot.source_record_digests,
        plan.samples.iter().map(|sample| sample.evidence_digest),
    )?;
    Ok(VerifiedTabularOperatorPlanV2 { plan })
}

pub fn fit_tabular_operator_verified_v2(
    verified: VerifiedTabularOperatorPlanV2,
) -> Result<TabularOperatorArtifactV1, OperatorDatasetBindingError> {
    fit_tabular_operator_strict_v2(verified.plan).map_err(OperatorDatasetBindingError::Learned)
}

pub fn verify_world_model_dataset_v2(
    model_id: StableId,
    samples: Vec<WorldModelSampleV1>,
    receipt: &DatasetSnapshotReceiptV3,
    now: u64,
) -> Result<VerifiedWorldModelDatasetV2, OperatorDatasetBindingError> {
    if samples.is_empty() {
        return Err(OperatorDatasetBindingError::WorldModel(
            WorldModelError::EmptyDataset,
        ));
    }
    if samples.len() > crate::world_model::MAX_COMPATIBILITY_SAMPLES {
        return Err(OperatorDatasetBindingError::WorldModel(
            WorldModelError::SampleLimit,
        ));
    }
    verify_dataset_snapshot_receipt_v3(receipt, now)?;
    verify_evidence_membership(
        &receipt.snapshot.source_record_digests,
        samples.iter().map(|sample| sample.evidence_digest),
    )?;
    Ok(VerifiedWorldModelDatasetV2 {
        model_id,
        dataset_digest: receipt.snapshot.dataset_digest,
        samples,
    })
}

pub fn fit_transition_model_verified_v2(
    verified: VerifiedWorldModelDatasetV2,
) -> Result<TabularWorldModelV1, OperatorDatasetBindingError> {
    fit_transition_model(verified.model_id, verified.dataset_digest, verified.samples)
        .map_err(OperatorDatasetBindingError::WorldModel)
}

/// Fit a paired law using the existing frozen evidence-membership admission.
/// Membership does not independently authenticate caller-supplied outcome values.
pub fn fit_joint_transition_model_verified_v1(
    verified: VerifiedWorldModelDatasetV2,
) -> Result<JointWorldModelV1, OperatorDatasetBindingError> {
    fit_joint_transition_model(verified.model_id, verified.dataset_digest, verified.samples)
        .map_err(OperatorDatasetBindingError::WorldModel)
}

fn verify_evidence_membership(
    frozen_records: &[Digest32],
    actual: impl ExactSizeIterator<Item = Digest32>,
) -> Result<(), OperatorDatasetBindingError> {
    if actual.len() != frozen_records.len() {
        return Err(OperatorDatasetBindingError::EvidenceSetMismatch);
    }
    let mut seen = std::collections::BTreeSet::new();
    for digest in actual {
        if frozen_records.binary_search(&digest).is_err() || !seen.insert(digest) {
            return Err(OperatorDatasetBindingError::EvidenceSetMismatch);
        }
    }
    Ok(())
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum OperatorDatasetBindingError {
    DatasetReceipt(DatasetReceiptError),
    DatasetDigestMismatch,
    ObjectiveDigestMismatch,
    EvidenceSetMismatch,
    Learned(StrictLearnedOperatorError),
    WorldModel(WorldModelError),
}

impl fmt::Display for OperatorDatasetBindingError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for OperatorDatasetBindingError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::DatasetReceipt(error) => Some(error),
            Self::Learned(error) => Some(error),
            Self::WorldModel(error) => Some(error),
            Self::DatasetDigestMismatch
            | Self::ObjectiveDigestMismatch
            | Self::EvidenceSetMismatch => None,
        }
    }
}

impl From<DatasetReceiptError> for OperatorDatasetBindingError {
    fn from(value: DatasetReceiptError) -> Self {
        Self::DatasetReceipt(value)
    }
}

#[cfg(test)]
#[path = "dataset_bound_tests.rs"]
mod tests;
