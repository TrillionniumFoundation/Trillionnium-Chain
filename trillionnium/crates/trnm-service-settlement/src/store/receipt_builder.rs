//! Read-only construction; the ordinary execution path owns admission.
use super::*;

impl ConsumptionSettlementStoreV1 {
    /// Fill an unsigned draft's empty cumulative fields from one exact current
    /// M12 snapshot. The draft retains the existing wire schema and must already
    /// name the original task, lease, attempt, result, meter, period and evidence.
    ///
    /// This is neither a reservation nor an accepted receipt. The read snapshot
    /// is released before returning, so signing happens outside it. Callers must
    /// retain the exact signed bytes for uncertain-commit retries and use the
    /// ordinary execute_committed_execution(AdmitReceipt) path, which rechecks
    /// all original signatures, context, sequence, prices, roots and CAS rules.
    /// A matching local evidence label is not independent model evaluation.
    pub fn prepare_receipt_body_v1(
        &self,
        expected_parent: &ConsumptionSettlementFreshReadbackV1,
        execution: &ConsumptionCommittedExecutionContextV1,
        draft: &ConsumptionReceiptBodyV1,
    ) -> ConsumptionSettlementResultV1<ConsumptionReceiptBodyV1> {
        reject_sidecars(&self.config.path)?;
        validate_execution_static(&self.config.trust_bundle, execution)?;
        let connection = open_read_snapshot(&self.config.path)?;
        let before = self.readback_from_snapshot(&connection)?;
        if &before != expected_parent {
            return Err(error(
                ConsumptionSettlementErrorCodeV1::StaleVersion,
                "unsigned receipt source differs from the exact fresh parent",
            ));
        }
        validate_execution_cas(execution, before.order_height, before.order_block_id)?;
        validate_preview_sqlite_bounds(execution.order_height, before.sequence, 1)?;
        let state = load_metadata(&connection, &self.config)?.3;
        let body = crate::engine::receipt_builder::prepare(
            &self.config.trust_bundle,
            &state,
            execution.order_height,
            draft,
        )?;
        drop(connection);
        if self.fresh_readback()? != before {
            return Err(error(
                ConsumptionSettlementErrorCodeV1::StaleVersion,
                "unsigned receipt source advanced during construction",
            ));
        }
        Ok(body)
    }
}
