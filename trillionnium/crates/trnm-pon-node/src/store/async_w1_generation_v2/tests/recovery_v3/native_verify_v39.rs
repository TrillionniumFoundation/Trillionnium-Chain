//! Actual Node/V3 recovery consumer of the selected HIA verify coordinator.
//! Runtime and verifier responses remain explicit fixtures, not real proof evidence.
use super::*;

fn ready() -> Fixture {
    let f = Fixture::prepared();
    let mut node = f.node();
    let mut runtime = f.runtime();
    let mut owner = f.owner(&mut node, &mut runtime).unwrap();
    assert!(matches!(
        owner.begin(f.id).unwrap(),
        DispatchDecisionV2::New
    ));
    owner.bind_job(f.id, job(&f.statement)).unwrap();
    drop(owner);
    drop(node);
    f
}

struct CountedRuntime {
    inner: Runtime,
    calls: [usize; 3],
    offline: bool,
    bad_owned: bool,
    bad_profile: bool,
}

impl CountedRuntime {
    fn new(f: &Fixture) -> Self {
        Self {
            inner: f.runtime(),
            calls: [0; 3],
            offline: false,
            bad_owned: false,
            bad_profile: false,
        }
    }
}

impl OwnedGenerationRuntimeV2 for CountedRuntime {
    fn clock_checkpoint(&mut self) -> Result<ClockCheckpointV2> {
        self.calls[0] += 1;
        assert!(
            !self.offline,
            "a replay called an unavailable runtime clock"
        );
        self.inner.clock_checkpoint()
    }
    fn reconcile_fresh_execution(
        &mut self,
        statement: &GenerationStatementV2,
        job: &ProviderJobV2,
        evidence: &GenerationEvidenceV2<'_>,
    ) -> Result<OwnedFullGenerationV2> {
        self.calls[1] += 1;
        assert!(
            !self.offline,
            "a replay called an unavailable execution owner"
        );
        let mut result = self
            .inner
            .reconcile_fresh_execution(statement, job, evidence)?;
        if self.bad_owned {
            result.evidence_digest[0] ^= 1;
        }
        Ok(result)
    }
    fn run_independent_verifier(
        &mut self,
        statement: &GenerationStatementV2,
        evidence: &GenerationEvidenceV2<'_>,
    ) -> Result<OwnedVerifierRunV2> {
        self.calls[2] += 1;
        assert!(!self.offline, "a replay called an unavailable verifier");
        let mut result = self.inner.run_independent_verifier(statement, evidence)?;
        if self.bad_profile {
            let mut json: serde_json::Value = serde_json::from_slice(&result.stdout).unwrap();
            json["profile_id"] = serde_json::json!("explicit-wrong-verifier-profile");
            result.stdout = serde_json::to_vec(&json).unwrap();
        }
        Ok(result)
    }
}

fn counted<'a>(
    f: &Fixture,
    node: &'a mut Node,
    runtime: &'a mut CountedRuntime,
) -> NodeGenerationOwnerV3<'a, CountedRuntime> {
    NodeGenerationOwnerV3::open(
        node,
        runtime,
        f.store(),
        f.external.client(),
        1,
        f.external.pin,
    )
    .unwrap()
}

fn equal_heads(f: &Fixture, sequence: u64) {
    let local = f.store().recovery_checkpoint_v3().unwrap();
    let signed = f.external.client().current().unwrap();
    assert_eq!(local.sequence, sequence);
    assert_eq!((local.sequence, local.root), (signed.sequence, signed.root));
}

#[test]
fn native_v39_node_full_verifier_then_cold_replay_preserves_signed_head_without_owner() {
    let f = ready();
    let mut node = f.node();
    let balance_before = balance(&node, f.statement.provider);
    let mut runtime = CountedRuntime::new(&f);
    let mut owner = counted(&f, &mut node, &mut runtime);
    let calls = f.external.calls.load(Ordering::SeqCst);
    owner.verify(f.id, &evidence()).unwrap();
    assert_eq!(f.external.calls.load(Ordering::SeqCst) - calls, 2);
    let verified = owner.historical_readback(f.id).unwrap();
    assert!(verified.verified.is_some() && verified.historical_payment.is_none());
    assert!(!owner.is_quarantined());
    drop(owner);
    assert_eq!(runtime.calls, [3, 1, 1]);
    assert_eq!(balance(&node, f.statement.provider), balance_before);
    drop(node);
    equal_heads(&f, 5);
    runtime.offline = true;
    let mut node = f.node();
    let mut owner = counted(&f, &mut node, &mut runtime);
    let calls = f.external.calls.load(Ordering::SeqCst);
    owner.verify(f.id, &evidence()).unwrap();
    assert_eq!(f.external.calls.load(Ordering::SeqCst) - calls, 1);
    assert_eq!(owner.historical_readback(f.id).unwrap(), verified);
    assert!(!owner.is_quarantined());
    drop(owner);
    assert_eq!(runtime.calls, [3, 1, 1]);
    equal_heads(&f, 5);
}

