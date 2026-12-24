//! Real ordinary Node/Witness tests of the compile-time V32 prepare consumer.
//! Only the verifier and monotonic clock retain the existing explicit fixtures.
use super::*;

struct CountedRuntime {
    inner: Runtime,
    clocks: Arc<AtomicUsize>,
}

impl OwnedGenerationRuntimeV2 for CountedRuntime {
    fn clock_checkpoint(&mut self) -> Result<ClockCheckpointV2> {
        self.clocks.fetch_add(1, Ordering::SeqCst);
        self.inner.clock_checkpoint()
    }
    fn reconcile_fresh_execution(
        &mut self,
        s: &GenerationStatementV2,
        j: &ProviderJobV2,
        e: &GenerationEvidenceV2<'_>,
    ) -> Result<OwnedFullGenerationV2> {
        self.inner.reconcile_fresh_execution(s, j, e)
    }
    fn run_independent_verifier(
        &mut self,
        s: &GenerationStatementV2,
        e: &GenerationEvidenceV2<'_>,
    ) -> Result<OwnedVerifierRunV2> {
        self.inner.run_independent_verifier(s, e)
    }
}

fn counted(f: &Fixture) -> (CountedRuntime, Arc<AtomicUsize>) {
    let clocks = Arc::new(AtomicUsize::new(0));
    (
        CountedRuntime {
            inner: f.runtime(),
            clocks: clocks.clone(),
        },
        clocks,
    )
}

fn next_task(node: &mut Node) -> GenerationStatementV2 {
    let (task, wire) = reserve_nonce(&node.settings, 2);
    let parent = node.active().unwrap().0;
    mine(node, parent, vec![wire]);
    let mut next = statement(task);
    // Each task has its own binding in the actual owner's unique operation registry.
    next.provider_operation = [23; 32];
    next.request_digest = [24; 32];
    next
}

#[test]
fn native_v32_cold_replay_preserves_original_head_without_clock_or_new_cas() {
    let f = Fixture::prepared();
    let before = f.external.client().current().unwrap();
    f.external.now.store(10_000, Ordering::SeqCst);
    let mut node = f.node();
    let (mut runtime, clocks) = counted(&f);
    let mut owner = NodeGenerationOwnerV3::open(
        &mut node,
        &mut runtime,
        f.store(),
        f.external.client(),
        1,
        f.external.pin,
    )
    .unwrap();
    let calls = f.external.calls.load(Ordering::SeqCst);
    assert_eq!(owner.prepare(f.statement.clone()).unwrap(), f.id);
    assert_eq!(clocks.load(Ordering::SeqCst), 0);
    assert_eq!(
        f.external.calls.load(Ordering::SeqCst) - calls,
        1,
        "Replay authenticates Current and issues no successor CAS"
    );
    assert!(!owner.is_quarantined());
    drop(owner);
    assert_eq!(f.external.client().current().unwrap(), before);
    assert_eq!(
        f.store().recovery_checkpoint_v3().unwrap().sequence,
        before.sequence
    );
}

#[test]
fn native_v32_fresh_prepare_returns_its_invocation_head_to_the_actual_v3_cas() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let next = next_task(&mut node);
    let (mut runtime, clocks) = counted(&f);
    let mut owner = NodeGenerationOwnerV3::open(
        &mut node,
        &mut runtime,
        f.store(),
        f.external.client(),
        1,
        f.external.pin,
    )
    .unwrap();
    let calls = f.external.calls.load(Ordering::SeqCst);
    let id = owner.prepare(next.clone()).unwrap();
    assert_eq!(id, next.id().unwrap());
    assert_eq!(clocks.load(Ordering::SeqCst), 1);
    assert_eq!(
        f.external.calls.load(Ordering::SeqCst) - calls,
        2,
        "The original owner performs one Current and one Advance"
    );
    assert!(!owner.is_quarantined());
    assert_eq!(owner.historical_readback(id).unwrap().statement, next);
    drop(owner);
    let physical = f.store().recovery_checkpoint_v3().unwrap();
    let signed = f.external.client().current().unwrap();
    assert_eq!(physical.sequence, 3);
    assert_eq!(
        (physical.sequence, physical.root),
        (signed.sequence, signed.root)
    );
}

#[test]
fn native_v32_held_writer_fence_rejects_a_real_suffix_before_clock_or_append() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let next = next_task(&mut node);
    let absent = next.id().unwrap();
    let (mut runtime, clocks) = counted(&f);
    let mut owner = NodeGenerationOwnerV3::open(
        &mut node,
        &mut runtime,
        f.store(),
        f.external.client(),
        1,
        f.external.pin,
    )
    .unwrap();
    let before = f.external.client().current().unwrap();
    let path = f.local().join("m12.sqlite");
    let config = f.config.clone();
    let id = f.id;
    *f.external.after_current.lock().unwrap() = Some(Box::new(move || {
        NativeGenerationStoreV2::open(&path, config)
            .unwrap()
            .cancel(id, [63; 32])
            .unwrap();
    }));
    let error = owner.prepare(next).unwrap_err();
    assert!(error
        .to_string()
        .contains("GENERATION_RECOVERY_TRANSACTION_HEAD"));
    assert_eq!(clocks.load(Ordering::SeqCst), 0);
    assert!(owner.is_quarantined());
    assert!(owner.historical_readback(absent).is_err());
    assert_eq!(
        owner.historical_readback(f.id).unwrap().cancellation,
        Some([63; 32])
    );
    assert_eq!(f.external.client().current().unwrap(), before);
}

#[test]
fn native_v32_lost_prepare_cas_ack_remains_replay_only_after_cold_reopen() {
    let f = Fixture::prepared();
    let mut node = f.node();
    let next = next_task(&mut node);
    let id = next.id().unwrap();
    let (mut runtime, clocks) = counted(&f);
    let mut owner = NodeGenerationOwnerV3::open(
        &mut node,
        &mut runtime,
        f.store(),
        f.external.client(),
        1,
        f.external.pin,
    )
    .unwrap();
    *f.external.cut.lock().unwrap() = Some(Cut::AfterCas(3));
    assert!(owner.prepare(next.clone()).is_err());
    assert!(
        f.external.cut.lock().unwrap().is_none(),
        "The prepare call must reach and consume the lost-CAS-ACK cut"
    );
    assert!(owner.is_quarantined());
    assert_eq!(clocks.load(Ordering::SeqCst), 1);
    assert_eq!(owner.historical_readback(id).unwrap().statement, next);
    drop(owner);
    drop(node);
    let mut node = f.node();
    let mut recovered = NodeGenerationOwnerV3::open(
        &mut node,
        &mut runtime,
        f.store(),
        f.external.client(),
        1,
        f.external.pin,
    )
    .unwrap();
    let calls = f.external.calls.load(Ordering::SeqCst);
    assert_eq!(recovered.prepare(next).unwrap(), id);
    assert_eq!(
        clocks.load(Ordering::SeqCst),
        1,
        "Cold replay performs no second clock call"
    );
    assert_eq!(f.external.calls.load(Ordering::SeqCst) - calls, 1);
    assert!(!recovered.is_quarantined());
}
