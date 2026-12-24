//! V44 readback through real Node transactions and the ML-DSA V3 witness.
//! Provider, verifier and clock remain explicit inherited fixtures. The local
//! directories share a host; these tests do not establish fresh provider work,
//! independent custody, verifier qualification or production activation.
use super::*;
use trnm_service_settlement::native_generation_budget_v2::GenerationReadbackV2;

fn assert_nine_fields(actual: &GenerationReadbackV2, expected: &GenerationReadbackV2) {
    // Keep the public record exhaustive without adding a Node dependency or
    // inventing a second wire codec. Native Borsh bytes are checked by M12.
    let GenerationReadbackV2 {
        statement,
        dispatch_intent,
        job,
        verified,
        failure,
        cancellation,
        settlement,
        historical_payment,
        resource_charge,
    } = actual;
    assert_eq!(statement, &expected.statement);
    assert_eq!(dispatch_intent, &expected.dispatch_intent);
    assert_eq!(job, &expected.job);
    assert_eq!(verified, &expected.verified);
    assert_eq!(failure, &expected.failure);
    assert_eq!(cancellation, &expected.cancellation);
    assert_eq!(settlement, &expected.settlement);
    assert_eq!(historical_payment, &expected.historical_payment);
    assert_eq!(resource_charge, &expected.resource_charge);
}

fn settle_canonically(f: &Fixture, node: &mut Node, runtime: &mut Runtime) -> (Hash, Vec<u8>, u64) {
    let reserved = node.active().unwrap().0;
    let mut owner = f.owner(node, runtime).unwrap();
    assert!(matches!(
        owner.begin(f.id).unwrap(),
        DispatchDecisionV2::New
    ));
    owner.bind_job(f.id, job(&f.statement)).unwrap();
    owner.verify(f.id, &evidence()).unwrap();
    drop(owner);
    let mut payload = f.statement.task.to_vec();
    payload.extend(f.id);
    let receipt = signed(&node.settings, 1, 1, 4, payload.clone());
    let receipt_head = mine(node, reserved, vec![receipt]);
    let wire = signed(&node.settings, 0, 2, 5, payload);
    let before_balance = balance(node, f.statement.provider);
    let mut owner = f.owner(node, runtime).unwrap();
    assert!(matches!(
        owner.prepare_settlement(f.id, wire.clone()).unwrap(),
        DispatchDecisionV2::New
    ));
    let pending = owner.readback_current(f.id).unwrap();
    assert_eq!(pending.settlement.as_ref().unwrap().exact_wire, wire);
    assert!(pending.historical_payment.is_none());
    drop(owner);
    mine(node, receipt_head, vec![wire.clone()]);
    assert_eq!(balance(node, f.statement.provider), before_balance + 1000);
    (reserved, wire, before_balance)
}

fn assert_paid(value: &GenerationReadbackV2, f: &Fixture, wire: &[u8]) {
    assert_eq!(value.statement, f.statement);
    assert!(value.dispatch_intent);
    assert_eq!(value.job, Some(job(&f.statement)));
    let verified = value.verified.as_ref().unwrap();
    assert!(value.failure.is_none());
    assert!(value.cancellation.is_none());
    assert_eq!(value.settlement.as_ref().unwrap().exact_wire, wire);
    let payment = value.historical_payment.as_ref().unwrap();
    assert_eq!(payment.gross_escrow_debit, 1000);
    assert_eq!(payment.beneficiary_credit, 1000);
    assert_eq!(payment.beneficiary, f.statement.provider);
    assert_eq!(value.resource_charge, verified.consumed);
    assert_ne!(value.resource_charge, f.statement.resource_cap);
}

