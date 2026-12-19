//! Actual HIA BEGIN versus the retained original method on independent real
//! SQLite journals. Owner fixtures carry no external execution or payment claim.
use super::*;
use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Arc,
};

struct TraceOwner {
    inner: MockOwner,
    calls: Vec<u8>,
    changed_source: bool,
    failure: Option<(u8, NativeBudgetErrorV1)>,
}

impl TraceOwner {
    fn new(statement: &GenerationStatementV2) -> Self {
        Self {
            inner: MockOwner::new(statement),
            calls: Vec::new(),
            changed_source: false,
            failure: None,
        }
    }

    fn enter(&mut self, stage: u8) -> Result<()> {
        self.calls.push(stage);
        if self.failure.as_ref().is_some_and(|(at, _)| *at == stage) {
            return Err(self.failure.take().unwrap().1);
        }
        Ok(())
    }
}

impl NativeFundingOwnerV1 for TraceOwner {
    fn observe_funding(
        &mut self,
        source: NativeFundingSourceV1,
    ) -> Result<NativeFundingObservationV1> {
        self.enter(2)?;
        let mut observed = self.inner.observe_funding(source)?;
        if self.changed_source {
            observed.source = NativeFundingSourceV1::Reward([0; 32]);
        }
        Ok(observed)
    }
}

impl NativeGenerationOwnerV2 for TraceOwner {
    fn clock_checkpoint(&mut self) -> Result<ClockCheckpointV2> {
        self.enter(1)?;
        self.inner.clock_checkpoint()
    }

    fn claim_generation_task(
        &mut self,
        statement: &GenerationStatementV2,
        journal: Hash,
    ) -> Result<()> {
        self.enter(3)?;
        self.inner.claim_generation_task(statement, journal)
    }

    fn verify_full_generation(
        &mut self,
        statement: &GenerationStatementV2,
        job: &ProviderJobV2,
        evidence: &GenerationEvidenceV2<'_>,
    ) -> Result<IndependentFullVerdictV2> {
        self.inner.verify_full_generation(statement, job, evidence)
    }

    fn check_settlement_wire(
        &mut self,
        statement: &GenerationStatementV2,
        bytes: &[u8],
    ) -> Result<NativePaymentQueryV1> {
        self.inner.check_settlement_wire(statement, bytes)
    }
}

type EventRow = (u64, Vec<u8>, Vec<u8>);
type JournalImage = (Vec<u8>, Vec<u8>, u64, Vec<u8>, Vec<EventRow>);

fn image(store: &NativeGenerationStoreV2) -> JournalImage {
    let (configuration, journal, sequence, root) = store
        .connection
        .query_row(
            "SELECT configuration,journal,sequence,root FROM native_generation_meta_v2",
            [],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
        )
        .unwrap();
    let mut query = store
        .connection
        .prepare("SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence")
        .unwrap();
    let rows = query
        .query_map([], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)))
        .unwrap()
        .collect::<rusqlite::Result<Vec<_>>>()
        .unwrap();
    (configuration, journal, sequence, root, rows)
}

fn prepared(path: &Path) -> (NativeGenerationStoreV2, TraceOwner, Hash) {
    let statement = statement();
    let mut store = NativeGenerationStoreV2::open(path, cfg()).unwrap();
    store.journal_identity = [91; 32];
    store
        .connection
        .execute(
            "UPDATE native_generation_meta_v2 SET journal=?1",
            [[91u8; 32].as_slice()],
        )
        .unwrap();
    let mut owner = TraceOwner::new(&statement);
    let id = store.prepare(&mut owner, statement).unwrap();
    owner.calls.clear();
    (store, owner, id)
}

fn outcome(result: &Result<DispatchDecisionV2>) -> String {
    match result {
        Ok(DispatchDecisionV2::New) => "NEW".into(),
        Ok(DispatchDecisionV2::Pending) => "PENDING".into(),
        Ok(DispatchDecisionV2::Done) => "DONE".into(),
        Err(error) => format!("{error:?}|{error}"),
    }
}

