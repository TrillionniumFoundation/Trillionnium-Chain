//! Explicit, opt-in glue for an existing authorized native PFT task.
//!
//! This public caller component does not install an Agentd provider. The
//! caller supplies the original owners, an independently authorized exact scope,
//! and a live host guard. No constructor here creates any of those authorities.
//! The original Node authenticates the funded task and computes the result;
//! its original target API persists the canonical result bytes.
//!
//! This module does not reserve, fund, meter, complete, pay, or activate anything.
//! A local target receipt establishes byte receipt, not useful remote consumption.
//! Host checks remain observations across stores, not atomic external FinalUse.
//!
//! The mandatory host guard has no implicit default:
//! ```compile_fail
//! use trnm_pon_node::pft_task_delegate_v1::{
//!     NativeTaskDelegateInputV1, NativeTaskDelegateV1,
//! };
//! fn missing_guard(delegate: &mut NativeTaskDelegateV1<'_>, input: NativeTaskDelegateInputV1<'_>) {
//!     let _ = delegate.execute(input);
//! }
//! ```
//!
//! Checked historical data cannot become a live computation:
//! ```compile_fail
//! use trnm_pon_node::pft_native_loader_v1::{
//!     task_execution::NativePftTaskReadoutV1, task_history::NativePftTaskHistoricalResultV1,
//! };
//! fn historical_is_not_live(value: NativePftTaskHistoricalResultV1) -> NativePftTaskReadoutV1 {
//!     value.into()
//! }
//! ```
//!
//! The original live computation remains non-cloneable:
//! ```compile_fail
//! use trnm_pon_node::pft_native_loader_v1::task_execution::NativePftTaskReadoutV1;
//! fn cannot_duplicate(value: NativePftTaskReadoutV1) {
//!     let _ = value.clone();
//! }
//! ```

use crate::cell_adoption_floor_v1::PftAdoptionUseV1;
use crate::pft_native_loader_v1::task_execution::{
    NativePftTaskOutcomeV1, NativePftTaskReadoutV1, NativePftTaskRequestV1,
};
use crate::{Error as NodeError, Node};
use std::time::{Duration, Instant};
use trnm_service_settlement::native_budget::task_artifact_target_v1::{
    NativeTaskArtifactReceiptV1, NativeTaskArtifactTargetConfigV1, NativeTaskArtifactTargetV1,
};
use trnm_service_settlement::native_budget::task_operation_v2::{
    NativeTaskOperationBindingV2, NativeTaskOperationStoreV2,
};
use trnm_service_settlement::native_budget::{
    NativeBudgetConfigV1, NativeBudgetErrorV1, NativeBudgetReplayV1,
};

/// Comparisons supplied by the real caller, not authorization credentials.
///
/// `binding` and `target` must originate from the caller's current authorized
/// dispatch, independently of an untrusted request. `choice` borrows the original
/// selected version and recovery floor; neither is copied into a new authority.
pub struct NativeTaskDelegateInputV1<'a> {
    pub binding: &'a NativeTaskOperationBindingV2,
    pub target: &'a NativeTaskArtifactTargetConfigV1,
    pub request: &'a NativePftTaskRequestV1,
    pub choice: PftAdoptionUseV1<'a>,
    pub candidate: &'a [u8],
    pub features: &'a [u8],
}

/// Complete immutable scope presented at every host currentness check.
pub struct NativeTaskDelegateScopeV1<'a> {
    pub binding: &'a NativeTaskOperationBindingV2,
    pub target: &'a NativeTaskArtifactTargetConfigV1,
    pub request: &'a NativePftTaskRequestV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeTaskDelegateStageV1 {
    BeforeCompute,
    Compute,
    Delivery,
}

/// Local monotonic elapsed observations only, including host guard work.
///
/// These are not CPU time, physical resource usage, an issuer receipt, price,
/// billable units, a metering record, or a service-time guarantee.
#[derive(Clone, Copy, Debug)]
pub struct NativeTaskDelegateTimingV1 {
    pub preflight: Duration,
    pub compute_call: Duration,
    pub delivery_call: Option<Duration>,
    pub total_call: Duration,
}

