//! A concrete read-only Node/M12/Cell join. It grants no target or money access.
use super::*;
use crate::cell_native_v1::{task_binding_dev_v1, ExpectedCellTask, VerifiedCell};

/// Produced only after the original native owners and full Cell replay agree.
/// Inspection/JSON export cannot import this type or grant cost/completion/use.
///
/// ```compile_fail
/// use trnm_pon_node::NativeCellTaskComputationObservationV1;
/// let forged: NativeCellTaskComputationObservationV1 =
///     serde_json::from_str(r#"{"computed_live":true}"#).unwrap();
/// ```
#[derive(Debug)]
pub struct NativeCellTaskComputationObservationV1 {
    computed: VerifiedCell,
    report: Value,
}

impl NativeCellTaskComputationObservationV1 {
    pub fn computed(&self) -> &VerifiedCell {
        &self.computed
    }
    pub fn observation(&self) -> &Value {
        &self.report
    }
}

struct ReadFence {
    epoch: (Hash, u64, i64),
    source: NativeFundingObservationV1,
    pins: BTreeMap<Hash, Pin>,
    records: Vec<Record>,
    checkpoint: NativeTaskOperationCheckpointV2,
}

struct Prepared {
    expected: ExpectedCellTask,
    fence: ReadFence,
    context: Hash,
    contract: Value,
    begin: Anchor,
}

fn context_digest(binding: &NativeTaskOperationBindingV2, pin: &Pin) -> Result<Hash> {
    let begin = pin.started_at.as_ref().ok_or("CELL_TASK_BEGIN_REQUIRED")?;
    // Each real anchor includes network, parameters and genesis. binding.id()
    // alone has no network context; exact Borsh bytes are explicitly included.
    Ok(hash(
        b"pon-native-cell-task-computation-dev-v1/native-context",
        &[&canonical(&json!({
            "binding_hex":hex::encode(binding.encode().map_err(budget_error)?),
            "original_reservation":pin.source,"original_begin":begin
        }))?],
    ))
}

