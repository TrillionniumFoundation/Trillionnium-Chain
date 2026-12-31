//! Execute one selected PFT invocation after the original concrete Node/M12 begin.
//! No cost, completion, delivery or payment command is issued by this module.
use super::*;
use crate::cell_adoption_floor_v1::PftAdoptionUseV1;
use crate::pft_native_loader_v1::{self as loader, task_execution::*};
use crate::pft_selected_readout_v1 as selected;
use trnm_data_availability::cell::{CellErrorV1, CellFileRoleV1};
use trnm_service_settlement::native_budget::{NativeBudgetReplayV1, NativeBudgetResourcesV1};

struct PftTaskFence {
    epoch: (Hash, u64, i64),
    source: NativeFundingObservationV1,
    pins: BTreeMap<Hash, Pin>,
    records: Vec<Record>,
    checkpoint: NativeTaskOperationCheckpointV2,
}

struct PftTaskSource {
    snapshot: NativeTaskOperationSnapshotV2,
    contract: FundedServiceContractV1,
    payer: Hash,
    consumer_epoch: u64,
    fence: PftTaskFence,
}

impl Node {
    fn read_pft_task_source_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        claim: Hash,
        request: &NativePftTaskRequestV1,
    ) -> Result<PftTaskSource> {
        self.ready()?;
        let epoch = self.native_money_observation_epoch()?;
        let pins = self.task_operation_pins_v1()?;
        self.validate_task_operation_history_v1(&pins)?;
        let records = self
            .read_task_operation_reconciliations_v2(&pins)
            .map_err(Error::local_integrity)?;
        let last = records.last().ok_or("PFT_TASK_RECONCILIATION_REQUIRED")?;
        let consumer_epoch = last.observation.consumer_epoch;
        let checkpoint = last.observation.checkpoint.native(&last.observation.anchor);
        let (snapshot, actual) = journal
            .snapshot_after_checkpoint(claim, Some(&checkpoint))
            .map_err(budget_error)?;
        ensure(actual == checkpoint, "PFT_TASK_UNRECONCILED_HEAD")?;
        let binding = &snapshot.binding;
        let binding_id = binding.id().map_err(budget_error)?;
        ensure(
            binding.claim == claim
                && records.iter().any(|record| {
                    record.observation.claim == claim
                        && record.observation.task == binding.task
                        && record.observation.binding == binding_id
                }),
            "PFT_TASK_RECONCILIATION_REQUIRED",
        )?;
        self.verify_operation_snapshot_v2(&snapshot, &pins)?;
        let source = self.native_funding_observation(NativeFundingSourceV1::Task(binding.task))?;
        ensure(
            (source.anchor.block, source.anchor.generation) == (epoch.0, epoch.1),
            "STALE_VIEW",
        )?;
        let current = self.contract_operation_from_native_v2(binding, source.clone())?;
        let row = source.row.as_ref().ok_or("PFT_TASK_SOURCE_ABSENT")?;
        let record = funded_service_v1::read_contract(binding.task, row, &self.settings.app)?
            .ok_or("TASK_OPERATION_CONTRACT_REQUIRED")?;
        ensure(
            canonical(row)?.len() <= 16 * 1024,
            "PFT_TASK_SOURCE_CAPACITY",
        )?;
        let frozen = request.commitments();
        ensure(
            record.terms.request == frozen.request()
                && record.terms.model == frozen.model()
                && record.terms.input == frozen.input()
                && record.terms.output_spec == frozen.output_spec()
                && record.terms.qualified_work == frozen.qualified_work()
                && record.terms.evaluation_protocol == frozen.evaluation_protocol()
                && binding.target_scope == frozen.request(),
            "PFT_TASK_FROZEN_INVOCATION",
        )?;
        ensure(
            matches!(&binding.resource_cap, NativeBudgetResourcesV1::Evaluation {
            evaluation_cpu_ns, evaluated_examples,
        } if *evaluation_cpu_ns > 0 && *evaluated_examples >= u64::from(request.expectations().input.rows)),
            "PFT_TASK_EVALUATION_CAP",
        )?;
        if snapshot.begun.is_none() {
            ensure(
                current.status == NativeTaskStatusV2::Reserved
                    && current.remaining == current.amount
                    && current.output.is_none()
                    && current.receipt_height.is_none()
                    && current.anchor.height < current.delivery_deadline
                    && snapshot.costs.is_none()
                    && snapshot.completion.is_none()
                    && snapshot.delivery.is_none()
                    && snapshot.payment.is_none(),
                "PFT_TASK_NOT_PROSPECTIVE",
            )?;
            // This implementation appends one ordinary reconciliation after Begin.
            // Refuse a deterministically full history before consuming that gate.
            ensure(
                records.len() < MAX_RECORDS,
                "PFT_TASK_RECONCILIATION_CAPACITY",
            )?;
        }
        let value = PftTaskSource {
            snapshot,
            contract: record.terms,
            payer: record.payer,
            consumer_epoch,
            fence: PftTaskFence {
                epoch,
                source,
                pins,
                records,
                checkpoint,
            },
        };
        self.check_pft_task_fence_v1(journal, &value.fence)?;
        Ok(value)
    }

    fn check_pft_task_fence_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        before: &PftTaskFence,
    ) -> Result<()> {
        self.check_native_money_observation_epoch(before.epoch)?;
        let source = self.native_funding_observation(before.source.source)?;
        ensure(
            source.anchor == before.source.anchor && source.row == before.source.row,
            "PFT_TASK_SOURCE_CHANGED",
        )?;
        ensure(
            self.task_operation_pins_v1()? == before.pins
                && self.read_task_operation_reconciliations_v2(&before.pins)? == before.records,
            "PFT_TASK_OWNER_CHANGED",
        )?;
        ensure(
            journal
                .verify_checkpoint(&before.checkpoint)
                .map_err(budget_error)?
                == before.checkpoint,
            "PFT_TASK_JOURNAL_CHANGED",
        )?;
        self.check_native_money_observation_epoch(before.epoch)
    }

    /// Execute only inside the concrete original Node's New control flow.
    ///
    /// The caller must already have reserved and reconciled this exact TSC1
    /// invocation through the original owners. The request is compared against
    /// the complete stored contract, not used to manufacture task authority.
    /// Both owner intent stores precede calculation. A failed or uncertain Begin,
    /// a previous Begin, or a crash after Begin permits reconciliation only.
    ///
    /// The typed selection floor is mandatory at the actual PFT entry and return.
    /// The original live resource/target guard remains required through
    /// check_current; this method cannot authenticate that caller or preempt it.
    /// Exact Node/M12 checks are bounded observations across separate stores,
    /// not atomic external FinalUse. No physical cost, independent work,
    /// usefulness, global exclusivity or portable-M12 authorization is inferred.
    ///
    /// An error is not a failed-task terminal record. After any uncertain return,
    /// cold-open the original owners and inspect `journal.snapshot(claim)`; an
    /// existing `begun` with no completion is Pending. Also inspect the original
    /// Node's `native_task_operation_pins_v1`: absence of a journal Begin does
    /// not prove that its native owner has not already consumed the gate.
    /// Reconcile the original claim with `reconcile_native_task_operation_v2`
    /// before retrying this API
    /// if its retained checkpoint is behind. An existing begin never dispatches
    /// again, even if the original numeric output was lost. This path has no
    /// abort, automatic requeue, cost, completion or payment authority; an
    /// unresolved Pending operation remains a liveness limit for its owner.
    #[allow(clippy::too_many_arguments)]
    pub fn execute_selected_pft_task_v1(
        &mut self,
        journal: &mut NativeTaskOperationStoreV2,
        claim: Hash,
        request: &NativePftTaskRequestV1,
        mut choice: PftAdoptionUseV1<'_>,
        candidate: &[u8],
        features: &[u8],
        mut check_current: impl FnMut() -> bool,
    ) -> Result<NativePftTaskOutcomeV1> {
        let before = self.read_pft_task_source_v1(journal, claim, request)?;
        let owner_started = before
            .fence
            .pins
            .get(&before.snapshot.binding.task)
            .is_some_and(|pin| pin.started_at.is_some());
        if before.snapshot.begun.is_some() || owner_started {
            let replay = journal.begin(self, claim).map_err(budget_error)?;
            ensure(replay != NativeBudgetReplayV1::New, "PFT_TASK_REPLAY_BEGIN")?;
            if before.snapshot.begun.is_none() {
                // The concrete Node consumed Begin before a journal interruption.
                // Retain its original Pending readback; never enter PFT preflight.
                self.reconcile_native_task_operation_v2(journal, claim, before.consumer_epoch)?;
            }
            return Ok(NativePftTaskOutcomeV1::NoDispatch(replay));
        }
        preflight_selected_pft(
            &mut choice,
            request,
            candidate,
            features,
            &mut check_current,
        )?;
        self.check_pft_task_fence_v1(journal, &before.fence)?;
        let replay = journal.begin(self, claim).map_err(budget_error)?;
        if replay != NativeBudgetReplayV1::New {
            self.reconcile_native_task_operation_v2(journal, claim, before.consumer_epoch)?;
            return Ok(NativePftTaskOutcomeV1::NoDispatch(replay));
        }
        // From this point, errors never reset either begin intent. In particular,
        // a failed reconciliation is not permission to calculate on another try.
        self.reconcile_native_task_operation_v2(journal, claim, before.consumer_epoch)?;
        let current = self.read_pft_task_source_v1(journal, claim, request)?;
        ensure(
            current.snapshot.binding == before.snapshot.binding
                && current.contract == before.contract
                && current.payer == before.payer
                && current.fence.source.row == before.fence.source.row,
            "PFT_TASK_BEGIN_REBOUND",
        )?;
        let begun = current
            .snapshot
            .begun
            .as_ref()
            .ok_or("PFT_TASK_BEGIN_REQUIRED")?;
        let pin = current
            .fence
            .pins
            .get(&current.snapshot.binding.task)
            .ok_or("PFT_TASK_PIN_REQUIRED")?;
        let begin = pin
            .started_at
            .as_ref()
            .ok_or("PFT_TASK_BEGIN_REQUIRED")?
            .native();
        ensure(
            begun.new_execution
                && begun.contract.anchor == begin
                && (begin.block, begin.generation)
                    == (current.fence.epoch.0, current.fence.epoch.1)
                && current.snapshot.costs.is_none()
                && current.snapshot.completion.is_none()
                && current.snapshot.delivery.is_none()
                && current.snapshot.payment.is_none(),
            "PFT_TASK_ORIGINAL_BEGIN_CHANGED",
        )?;
        let readout = selected::predict_selected_pft(
            choice,
            candidate,
            features,
            request.expectations(),
            || {
                self.check_pft_task_fence_v1(journal, &current.fence)
                    .is_ok()
                    && check_current()
            },
        )
        .map_err(|error| Error::from(format!("PFT_TASK_READOUT:{error:?}")))?;
        self.check_pft_task_fence_v1(journal, &current.fence)?;
        ensure(
            readout.version_commitment() == request.version()
                && readout.model_descriptor() == &request.expectations().model
                && readout.input_descriptor() == &request.expectations().input,
            "PFT_TASK_READOUT_BINDING",
        )?;
        let preimage = observation_preimage(
            &current.snapshot.binding,
            &current.contract,
            begin,
            &current.fence.checkpoint,
            request,
            &readout,
            &current.fence.source,
        )?;
        Ok(NativePftTaskOutcomeV1::Computed(Box::new(
            NativePftTaskReadoutV1 {
                binding: current.snapshot.binding,
                contract: current.contract,
                payer: current.payer,
                begin,
                checkpoint: current.fence.checkpoint,
                request: request.clone(),
                readout,
                preimage,
            },
        )))
    }
}

