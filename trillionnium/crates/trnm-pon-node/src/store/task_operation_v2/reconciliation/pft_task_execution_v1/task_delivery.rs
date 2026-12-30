//! Delivery of an original live PFT computation to an explicit artifact target.
use super::*;
use trnm_service_settlement::native_budget::task_artifact_target_v1::{
    NativeTaskArtifactReceiptV1, NativeTaskArtifactTargetV1,
};
mod intents;

impl Node {
    /// Retain the original numeric result, then deliver its exact canonical
    /// observation bytes to one concrete local target. The original Node durably
    /// pins that target configuration before acceptance; a different target ID
    /// cannot receive the same operation through this API. Only the original opaque
    /// Computed value is accepted; historical Stored/Recovered data has no entry.
    ///
    /// Target acceptance is an independently committed local effect. If the
    /// response is lost, query that same target; do not redispatch calculation.
    /// After the real metering owner records costs, `target.complete_received`
    /// can reconcile the already received artifact into the original journal.
    /// This performs no provider transaction, payment or remote user operation.
    /// It verifies local receipt of bytes, not their useful consumption or a
    /// remote target signature. The host must supply its current target/source
    /// authorization and resource guard; cross-owner checks are observations,
    /// not an atomic external FinalUse fence.
    pub fn deliver_computed_pft_task_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        target: &mut NativeTaskArtifactTargetV1,
        output: &NativePftTaskReadoutV1,
        mut check_current: impl FnMut() -> bool,
    ) -> Result<NativeTaskArtifactReceiptV1> {
        ensure(
            target.configuration().journal == output.journal_checkpoint().configuration,
            "PFT_TARGET_CONFIGURATION",
        )?;
        ensure(check_current(), "PFT_TARGET_CURRENT")?;
        // This rederives the complete original computation preimage and checks
        // the original Begin and empty accounting state before retaining it.
        self.retain_native_pft_target_result_v2(journal, output)?;
        let source =
            self.read_pft_task_source_v1(journal, output.binding.claim, &output.request)?;
        ensure(
            source.snapshot.binding == output.binding
                && source.fence.checkpoint == output.checkpoint,
            "PFT_TARGET_OWNER_CHANGED",
        )?;
        let intent = self.pin_pft_task_target_v1(journal, &source, target.configuration())?;
        target
            .accept(output.binding.clone(), &output.preimage, || {
                check_current()
                    && self.check_pft_task_fence_v1(journal, &source.fence).is_ok()
                    && self.check_pft_task_target_v1(&source, &intent).is_ok()
            })
            .map_err(budget_error)
    }
}
