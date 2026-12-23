//! Complete empirical candidate tables with a whole-table structural work check.
//! Entries remain detached estimates; no action is selected or authority granted.

use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::FrozenJointEntropicTargetV1;
use crate::JointEntropicError;
use crate::JointEntropicEstimateV1;
use crate::JointWorldModelV1;
use crate::WorkControlError;
use crate::WorkControlV1;
use crate::WorldModelError;
use crate::evaluate_joint_entropic_controlled_v1;
use crate::predict_joint_transition;

const MAX_ACTIONS: usize = 64;

/// Immutable, complete estimates in caller order for one model, state, and target.
/// The table digest binds the ordered output digests, not owner authentication.
#[derive(Clone, Debug, PartialEq)]
pub struct JointEntropicActionTableV1 {
    estimates: Vec<JointEntropicEstimateV1>,
    structural_work_units: u64,
    table_digest: Digest32,
    authority: AuthorityPosture,
}

impl JointEntropicActionTableV1 {
    #[must_use]
    pub fn estimates(&self) -> &[JointEntropicEstimateV1] {
        &self.estimates
    }

    #[must_use]
    pub fn structural_work_units(&self) -> u64 {
        self.structural_work_units
    }

    #[must_use]
    pub fn table_digest(&self) -> Digest32 {
        self.table_digest
    }

    #[must_use]
    pub fn authority(&self) -> AuthorityPosture {
        self.authority
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum JointActionTableError {
    EmptyActions,
    ActionLimit,
    DuplicateAction(String),
    Arithmetic,
    WorldModel(WorldModelError),
    Entropic(JointEntropicError),
    WorkControl(WorkControlError),
}

impl fmt::Display for JointActionTableError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for JointActionTableError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::WorldModel(error) => Some(error),
            Self::Entropic(error) => Some(error),
            Self::WorkControl(error) => Some(error),
            Self::EmptyActions
            | Self::ActionLimit
            | Self::DuplicateAction(_)
            | Self::Arithmetic => None,
        }
    }
}

impl From<WorkControlError> for JointActionTableError {
    fn from(error: WorkControlError) -> Self {
        Self::WorkControl(error)
    }
}

/// Evaluate 1..=64 unique supported actions, preserving order and returning no partial table.
/// Every successor needs a frozen continuation; any failure rejects the table.
/// Check 3 * sum(atom_count) structural units before any entropic evaluation.
/// The same control checks deadline/cancellation around every prediction and evaluation.
/// Structural units exclude cloning, provenance, and hashing costs; they are not MACs
/// or a latency bound. Checks are cooperative and do not accumulate across table calls.
pub fn evaluate_joint_action_table_controlled_v1(
    model: &JointWorldModelV1,
    state: &StableId,
    actions: &[StableId],
    target: &FrozenJointEntropicTargetV1,
    control: &WorkControlV1,
) -> Result<JointEntropicActionTableV1, JointActionTableError> {
    control.checkpoint(0)?;
    if actions.is_empty() {
        return Err(JointActionTableError::EmptyActions);
    }
    if actions.len() > MAX_ACTIONS {
        return Err(JointActionTableError::ActionLimit);
    }
    let mut unique_actions = BTreeSet::new();
    for action in actions {
        if !unique_actions.insert(action) {
            return Err(JointActionTableError::DuplicateAction(action.to_string()));
        }
    }

    let mut structural_work_units = 0_u64;
    for action in actions {
        control.checkpoint(0)?;
        let prediction = predict_joint_transition(model, state, action)
            .map_err(JointActionTableError::WorldModel)?;
        let atom_count =
            u64::try_from(prediction.atoms.len()).map_err(|_| JointActionTableError::Arithmetic)?;
        structural_work_units = atom_count
            .checked_mul(3)
            .and_then(|action_work| structural_work_units.checked_add(action_work))
            .ok_or(JointActionTableError::Arithmetic)?;
        control.checkpoint(0)?;
    }
    control.checkpoint(structural_work_units)?;

    let mut estimates = Vec::with_capacity(actions.len());
    let mut bytes = b"hepta.bellman-operator.joint-entropic-action-table.v1".to_vec();
    bytes.extend_from_slice(&(actions.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&structural_work_units.to_be_bytes());
    for action in actions {
        control.checkpoint(structural_work_units)?;
        let estimate = evaluate_joint_entropic_controlled_v1(model, state, action, target, control)
            .map_err(JointActionTableError::Entropic)?;
        control.checkpoint(structural_work_units)?;
        bytes.extend_from_slice(estimate.output_digest.as_array());
        estimates.push(estimate);
    }
    let table_digest = Digest32::of_bytes(&bytes);
    control.checkpoint(structural_work_units)?;
    Ok(JointEntropicActionTableV1 {
        estimates,
        structural_work_units,
        table_digest,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "joint_action_table_tests.rs"]
mod tests;
