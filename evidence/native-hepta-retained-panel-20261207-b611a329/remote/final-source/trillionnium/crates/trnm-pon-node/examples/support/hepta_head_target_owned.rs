//! The concrete process route shares the original durable target journal.
//! No caller callback or deserialized history can enter this live path.
use super::super::hepta_head_grading::{
    admit_panel_identity,
    process_owner::{FixedProcessOwner, LiveOwnedComputation},
    AdmittedPanelIdentity, ProcessLimits, ProcessObservation,
};
use super::*;

#[path = "hepta_head_retained_panel.rs"]
pub mod retained_panel;

pub enum OwnedTargetExecution {
    Fresh {
        prediction: PanelPrediction,
        observation: Box<ProcessObservation>,
        checkpoint: TargetCheckpoint,
    },
    Refused {
        error_sha256: Hash,
        observation: Box<ProcessObservation>,
        checkpoint: TargetCheckpoint,
    },
    Historical(HistoricalExecution),
}
pub enum OwnedDispatch<'target, 'input> {
    Pending(PendingOwnedAttempt<'target, 'input>),
    Historical(HistoricalExecution),
}
/// Linear phases expose controlled process-crash boundaries without callbacks.
/// Dropping a phase does not rewind the target or authorize another dispatch.
pub struct PendingOwnedAttempt<'target, 'input> {
    target: &'target mut HeadTarget,
    owner: Box<FixedProcessOwner>,
    operation: Hash,
    inputs: [&'input [u8]; 4],
    identity: AdmittedPanelIdentity,
}
pub struct ComputedOwnedAttempt<'target> {
    target: &'target mut HeadTarget,
    operation: Hash,
    live: LiveOwnedComputation,
}
pub struct PersistedOwnedAttempt {
    live: LiveOwnedComputation,
    checkpoint: TargetCheckpoint,
}
impl<'target> PendingOwnedAttempt<'target, '_> {
    pub fn compute(self) -> Result<ComputedOwnedAttempt<'target>> {
        let live = (*self.owner).execute(self.operation, self.inputs, self.identity)?;
        Ok(ComputedOwnedAttempt {
            target: self.target,
            operation: self.operation,
            live,
        })
    }
}
impl ComputedOwnedAttempt<'_> {
    pub fn persist(self) -> Result<PersistedOwnedAttempt> {
        let completion = match self.live.bytes()? {
            Some(bytes) => Completion::Prediction {
                sha256: sha(&bytes),
                bytes,
            },
            None => Completion::Refusal {
                error_sha256: self
                    .live
                    .refusal_sha256()
                    .ok_or("HEAD_LIVE_MISSING_REFUSAL")?,
            },
        };
        let checkpoint = self.target.append(Event::Complete {
            operation: self.operation,
            completion,
        })?;
        Ok(PersistedOwnedAttempt {
            live: self.live,
            checkpoint,
        })
    }
}
impl PersistedOwnedAttempt {
    /// Only the path that retained Complete releases the opaque prediction.
    /// It remains an unqualified computation, never a useful-work permission.
    pub fn finish(self) -> Result<OwnedTargetExecution> {
        let (prediction, refusal, observation) = self.live.consume();
        match (prediction, refusal) {
            (Some(prediction), None) => Ok(OwnedTargetExecution::Fresh {
                prediction,
                observation: Box::new(observation),
                checkpoint: self.checkpoint,
            }),
            (None, Some(error_sha256)) => Ok(OwnedTargetExecution::Refused {
                error_sha256,
                observation: Box::new(observation),
                checkpoint: self.checkpoint,
            }),
            _ => Err("HEAD_LIVE_OUTCOME".into()),
        }
    }
}
impl HeadTarget {
    /// Approve this running image only while the real target journal is empty.
    /// An interrupted/missing installation is never reconstructed automatically.
    pub fn install_fixed_process_owner(&mut self, limits: ProcessLimits) -> Result<()> {
        let tx = self
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let h = load(&tx, &self.cfg)?;
        ensure(
            h.sequence == 0 && h.state.records.is_empty(),
            "HEAD_LIVE_BOOTSTRAP_AFTER_INTENT",
        )?;
        FixedProcessOwner::create(&self.root.join("process-owner"), self.cfg.target_id, limits)?;
        tx.commit()?;
        Ok(())
    }
    pub fn begin_owned<'target, 'input>(
        &'target mut self,
        node: &mut Node,
        operations: &mut NativeTaskOperationStoreV2,
        binding: &NativeTaskOperationBindingV2,
        terms: &FundedServiceContractV1,
        input: &TargetInput<'input>,
    ) -> Result<OwnedDispatch<'target, 'input>> {
        let identity = admit_panel_identity(
            input.worker,
            input.worker_sha256,
            input.pair,
            input.parent,
            input.candidate,
        )?;
        // Reconciliation never needs an executable, child launch or live parser.
        // retain_intent still verifies all exact binding/terms/input bytes.
        if self
            .history(None)?
            .state
            .records
            .contains_key(&binding.operation)
        {
            let (original, rows) = input.identity()?;
            ensure(
                !self.retain_intent(binding, terms, original, rows)?,
                "HEAD_LIVE_HISTORY_RACE",
            )?;
            return Ok(OwnedDispatch::Historical(
                self.observe(binding.operation, None)?,
            ));
        }
        let owner = FixedProcessOwner::open(&self.root.join("process-owner"), self.cfg.target_id)?;
        if !self.start_once(node, operations, binding, terms, input)? {
            return Ok(OwnedDispatch::Historical(
                self.observe(binding.operation, None)?,
            ));
        }
        Ok(OwnedDispatch::Pending(PendingOwnedAttempt {
            target: self,
            owner: Box::new(owner),
            operation: binding.operation,
            inputs: [input.worker, input.pair, input.parent, input.candidate],
            identity,
        }))
    }
    pub fn execute_owned(
        &mut self,
        node: &mut Node,
        operations: &mut NativeTaskOperationStoreV2,
        binding: &NativeTaskOperationBindingV2,
        terms: &FundedServiceContractV1,
        input: &TargetInput<'_>,
    ) -> Result<OwnedTargetExecution> {
        match self.begin_owned(node, operations, binding, terms, input)? {
            OwnedDispatch::Historical(history) => Ok(OwnedTargetExecution::Historical(history)),
            OwnedDispatch::Pending(pending) => pending.compute()?.persist()?.finish(),
        }
    }
}
