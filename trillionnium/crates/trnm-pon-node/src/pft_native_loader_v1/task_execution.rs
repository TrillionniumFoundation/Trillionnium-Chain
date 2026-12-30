//! Prior PFT invocation bytes and opaque local task observations.
//! These values do not authorize a caller, attest a host, or create payment rights.
use super::PftNativeExpectationsV1;
use crate::pft_readout_f64_v1 as core;
use crate::pft_selected_readout_v1::PftSelectedReadoutV1;
use crate::{ensure, Result};
use sha2::{Digest, Sha256};
use trnm_data_availability::cell::{CellExecutionBoundaryV1, CellVersionCommitmentV1};
use trnm_protocol::funded_service_task_v1::FundedServiceContractV1;
use trnm_service_settlement::native_budget::task_operation_v2::{
    NativeTaskOperationBindingV2, NativeTaskOperationCheckpointV2,
};
use trnm_service_settlement::native_budget::{NativeBudgetAnchorV1, NativeBudgetReplayV1};

pub const PROFILE: &str = "pon-native-pft-task-execution-dev-v1";
pub const MAX_REQUEST_PREIMAGE_BYTES: usize = 2048;
pub const MAX_OBSERVATION_PREIMAGE_BYTES: usize = 96 * 1024;
const REQUEST_DOMAIN: &[u8] = b"trnm.pft.native-task-invocation.v1\0";

/// Exact invocation comparisons to be committed by the existing TSC1 task.
/// Constructing this value grants nothing. The concrete Node must compare it
/// with its actual native task before consuming that task's original begin gate.
#[derive(Clone, Debug)]
pub struct NativePftTaskRequestV1 {
    version: CellVersionCommitmentV1,
    execution: CellExecutionBoundaryV1,
    expected: PftNativeExpectationsV1,
    preimage: Vec<u8>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NativePftTaskCommitmentsV1 {
    request: [u8; 32],
    model: [u8; 32],
    input: [u8; 32],
    output_spec: [u8; 32],
    qualified_work: [u8; 32],
    evaluation_protocol: [u8; 32],
}

fn tagged(domain: &[u8], value: &[u8]) -> [u8; 32] {
    let mut digest = Sha256::new();
    digest.update(REQUEST_DOMAIN);
    digest.update((domain.len() as u32).to_le_bytes());
    digest.update(domain);
    digest.update((value.len() as u32).to_le_bytes());
    digest.update(value);
    digest.finalize().into()
}

impl NativePftTaskRequestV1 {
    pub fn new(
        version: CellVersionCommitmentV1,
        execution: CellExecutionBoundaryV1,
        expected: PftNativeExpectationsV1,
    ) -> Result<Self> {
        let model = &expected.model;
        let input = &expected.input;
        let execution_pins = [
            execution.network,
            execution.consensus,
            execution.fees,
            execution.root_authority,
            execution.node_software,
            execution.protocol_configuration,
        ];
        ensure(
            version != [0; 64]
                && !execution_pins.contains(&[0; 32])
                && expected.profile == super::PROFILE
                && model.schema == core::MODEL_SCHEMA
                && model.family == core::FAMILY
                && model.numeric_profile == core::PROFILE
                && input.schema == core::INPUT_SCHEMA,
            "PFT_TASK_REQUEST_PROFILE",
        )?;
        ensure(
            (1..=1024).contains(&model.dimension)
                && (1..=32).contains(&model.outputs)
                && (1..=256).contains(&input.rows)
                && input.dimension == model.dimension
                && input.candidate_sha256 == model.candidate_sha256
                && input.weight_sha256 == model.weight_sha256
                && input.contract_sha256 == model.contract_sha256
                && input.feature_program_sha256 == model.feature_program_sha256
                && input.normalization_sha256 == model.normalization_sha256
                && input.time_semantics_sha256 == model.time_semantics_sha256,
            "PFT_TASK_REQUEST_SHAPE",
        )?;
        let model_pins = [
            model.candidate_sha256,
            model.contract_sha256,
            model.head,
            model.weight_sha256,
            model.feature_program_sha256,
            model.normalization_sha256,
            model.time_semantics_sha256,
        ];
        let input_pins = [
            input.candidate_sha256,
            input.weight_sha256,
            input.contract_sha256,
            input.feature_program_sha256,
            input.normalization_sha256,
            input.time_semantics_sha256,
            input.request_id,
            input.source_sha256,
            input.row_ids_sha256,
            input.feature_packet_sha256,
        ];
        let other_pins = [
            expected.parent_model_sha256,
            expected.objective_sha256,
            expected.feature_binary_sha256,
        ];
        ensure(
            !model_pins.contains(&[0; 32])
                && !input_pins.contains(&[0; 32])
                && !other_pins.contains(&[0; 32]),
            "PFT_TASK_REQUEST_PIN",
        )?;
        let mut preimage = REQUEST_DOMAIN.to_vec();
        for label in [
            PROFILE,
            super::PROFILE,
            core::MODEL_SCHEMA,
            core::INPUT_SCHEMA,
            core::FAMILY,
            core::PROFILE,
        ] {
            preimage.extend_from_slice(&(label.len() as u32).to_le_bytes());
            preimage.extend_from_slice(label.as_bytes());
        }
        preimage.extend_from_slice(&version);
        for pin in execution_pins
            .into_iter()
            .chain(model_pins)
            .chain(input_pins)
            .chain(other_pins)
        {
            preimage.extend_from_slice(&pin);
        }
        for number in [model.dimension, model.outputs, input.rows, input.dimension] {
            preimage.extend_from_slice(&number.to_le_bytes());
        }
        ensure(
            preimage.len() <= MAX_REQUEST_PREIMAGE_BYTES,
            "PFT_TASK_REQUEST_CAPACITY",
        )?;
        Ok(Self {
            version,
            execution,
            expected,
            preimage,
        })
    }

