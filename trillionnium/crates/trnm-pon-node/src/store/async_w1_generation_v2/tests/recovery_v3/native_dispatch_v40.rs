//! The actual Node/V3 recovery owner around the explicitly selected HIA BEGIN.
//! The inherited runtime fixtures do not establish live provider execution.
use super::*;

#[test]
fn native_v40_new_pending_done_and_cold_replay_preserve_signed_ownership() {
    let fixture = Fixture::prepared();
    let mut node = fixture.node();
    let mut runtime = fixture.runtime();
    let mut owner = fixture.owner(&mut node, &mut runtime).unwrap();
    assert!(matches!(
        owner.begin(fixture.id).unwrap(),
        DispatchDecisionV2::New
    ));
    let pending = owner.historical_readback(fixture.id).unwrap();
    assert!(pending.dispatch_intent);
    assert_eq!(pending.resource_charge, fixture.statement.resource_cap);
    let signed = fixture.external.client().current().unwrap();
    assert!(matches!(
        owner.begin(fixture.id).unwrap(),
        DispatchDecisionV2::Pending
    ));
    assert_eq!(fixture.external.client().current().unwrap(), signed);
    assert_eq!(owner.historical_readback(fixture.id).unwrap(), pending);
    owner.cancel(fixture.id, [73; 32]).unwrap();
    let cancelled = owner.historical_readback(fixture.id).unwrap();
    assert_eq!(cancelled.cancellation, Some([73; 32]));
    assert_eq!(cancelled.resource_charge, fixture.statement.resource_cap);
    let terminal = fixture.external.client().current().unwrap();
    assert!(matches!(
        owner.begin(fixture.id).unwrap(),
        DispatchDecisionV2::Done
    ));
    assert_eq!(fixture.external.client().current().unwrap(), terminal);
    assert!(!owner.is_quarantined());
    drop(owner);
    drop(node);
    let mut node = fixture.node();
    let mut recovered = fixture.owner(&mut node, &mut runtime).unwrap();
    assert!(matches!(
        recovered.begin(fixture.id).unwrap(),
        DispatchDecisionV2::Done
    ));
    assert_eq!(
        recovered.historical_readback(fixture.id).unwrap(),
        cancelled
    );
    assert_eq!(fixture.external.client().current().unwrap(), terminal);
    assert!(!recovered.is_quarantined());
    drop(recovered);
    let physical = fixture.store().recovery_checkpoint_v3().unwrap();
    assert_eq!(
        (physical.sequence, physical.root),
        (terminal.sequence, terminal.root)
    );
}
