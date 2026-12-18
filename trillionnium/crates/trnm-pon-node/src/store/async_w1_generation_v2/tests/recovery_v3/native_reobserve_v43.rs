//! GR43 current payment readback through the actual Node/V3 signed recovery
//! owner and canonical native task payment. Verifier/clock are explicit test
//! fixtures; no live provider or independent custody qualification is claimed.
use super::*;

fn settle_on_chain(f: &Fixture, node: &mut Node, runtime: &mut Runtime) -> (Hash, u64) {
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
    let pending = owner.historical_readback(f.id).unwrap();
    let signed_before = f.external.client().current().unwrap();
    assert!(owner.record_payment(f.id).is_err());
    assert_eq!(owner.historical_readback(f.id).unwrap(), pending);
    assert_eq!(f.external.client().current().unwrap(), signed_before);
    assert!(!owner.is_quarantined());
    drop(owner);
    mine(node, receipt_head, vec![wire]);
    assert_eq!(balance(node, f.statement.provider), before_balance + 1000);
    (reserved, before_balance)
}

#[test]
fn native_v43_current_and_advanced_canonical_payment_reads_preserve_signed_checkpoint() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let (_, before_balance) = settle_on_chain(&f, &mut node, &mut runtime);
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    owner.record_payment(f.id).unwrap();
    let history = owner.historical_readback(f.id).unwrap();
    let historical = history.historical_payment.as_ref().unwrap();
    let signed = f.external.client().current().unwrap();
    assert_eq!(owner.reobserve_payment(f.id).unwrap(), *historical);
    assert_eq!(owner.reobserve_payment(f.id).unwrap(), *historical);
    assert_eq!(owner.historical_readback(f.id).unwrap(), history);
    assert_eq!(f.external.client().current().unwrap(), signed);
    assert!(!owner.is_quarantined());
    drop(owner);
    let previous = node.active().unwrap().0;
    mine(&mut node, previous, vec![]);
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    let current = owner.reobserve_payment(f.id).unwrap();
    assert!(current.anchor.generation > historical.anchor.generation);
    assert_eq!(current.operation, historical.operation);
    assert_eq!(current.gross_escrow_debit, 1000);
    assert_eq!(current.beneficiary_credit, 1000);
    assert_eq!(owner.historical_readback(f.id).unwrap(), history);
    assert_eq!(f.external.client().current().unwrap(), signed);
    drop(owner);
    drop(node);
    let mut node = f.node();
    let mut cold = f.owner(&mut node, &mut runtime).unwrap();
    assert_eq!(cold.reobserve_payment(f.id).unwrap(), current);
    assert_eq!(cold.historical_readback(f.id).unwrap(), history);
    assert_eq!(f.external.client().current().unwrap(), signed);
    assert!(!cold.is_quarantined());
    drop(cold);
    assert_eq!(balance(&node, f.statement.provider), before_balance + 1000);
    let physical = f.store().recovery_checkpoint_v3().unwrap();
    assert_eq!(
        (physical.sequence, physical.root),
        (signed.sequence, signed.root)
    );
}

#[test]
fn native_v43_reorganized_payment_refuses_readback_without_replacing_signed_history() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let (reserved, _) = settle_on_chain(&f, &mut node, &mut runtime);
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    owner.record_payment(f.id).unwrap();
    let history = owner.historical_readback(f.id).unwrap();
    let signed = f.external.client().current().unwrap();
    assert!(owner.reobserve_payment(f.id).is_ok());
    drop(owner);
    let fork2 = mine(&mut node, reserved, vec![]);
    let fork3 = mine(&mut node, fork2, vec![]);
    mine(&mut node, fork3, vec![]);
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(owner.reobserve_payment(f.id).is_err());
    assert_eq!(owner.historical_readback(f.id).unwrap(), history);
    assert_eq!(f.external.client().current().unwrap(), signed);
    assert!(!owner.is_quarantined());
    owner.record_payment(f.id).unwrap();
    assert_eq!(owner.historical_readback(f.id).unwrap(), history);
    assert_eq!(f.external.client().current().unwrap(), signed);
    drop(owner);
    drop(node);
    let mut node = f.node();
    let mut cold = f.owner(&mut node, &mut runtime).unwrap();
    assert!(cold.reobserve_payment(f.id).is_err());
    assert_eq!(cold.historical_readback(f.id).unwrap(), history);
    assert_eq!(f.external.client().current().unwrap(), signed);
    assert!(!cold.is_quarantined());
    drop(cold);
    let physical = f.store().recovery_checkpoint_v3().unwrap();
    assert_eq!(
        (physical.sequence, physical.root),
        (signed.sequence, signed.root)
    );
}

#[test]
fn native_v43_lost_payment_ack_recovers_then_reads_without_another_signed_advance() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let (_, before_balance) = settle_on_chain(&f, &mut node, &mut runtime);
    let before = f.external.client().current().unwrap();
    *f.external.cut.lock().unwrap() = Some(Cut::AfterCas(before.sequence + 1));
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(owner.record_payment(f.id).is_err());
    assert!(owner.is_quarantined());
    let history = owner.historical_readback(f.id).unwrap();
    assert!(history.historical_payment.is_some());
    let signed = f.external.client().current().unwrap();
    assert_eq!(signed.sequence, before.sequence + 1);
    assert!(owner.reobserve_payment(f.id).is_err());
    assert_eq!(owner.historical_readback(f.id).unwrap(), history);
    assert_eq!(f.external.client().current().unwrap(), signed);
    drop(owner);
    drop(node);
    let mut node = f.node();
    let mut recovered = f.owner(&mut node, &mut runtime).unwrap();
    assert_eq!(
        recovered.reobserve_payment(f.id).unwrap(),
        *history.historical_payment.as_ref().unwrap()
    );
    assert_eq!(recovered.historical_readback(f.id).unwrap(), history);
    assert_eq!(f.external.client().current().unwrap(), signed);
    assert!(!recovered.is_quarantined());
    drop(recovered);
    assert_eq!(balance(&node, f.statement.provider), before_balance + 1000);
    let physical = f.store().recovery_checkpoint_v3().unwrap();
    assert_eq!(
        (physical.sequence, physical.root),
        (signed.sequence, signed.root)
    );
}
