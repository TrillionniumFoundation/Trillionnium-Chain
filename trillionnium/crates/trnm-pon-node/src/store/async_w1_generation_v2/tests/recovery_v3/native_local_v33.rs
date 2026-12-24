//! Real Node/V3 ownership around the explicitly selected HIA local mutations.
//! The existing runtime/verifier fixtures do not claim real provider effects.
use super::*;

#[test]
fn native_v33_local_sequence_and_cold_replays_retain_actual_v3_ownership() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    let calls = f.external.calls.load(Ordering::SeqCst);
    assert!(matches!(
        owner.begin(f.id).unwrap(),
        DispatchDecisionV2::New
    ));
    let bound = job(&f.statement);
    owner.bind_job(f.id, bound.clone()).unwrap();
    owner.cancel(f.id, [71; 32]).unwrap();
    let failure = owner.reconcile_terminal_failure(f.id).unwrap();
    assert_eq!(failure.kind, FailureKindV2::Unknown);
    assert!(failure.consumed.is_none());
    assert_eq!(f.external.calls.load(Ordering::SeqCst) - calls, 8);
    assert!(!owner.is_quarantined());
    let before = owner.historical_readback(f.id).unwrap();
    assert_eq!(before.job, Some(bound.clone()));
    assert_eq!(before.cancellation, Some([71; 32]));
    assert_eq!(before.failure, Some(failure.clone()));
    assert_eq!(before.resource_charge, f.statement.resource_cap);
    assert!(before.settlement.is_none() && before.historical_payment.is_none());
    drop(owner);
    drop(node);
    assert_eq!(runtime.terminal_calls, 1);
    let physical = f.store().recovery_checkpoint_v3().unwrap();
    let signed = f.external.client().current().unwrap();
    assert_eq!(physical.sequence, 6);
    assert_eq!(
        (physical.sequence, physical.root),
        (signed.sequence, signed.root)
    );
    let mut node = f.node();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    let calls = f.external.calls.load(Ordering::SeqCst);
    owner.bind_job(f.id, bound).unwrap();
    owner.cancel(f.id, [0; 32]).unwrap();
    assert_eq!(owner.reconcile_terminal_failure(f.id).unwrap(), failure);
    assert_eq!(f.external.calls.load(Ordering::SeqCst) - calls, 3);
    assert_eq!(owner.historical_readback(f.id).unwrap(), before);
    assert!(!owner.is_quarantined());
    drop(owner);
    assert_eq!(runtime.terminal_calls, 1);
    assert_eq!(f.external.client().current().unwrap(), signed);
}

#[test]
fn native_v33_lost_bind_job_ack_cold_replays_the_same_binding_without_new_cas() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(matches!(
        owner.begin(f.id).unwrap(),
        DispatchDecisionV2::New
    ));
    let bound = job(&f.statement);
    *f.external.cut.lock().unwrap() = Some(Cut::AfterCas(4));
    assert!(owner.bind_job(f.id, bound.clone()).is_err());
    assert!(f.external.cut.lock().unwrap().is_none());
    assert!(owner.is_quarantined());
    assert_eq!(
        owner.historical_readback(f.id).unwrap().job,
        Some(bound.clone())
    );
    drop(owner);
    drop(node);
    let mut node = f.node();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    let calls = f.external.calls.load(Ordering::SeqCst);
    owner.bind_job(f.id, bound.clone()).unwrap();
    assert_eq!(f.external.calls.load(Ordering::SeqCst) - calls, 1);
    assert!(!owner.is_quarantined());
    assert_eq!(owner.historical_readback(f.id).unwrap().job, Some(bound));
    drop(owner);
    let physical = f.store().recovery_checkpoint_v3().unwrap();
    let signed = f.external.client().current().unwrap();
    assert_eq!(physical.sequence, 4);
    assert_eq!(
        (physical.sequence, physical.root),
        (signed.sequence, signed.root)
    );
}

#[test]
fn native_v33_lost_terminal_ack_preserves_one_actual_reconciliation_on_reopen() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(matches!(
        owner.begin(f.id).unwrap(),
        DispatchDecisionV2::New
    ));
    owner.bind_job(f.id, job(&f.statement)).unwrap();
    *f.external.cut.lock().unwrap() = Some(Cut::AfterCas(5));
    assert!(owner.reconcile_terminal_failure(f.id).is_err());
    assert!(f.external.cut.lock().unwrap().is_none());
    assert!(owner.is_quarantined());
    let observed = owner.historical_readback(f.id).unwrap();
    let failure = observed.failure.clone().unwrap();
    assert_eq!(failure.kind, FailureKindV2::Unknown);
    assert!(failure.consumed.is_none());
    drop(owner);
    drop(node);
    assert_eq!(runtime.terminal_calls, 1);
    let mut node = f.node();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    let calls = f.external.calls.load(Ordering::SeqCst);
    assert_eq!(owner.reconcile_terminal_failure(f.id).unwrap(), failure);
    assert_eq!(f.external.calls.load(Ordering::SeqCst) - calls, 1);
    assert!(!owner.is_quarantined());
    assert_eq!(owner.historical_readback(f.id).unwrap(), observed);
    drop(owner);
    assert_eq!(runtime.terminal_calls, 1);
    let physical = f.store().recovery_checkpoint_v3().unwrap();
    let signed = f.external.client().current().unwrap();
    assert_eq!(physical.sequence, 5);
    assert_eq!(
        (physical.sequence, physical.root),
        (signed.sequence, signed.root)
    );
}

#[test]
fn native_v33_held_writer_fence_blocks_binding_after_actual_current() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(matches!(
        owner.begin(f.id).unwrap(),
        DispatchDecisionV2::New
    ));
    let before = f.external.client().current().unwrap();
    let path = f.local().join("m12.sqlite");
    let configuration = f.config.clone();
    let id = f.id;
    *f.external.after_current.lock().unwrap() = Some(Box::new(move || {
        NativeGenerationStoreV2::open(&path, configuration)
            .unwrap()
            .cancel(id, [72; 32])
            .unwrap();
    }));
    let error = owner.bind_job(f.id, job(&f.statement)).unwrap_err();
    assert!(error
        .to_string()
        .contains("GENERATION_RECOVERY_TRANSACTION_HEAD"));
    assert!(owner.is_quarantined());
    let after = owner.historical_readback(f.id).unwrap();
    assert!(after.job.is_none());
    assert_eq!(after.cancellation, Some([72; 32]));
    assert_eq!(f.external.client().current().unwrap(), before);
}