#[test]
fn native_v39_node_lost_verification_ack_keeps_positive_and_cold_replays_once() {
    let f = ready();
    let mut node = f.node();
    let mut runtime = CountedRuntime::new(&f);
    let mut owner = counted(&f, &mut node, &mut runtime);
    *f.external.cut.lock().unwrap() = Some(Cut::AfterCas(5));
    assert!(owner.verify(f.id, &evidence()).is_err());
    assert!(f.external.cut.lock().unwrap().is_none() && owner.is_quarantined());
    let verified = owner.historical_readback(f.id).unwrap();
    assert!(verified.verified.is_some());
    assert!(owner.verify(f.id, &evidence()).is_err());
    drop(owner);
    assert_eq!(runtime.calls, [3, 1, 1]);
    drop(node);
    equal_heads(&f, 5);
    runtime.offline = true;
    let mut node = f.node();
    let mut owner = counted(&f, &mut node, &mut runtime);
    let calls = f.external.calls.load(Ordering::SeqCst);
    owner.verify(f.id, &evidence()).unwrap();
    assert_eq!(f.external.calls.load(Ordering::SeqCst) - calls, 1);
    assert_eq!(owner.historical_readback(f.id).unwrap(), verified);
    assert!(!owner.is_quarantined());
    drop(owner);
    assert_eq!(runtime.calls, [3, 1, 1]);
}

#[test]
fn native_v39_node_checks_actual_owned_execution_before_independent_verifier() {
    let f = ready();
    let mut node = f.node();
    let mut runtime = CountedRuntime::new(&f);
    runtime.bad_owned = true;
    let mut owner = counted(&f, &mut node, &mut runtime);
    let before = owner.historical_readback(f.id).unwrap();
    let signed_before = f.external.client().current().unwrap();
    let calls = f.external.calls.load(Ordering::SeqCst);
    let error = owner.verify(f.id, &evidence()).unwrap_err();
    assert!(error
        .to_string()
        .contains("GENERATION_FRESH_OWNED_EXECUTION"));
    assert_eq!(f.external.calls.load(Ordering::SeqCst) - calls, 1);
    assert_eq!(owner.historical_readback(f.id).unwrap(), before);
    assert!(!owner.is_quarantined());
    drop(owner);
    assert_eq!(runtime.calls, [2, 1, 0]);
    assert_eq!(f.external.client().current().unwrap(), signed_before);
    equal_heads(&f, 4);
}

#[test]
fn native_v39_node_retains_independent_verifier_profile_refusal_without_successor() {
    let f = ready();
    let mut node = f.node();
    let mut runtime = CountedRuntime::new(&f);
    runtime.bad_profile = true;
    let mut owner = counted(&f, &mut node, &mut runtime);
    let before = owner.historical_readback(f.id).unwrap();
    let signed_before = f.external.client().current().unwrap();
    let calls = f.external.calls.load(Ordering::SeqCst);
    let error = owner.verify(f.id, &evidence()).unwrap_err();
    assert!(error
        .to_string()
        .contains("GENERATION_INDEPENDENT_VERIFIER_PROFILE"));
    assert_eq!(f.external.calls.load(Ordering::SeqCst) - calls, 1);
    assert_eq!(owner.historical_readback(f.id).unwrap(), before);
    assert!(!owner.is_quarantined());
    drop(owner);
    assert_eq!(runtime.calls, [2, 1, 1]);
    assert_eq!(f.external.client().current().unwrap(), signed_before);
    equal_heads(&f, 4);
}

#[test]
fn native_v39_node_current_then_local_writer_refuses_before_any_runtime_call() {
    let f = ready();
    let mut node = f.node();
    let mut runtime = CountedRuntime::new(&f);
    let mut owner = counted(&f, &mut node, &mut runtime);
    let signed_before = f.external.client().current().unwrap();
    let path = f.local().join("m12.sqlite");
    let config = f.config.clone();
    let id = f.id;
    *f.external.after_current.lock().unwrap() = Some(Box::new(move || {
        NativeGenerationStoreV2::open(&path, config)
            .unwrap()
            .cancel(id, [85; 32])
            .unwrap();
    }));
    let error = owner.verify(f.id, &evidence()).unwrap_err();
    assert!(error
        .to_string()
        .contains("GENERATION_RECOVERY_TRANSACTION_HEAD"));
    assert!(owner.is_quarantined());
    let actual = owner.historical_readback(f.id).unwrap();
    assert_eq!(actual.cancellation, Some([85; 32]));
    assert!(actual.verified.is_none());
    drop(owner);
    assert_eq!(runtime.calls, [0, 0, 0]);
    assert_eq!(f.external.client().current().unwrap(), signed_before);
}