#[test]
fn native_v44_signed_payment_history_keeps_all_nine_fields_across_reorg_and_cold_readback() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let (reserved, wire, before_balance) = settle_canonically(&f, &mut node, &mut runtime);
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    owner.record_payment(f.id).unwrap();
    let paid = owner.readback_current(f.id).unwrap();
    assert_paid(&paid, &f, &wire);
    let anchored = f.external.client().current().unwrap();
    let calls = f.external.calls.load(Ordering::SeqCst);
    assert_eq!(owner.historical_readback(f.id).unwrap(), paid);
    assert_eq!(f.external.calls.load(Ordering::SeqCst), calls);
    assert_nine_fields(&owner.readback_current(f.id).unwrap(), &paid);
    owner.record_payment(f.id).unwrap();
    assert_eq!(f.external.client().current().unwrap(), anchored);
    drop(owner);
    assert_eq!(balance(&node, f.statement.provider), before_balance + 1000);

    let fork2 = mine(&mut node, reserved, vec![]);
    let fork3 = mine(&mut node, fork2, vec![]);
    mine(&mut node, fork3, vec![]);
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(owner.reobserve_payment(f.id).is_err());
    assert_eq!(owner.readback_current(f.id).unwrap(), paid);
    assert_nine_fields(&owner.historical_readback(f.id).unwrap(), &paid);
    assert!(!owner.is_quarantined());
    assert_eq!(f.external.client().current().unwrap(), anchored);
    drop(owner);
    drop(node);

    let mut node = f.node();
    let mut cold = f.owner(&mut node, &mut runtime).unwrap();
    assert_eq!(cold.readback_current(f.id).unwrap(), paid);
    assert_nine_fields(&cold.historical_readback(f.id).unwrap(), &paid);
    assert_eq!(f.external.client().current().unwrap(), anchored);
    assert!(!cold.is_quarantined());
    drop(cold);
    let physical = f.store().recovery_checkpoint_v3().unwrap();
    assert_eq!(
        (physical.sequence, physical.root),
        (anchored.sequence, anchored.root)
    );
}

#[test]
fn native_v44_unknown_record_and_unavailable_witness_preserve_history_without_clearing_quarantine()
{
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    let prepared = owner.readback_current(f.id).unwrap();
    let anchored = f.external.client().current().unwrap();
    let missing = [0; 32];
    assert_ne!(missing, f.id);
    for error in [
        owner.historical_readback(missing).unwrap_err(),
        owner.readback_current(missing).unwrap_err(),
    ] {
        assert!(error.to_string().contains("GENERATION_UNKNOWN"));
    }
    assert!(!owner.is_quarantined());
    assert_eq!(owner.readback_current(f.id).unwrap(), prepared);
    assert_eq!(f.external.client().current().unwrap(), anchored);

    f.external.offline.store(true, Ordering::SeqCst);
    assert!(owner.readback_current(f.id).is_err());
    assert!(owner.is_quarantined());
    let calls = f.external.calls.load(Ordering::SeqCst);
    assert_nine_fields(&owner.historical_readback(f.id).unwrap(), &prepared);
    assert!(owner
        .historical_readback(missing)
        .unwrap_err()
        .to_string()
        .contains("GENERATION_UNKNOWN"));
    f.external.offline.store(false, Ordering::SeqCst);
    assert!(owner
        .readback_current(f.id)
        .unwrap_err()
        .to_string()
        .contains("GENERATION_RECOVERY_QUARANTINED"));
    assert_eq!(f.external.calls.load(Ordering::SeqCst), calls);
    assert!(owner.is_quarantined());
    drop(owner);
    drop(node);
    let mut node = f.node();
    let mut cold = f.owner(&mut node, &mut runtime).unwrap();
    assert_eq!(cold.readback_current(f.id).unwrap(), prepared);
    assert_eq!(f.external.client().current().unwrap(), anchored);
    assert!(!cold.is_quarantined());
}

#[test]
fn native_v44_lost_payment_ack_preserves_nine_fields_until_signed_cold_recovery() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let (_, wire, before_balance) = settle_canonically(&f, &mut node, &mut runtime);
    let before = f.external.client().current().unwrap();
    *f.external.cut.lock().unwrap() = Some(Cut::AfterCas(before.sequence + 1));
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(owner.record_payment(f.id).is_err());
    assert!(owner.is_quarantined());
    assert!(f.external.cut.lock().unwrap().is_none());
    let paid = owner.historical_readback(f.id).unwrap();
    assert_paid(&paid, &f, &wire);
    let anchored = f.external.client().current().unwrap();
    assert_eq!(anchored.sequence, before.sequence + 1);
    let calls = f.external.calls.load(Ordering::SeqCst);
    assert!(owner
        .readback_current(f.id)
        .unwrap_err()
        .to_string()
        .contains("GENERATION_RECOVERY_QUARANTINED"));
    assert_nine_fields(&owner.historical_readback(f.id).unwrap(), &paid);
    assert_eq!(f.external.calls.load(Ordering::SeqCst), calls);
    assert!(owner.is_quarantined());
    drop(owner);
    drop(node);

    let mut node = f.node();
    let mut cold = f.owner(&mut node, &mut runtime).unwrap();
    assert_eq!(cold.readback_current(f.id).unwrap(), paid);
    assert_nine_fields(&cold.historical_readback(f.id).unwrap(), &paid);
    cold.record_payment(f.id).unwrap();
    assert_eq!(cold.readback_current(f.id).unwrap(), paid);
    assert_eq!(f.external.client().current().unwrap(), anchored);
    assert!(!cold.is_quarantined());
    drop(cold);
    assert_eq!(balance(&node, f.statement.provider), before_balance + 1000);
    let physical = f.store().recovery_checkpoint_v3().unwrap();
    assert_eq!(
        (physical.sequence, physical.root),
        (anchored.sequence, anchored.root)
    );
}