fn preflight_selected_pft(
    choice: &mut PftAdoptionUseV1<'_>,
    request: &NativePftTaskRequestV1,
    candidate: &[u8],
    features: &[u8],
    check_current: &mut impl FnMut() -> bool,
) -> Result<()> {
    ensure(
        choice.selection.execution == request.execution()
            && choice.selection.snapshot.selected() == Some(request.version()),
        "PFT_TASK_SELECTION_PIN",
    )?;
    let recovery = choice.recovery;
    let snapshot = choice.selection.snapshot;
    recovery
        .require_current(snapshot)
        .map_err(|error| Error::from(format!("PFT_TASK_RECOVERY_FLOOR:{error:?}")))?;
    choice
        .selection
        .owner
        .with_selected_manifest_guard(
            snapshot,
            request.version(),
            choice.selection.execution,
            |version| {
                recovery
                    .require_current(snapshot)
                    .map_err(|_| CellErrorV1::Invalid("PFT task recovery floor"))?;
                if !check_current() {
                    return Err(CellErrorV1::Invalid("PFT task resource boundary"));
                }
                let closure = version.model().closure();
                let context = closure.release().context();
                let files = closure.files();
                if closure.loader_profile() != selected::loader_profile_digest()
                    || context.family != crate::pft_readout_f64_v1::FAMILY
                    || context.tokenizer != crate::pft_selected_inspection_v1::no_tokenizer_digest()
                    || files.len() != 1
                    || closure.roots() != [0]
                    || files[0].path != "pft/online-candidate.json"
                    || files[0].role != CellFileRoleV1::Base
                    || !files[0].dependencies.is_empty()
                    || files[0].payload_sha256 != request.expectations().model.candidate_sha256
                    || files[0].payload_bytes != candidate.len() as u64
                    || context.layout != request.expectations().model.contract_sha256
                    || context.base != request.expectations().parent_model_sha256
                {
                    return Err(CellErrorV1::Invalid("PFT task selected profile"));
                }
                // Parse/check exact bytes before Begin, but perform no prediction.
                loader::load_pinned_pft(candidate, features, request.expectations())
                    .map_err(|_| CellErrorV1::Invalid("PFT task input preflight"))?;
                if !check_current() {
                    return Err(CellErrorV1::Invalid("PFT task resource boundary"));
                }
                recovery
                    .require_current(snapshot)
                    .map_err(|_| CellErrorV1::Invalid("PFT task recovery floor"))?;
                // The final custodian response may have waited past withdrawal.
                if !check_current() {
                    return Err(CellErrorV1::Invalid("PFT task resource boundary"));
                }
                Ok(())
            },
        )
        .map_err(|error| Error::from(format!("PFT_TASK_SELECTION_PREFLIGHT:{error:?}")))
}