impl Node {
    fn prepare_cell_task_computation_dev_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        binding: &NativeTaskOperationBindingV2,
        owner_raw: &[u8],
    ) -> Result<Prepared> {
        let epoch = self.native_money_observation_epoch()?;
        let binding_id = binding.id().map_err(budget_error)?;
        let pins = self.task_operation_pins_v1()?;
        self.validate_task_operation_history_v1(&pins)?;
        let records = self
            .read_task_operation_reconciliations_v2(&pins)
            .map_err(Error::local_integrity)?;
        let last = records.last().ok_or("CELL_TASK_RECONCILIATION_REQUIRED")?;
        ensure(
            records.iter().any(|record| {
                record.observation.claim == binding.claim
                    && record.observation.task == binding.task
                    && record.observation.binding == binding_id
            }),
            "CELL_TASK_RECONCILIATION_REQUIRED",
        )?;
        let checkpoint = last.observation.checkpoint.native(&last.observation.anchor);
        let (snapshot, actual) = journal
            .snapshot_after_checkpoint(binding.claim, Some(&checkpoint))
            .map_err(budget_error)?;
        ensure(actual == checkpoint, "CELL_TASK_UNRECONCILED_HEAD")?;
        ensure(snapshot.binding == *binding, "CELL_TASK_BINDING")?;
        self.verify_operation_snapshot_v2(&snapshot, &pins)?;
        ensure(
            snapshot.begun.is_some()
                && snapshot.costs.is_none()
                && snapshot.completion.is_none()
                && snapshot.delivery.is_none()
                && snapshot.payment.is_none(),
            "CELL_TASK_NOT_PRE_COST",
        )?;
        let pin = pins.get(&binding.task).ok_or("CELL_TASK_PIN_REQUIRED")?;
        let begin = pin.started_at.clone().ok_or("CELL_TASK_BEGIN_REQUIRED")?;
        // A recovered M12 Pending may describe a later tip. The retained Node
        // begin is the only original anchor; neither callers nor Pending set it.
        ensure(
            (begin.block, begin.generation) == (epoch.0, epoch.1),
            "CELL_TASK_ORIGINAL_BEGIN_NOT_CURRENT",
        )?;
        let source = self.native_funding_observation(NativeFundingSourceV1::Task(binding.task))?;
        ensure(
            (source.anchor.block, source.anchor.generation) == (epoch.0, epoch.1),
            "STALE_VIEW",
        )?;
        let current = self.contract_operation_from_native_v2(binding, source.clone())?;
        ensure(
            current.status == NativeTaskStatusV2::Reserved
                && current.remaining == current.amount
                && current.output.is_none()
                && current.receipt_height.is_none()
                && current.anchor.height < current.delivery_deadline,
            "CELL_TASK_SOURCE_CLOSED",
        )?;
        let row = source.row.as_ref().ok_or("CELL_TASK_SOURCE_ABSENT")?;
        let contract = funded_service_v1::read_contract(binding.task, row, &self.settings.app)?
            .ok_or("TASK_OPERATION_CONTRACT_REQUIRED")?;
        let expected =
            self.cell_expected_from_owner(begin.block, owner_raw, contract.terms.request)?;
        let commitments = expected.native_task_commitments()?;
        ensure(
            commitments.request() == contract.terms.request
                && commitments.model() == contract.terms.model
                && commitments.input() == contract.terms.input
                && commitments.output_spec() == contract.terms.output_spec
                && commitments.qualified_work() == contract.terms.qualified_work
                && commitments.evaluation_protocol() == contract.terms.evaluation_protocol
                && binding.target_scope == commitments.evaluation_protocol(),
            "CELL_TASK_FROZEN_COMMITMENTS",
        )?;
        let context = context_digest(binding, pin)?;
        let prepared = Prepared {
            expected: expected.with_native_task_context(context),
            context,
            contract: serde_json::to_value(contract)?,
            begin,
            fence: ReadFence {
                epoch,
                source,
                pins,
                records,
                checkpoint,
            },
        };
        self.check_cell_task_fence_dev_v1(journal, &prepared.fence)?;
        Ok(prepared)
    }

    fn check_cell_task_fence_dev_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        before: &ReadFence,
    ) -> Result<()> {
        self.check_native_money_observation_epoch(before.epoch)?;
        let source = self.native_funding_observation(before.source.source)?;
        ensure(
            source.anchor == before.source.anchor && source.row == before.source.row,
            "CELL_TASK_SOURCE_CHANGED",
        )?;
        ensure(
            self.task_operation_pins_v1()? == before.pins
                && self.read_task_operation_reconciliations_v2(&before.pins)? == before.records,
            "CELL_TASK_OWNER_CHANGED",
        )?;
        ensure(
            journal
                .verify_checkpoint(&before.checkpoint)
                .map_err(budget_error)?
                == before.checkpoint,
            "CELL_TASK_JOURNAL_CHANGED",
        )?;
        self.check_native_money_observation_epoch(before.epoch)
    }

    /// Freeze expected computation from the original native Task/begin and an
    /// already reconciled M12 head. No begin, dispatch or state mutation occurs.
    /// This context may be used by the bounded reference prover. It is neither
    /// a work lease nor a claim that any new worker computation has happened.
    pub fn native_cell_task_expected_dev_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        binding: &NativeTaskOperationBindingV2,
        owner_admission_raw: &[u8],
    ) -> Result<ExpectedCellTask> {
        Ok(self
            .prepare_cell_task_computation_dev_v1(journal, binding, owner_admission_raw)?
            .expected)
    }

    /// Re-read the real owners, perform all five original W1 verifications and
    /// the complete Cell replay, then recheck exact Node and M12 observations.
    /// The clock is the real local clock, not a caller-selected test argument.
    ///
    /// Across two SQLite owners these are bounded observations, not atomic
    /// external FinalUse. A later append/reorg invalidates freshness. Distinct
    /// task-bound claims may reuse calculation results: this proves neither
    /// distinct execution nor independent useful work, physical costs or gain.
    pub fn observe_native_cell_task_computation_dev_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        binding: &NativeTaskOperationBindingV2,
        owner_admission_raw: &[u8],
        claim_raw: &[u8],
    ) -> Result<NativeCellTaskComputationObservationV1> {
        let start = crate::ingress::now()?;
        let prepared =
            self.prepare_cell_task_computation_dev_v1(journal, binding, owner_admission_raw)?;
        let computed = self.verify_cell_live(&prepared.expected, claim_raw, crate::ingress::now)?;
        let report = json!({
            "schema":task_binding_dev_v1::PROFILE,
            "scope":"COMPUTED_NATIVE_TASK_BOUND_DEV_OBSERVATION",
            "claim":hex::encode(binding.claim),"task":hex::encode(binding.task),
            "binding":hex::encode(binding.id().map_err(budget_error)?),
            "operation":hex::encode(binding.operation),
            "native_context":hex::encode(prepared.context),
            "cell_contract":hex::encode(prepared.expected.contract_id()),
            "original_full_contract":prepared.contract,
            "original_begin":prepared.begin,
            "observed_anchor":Anchor::from(prepared.fence.source.anchor),
            "journal_sequence":prepared.fence.checkpoint.sequence,
            "journal_root":hex::encode(prepared.fence.checkpoint.root),
            "computed":computed.observation(),
            "actual_worker_execution_verified":false,"independent_work_verified":false,
            "source_provenance_verified":false,"runtime_attestation_verified":false,
            "physical_costs_verified":false,"independent_evaluation_verified":false,
            "current_key_revocation_verified":false,"current_consumer_authorization_verified":false,
            "operation_consumed_by_this_observation":false,"cost_recorded":false,
            "completion_recorded":false,"authorizes_native_payment":false,
            "final_use_granted":false,"atomic_external_final_use":false,
            "actual_consumer_use_verified":false,"learning_improvement_bonus":false,
            "consensus_weight_eligible":false,"chainwork_awarded":0,"production_activation":false
        });
        ensure(
            canonical(&report)?.len() <= crate::cell_native_v1::CLAIM_LIMIT,
            "CELL_TASK_REPORT_BYTES",
        )?;
        self.check_cell_task_fence_dev_v1(journal, &prepared.fence)?;
        let finish = crate::ingress::now()?;
        let (issued, deadline) = prepared.expected.native_task_live_window();
        ensure(
            issued <= start && start <= finish && finish <= deadline,
            "CELL_TASK_FINISH_WINDOW",
        )?;
        Ok(NativeCellTaskComputationObservationV1 { computed, report })
    }
}

#[cfg(test)]
mod tests;