/// Rejection before this delegate invokes Node execution or target acceptance.
/// The caller's guard can itself perform owner reads; it must not dispatch work.
#[derive(Debug)]
pub enum NativeTaskDelegatePreflightErrorV1 {
    InvalidBinding(NativeBudgetErrorV1),
    Journal(NativeBudgetErrorV1),
    BindingChanged,
    TargetChanged,
    JournalTargetMismatch,
    RequestScopeMismatch,
    NotCurrent,
}

/// Every post-dispatch outcome retains the original owners' semantics.
///
/// There is deliberately no serde or public constructor for a live computation
/// or receipt. This enum only moves values returned by the original APIs.
#[must_use = "Inspect the outcome; an uncertain original operation needs owner reconciliation"]
pub enum NativeTaskDelegateOutcomeV1 {
    /// The original Node refused new computation through its existing begin gate.
    /// No target call was made. This is not a new execution capability.
    NoDispatch {
        original: NativeBudgetReplayV1,
        timing: NativeTaskDelegateTimingV1,
    },
    /// Actual computation and local target byte receipt. Accounting remains open.
    Delivered {
        computed: Box<NativePftTaskReadoutV1>,
        receipt: Box<NativeTaskArtifactReceiptV1>,
        timing: NativeTaskDelegateTimingV1,
    },
    /// Preserve the original live result when acceptance returns an error.
    /// Inspect that same target and original owners; never redispatch computation.
    DeliveryUncertain {
        computed: Box<NativePftTaskReadoutV1>,
        error: NodeError,
        timing: NativeTaskDelegateTimingV1,
    },
    /// Defensive integration check: preserve the original result but make no
    /// target call if a future library returns a different comparison scope.
    ComputedScopeMismatch {
        computed: Box<NativePftTaskReadoutV1>,
        timing: NativeTaskDelegateTimingV1,
    },
    /// A Node error can follow a durable Begin. It is not an abort or terminal.
    /// Inspect both original Node and journal state before owner reconciliation.
    OriginalOwnerReconciliationRequired {
        error: NodeError,
        timing: NativeTaskDelegateTimingV1,
    },
}

/// Borrow the already existing owner instances for one explicit call.
/// This does not open databases, choose a new target, or install a scheduler.
pub struct NativeTaskDelegateV1<'a> {
    node: &'a mut Node,
    journal: &'a mut NativeTaskOperationStoreV2,
    target: &'a mut NativeTaskArtifactTargetV1,
}

impl<'a> NativeTaskDelegateV1<'a> {
    pub fn new(
        node: &'a mut Node,
        journal: &'a mut NativeTaskOperationStoreV2,
        target: &'a mut NativeTaskArtifactTargetV1,
    ) -> Self {
        Self {
            node,
            journal,
            target,
        }
    }

