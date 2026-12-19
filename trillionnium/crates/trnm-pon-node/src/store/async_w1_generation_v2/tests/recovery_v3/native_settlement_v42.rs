//! GS42 through the real Node/V3 signed recovery owner and native signed
//! TaskSettle wire. Verifier/clock fixtures remain explicit; these tests make
//! no live provider, independent-custody or production activation claim.
use super::*;

fn receipt_on_chain(
    f: &Fixture,
    node: &mut Node,
    runtime: &mut Runtime,
) -> (Hash, Hash, Vec<u8>, u64) {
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
    let balance = balance(node, f.statement.provider);
    (reserved, receipt_head, wire, balance)
}

#[test]
fn native_v42_signed_settlement_new_pending_done_reorg_and_cold_recovery_preserve_history() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let (reserved, receipt, wire, before_balance) = receipt_on_chain(&f, &mut node, &mut runtime);
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    let before = owner.historical_readback(f.id).unwrap();
    let signed_before = f.external.client().current().unwrap();
    let mut invalid = wire.clone();
    assert!(invalid.pop().is_some());
    assert!(owner.prepare_settlement(f.id, invalid).is_err());
    assert_eq!(owner.historical_readback(f.id).unwrap(), before);
    assert_eq!(f.external.client().current().unwrap(), signed_before);
    assert!(!owner.is_quarantined());
    assert!(matches!(
        owner.prepare_settlement(f.id, wire.clone()).unwrap(),
        DispatchDecisionV2::New
    ));
    let pending = owner.historical_readback(f.id).unwrap();
    assert_eq!(pending.settlement.as_ref().unwrap().exact_wire, wire);
    assert!(pending.historical_payment.is_none());
    let signed_pending = f.external.client().current().unwrap();
    assert_eq!(signed_pending.sequence, signed_before.sequence + 1);
    assert!(matches!(
        owner.prepare_settlement(f.id, wire.clone()).unwrap(),
        DispatchDecisionV2::Pending
    ));
    assert_eq!(f.external.client().current().unwrap(), signed_pending);
    assert_eq!(owner.historical_readback(f.id).unwrap(), pending);
    let mut different = wire.clone();
    different.push(0);
    assert!(owner.prepare_settlement(f.id, different).is_err());
    assert_eq!(owner.historical_readback(f.id).unwrap(), pending);
    drop(owner);
    assert_eq!(balance(&node, f.statement.provider), before_balance);
    mine(&mut node, receipt, vec![wire.clone()]);
    assert_eq!(balance(&node, f.statement.provider), before_balance + 1000);
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    owner.record_payment(f.id).unwrap();
    let paid = owner.historical_readback(f.id).unwrap();
    assert!(paid.historical_payment.is_some());
    let signed_paid = f.external.client().current().unwrap();
    assert!(matches!(
        owner.prepare_settlement(f.id, wire.clone()).unwrap(),
        DispatchDecisionV2::Done
    ));
    assert_eq!(f.external.client().current().unwrap(), signed_paid);
    drop(owner);
    let fork2 = mine(&mut node, reserved, vec![]);
    let fork3 = mine(&mut node, fork2, vec![]);
    mine(&mut node, fork3, vec![]);
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(owner.reobserve_payment(f.id).is_err());
    assert!(matches!(
        owner.prepare_settlement(f.id, wire.clone()).unwrap(),
        DispatchDecisionV2::Done
    ));
    assert_eq!(owner.historical_readback(f.id).unwrap(), paid);
    assert_eq!(f.external.client().current().unwrap(), signed_paid);
    drop(owner);
    drop(node);
    let mut node = f.node();
    let mut cold = f.owner(&mut node, &mut runtime).unwrap();
    assert!(matches!(
        cold.prepare_settlement(f.id, wire).unwrap(),
        DispatchDecisionV2::Done
    ));
    assert_eq!(cold.historical_readback(f.id).unwrap(), paid);
    assert_eq!(f.external.client().current().unwrap(), signed_paid);
    assert!(!cold.is_quarantined());
}

#[test]
fn native_v42_lost_signed_ack_recovers_the_exact_pending_intent_without_submission() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let (_, _, wire, before_balance) = receipt_on_chain(&f, &mut node, &mut runtime);
    let before = f.external.client().current().unwrap();
    *f.external.cut.lock().unwrap() = Some(Cut::AfterCas(before.sequence + 1));
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(owner.prepare_settlement(f.id, wire.clone()).is_err());
    assert!(owner.is_quarantined());
    let pending = owner.historical_readback(f.id).unwrap();
    assert_eq!(pending.settlement.as_ref().unwrap().exact_wire, wire);
    assert!(pending.historical_payment.is_none());
    let signed = f.external.client().current().unwrap();
    assert_eq!(signed.sequence, before.sequence + 1);
    drop(owner);
    drop(node);
    let mut node = f.node();
    let mut recovered = f.owner(&mut node, &mut runtime).unwrap();
    assert!(matches!(
        recovered.prepare_settlement(f.id, wire).unwrap(),
        DispatchDecisionV2::Pending
    ));
    assert_eq!(recovered.historical_readback(f.id).unwrap(), pending);
    assert_eq!(f.external.client().current().unwrap(), signed);
    assert!(!recovered.is_quarantined());
    drop(recovered);
    assert_eq!(balance(&node, f.statement.provider), before_balance);
}

#[test]
fn native_v42_restored_pre_intent_journal_cannot_pass_the_retained_signed_fence() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let (_, _, wire, _) = receipt_on_chain(&f, &mut node, &mut runtime);
    let old = f.external.client().current().unwrap();
    let path = f.local().join("m12.sqlite");
    let backup = f.directory.path().join("pre-settlement.sqlite");
    assert!(!f.local().join("m12.sqlite-wal").exists());
    std::fs::copy(&path, &backup).unwrap();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(matches!(
        owner.prepare_settlement(f.id, wire.clone()).unwrap(),
        DispatchDecisionV2::New
    ));
    assert_eq!(
        owner
            .historical_readback(f.id)
            .unwrap()
            .settlement
            .unwrap()
            .exact_wire,
        wire
    );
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