fn observation_preimage(
    binding: &NativeTaskOperationBindingV2,
    contract: &FundedServiceContractV1,
    begin: NativeBudgetAnchorV1,
    checkpoint: &NativeTaskOperationCheckpointV2,
    request: &NativePftTaskRequestV1,
    readout: &selected::PftSelectedReadoutV1,
    source: &NativeFundingObservationV1,
) -> Result<Vec<u8>> {
    let mut bytes = b"trnm.pft.native-task-observation.v1\0".to_vec();
    let fields = [
        request.preimage().to_vec(),
        binding.encode().map_err(budget_error)?,
        canonical(&serde_json::to_value(contract)?)?,
        canonical(source.row.as_ref().ok_or("PFT_TASK_SOURCE_ABSENT")?)?,
        canonical(&serde_json::to_value(Anchor::from(begin))?)?,
        canonical(&json!({
            "configuration": {
                "network": checkpoint.configuration.network,
                "parameters": checkpoint.configuration.parameters,
                "genesis": checkpoint.configuration.genesis,
                "max_records": checkpoint.configuration.max_records,
            },
            "sequence": checkpoint.sequence,
            "root": checkpoint.root,
        }))?,
    ];
    for field in fields {
        bytes.extend_from_slice(&(field.len() as u32).to_le_bytes());
        bytes.extend_from_slice(&field);
    }
    bytes.extend_from_slice(&readout.version_commitment());
    bytes.extend_from_slice(&readout.selection_revision().to_le_bytes());
    bytes.extend_from_slice(&readout.model_generation().to_le_bytes());
    for dimension in readout.prediction().shape() {
        bytes.extend_from_slice(&dimension.to_le_bytes());
    }
    let output = readout.prediction().to_le_bytes();
    bytes.extend_from_slice(&(output.len() as u32).to_le_bytes());
    bytes.extend_from_slice(&output);
    ensure(
        bytes.len() <= MAX_OBSERVATION_PREIMAGE_BYTES,
        "PFT_TASK_OBSERVATION_CAPACITY",
    )?;
    Ok(bytes)
}

mod bounded_metadata;
mod completion_readback;
mod result_history;
mod task_delivery;

#[cfg(test)]
mod tests;
