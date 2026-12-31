//! Optional binding of actual retained PFT bytes to an original current payment.
//! No Begin, cost, Complete, delivery, payment or reconciliation write is issued.
use super::*;
use crate::pft_native_loader_v1::task_completion_binding::{
    native_pft_task_output_commitment_v1, NativePftTaskCompletionObservationV1,
};

impl Node {
    /// Observe a current paid Task whose output uses the explicit retained-PFT
    /// commitment profile. Full expected facts must come from the original
    /// caller's owners; this method cannot authenticate that caller's provenance.
    ///
    /// Legacy Complete/payment APIs remain compatible and do not require this
    /// check. A legacy or unrelated output commitment refuses here, without
    /// rewriting its history. The original result and V3 paid observers retain
    /// their namespace, current native branch, journal and owner checks. A
    /// withdrawn current model need not be reactivated to read historical work.
    ///
    /// Neither a match nor the returned opaque type proves target receipt truth,
    /// physical costs, Hepta RunStart/consumer use, finality or permission to act.
    /// The two owners remain separate: this is a bounded readback, not atomic
    /// external FinalUse or a promise of future freshness.
    pub fn observe_current_native_pft_task_completion_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        expected_binding: &NativeTaskOperationBindingV2,
        expected_contract: &FundedServiceContractV1,
        expected_request: &NativePftTaskRequestV1,
        consumer_epoch: u64,
    ) -> Result<NativePftTaskCompletionObservationV1> {
        let epoch = self.native_money_observation_epoch()?;
        let checkpoint = journal.checkpoint().map_err(budget_error)?;
        let pins = self.task_operation_pins_v1()?;
        let records = self
            .read_task_operation_reconciliations_v2(&pins)
            .map_err(Error::local_integrity)?;
        let view = self.query_native_pft_task_result_v1(journal, expected_binding.claim)?;
        ensure(
            (
                view.observed_native_head(),
                view.observed_native_generation(),
            ) == (epoch.0, epoch.1),
            "PFT_COMPLETION_NATIVE_CHANGED",
        )?;
        let result_head = view.result_head();
        let result_count = view.record_count();
        let result = view.into_result().ok_or("PFT_COMPLETION_RESULT_REQUIRED")?;
        ensure(
            result.binding() == expected_binding
                && result.contract() == expected_contract
                && result.request().preimage() == expected_request.preimage(),
            "PFT_COMPLETION_EXPECTATION_MISMATCH",
        )?;
        let output_commitment = native_pft_task_output_commitment_v1(&result);
        let paid_task = self.observe_current_native_task_operation_v3(
            journal,
            expected_binding,
            expected_contract,
            consumer_epoch,
        )?;

        #[cfg(all(test, unix))]
        run_after_paid_hook();

        let (snapshot, observed_checkpoint) = journal
            .snapshot_after_checkpoint(expected_binding.claim, Some(&checkpoint))
            .map_err(budget_error)?;
        ensure(
            observed_checkpoint == checkpoint,
            "PFT_COMPLETION_JOURNAL_CHANGED",
        )?;
        let completion = snapshot
            .completion
            .as_ref()
            .ok_or("PFT_COMPLETION_COMPLETE_REQUIRED")?;
        ensure(
            snapshot.binding == *expected_binding
                && completion.operation == expected_binding.operation,
            "PFT_COMPLETION_OPERATION_MISMATCH",
        )?;
        ensure(
            completion.output == output_commitment
                && paid_task["output"].as_str() == Some(hex::encode(output_commitment).as_str()),
            "PFT_COMPLETION_OUTPUT_MISMATCH",
        )?;
        self.check_native_money_observation_epoch(epoch)?;
        ensure(
            self.task_operation_pins_v1()? == pins
                && self.read_task_operation_reconciliations_v2(&pins)? == records,
            "PFT_COMPLETION_OWNER_CHANGED",
        )?;
        ensure(
            journal
                .verify_checkpoint(&checkpoint)
                .map_err(budget_error)?
                == checkpoint,
            "PFT_COMPLETION_JOURNAL_CHANGED",
        )?;
        let observation = NativePftTaskCompletionObservationV1 {
            result,
            output_commitment,
            result_head: result_head.ok_or("PFT_COMPLETION_RESULT_HEAD_REQUIRED")?,
            result_count,
            native_head: epoch.0,
            native_generation: epoch.1,
            checkpoint,
            consumer_epoch,
            paid_task,
        };
        ensure(
            canonical(&observation.report())?.len() <= 65_536,
            "PFT_COMPLETION_REPORT_CAPACITY",
        )?;
        self.check_native_money_observation_epoch(epoch)?;
        Ok(observation)
    }
}

// Test-only owner changes after the original V3 read, before the return fences.
// There is no callback, environment switch or public setter in production.
#[cfg(all(test, unix))]
thread_local! {
    static AFTER_PAID_HOOK: std::cell::RefCell<Option<Box<dyn FnOnce()>>> =
        const { std::cell::RefCell::new(None) };
}

#[cfg(all(test, unix))]
fn run_after_paid_hook() {
    let hook = AFTER_PAID_HOOK.with(|slot| slot.borrow_mut().take());
    if let Some(hook) = hook {
        hook();
    }
}

#[cfg(all(test, unix))]
pub(super) fn with_after_paid_hook<T>(
    hook: impl FnOnce() + 'static,
    operation: impl FnOnce() -> T,
) -> T {
    struct Reset;
    impl Drop for Reset {
        fn drop(&mut self) {
            AFTER_PAID_HOOK.with(|slot| *slot.borrow_mut() = None);
        }
    }
    AFTER_PAID_HOOK.with(|slot| {
        assert!(slot.borrow().is_none(), "nested PFT completion test hook");
        *slot.borrow_mut() = Some(Box::new(hook));
    });
    let _reset = Reset;
    operation()
}
