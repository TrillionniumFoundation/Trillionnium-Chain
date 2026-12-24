//! GP41 through the actual Node/V3 signed recovery owner and ordinary native
//! task payment. The inherited verifier/clock are explicit fixtures; these
//! tests make no live provider or independent-custody qualification claim.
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
fn native_v41_canonical_payment_replay_reorg_and_cold_recovery_preserve_signed_history() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let (reserved, before_balance) = settle_on_chain(&f, &mut node, &mut runtime);
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(owner
        .historical_readback(f.id)
        .unwrap()
        .historical_payment
        .is_none());
    owner.record_payment(f.id).unwrap();
    let paid = owner.historical_readback(f.id).unwrap();
    let payment = paid.historical_payment.as_ref().unwrap();
    assert_eq!(payment.gross_escrow_debit, 1000);
    assert_eq!(payment.beneficiary_credit, 1000);
    assert_eq!(payment.beneficiary, f.statement.provider);
    let signed = f.external.client().current().unwrap();
    owner.record_payment(f.id).unwrap();
    assert_eq!(owner.historical_readback(f.id).unwrap(), paid);
    assert_eq!(f.external.client().current().unwrap(), signed);
    assert!(!owner.is_quarantined());
    drop(owner);
    assert_eq!(balance(&node, f.statement.provider), before_balance + 1000);

    let fork2 = mine(&mut node, reserved, vec![]);
    let fork3 = mine(&mut node, fork2, vec![]);
    mine(&mut node, fork3, vec![]);
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(owner.reobserve_payment(f.id).is_err());
    // Historical replay must not requery the now-absent canonical payment.
    owner.record_payment(f.id).unwrap();
    assert_eq!(owner.historical_readback(f.id).unwrap(), paid);
    assert_eq!(f.external.client().current().unwrap(), signed);
    drop(owner);
    drop(node);
    let mut node = f.node();
    let mut cold = f.owner(&mut node, &mut runtime).unwrap();
    cold.record_payment(f.id).unwrap();
    assert_eq!(cold.historical_readback(f.id).unwrap(), paid);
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
fn native_v41_lost_signed_ack_recovers_the_recorded_payment_without_another_effect() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let (_, before_balance) = settle_on_chain(&f, &mut node, &mut runtime);
    let before = f.external.client().current().unwrap();
    *f.external.cut.lock().unwrap() = Some(Cut::AfterCas(before.sequence + 1));
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(owner.record_payment(f.id).is_err());
    assert!(owner.is_quarantined());
    let paid = owner.historical_readback(f.id).unwrap();
    assert!(paid.historical_payment.is_some());
    let signed = f.external.client().current().unwrap();
    assert_eq!(signed.sequence, before.sequence + 1);
    drop(owner);
    drop(node);
    let mut node = f.node();
    let mut recovered = f.owner(&mut node, &mut runtime).unwrap();
    recovered.record_payment(f.id).unwrap();
    assert_eq!(recovered.historical_readback(f.id).unwrap(), paid);
    assert_eq!(f.external.client().current().unwrap(), signed);
    assert!(!recovered.is_quarantined());
    drop(recovered);
    assert_eq!(balance(&node, f.statement.provider), before_balance + 1000);
}

#[test]
fn native_v41_restored_pre_payment_journal_cannot_pass_the_retained_signed_fence() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    settle_on_chain(&f, &mut node, &mut runtime);
    let old = f.external.client().current().unwrap();
    let path = f.local().join("m12.sqlite");
    let backup = f.directory.path().join("pre-payment.sqlite");
    // All local M12 handles have closed and checkpointed their WAL.
    assert!(!f.local().join("m12.sqlite-wal").exists());
    std::fs::copy(&path, &backup).unwrap();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    owner.record_payment(f.id).unwrap();
    let paid = owner.historical_readback(f.id).unwrap();
    assert!(paid.historical_payment.is_some());
    let signed = f.external.client().current().unwrap();
    assert_eq!(signed.sequence, old.sequence + 1);
    drop(owner);
    drop(node);
    assert!(!f.local().join("m12.sqlite-wal").exists());
    std::fs::copy(&backup, &path).unwrap();
    let physical = f.store().recovery_checkpoint_v3().unwrap();
    assert_eq!((physical.sequence, physical.root), (old.sequence, old.root));
    let mut node = f.node();
    assert!(f.owner(&mut node, &mut runtime).is_err());
    assert_eq!(f.external.client().current().unwrap(), signed);
}