fn configure(case: usize, store: &mut NativeGenerationStoreV2, owner: &mut TraceOwner, id: Hash) {
    match case {
        0 | 5 => {}
        1 | 3 | 4 | 16 => {
            assert!(matches!(
                store.begin_original_v2(owner, id).unwrap(),
                DispatchDecisionV2::New
            ));
            if case == 3 {
                store
                    .fail(
                        id,
                        FailureV2 {
                            kind: FailureKindV2::Unknown,
                            evidence_digest: [82; 32],
                            consumed: None,
                        },
                    )
                    .unwrap();
            } else if case == 4 {
                store.bind_job(id, job(&statement())).unwrap();
                store.verify(owner, id, &evidence()).unwrap();
            }
            if case == 16 {
                owner.inner.clock.now_ns = u64::MAX;
                owner.inner.row = None;
            }
        }
        2 | 17 => {
            store.cancel(id, [83; 32]).unwrap();
            if case == 17 {
                owner.inner.clock.now_ns = u64::MAX;
                owner.inner.row = None;
            }
        }
        6..=8 => {
            owner.failure = Some((
                case as u8 - 5,
                NativeBudgetErrorV1::Owner("BEGIN_OWNER_ERROR".into()),
            ));
        }
        9 => owner.inner.clock.clock_domain = [92; 32],
        10 => owner.inner.clock.now_ns = statement().original_deadline.deadline_ns,
        11 => owner.inner.row = None,
        12 => owner.changed_source = true,
        13 => owner.inner.row.as_mut().unwrap()["remaining"] = json!(101),
        14 => owner.inner.anchor.network = [93; 32],
        15 => owner.inner.anchor.generation = 0,
        18 => owner.inner.row.as_mut().unwrap()["status"] = json!("closed"),
        19 => owner.inner.row.as_mut().unwrap()["owner"] = json!("a".repeat(65)),
        20 => {
            assert!(matches!(
                store.begin_original_v2(owner, id).unwrap(),
                DispatchDecisionV2::New
            ));
            store.cancel(id, [84; 32]).unwrap();
            owner.inner.clock.clock_domain = [99; 32];
            owner.inner.row = None;
        }
        21 => owner.inner.clock.now_ns = 99,
        22 => owner.inner.clock.now_ns = 100,
        23 => owner.inner.clock.now_ns = 999,
        24 => owner.inner.clock.now_ns = 1001,
        25 => {
            owner.changed_source = true;
            owner.inner.row = None;
        }
        26..=28 => {
            let row = owner.inner.row.as_mut().unwrap();
            row["status"] = json!("receipt");
            row["output"] = match case {
                26 => json!(hex(id)),
                27 => json!("A".repeat(64)),
                _ => json!("00".repeat(32)),
            };
        }
        29 => {
            owner
                .inner
                .row
                .as_mut()
                .unwrap()
                .as_object_mut()
                .unwrap()
                .remove("output");
        }
        30 => owner.inner.row.as_mut().unwrap()["output"] = json!(false),
        31 => owner.inner.row.as_mut().unwrap()["owner"] = json!(hex([96; 32])),
        32 => owner.inner.row.as_mut().unwrap()["provider"] = json!(hex([96; 32])),
        33 => owner.inner.row.as_mut().unwrap()["provider"] = json!(false),
        34 => owner.inner.row.as_mut().unwrap()["remaining"] = json!(0),
        35 => owner.inner.row.as_mut().unwrap()["remaining"] = json!(-1),
        36 => owner.inner.row.as_mut().unwrap()["remaining"] = json!("100"),
        37 => owner.inner.row.as_mut().unwrap()["deadline"] = json!(true),
        38 => owner.inner.row.as_mut().unwrap()["deadline"] = json!(statement().chain_deadline + 1),
        39 => owner.inner.anchor.height = statement().chain_deadline,
        40 => owner.inner.anchor.block[0] ^= 1,
        41 => owner.inner.anchor.parameters = [93; 32],
        42 => {
            owner.inner.anchor.generation += 1;
            owner.inner.anchor.height += 1;
            owner.inner.anchor.block[0] ^= 1;
        }
        43 => {
            owner.inner.anchor.network = [93; 32];
            owner.failure = Some((
                3,
                NativeBudgetErrorV1::Owner("CLAIM_PRECEDES_CONTEXT".into()),
            ));
        }
        44 => {
            owner.inner.clock.clock_domain = [99; 32];
            owner.inner.row = None;
        }
        45 => owner.inner.row.as_mut().unwrap()["owner"] = json!("a".repeat(1_048_577)),
        46 => owner.inner.row.as_mut().unwrap()["remaining"] = json!(null),
        47 => owner.inner.row.as_mut().unwrap()["deadline"] = json!(1.5),
        48 => owner.inner.row.as_mut().unwrap()["output"] = json!(""),
        49 => {
            let mut other = statement();
            other.task[0] ^= 1;
            other.input_sha256[0] ^= 1;
            let mut other_owner = TraceOwner::new(&other);
            let other_id = store.prepare(&mut other_owner, other).unwrap();
            assert!(matches!(
                store.begin_original_v2(&mut other_owner, other_id).unwrap(),
                DispatchDecisionV2::New
            ));
        }
        _ => panic!("unknown case"),
    }
    owner.calls.clear();
}

