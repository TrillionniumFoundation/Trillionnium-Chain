//! Historical PFT data retained by the concrete Node owner.
//!
//! These types never reconstruct a current selected readout, execution grant,
//! cost record, completion, delivery or payment capability.
use super::task_execution::NativePftTaskRequestV1;
use trnm_protocol::funded_service_task_v1::FundedServiceContractV1;
use trnm_service_settlement::native_budget::task_operation_v2::{
    NativeTaskOperationBindingV2, NativeTaskOperationCheckpointV2,
};
use trnm_service_settlement::native_budget::{NativeBudgetAnchorV1, NativeBudgetReplayV1};

/// Checked historical bytes. Clone copies data, never a current-use permission.
/// There is no public constructor or serde/import path to an execution token.
#[derive(Clone, Debug)]
pub struct NativePftTaskHistoricalResultV1 {
    pub(crate) binding: NativeTaskOperationBindingV2,
    pub(crate) contract: FundedServiceContractV1,
    pub(crate) payer: [u8; 32],
    pub(crate) begin: NativeBudgetAnchorV1,
    pub(crate) checkpoint: NativeTaskOperationCheckpointV2,
    pub(crate) request: NativePftTaskRequestV1,
    pub(crate) selection_revision: u64,
    pub(crate) model_generation: u64,
    pub(crate) shape: [u32; 2],
    pub(crate) output: Vec<u8>,
    pub(crate) preimage: Vec<u8>,
}

impl NativePftTaskHistoricalResultV1 {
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
    /// The retained original journal prefix; this is not a new current grant.
    pub fn journal_checkpoint(&self) -> &NativeTaskOperationCheckpointV2 {
        &self.checkpoint
    }
    pub fn request(&self) -> &NativePftTaskRequestV1 {
        &self.request
    }
    pub fn selection_revision(&self) -> u64 {
        self.selection_revision
    }
    pub fn model_generation(&self) -> u64 {
        self.model_generation
    }
    pub fn shape(&self) -> [u32; 2] {
        self.shape
    }
    pub fn output_le_bytes(&self) -> &[u8] {
        &self.output
    }
    /// Existing observation bytes, unchanged. Retention is local to this owner.
    pub fn measurement_preimage(&self) -> &[u8] {
        &self.preimage
    }
}

/// One audited Node read snapshot. The journal is a separate owner: any stored
/// prefix is independently checked, never advertised as a cross-store atomic view.
#[derive(Debug)]
pub struct NativePftTaskResultViewV1 {
    pub(crate) record_count: usize,
    pub(crate) result_head: Option<[u8; 32]>,
    pub(crate) native_head: [u8; 32],
    pub(crate) native_generation: u64,
    pub(crate) result: Option<Box<NativePftTaskHistoricalResultV1>>,
}

impl NativePftTaskResultViewV1 {
    pub fn record_count(&self) -> usize {
        self.record_count
    }
    pub fn result_head(&self) -> Option<[u8; 32]> {
        self.result_head
    }
    pub fn observed_native_head(&self) -> [u8; 32] {
        self.native_head
    }
    pub fn observed_native_generation(&self) -> u64 {
        self.native_generation
    }
    /// None means this audited snapshot retains no result for the requested
    /// claim. It never proves that computation or a result commit did not occur.
    pub fn result(&self) -> Option<&NativePftTaskHistoricalResultV1> {
        self.result.as_deref()
    }
    pub fn into_result(self) -> Option<Box<NativePftTaskHistoricalResultV1>> {
        self.result
    }
}

/// Only Stored follows the original New/compute path in this call. Recovered is
/// historical readback; neither variant is an original task completion.
#[derive(Debug)]
pub enum NativePftRecordedTaskOutcomeV1 {
    NoDispatch(NativeBudgetReplayV1),
    Stored(Box<NativePftTaskHistoricalResultV1>),
    Recovered(Box<NativePftTaskHistoricalResultV1>),
}