#[test]
fn native_v44_cancelled_terminal_failure_keeps_full_charge_and_all_optional_fields() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(matches!(
        owner.begin(f.id).unwrap(),
        DispatchDecisionV2::New
    ));
    owner.bind_job(f.id, job(&f.statement)).unwrap();
    owner.cancel(f.id, [55; 32]).unwrap();
    let failure = owner.reconcile_terminal_failure(f.id).unwrap();
    assert_eq!(failure.kind, FailureKindV2::Unknown);
    assert!(failure.consumed.is_none());
    let terminal = owner.readback_current(f.id).unwrap();
    let expected = GenerationReadbackV2 {
        statement: f.statement.clone(),
        dispatch_intent: true,
        job: Some(job(&f.statement)),
        verified: None,
        failure: Some(failure.clone()),
        cancellation: Some([55; 32]),
        settlement: None,
        historical_payment: None,
        resource_charge: f.statement.resource_cap.clone(),
    };
    assert_eq!(terminal, expected);
    let anchored = f.external.client().current().unwrap();
    assert_nine_fields(&owner.historical_readback(f.id).unwrap(), &expected);
    assert_nine_fields(&owner.readback_current(f.id).unwrap(), &expected);
    assert_eq!(f.external.client().current().unwrap(), anchored);
    drop(owner);
    assert_eq!(runtime.terminal_calls, 1);
    drop(node);

    let mut node = f.node();
    let mut cold = f.owner(&mut node, &mut runtime).unwrap();
    assert_eq!(cold.reconcile_terminal_failure(f.id).unwrap(), failure);
    assert_eq!(cold.readback_current(f.id).unwrap(), expected);
    assert_nine_fields(&cold.historical_readback(f.id).unwrap(), &expected);
    assert_eq!(f.external.client().current().unwrap(), anchored);
    drop(cold);
    assert_eq!(runtime.terminal_calls, 1);
}

#[test]
fn native_v44_changed_sqlite_head_after_signed_read_refuses_before_unknown_record_lookup() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    let mut expected = owner.readback_current(f.id).unwrap();
    expected.cancellation = Some([61; 32]);
    let anchored = f.external.client().current().unwrap();
    let path = f.local().join("m12.sqlite");
    let config = f.config.clone();
    let id = f.id;
    *f.external.after_current.lock().unwrap() = Some(Box::new(move || {
        // The actual second SQLite connection has no V3 witness authority.
        NativeGenerationStoreV2::open(&path, config)
            .unwrap()
            .cancel(id, [61; 32])
            .unwrap();
    }));
    let missing = [0; 32];
    assert_ne!(missing, f.id);
    assert!(owner
        .readback_current(missing)
        .unwrap_err()
        .to_string()
        .contains("GENERATION_RECOVERY_TRANSACTION_HEAD"));
    assert!(f.external.after_current.lock().unwrap().is_none());
    // The failed read released its ephemeral fence. It did not authenticate
    // or advance the independently committed local cancellation.
    assert_eq!(owner.historical_readback(f.id).unwrap(), expected);
    assert_nine_fields(&owner.historical_readback(f.id).unwrap(), &expected);
    assert_eq!(f.external.client().current().unwrap(), anchored);
    assert!(owner
        .readback_current(f.id)
        .unwrap_err()
        .to_string()
        .contains("GENERATION_RECOVERY_ROLLBACK_OR_UNWITNESSED"));
    assert!(owner.is_quarantined());
    assert_eq!(owner.historical_readback(f.id).unwrap(), expected);
    drop(owner);
    drop(node);
    let mut node = f.node();
    assert!(f
        .owner(&mut node, &mut runtime)
        .err()
        .unwrap()
        .to_string()
        .contains("GENERATION_RECOVERY_ROLLBACK_OR_UNWITNESSED"));
    assert_eq!(f.external.client().current().unwrap(), anchored);
}