#[test]
fn native_v40_original_decisions_errors_callbacks_and_full_journals_match() {
    for case in 0..50 {
        let directory = tempfile::tempdir().unwrap();
        let (mut native, mut a, id) = prepared(&directory.path().join("native.sqlite"));
        let (mut original, mut b, _) = prepared(&directory.path().join("original.sqlite"));
        configure(case, &mut native, &mut a, id);
        configure(case, &mut original, &mut b, id);
        let requested = if case == 5 { [0; 32] } else { id };
        let n = native.begin(&mut a, requested);
        let o = original.begin_original_v2(&mut b, requested);
        assert_eq!(outcome(&n), outcome(&o), "result case {case}");
        assert_eq!(a.calls, b.calls, "callback order case {case}");
        assert_eq!(
            a.inner.task_owners, b.inner.task_owners,
            "claims case {case}"
        );
        assert_eq!(
            image(&native),
            image(&original),
            "complete journal case {case}"
        );
        assert!(native.connection.is_autocommit() && original.connection.is_autocommit());
        if matches!(case, 1..=4 | 16 | 17 | 20) {
            assert!(
                a.calls.is_empty(),
                "replay consulted an owner in case {case}"
            );
        }
    }
}

#[test]
fn native_v40_callback_errors_move_once_without_owner_retry_or_append() {
    for stage in 1..=3 {
        let directory = tempfile::tempdir().unwrap();
        let (mut store, mut owner, id) = prepared(&directory.path().join("native.sqlite"));
        let before = image(&store);
        let error = format!("V40_OWNED_CALLBACK_ERROR_{stage}");
        let pointer = error.as_ptr();
        owner.failure = Some((stage, NativeBudgetErrorV1::Owner(error)));
        match store.begin(&mut owner, id) {
            Err(NativeBudgetErrorV1::Owner(actual)) => assert_eq!(actual.as_ptr(), pointer),
            Err(other) => panic!("callback error object changed: {other:?}"),
            Ok(_) => panic!("callback failure reported dispatch success"),
        }
        assert_eq!(owner.calls, (1..=stage).collect::<Vec<_>>());
        assert_eq!(image(&store), before);
        assert!(store.connection.is_autocommit());
    }
}

#[test]
fn native_v40_postcommit_failure_keeps_actual_checkpoint_and_cold_pending() {
    let directory = tempfile::tempdir().unwrap();
    let native_path = directory.path().join("native.sqlite");
    let (mut native, mut a, id) = prepared(&native_path);
    let (mut original, mut b, _) = prepared(&directory.path().join("original.sqlite"));
    for store in [&mut native, &mut original] {
        store.recovery_expected_v3 = Some(store.recovery_checkpoint_v3().unwrap());
        let begins = Arc::new(AtomicUsize::new(0));
        store
            .connection
            .authorizer(Some(move |context: AuthContext<'_>| {
                if matches!(
                    context.action,
                    AuthAction::Transaction {
                        operation: TransactionOperation::Begin
                    }
                ) && begins.fetch_add(1, Ordering::SeqCst) == 1
                {
                    return Authorization::Deny;
                }
                Authorization::Allow
            }))
            .unwrap();
    }
    let n = native.begin(&mut a, id);
    let o = original.begin_original_v2(&mut b, id);
    assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
    assert_eq!(outcome(&n), outcome(&o));
    assert_eq!(image(&native), image(&original));
    assert_eq!(native.recovery_committed_v3, original.recovery_committed_v3);
    assert!(native.recovery_committed_v3.is_some());
    assert_ne!(native.recovery_committed_v3, native.recovery_expected_v3);
    assert!(native.connection.is_autocommit());
    let before = image(&native);
    drop(native);
    let mut cold = NativeGenerationStoreV2::open(&native_path, cfg()).unwrap();
    a.calls.clear();
    a.inner.clock.now_ns = u64::MAX;
    a.inner.row = None;
    assert!(matches!(
        cold.begin(&mut a, id).unwrap(),
        DispatchDecisionV2::Pending
    ));
    assert!(a.calls.is_empty());
    assert_eq!(image(&cold), before);
}