    /// Bounded canonical invocation bytes for the existing CAS to retain.
    /// They bind comparisons, not provenance, availability or authority.
    pub fn preimage(&self) -> &[u8] {
        &self.preimage
    }
    pub fn version(&self) -> CellVersionCommitmentV1 {
        self.version
    }
    pub fn execution(&self) -> &CellExecutionBoundaryV1 {
        &self.execution
    }
    pub fn expectations(&self) -> &PftNativeExpectationsV1 {
        &self.expected
    }

    pub fn commitments(&self) -> NativePftTaskCommitmentsV1 {
        let mut shape = Vec::with_capacity(8);
        shape.extend_from_slice(&self.expected.input.rows.to_le_bytes());
        shape.extend_from_slice(&self.expected.model.outputs.to_le_bytes());
        NativePftTaskCommitmentsV1 {
            request: tagged(b"request", &self.preimage),
            model: tagged(b"complete-tcv1", &self.version),
            input: self.expected.input.feature_packet_sha256,
            output_spec: tagged(b"binary64-output-shape", &shape),
            // This required TSC1 field explicitly identifies a no-PoW profile.
            qualified_work: tagged(b"qualified-work-field", b"no-consensus-work"),
            evaluation_protocol: tagged(b"evaluation-protocol", PROFILE.as_bytes()),
        }
    }
}

impl NativePftTaskCommitmentsV1 {
    pub fn request(&self) -> [u8; 32] {
        self.request
    }
    pub fn model(&self) -> [u8; 32] {
        self.model
    }
    pub fn input(&self) -> [u8; 32] {
        self.input
    }
    pub fn output_spec(&self) -> [u8; 32] {
        self.output_spec
    }
    pub fn qualified_work(&self) -> [u8; 32] {
        self.qualified_work
    }
    pub fn evaluation_protocol(&self) -> [u8; 32] {
        self.evaluation_protocol
    }
}

/// An original begin replay never dispatches this PFT calculation again.
/// A computed value is an in-memory observation, not durable completion.
pub enum NativePftTaskOutcomeV1 {
    NoDispatch(NativeBudgetReplayV1),
    Computed(Box<NativePftTaskReadoutV1>),
}

/// Constructed only by the concrete Node's task-to-compute path.
/// No serde/import constructor, public fields or Clone implementation exists.
/// This is not a portable M12 ConsumptionReceipt or a target access capability.
pub struct NativePftTaskReadoutV1 {
    pub(crate) binding: NativeTaskOperationBindingV2,
    pub(crate) contract: FundedServiceContractV1,
    pub(crate) payer: [u8; 32],
    pub(crate) begin: NativeBudgetAnchorV1,
    pub(crate) checkpoint: NativeTaskOperationCheckpointV2,
    pub(crate) request: NativePftTaskRequestV1,
    pub(crate) readout: PftSelectedReadoutV1,
    pub(crate) preimage: Vec<u8>,
}

impl NativePftTaskReadoutV1 {
    pub fn binding(&self) -> &NativeTaskOperationBindingV2 {
        &self.binding
    }
    pub fn contract(&self) -> &FundedServiceContractV1 {
        &self.contract
    }
    pub fn payer(&self) -> [u8; 32] {
        self.payer
    }
    pub fn original_begin(&self) -> NativeBudgetAnchorV1 {
        self.begin
    }
    pub fn journal_checkpoint(&self) -> &NativeTaskOperationCheckpointV2 {
        &self.checkpoint
    }
    pub fn request(&self) -> &NativePftTaskRequestV1 {
        &self.request
    }
    pub fn readout(&self) -> &PftSelectedReadoutV1 {
        &self.readout
    }
    /// Complete bounded content for cold review through the existing CAS.
    /// Retaining or hashing it does not establish distributed availability.
    pub fn measurement_preimage(&self) -> &[u8] {
        &self.preimage
    }
}