    /// Compute and attempt local delivery through the original public owner APIs.
    ///
    /// Before calling this method, the original owners must already have funded,
    /// reserved and reconciled this exact task/operation, selected the model, and
    /// authorized the model, features, source, target and resource cap. The host
    /// guard must consult their real current authorization/revocation state; no
    /// default guard exists. It must not dispatch work or alter the given scope.
    ///
    /// Neither this function nor repeated calls promise exactly-once external
    /// effects. The original Node owns Begin; existing Begin returns NoDispatch.
    /// No outcome here authorizes automatic retry, requeue, completion or payment.
    pub fn execute(
        &mut self,
        input: NativeTaskDelegateInputV1<'_>,
        mut check_current: impl FnMut(&NativeTaskDelegateScopeV1<'_>, NativeTaskDelegateStageV1) -> bool,
    ) -> Result<NativeTaskDelegateOutcomeV1, NativeTaskDelegatePreflightErrorV1> {
        use NativeTaskDelegatePreflightErrorV1 as Preflight;
        let started = Instant::now();
        let scope = NativeTaskDelegateScopeV1 {
            binding: input.binding,
            target: input.target,
            request: input.request,
        };
        check_invocation_comparisons(
            input.binding,
            input.target,
            self.target.configuration(),
            input.request.commitments().request(),
        )?;
        let (snapshot, checkpoint) = self
            .journal
            .snapshot_after_checkpoint(input.binding.claim, None)
            .map_err(Preflight::Journal)?;
        check_original_owner_comparisons(
            input.binding,
            &input.target.journal,
            &snapshot.binding,
            &checkpoint.configuration,
        )?;
        if !check_current(&scope, NativeTaskDelegateStageV1::BeforeCompute) {
            return Err(Preflight::NotCurrent);
        }
        let preflight = started.elapsed();
        let compute_started = Instant::now();
        let outcome = self.node.execute_selected_pft_task_v1(
            self.journal,
            input.binding.claim,
            input.request,
            input.choice,
            input.candidate,
            input.features,
            || check_current(&scope, NativeTaskDelegateStageV1::Compute),
        );
        let compute_call = compute_started.elapsed();
        let mut timing = NativeTaskDelegateTimingV1 {
            preflight,
            compute_call,
            delivery_call: None,
            total_call: started.elapsed(),
        };
        let computed = match outcome {
            Ok(NativePftTaskOutcomeV1::NoDispatch(original)) => {
                return Ok(NativeTaskDelegateOutcomeV1::NoDispatch { original, timing });
            }
            Err(error) => {
                return Ok(
                    NativeTaskDelegateOutcomeV1::OriginalOwnerReconciliationRequired {
                        error,
                        timing,
                    },
                );
            }
            Ok(NativePftTaskOutcomeV1::Computed(computed)) => computed,
        };
        if computed.binding() != input.binding
            || computed.request().preimage() != input.request.preimage()
            || computed.journal_checkpoint().configuration != input.target.journal
        {
            timing.total_call = started.elapsed();
            return Ok(NativeTaskDelegateOutcomeV1::ComputedScopeMismatch { computed, timing });
        }
        let delivery_started = Instant::now();
        let delivery =
            self.node
                .deliver_computed_pft_task_v1(self.journal, self.target, &computed, || {
                    check_current(&scope, NativeTaskDelegateStageV1::Delivery)
                });
        timing.delivery_call = Some(delivery_started.elapsed());
        timing.total_call = started.elapsed();
        Ok(match delivery {
            Ok(receipt) => NativeTaskDelegateOutcomeV1::Delivered {
                computed,
                receipt: Box::new(receipt),
                timing,
            },
            Err(error) => NativeTaskDelegateOutcomeV1::DeliveryUncertain {
                computed,
                error,
                timing,
            },
        })
    }
}

// Comparison-only helpers: a successful return creates no owner or permission.
// The execution entry obtains observed values from its actual borrowed owners.
fn check_invocation_comparisons(
    binding: &NativeTaskOperationBindingV2,
    target: &NativeTaskArtifactTargetConfigV1,
    observed_target: &NativeTaskArtifactTargetConfigV1,
    request_scope: [u8; 32],
) -> Result<(), NativeTaskDelegatePreflightErrorV1> {
    use NativeTaskDelegatePreflightErrorV1 as Error;
    binding.validate().map_err(Error::InvalidBinding)?;
    if target != observed_target {
        return Err(Error::TargetChanged);
    }
    if binding.target_scope != request_scope {
        return Err(Error::RequestScopeMismatch);
    }
    Ok(())
}

fn check_original_owner_comparisons(
    binding: &NativeTaskOperationBindingV2,
    journal: &NativeBudgetConfigV1,
    observed_binding: &NativeTaskOperationBindingV2,
    observed_journal: &NativeBudgetConfigV1,
) -> Result<(), NativeTaskDelegatePreflightErrorV1> {
    use NativeTaskDelegatePreflightErrorV1 as Error;
    if binding != observed_binding {
        return Err(Error::BindingChanged);
    }
    if journal != observed_journal {
        return Err(Error::JournalTargetMismatch);
    }
    Ok(())
}

#[cfg(test)]
mod tests;