#[test]
fn native_v40_commit_refusal_rolls_back_and_next_call_remains_new() {
    let directory = tempfile::tempdir().unwrap();
    let (mut native, mut a, id) = prepared(&directory.path().join("native.sqlite"));
    let (mut original, mut b, _) = prepared(&directory.path().join("original.sqlite"));
    let before = image(&native);
    for store in [&mut native, &mut original] {
        store.recovery_expected_v3 = Some(store.recovery_checkpoint_v3().unwrap());
        store.connection.commit_hook(Some(|| true)).unwrap();
    }
    let n = native.begin(&mut a, id);
    let o = original.begin_original_v2(&mut b, id);
    assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
    assert_eq!(outcome(&n), outcome(&o));
    assert_eq!(image(&native), before);
    assert_eq!(image(&original), before);
    assert!(native.recovery_committed_v3.is_none() && original.recovery_committed_v3.is_none());
    for store in [&mut native, &mut original] {
        assert!(store.connection.is_autocommit());
        store.connection.commit_hook(None::<fn() -> bool>).unwrap();
    }
    assert!(matches!(
        native.begin(&mut a, id).unwrap(),
        DispatchDecisionV2::New
    ));
    assert!(matches!(
        original.begin_original_v2(&mut b, id).unwrap(),
        DispatchDecisionV2::New
    ));
    assert_eq!(image(&native), image(&original));
}

#[test]
fn native_v40_physical_sql_refusals_preserve_original_error_order_and_rollback() {
    for point in 0..3 {
        let directory = tempfile::tempdir().unwrap();
        let (mut native, mut a, id) = prepared(&directory.path().join("native.sqlite"));
        let (mut original, mut b, _) = prepared(&directory.path().join("original.sqlite"));
        let before = image(&native);
        for store in [&mut native, &mut original] {
            store.recovery_expected_v3 = Some(store.recovery_checkpoint_v3().unwrap());
            store
                .connection
                .authorizer(Some(move |context: AuthContext<'_>| {
                    let refused = match point {
                        0 => matches!(
                            context.action,
                            AuthAction::Transaction {
                                operation: TransactionOperation::Begin
                            }
                        ),
                        1 => matches!(
                            context.action,
                            AuthAction::Insert {
                                table_name: "native_generation_events_v2"
                            }
                        ),
                        _ => matches!(
                            context.action,
                            AuthAction::Update {
                                table_name: "native_generation_meta_v2",
                                ..
                            }
                        ),
                    };
                    if refused {
                        Authorization::Deny
                    } else {
                        Authorization::Allow
                    }
                }))
                .unwrap();
        }
        let n = native.begin(&mut a, id);
        let o = original.begin_original_v2(&mut b, id);
        assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
        assert_eq!(outcome(&n), outcome(&o), "physical error point {point}");
        assert_eq!(a.calls, b.calls, "physical error callbacks point {point}");
        assert_eq!(a.calls, if point == 0 { vec![] } else { vec![1, 2, 3] });
        assert_eq!(a.inner.task_owners, b.inner.task_owners);
        for store in [&mut native, &mut original] {
            assert!(store.connection.is_autocommit());
            assert!(store.recovery_committed_v3.is_none());
            store
                .connection
                .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
                .unwrap();
            assert_eq!(image(store), before);
        }
        assert!(matches!(
            native.begin(&mut a, id).unwrap(),
            DispatchDecisionV2::New
        ));
        assert!(matches!(
            original.begin_original_v2(&mut b, id).unwrap(),
            DispatchDecisionV2::New
        ));
        assert_eq!(image(&native), image(&original));
    }
}

#[test]
fn native_v40_stale_recovery_fence_refuses_before_owner_calls() {
    let directory = tempfile::tempdir().unwrap();
    let (mut native, mut a, id) = prepared(&directory.path().join("native.sqlite"));
    let (mut original, mut b, _) = prepared(&directory.path().join("original.sqlite"));
    let before = image(&native);
    for store in [&mut native, &mut original] {
        let mut expected = store.recovery_checkpoint_v3().unwrap();
        expected.root[0] ^= 1;
        store.recovery_expected_v3 = Some(expected);
    }
    let n = native.begin(&mut a, id);
    let o = original.begin_original_v2(&mut b, id);
    assert!(matches!(
        n,
        Err(NativeBudgetErrorV1::Invalid(
            "GENERATION_RECOVERY_TRANSACTION_HEAD"
        ))
    ));
    assert_eq!(outcome(&n), outcome(&o));
    assert!(a.calls.is_empty() && b.calls.is_empty());
    assert_eq!(image(&native), before);
    assert_eq!(image(&original), before);
    assert!(native.connection.is_autocommit() && original.connection.is_autocommit());
}
