//! Typed readback of a retained PFT output and the original current paid Task.
//!
//! This optional profile does not change legacy Complete or payment rules. It
//! grants no target access, physical-cost attestation, execution or FinalUse.
use super::task_history::NativePftTaskHistoricalResultV1;
use crate::hash;
use serde_json::{json, Value};
use trnm_service_settlement::native_budget::task_operation_v2::NativeTaskOperationCheckpointV2;

pub const PROFILE: &str = "pon-native-pft-task-completion-binding-v1";
pub const OUTPUT_PROFILE: &str = "trnm.pft.retained-task-output.v1";

/// Identify the complete original computation observation, not just its vector.
/// The retained preimage binds task/operation, complete request, original Begin,
/// contract, journal prefix, model/input identities, shape and exact output bytes.
/// Computing this identity does not authenticate a target receipt or grant use.
pub fn native_pft_task_output_commitment_v1(result: &NativePftTaskHistoricalResultV1) -> [u8; 32] {
    hash(OUTPUT_PROFILE.as_bytes(), &[result.measurement_preimage()])
}

/// Constructed only by the concrete Node's checked current readback path.
///
/// There is no public constructor, serde/import path, or mutable accessor. The
/// observation is bounded in time across the original separate owners; copying
/// its exported JSON does not create this type or any current-use capability.
#[derive(Debug)]
pub struct NativePftTaskCompletionObservationV1 {
    pub(crate) result: Box<NativePftTaskHistoricalResultV1>,
    pub(crate) output_commitment: [u8; 32],
    pub(crate) result_head: [u8; 32],
    pub(crate) result_count: usize,
    pub(crate) native_head: [u8; 32],
    pub(crate) native_generation: u64,
    pub(crate) checkpoint: NativeTaskOperationCheckpointV2,
    pub(crate) consumer_epoch: u64,
    pub(crate) paid_task: Value,
}

impl NativePftTaskCompletionObservationV1 {
    pub fn result(&self) -> &NativePftTaskHistoricalResultV1 {
        &self.result
    }

    pub fn output_commitment(&self) -> [u8; 32] {
        self.output_commitment
    }

    pub fn observed_native_head(&self) -> [u8; 32] {
        self.native_head
    }

    pub fn observed_native_generation(&self) -> u64 {
        self.native_generation
    }

    pub fn journal_checkpoint(&self) -> &NativeTaskOperationCheckpointV2 {
        &self.checkpoint
    }

    /// Original V3 current-branch paid-Task observation, without promotion of
    /// its target, cost, customer, consumer-use or finality qualifications.
    pub fn current_paid_task(&self) -> &Value {
        &self.paid_task
    }

    /// Exported comparison data, never an authenticated import or authority.
    pub fn report(&self) -> Value {
        let binding = self.result.binding();
        json!({
            "schema": PROFILE,
            "scope": "CURRENT_PAID_NATIVE_TASK_PFT_OUTPUT_BINDING",
            "output_commitment_profile": OUTPUT_PROFILE,
            "claim": hex::encode(binding.claim),
            "task": hex::encode(binding.task),
            "operation": hex::encode(binding.operation),
            "request_commitment": hex::encode(self.result.request().commitments().request()),
            "output_commitment": hex::encode(self.output_commitment),
            "output_shape": self.result.shape(),
            "output_bytes": self.result.output_le_bytes().len(),
            "retained_result_head": hex::encode(self.result_head),
            "retained_result_count": self.result_count,
            "observed_native_head": hex::encode(self.native_head),
            "observed_native_generation": self.native_generation,
            "declared_consumer_epoch": self.consumer_epoch,
            "journal_checkpoint": {
                "network": hex::encode(self.checkpoint.configuration.network),
                "parameters": hex::encode(self.checkpoint.configuration.parameters),
                "genesis": hex::encode(self.checkpoint.configuration.genesis),
                "max_records": self.checkpoint.configuration.max_records,
                "sequence": self.checkpoint.sequence,
                "root": hex::encode(self.checkpoint.root),
            },
            "current_paid_task": self.paid_task,
            "retained_pft_output_bound_to_current_completion": true,
            "legacy_complete_requires_this_profile": false,
            "hepta_run_start_authenticated": false,
            "authenticated_target_receipt": false,
            "physical_costs_verified": false,
            "actual_consumer_use_verified": false,
            "atomic_external_final_use": false,
            "learning_improvement_bonus": false,
            "execution_authority": false,
            "authorizes_native_payment": false,
            "consensus_weight_eligible": false,
            "production_activation": false,
        })
    }
}
