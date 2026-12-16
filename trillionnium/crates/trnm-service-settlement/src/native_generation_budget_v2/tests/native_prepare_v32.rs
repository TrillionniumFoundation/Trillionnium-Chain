//! Real feature-selected store compared with the original test-only make path.
use super::*;

struct TraceOwner {
    inner: MockOwner,
    calls: Vec<u8>,
    source: Option<NativeFundingSourceV1>,
    fail: Option<(u8, NativeBudgetErrorV1)>,
}
impl TraceOwner {
    fn new(s: &GenerationStatementV2) -> Self {
        Self {
            inner: MockOwner::new(s),
            calls: Vec::new(),
            source: None,
            fail: None,
        }
    }
    fn enter(&mut self, stage: u8) -> Result<()> {
        self.calls.push(stage);
        if self
            .fail
            .as_ref()
            .is_some_and(|(selected, _)| *selected == stage)
        {
            return Err(self.fail.take().unwrap().1);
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
        if let Some(changed) = self.source {
            observed.source = changed;
        }
        Ok(observed)
    }
}
impl NativeGenerationOwnerV2 for TraceOwner {
    fn clock_checkpoint(&mut self) -> Result<ClockCheckpointV2> {
        self.enter(1)?;
        self.inner.clock_checkpoint()
    }
    fn claim_generation_task(&mut self, s: &GenerationStatementV2, journal: Hash) -> Result<()> {
        self.enter(3)?;
        self.inner.claim_generation_task(s, journal)
    }
    fn verify_full_generation(
        &mut self,
        s: &GenerationStatementV2,
        j: &ProviderJobV2,
        e: &GenerationEvidenceV2<'_>,
    ) -> Result<IndependentFullVerdictV2> {
        self.inner.verify_full_generation(s, j, e)
    }
    fn check_settlement_wire(
        &mut self,
        s: &GenerationStatementV2,
        wire: &[u8],
    ) -> Result<NativePaymentQueryV1> {
        self.inner.check_settlement_wire(s, wire)
    }
}

// Unchanged original make closure: independent oracle, never production fallback.
fn original_prepare(
    store: &mut NativeGenerationStoreV2,
    owner: &mut impl NativeGenerationOwnerV2,
    s: GenerationStatementV2,
) -> Result<Hash> {
    s.check()?;
    let id = s.id()?;
    let journal = store.journal_identity;
    let configuration = store.configuration.clone();
    store.update(|state| {
        if let Some(r) = state.records.get(&id) {
            require(r.statement == s, "GENERATION_STATEMENT_REPLAY")?;
            owner.claim_generation_task(&s, journal)?;
            return Ok(Update::Replay(id));
        }
        let (anchor, clock, funding) = observe_task(owner, &s, false)?;
        state.check_prepare(anchor, &clock, &s, &funding, &configuration)?;
        owner.claim_generation_task(&s, journal)?;
        Ok(Update::append(
            Event::Prepare {
                anchor,
                clock,
                statement: Box::new(s),
                funding,
            },
            id,
        ))
    })
}

fn opened(path: &Path, configuration: ConfigurationV2) -> NativeGenerationStoreV2 {
    let mut store = NativeGenerationStoreV2::open(path, configuration).unwrap();
    store.journal_identity = [91; 32];
    store
        .connection
        .execute(
            "UPDATE native_generation_meta_v2 SET journal=?1",
            [[91u8; 32].as_slice()],
        )
        .unwrap();
    store
}
fn outcome(value: &Result<Hash>) -> String {
    match value {
        Ok(id) => format!("OK:{id:?}"),
        Err(error) => format!("{error:?}|{error}"),
    }
}
type JournalEventRow = (u64, Vec<u8>, Vec<u8>);
type JournalImage = (u64, Vec<u8>, Vec<JournalEventRow>);

fn image(store: &NativeGenerationStoreV2) -> JournalImage {
    let (count, root) = store
        .connection
        .query_row(
            "SELECT sequence,root FROM native_generation_meta_v2",
            [],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .unwrap();
    let mut statement = store
        .connection
        .prepare("SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence")
        .unwrap();
    let rows = statement
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .unwrap()
        .collect::<rusqlite::Result<Vec<_>>>()
        .unwrap();
    (count, root, rows)
}

fn configure(case: usize, s: &mut GenerationStatementV2, owner: &mut TraceOwner) {
    match case {
        0 => {}
        1 => s.original_deadline.winner_ns = s.original_deadline.deadline_ns,
        2 => {
            owner.inner.clock.clock_domain = [92; 32];
            owner.inner.clock.now_ns = 10_000;
        }
        3 => owner.inner.clock.now_ns = s.original_deadline.deadline_ns,
        4 => owner.source = Some(NativeFundingSourceV1::Reward(s.task)),
        5 => owner.inner.row = None,
        6 => owner.inner.row.as_mut().unwrap()["status"] = json!("spent"),
        7 => {
            owner
                .inner
                .row
                .as_mut()
                .unwrap()
                .as_object_mut()
                .unwrap()
                .remove("output");
        }
        8 => {
            let row = owner.inner.row.as_mut().unwrap();
            row["status"] = json!("receipt");
            row["output"] = json!("A".repeat(64));
        }
        9 => {
            let row = owner.inner.row.as_mut().unwrap();
            row["status"] = json!("receipt");
            row["output"] = json!("00".repeat(32));
        }
        10 => owner.inner.row.as_mut().unwrap()["owner"] = json!("00".repeat(31)),
        11 => owner.inner.row.as_mut().unwrap()["provider"] = json!(false),
        12 => owner.inner.row.as_mut().unwrap()["remaining"] = json!(-1),
        13 => owner.inner.row.as_mut().unwrap()["deadline"] = json!("20"),
        14 => owner.inner.row.as_mut().unwrap()["remaining"] = json!(0),
        15 => owner.inner.anchor.height = s.chain_deadline,
        16 => owner.inner.anchor.network = [93; 32],
        17 => {
            owner.inner.anchor.network = [93; 32];
            owner.inner.row.as_mut().unwrap()["remaining"] = json!(0);
        }
        18 => owner.inner.row.as_mut().unwrap()["owner"] = json!(hex([94; 32])),
        19 => owner.inner.row.as_mut().unwrap()["remaining"] = json!(""),
        20 => owner.inner.row.as_mut().unwrap()["remaining"] = json!("100"),
        21 => owner.inner.row.as_mut().unwrap()["remaining"] = json!(true),
        22 => owner.inner.row.as_mut().unwrap()["remaining"] = json!(null),
        23 => owner.inner.row.as_mut().unwrap()["remaining"] = json!([]),
        24 => owner.inner.row.as_mut().unwrap()["remaining"] = json!({}),
        25 => owner.inner.row.as_mut().unwrap()["remaining"] = json!(1.5),
        26 => owner.inner.row.as_mut().unwrap()["remaining"] = json!("x".repeat(1_048_577)),
        27 => owner.inner.row.as_mut().unwrap()["deadline"] = json!(""),
        28 => owner.inner.row.as_mut().unwrap()["deadline"] = json!("x".repeat(65)),
        29 => owner.inner.row.as_mut().unwrap()["deadline"] = json!(true),
        30 => owner.inner.row.as_mut().unwrap()["deadline"] = json!(null),
        31 => owner.inner.row.as_mut().unwrap()["deadline"] = json!([]),
        32 => owner.inner.row.as_mut().unwrap()["deadline"] = json!({}),
        33 => owner.inner.row.as_mut().unwrap()["deadline"] = json!(1.5),
        34 => owner.inner.row.as_mut().unwrap()["deadline"] = json!("x".repeat(1_048_577)),
        _ => unreachable!(),
    }
}

#[test]
fn native_v32_original_error_precedence_callbacks_and_physical_journal_match() {
    for case in 0..35 {
        let directory = tempfile::tempdir().unwrap();
        let mut native = opened(&directory.path().join("native.sqlite"), cfg());
        let mut original = opened(&directory.path().join("original.sqlite"), cfg());
        let mut a = statement();
        let mut b = a.clone();
        let mut na = TraceOwner::new(&a);
        let mut ob = TraceOwner::new(&b);
        configure(case, &mut a, &mut na);
        configure(case, &mut b, &mut ob);
        let n = native.prepare(&mut na, a.clone());
        let o = original_prepare(&mut original, &mut ob, b.clone());
        assert_eq!(
            outcome(&n),
            outcome(&o),
            "public result differs for case {case}"
        );
        assert_eq!(na.calls, ob.calls, "owner calls differ for case {case}");
        assert_eq!(
            image(&native),
            image(&original),
            "physical journal differs for case {case}"
        );
        assert!(native.connection.is_autocommit());
        if case == 0 {
            na.calls.clear();
            ob.calls.clear();
            na.inner.clock.now_ns = 10_000;
            ob.inner.clock.now_ns = 10_000;
            na.inner.row = None;
            ob.inner.row = None;
            assert_eq!(
                outcome(&native.prepare(&mut na, a)),
                outcome(&original_prepare(&mut original, &mut ob, b))
            );
            assert_eq!(na.calls, vec![3]);
            assert_eq!(na.calls, ob.calls);
            assert_eq!(image(&native), image(&original));
        }
    }
}

#[test]
fn native_v32_callback_error_objects_move_once_without_owner_retries() {
    for stage in 1..=3 {
        let directory = tempfile::tempdir().unwrap();
        let mut store = opened(&directory.path().join("native.sqlite"), cfg());
        let s = statement();
        let mut owner = TraceOwner::new(&s);
        let text = format!("OWNED_NATIVE_CALLBACK_ERROR_{stage}");
        let pointer = text.as_ptr();
        owner.fail = Some((stage, NativeBudgetErrorV1::Owner(text)));
        match store.prepare(&mut owner, s).unwrap_err() {
            NativeBudgetErrorV1::Owner(actual) => assert_eq!(actual.as_ptr(), pointer),
            other => panic!("Actual callback error changed: {other:?}"),
        }
        assert_eq!(owner.calls, (1..=stage).collect::<Vec<_>>());
        assert_eq!(image(&store).0, 0);
        assert!(store.connection.is_autocommit());
    }
}

#[test]
fn native_v32_original_codec_error_and_root_before_codec_precedence_match() {
    for payload in [
        vec![],
        vec![8],
        vec![0],
        [vec![5], vec![0; 64], vec![1]].concat(),
        [vec![4], vec![0; 32], vec![4]].concat(),
    ] {
        for broken_root in [false, true] {
            let directory = tempfile::tempdir().unwrap();
            let mut native = opened(&directory.path().join("native.sqlite"), cfg());
            let mut original = opened(&directory.path().join("original.sqlite"), cfg());
            let mut root = event_root([91; 32], [0; 32], 1, &payload);
            if broken_root {
                root[0] ^= 1;
            }
            for store in [&mut native, &mut original] {
                store
                    .connection
                    .execute_batch("PRAGMA ignore_check_constraints=ON")
                    .unwrap();
                store
                    .connection
                    .execute(
                        "INSERT INTO native_generation_events_v2 VALUES(1,?1,?2)",
                        params![&payload, root.as_slice()],
                    )
                    .unwrap();
                store
                    .connection
                    .execute(
                        "UPDATE native_generation_meta_v2 SET sequence=1,root=?1",
                        [root.as_slice()],
                    )
                    .unwrap();
            }
            let s = statement();
            let mut na = TraceOwner::new(&s);
            let mut ob = TraceOwner::new(&s);
            let n = native.prepare(&mut na, s.clone());
            let o = original_prepare(&mut original, &mut ob, s);
            assert_eq!(
                outcome(&n),
                outcome(&o),
                "payload={payload:?}, broken_root={broken_root}"
            );
            assert!(na.calls.is_empty());
            assert!(ob.calls.is_empty());
            assert_eq!(image(&native), image(&original));
        }
    }
}

#[test]
fn native_v32_borrows_original_connection_and_retains_the_long_path_domain() {
    let directory = tempfile::tempdir().unwrap();
    let path = PathBuf::from(format!(
        "{}/{}generation.sqlite",
        directory.path().display(),
        "./".repeat(300)
    ));
    assert!(path.as_os_str().len() > 512);
    let mut store = opened(&path, cfg());
    let s = statement();
    let mut owner = TraceOwner::new(&s);
    let id = store.prepare(&mut owner, s.clone()).unwrap();
    assert_eq!(id, s.id().unwrap());
    assert_eq!(owner.calls, vec![1, 2, 3]);
    assert!(store.connection.is_autocommit());
    assert_eq!(store.readback(id).unwrap().statement, s);
}

#[test]
fn native_v32_held_writer_fence_rejects_a_real_head_change_before_all_callbacks() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("generation.sqlite");
    let mut store = opened(&path, cfg());
    let s = statement();
    let mut owner = TraceOwner::new(&s);
    let id = store.prepare(&mut owner, s.clone()).unwrap();
    let expected = store.recovery_checkpoint_v3().unwrap();
    NativeGenerationStoreV2::open(&path, cfg())
        .unwrap()
        .cancel(id, [95; 32])
        .unwrap();
    owner.calls.clear();
    let result = store.with_recovery_fence_v3(expected, |store| store.prepare(&mut owner, s));
    assert!(matches!(
        result,
        Err(NativeBudgetErrorV1::Invalid(
            "GENERATION_RECOVERY_TRANSACTION_HEAD"
        ))
    ));
    assert!(owner.calls.is_empty());
    assert_eq!(store.readback(id).unwrap().cancellation, Some([95; 32]));
}

#[test]
fn native_v32_postcommit_store_error_keeps_the_original_invocation_checkpoint() {
    use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
    use std::sync::{
        atomic::{AtomicUsize, Ordering},
        Arc,
    };
    let directory = tempfile::tempdir().unwrap();
    let mut native = opened(&directory.path().join("native.sqlite"), cfg());
    let mut original = opened(&directory.path().join("original.sqlite"), cfg());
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
    let s = statement();
    let mut na = TraceOwner::new(&s);
    let mut ob = TraceOwner::new(&s);
    let n = native.prepare(&mut na, s.clone());
    let o = original_prepare(&mut original, &mut ob, s);
    assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
    assert_eq!(outcome(&n), outcome(&o));
    assert_eq!(na.calls, ob.calls);
    assert_eq!(image(&native), image(&original));
    assert_eq!(image(&native).0, 1);
    assert_eq!(native.recovery_committed_v3, original.recovery_committed_v3);
    let committed = native.recovery_committed_v3.unwrap();
    assert_eq!(committed.sequence, 2);
    assert_ne!(Some(committed), native.recovery_expected_v3);
    assert!(native.connection.is_autocommit());
}

#[test]
fn native_v32_cleanup_secondary_error_does_not_replace_the_original_primary() {
    use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
    use std::sync::{
        atomic::{AtomicUsize, Ordering},
        Arc,
    };
    let directory = tempfile::tempdir().unwrap();
    let mut native = opened(&directory.path().join("native.sqlite"), cfg());
    let mut original = opened(&directory.path().join("original.sqlite"), cfg());
    let mut attempts = Vec::new();
    for store in [&mut native, &mut original] {
        let calls = Arc::new(AtomicUsize::new(0));
        let observed = Arc::clone(&calls);
        store
            .connection
            .authorizer(Some(move |context: AuthContext<'_>| {
                if matches!(
                    context.action,
                    AuthAction::Transaction {
                        operation: TransactionOperation::Rollback
                    }
                ) && observed.fetch_add(1, Ordering::SeqCst) == 0
                {
                    return Authorization::Deny;
                }
                Authorization::Allow
            }))
            .unwrap();
        attempts.push(calls);
    }
    let s = statement();
    let mut na = TraceOwner::new(&s);
    let mut ob = TraceOwner::new(&s);
    na.inner.clock.now_ns = s.original_deadline.deadline_ns;
    ob.inner.clock.now_ns = s.original_deadline.deadline_ns;
    let n = native.prepare(&mut na, s.clone());
    let o = original_prepare(&mut original, &mut ob, s);
    assert!(matches!(
        n,
        Err(NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE"))
    ));
    assert_eq!(outcome(&n), outcome(&o));
    assert_eq!(na.calls, ob.calls);
    assert!(!native.connection.is_autocommit());
    assert!(!original.connection.is_autocommit());
    assert_eq!(attempts[0].load(Ordering::SeqCst), 1);
    assert_eq!(attempts[1].load(Ordering::SeqCst), 1);
    for store in [&mut native, &mut original] {
        store
            .connection
            .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
            .unwrap();
        store.connection.execute_batch("ROLLBACK").unwrap();
    }
}

#[test]
fn native_v32_full_original_record_operation_and_history_domain_replays() {
    let directory = tempfile::tempdir().unwrap();
    let mut configuration = cfg();
    configuration.max_records = 4096;
    let mut store = opened(
        &directory.path().join("generation.sqlite"),
        configuration.clone(),
    );
    let mut state = State::default();
    let mut count = 0u64;
    let mut root = [0; 32];
    let mut bytes = 0usize;
    let tx = store
        .connection
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .unwrap();
    for index in 0..4096u64 {
        let mut s = statement();
        s.task = sha256(&index.to_le_bytes());
        s.provider_operation = sha256(&[b"provider".as_slice(), &index.to_le_bytes()].concat());
        s.request_digest = sha256(&[b"request".as_slice(), &index.to_le_bytes()].concat());
        let mut owner = MockOwner::new(&s);
        let id = s.id().unwrap();
        let (anchor, clock, funding) = observe_task(&mut owner, &s, false).unwrap();
        let verdict = owner
            .verify_full_generation(&s, &job(&s), &evidence())
            .unwrap();
        let events = [
            Event::Prepare {
                anchor,
                clock: clock.clone(),
                statement: Box::new(s.clone()),
                funding,
            },
            Event::Intent {
                id,
                anchor,
                clock: clock.clone(),
            },
            Event::BindJob { id, job: job(&s) },
            Event::Verified {
                id,
                anchor,
                clock: clock.clone(),
                verdict: Box::new(verdict),
            },
            Event::Settlement {
                id,
                anchor,
                clock,
                intent: SettlementIntentV2 {
                    operation: sha256(&[b"settlement".as_slice(), &index.to_le_bytes()].concat()),
                    exact_wire: vec![1],
                },
            },
        ];
        for event in events {
            state.apply(&event, &configuration).unwrap();
            let payload = encode(&event).unwrap();
            bytes += payload.len();
            count += 1;
            root = event_root([91; 32], root, count, &payload);
            tx.execute(
                "INSERT INTO native_generation_events_v2 VALUES(?1,?2,?3)",
                params![count, payload, root.as_slice()],
            )
            .unwrap();
        }
    }
    tx.execute(
        "UPDATE native_generation_meta_v2 SET sequence=?1,root=?2",
        params![count, root.as_slice()],
    )
    .unwrap();
    tx.commit().unwrap();
    assert_eq!(state.records.len(), 4096);
    assert_eq!(state.operations.len(), 8192);
    assert_eq!(count, 20480);
    assert!(bytes > 1_048_576);
    let (original, original_count, original_root) = store.snapshot_with_head().unwrap();
    assert!(original == state);
    assert_eq!((original_count, original_root), (count, root));
    let s = state
        .records
        .values()
        .next_back()
        .unwrap()
        .statement
        .clone();
    let mut owner = TraceOwner::new(&s);
    owner.inner.clock.now_ns = 10_000;
    owner.inner.row = None;
    assert_eq!(
        store.prepare(&mut owner, s.clone()).unwrap(),
        s.id().unwrap()
    );
    assert_eq!(owner.calls, vec![3]);
    let (replayed, next_count, next_root) = store.snapshot_with_head().unwrap();
    assert!(replayed == state);
    assert_eq!((next_count, next_root), (count, root));
}
