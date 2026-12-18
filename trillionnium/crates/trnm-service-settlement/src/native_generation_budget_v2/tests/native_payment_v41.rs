//! Actual GP41 versus the retained original payment method on independent
//! SQLite journals. Owners are explicit trusted-boundary fixtures, never a
//! cryptographic payment proof. Node integration uses the actual native owner.
use super::*;
use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Arc,
};

type Query = (NativeFundingSourceV1, Hash, Hash, Hash, u64);
type EventRow = (u64, Vec<u8>, Vec<u8>);
type JournalImage = (Vec<u8>, Vec<u8>, u64, Vec<u8>, Vec<EventRow>);

// Deliberately does not implement NativeGenerationOwnerV2. The selected
// public payment method must preserve the original weaker capability bound.
struct PaymentOnlyOwner {
    inner: MockOwner,
    queries: Vec<Query>,
    failure: Option<NativeBudgetErrorV1>,
    variant: usize,
}

impl NativeFundingOwnerV1 for PaymentOnlyOwner {
    fn observe_funding(&mut self, _: NativeFundingSourceV1) -> Result<NativeFundingObservationV1> {
        panic!("payment requested an unrelated funding-row observation")
    }

    fn observe_payment(
        &mut self,
        query: &NativePaymentQueryV1,
    ) -> Result<NativePaymentObservationV1> {
        self.queries.push((
            query.source,
            query.subject,
            query.beneficiary,
            query.operation,
            query.maximum_gross_units,
        ));
        if let Some(error) = self.failure.take() {
            return Err(error);
        }
        let mut observed = self.inner.observe_payment(query)?;
        match self.variant {
            12 | 30 => observed.anchor.network[0] ^= 1,
            13 => observed.anchor.parameters[0] ^= 1,
            14 => observed.anchor.genesis[0] ^= 1,
            15 | 31 => observed.anchor.generation = 0,
            16 => observed.anchor.block[0] ^= 1,
            17 => observed.anchor.state_root[0] ^= 1,
            18 | 35 | 39 => {
                observed.anchor.generation += 1;
                observed.anchor.block[0] ^= 1;
                observed.anchor.height = if self.variant == 39 { 0 } else { 7 };
            }
            19 => observed.source = NativeFundingSourceV1::Reward(statement().task),
            20 => observed.source = NativeFundingSourceV1::Task([77; 32]),
            21 => observed.subject[0] ^= 1,
            22 => observed.beneficiary[0] ^= 1,
            23 => observed.operation[0] ^= 1,
            24 => observed.gross_escrow_debit = 0,
            25 => observed.gross_escrow_debit = 99,
            26 => observed.gross_escrow_debit = 101,
            27 => observed.beneficiary_credit = 0,
            28 => observed.beneficiary_credit = 99,
            29 => observed.beneficiary_credit = 101,
            40 => observed.gross_escrow_debit = u64::MAX,
            41 => observed.beneficiary_credit = u64::MAX,
            42 => observed.source = NativeFundingSourceV1::Quota(statement().task),
            _ => {}
        }
        if matches!(self.variant, 30 | 31 | 35) {
            observed.beneficiary[0] ^= 1;
            observed.gross_escrow_debit = 0;
        }
        Ok(observed)
    }
}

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

fn fixture(path: &Path, stage: usize) -> (NativeGenerationStoreV2, PaymentOnlyOwner, Hash) {
    let s = statement();
    let mut store = NativeGenerationStoreV2::open(path, cfg()).unwrap();
    store.journal_identity = [91; 32];
    store
        .connection
        .execute(
            "UPDATE native_generation_meta_v2 SET journal=?1",
            [[91u8; 32].as_slice()],
        )
        .unwrap();
    let mut owner = MockOwner::new(&s);
    let id = store.prepare(&mut owner, s.clone()).unwrap();
    if stage >= 1 {
        assert!(matches!(
            store.begin(&mut owner, id).unwrap(),
            DispatchDecisionV2::New
        ));
        store.bind_job(id, job(&s)).unwrap();
    }
    if stage >= 2 {
        store.verify(&mut owner, id, &evidence()).unwrap();
    }
    if stage >= 3 {
        owner.receipt(&s);
        store
            .prepare_settlement(&mut owner, id, b"GP41-EXACT-SETTLEMENT-WIRE".to_vec())
            .unwrap();
    }
    owner.paid = true;
    (
        store,
        PaymentOnlyOwner {
            inner: owner,
            queries: Vec::new(),
            failure: None,
            variant: 0,
        },
        id,
    )
}

fn outcome(result: &Result<()>) -> String {
    match result {
        Ok(()) => "OK".into(),
        Err(error) => format!("{error:?}|{error}"),
    }
}

fn configure(
    case: usize,
    store: &mut NativeGenerationStoreV2,
    owner: &mut PaymentOnlyOwner,
    id: Hash,
) {
    owner.variant = case;
    match case {
        5 | 34 | 43 => {
            store.record_payment_original_v2(owner, id).unwrap();
            owner.failure = Some(NativeBudgetErrorV1::Owner(
                "REPLAY_MUST_NOT_CALL_OWNER".into(),
            ));
            owner.inner.anchor.network = [99; 32];
        }
        6 => store.cancel(id, [82; 32]).unwrap(),
        7 => store
            .fail(
                id,
                FailureV2 {
                    kind: FailureKindV2::Unknown,
                    evidence_digest: [83; 32],
                    consumed: None,
                },
            )
            .unwrap(),
        8 | 32 | 33 | 36 => {
            owner.failure = Some(NativeBudgetErrorV1::Invalid("GP41_EXACT_OWNER_INVALID"))
        }
        9 => owner.failure = Some(NativeBudgetErrorV1::Owner("GP41_EXACT_OWNER_ERROR".into())),
        10 => owner.failure = Some(NativeBudgetErrorV1::Store(rusqlite::Error::InvalidQuery)),
        11 => {
            owner.failure = Some(NativeBudgetErrorV1::Io(std::io::Error::from_raw_os_error(
                13,
            )))
        }
        37 => {
            store
                .connection
                .execute(
                    "UPDATE native_generation_meta_v2 SET root=?1",
                    [[88u8; 32].as_slice()],
                )
                .unwrap();
        }
        38 => {
            store
                .connection
                .execute(
                    "UPDATE native_generation_meta_v2 SET journal=?1",
                    [[89u8; 32].as_slice()],
                )
                .unwrap();
        }
        _ => {}
    }
    if case == 36 {
        let mut expected = store.recovery_checkpoint_v3().unwrap();
        expected.root[0] ^= 1;
        store.recovery_expected_v3 = Some(expected);
    }
    owner.queries.clear();
}

#[test]
fn native_v41_original_results_queries_error_precedence_and_complete_journals_match() {
    for case in 0..44 {
        let directory = tempfile::tempdir().unwrap();
        let stage = match case {
            2 | 6 | 33 => 0,
            3 | 7 => 1,
            4 => 2,
            _ => 3,
        };
        let (mut native, mut a, id) = fixture(&directory.path().join("native.sqlite"), stage);
        let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), stage);
        configure(case, &mut native, &mut a, id);
        configure(case, &mut original, &mut b, id);
        let requested = if matches!(case, 1 | 32) { [0; 32] } else { id };
        let n = native.record_payment(&mut a, requested);
        let o = original.record_payment_original_v2(&mut b, requested);
        assert_eq!(outcome(&n), outcome(&o), "payment result case {case}");
        assert_eq!(a.queries, b.queries, "exact payment queries case {case}");
        assert_eq!(
            image(&native),
            image(&original),
            "complete journal case {case}"
        );
        assert_eq!(native.recovery_committed_v3, original.recovery_committed_v3);
        assert!(native.connection.is_autocommit() && original.connection.is_autocommit());
        if matches!(case, 1..=7 | 32..=34 | 36..=38 | 43) {
            assert!(
                a.queries.is_empty(),
                "owner called before its admitted boundary in case {case}"
            );
        } else {
            assert_eq!(a.queries.len(), 1, "owner retried in case {case}");
            assert_eq!(
                a.queries[0],
                (
                    NativeFundingSourceV1::Task(statement().task),
                    id,
                    statement().provider,
                    sha256(b"GP41-EXACT-SETTLEMENT-WIRE"),
                    100,
                )
            );
        }
    }
}

#[test]
fn native_v41_callback_error_objects_move_once_without_retry_or_append() {
    let directory = tempfile::tempdir().unwrap();
    let (mut store, mut owner, id) = fixture(&directory.path().join("native.sqlite"), 3);
    let before = image(&store);
    let message = String::from("V41_OWNED_CALLBACK_ERROR");
    let pointer = message.as_ptr();
    owner.failure = Some(NativeBudgetErrorV1::Owner(message));
    match store.record_payment(&mut owner, id) {
        Err(NativeBudgetErrorV1::Owner(actual)) => assert_eq!(actual.as_ptr(), pointer),
        other => panic!("original owned callback error changed: {other:?}"),
    }
    assert_eq!(owner.queries.len(), 1);
    assert_eq!(image(&store), before);
    assert!(store.connection.is_autocommit());

    #[derive(Debug)]
    struct Marker;
    impl std::fmt::Display for Marker {
        fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
            f.write_str("GP41_IO_MARKER")
        }
    }
    impl std::error::Error for Marker {}
    let marker = Box::new((Marker, [41u8; 17]));
    // The nonzero-sized error stores an observable owned allocation.
    #[derive(Debug)]
    struct OwnedMarker(Box<(Marker, [u8; 17])>);
    impl std::fmt::Display for OwnedMarker {
        fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
            f.write_str("GP41_OWNED_IO_MARKER")
        }
    }
    impl std::error::Error for OwnedMarker {}
    let address = (&*marker as *const (Marker, [u8; 17])) as usize;
    owner.failure = Some(NativeBudgetErrorV1::Io(std::io::Error::other(OwnedMarker(
        marker,
    ))));
    match store.record_payment(&mut owner, id) {
        Err(NativeBudgetErrorV1::Io(error)) => {
            let owned = error
                .get_ref()
                .unwrap()
                .downcast_ref::<OwnedMarker>()
                .unwrap();
            assert_eq!((&*owned.0 as *const (Marker, [u8; 17])) as usize, address);
        }
        other => panic!("original typed I/O error changed: {other:?}"),
    }
    assert_eq!(owner.queries.len(), 2);
    assert_eq!(image(&store), before);
    assert!(store.connection.is_autocommit());
}

#[test]
fn native_v41_postcommit_failure_preserves_actual_head_and_cold_owner_free_replay() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("native.sqlite");
    let (mut native, mut a, id) = fixture(&path, 3);
    let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), 3);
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
                    Authorization::Deny
                } else {
                    Authorization::Allow
                }
            }))
            .unwrap();
    }
    let n = native.record_payment(&mut a, id);
    let o = original.record_payment_original_v2(&mut b, id);
    assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
    assert_eq!(outcome(&n), outcome(&o));
    assert_eq!(image(&native), image(&original));
    assert_eq!(native.recovery_committed_v3, original.recovery_committed_v3);
    assert!(native.recovery_committed_v3.is_some());
    assert_ne!(native.recovery_committed_v3, native.recovery_expected_v3);
    assert!(native.connection.is_autocommit());
    let before = image(&native);
    drop(native);
    let mut cold = NativeGenerationStoreV2::open(&path, cfg()).unwrap();
    a.queries.clear();
    a.failure = Some(NativeBudgetErrorV1::Owner(
        "COLD_REPLAY_OWNER_MUST_NOT_RUN".into(),
    ));
    cold.record_payment(&mut a, id).unwrap();
    assert!(a.queries.is_empty());
    assert_eq!(image(&cold), before);
    assert!(cold.readback(id).unwrap().historical_payment.is_some());
}

#[test]
fn native_v41_commit_refusal_rolls_back_and_retry_records_one_payment() {
    let directory = tempfile::tempdir().unwrap();
    let (mut native, mut a, id) = fixture(&directory.path().join("native.sqlite"), 3);
    let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), 3);
    let before = image(&native);
    for store in [&mut native, &mut original] {
        store.recovery_expected_v3 = Some(store.recovery_checkpoint_v3().unwrap());
        store.connection.commit_hook(Some(|| true)).unwrap();
    }
    let n = native.record_payment(&mut a, id);
    let o = original.record_payment_original_v2(&mut b, id);
    assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
    assert_eq!(outcome(&n), outcome(&o));
    assert_eq!(image(&native), before);
    assert_eq!(image(&original), before);
    for store in [&mut native, &mut original] {
        assert!(store.connection.is_autocommit());
        assert!(store.recovery_committed_v3.is_none());
        store.connection.commit_hook(None::<fn() -> bool>).unwrap();
    }
    native.record_payment(&mut a, id).unwrap();
    original.record_payment_original_v2(&mut b, id).unwrap();
    assert_eq!(image(&native), image(&original));
    assert_eq!(image(&native).2, before.2 + 1);
    assert_eq!(a.queries.len(), 2);
    let acknowledged = native.recovery_committed_v3.unwrap();
    assert_eq!(original.recovery_committed_v3, Some(acknowledged));
    native.recovery_committed_v3 = None;
    original.recovery_committed_v3 = None;
    let n = native.record_payment(&mut a, id);
    let o = original.record_payment_original_v2(&mut b, id);
    assert!(matches!(
        n,
        Err(NativeBudgetErrorV1::Invalid(
            "GENERATION_RECOVERY_TRANSACTION_HEAD"
        ))
    ));
    assert_eq!(outcome(&n), outcome(&o));
    assert!(native.recovery_committed_v3.is_none() && original.recovery_committed_v3.is_none());
    assert_eq!(a.queries.len(), 2);
    // A subsequent fenced invocation needs the trusted caller's acknowledged
    // first COMMIT, not the stale predecessor or an inferred physical head.
    native.recovery_expected_v3 = Some(acknowledged);
    original.recovery_expected_v3 = Some(acknowledged);
    native.record_payment(&mut a, id).unwrap();
    original.record_payment_original_v2(&mut b, id).unwrap();
    assert_eq!(native.recovery_committed_v3, Some(acknowledged));
    assert_eq!(image(&native), image(&original));
    assert_eq!(a.queries.len(), 2);
}

#[test]
fn native_v41_physical_sql_refusals_preserve_callback_order_error_type_and_rollback() {
    for point in 0..3 {
        let directory = tempfile::tempdir().unwrap();
        let (mut native, mut a, id) = fixture(&directory.path().join("native.sqlite"), 3);
        let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), 3);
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
        let n = native.record_payment(&mut a, id);
        let o = original.record_payment_original_v2(&mut b, id);
        assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
        assert_eq!(outcome(&n), outcome(&o), "physical point {point}");
        assert_eq!(a.queries, b.queries);
        assert_eq!(a.queries.len(), usize::from(point != 0));
        for store in [&mut native, &mut original] {
            assert!(store.connection.is_autocommit());
            assert!(store.recovery_committed_v3.is_none());
            store
                .connection
                .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
                .unwrap();
            assert_eq!(image(store), before);
        }
        native.record_payment(&mut a, id).unwrap();
        original.record_payment_original_v2(&mut b, id).unwrap();
        assert_eq!(image(&native), image(&original));
    }
}

#[test]
fn native_v41_stale_recovery_fence_refuses_before_the_owner_observation() {
    let directory = tempfile::tempdir().unwrap();
    let (mut native, mut a, id) = fixture(&directory.path().join("native.sqlite"), 3);
    let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), 3);
    let before = image(&native);
    for store in [&mut native, &mut original] {
        let mut expected = store.recovery_checkpoint_v3().unwrap();
        expected.root[0] ^= 1;
        store.recovery_expected_v3 = Some(expected);
    }
    let n = native.record_payment(&mut a, id);
    let o = original.record_payment_original_v2(&mut b, id);
    assert!(matches!(
        n,
        Err(NativeBudgetErrorV1::Invalid(
            "GENERATION_RECOVERY_TRANSACTION_HEAD"
        ))
    ));
    assert_eq!(outcome(&n), outcome(&o));
    assert!(a.queries.is_empty() && b.queries.is_empty());
    assert_eq!(image(&native), before);
    assert_eq!(image(&original), before);
    assert!(native.connection.is_autocommit() && original.connection.is_autocommit());
}

#[test]
fn native_v41_payment_crosses_the_first_record_bank_without_truncating_the_journal() {
    fn large(path: &Path) -> (NativeGenerationStoreV2, PaymentOnlyOwner, Hash) {
        let mut configuration = cfg();
        configuration.max_records = 200;
        let mut store = NativeGenerationStoreV2::open(path, configuration).unwrap();
        store.journal_identity = [91; 32];
        store
            .connection
            .execute(
                "UPDATE native_generation_meta_v2 SET journal=?1",
                [[91u8; 32].as_slice()],
            )
            .unwrap();
        let mut last = None;
        for number in 0u64..181 {
            let mut s = statement();
            s.task[..8].copy_from_slice(&number.to_le_bytes());
            s.provider_operation[..8].copy_from_slice(&number.to_le_bytes());
            s.request_digest[..8].copy_from_slice(&number.to_le_bytes());
            let mut owner = MockOwner::new(&s);
            let id = store.prepare(&mut owner, s.clone()).unwrap();
            last = Some((s, owner, id));
        }
        let (s, mut owner, id) = last.unwrap();
        assert!(matches!(
            store.begin(&mut owner, id).unwrap(),
            DispatchDecisionV2::New
        ));
        store.bind_job(id, job(&s)).unwrap();
        store.verify(&mut owner, id, &evidence()).unwrap();
        owner.receipt(&s);
        store
            .prepare_settlement(&mut owner, id, b"GP41-BANK-181".to_vec())
            .unwrap();
        owner.paid = true;
        (
            store,
            PaymentOnlyOwner {
                inner: owner,
                queries: Vec::new(),
                failure: None,
                variant: 0,
            },
            id,
        )
    }
    let directory = tempfile::tempdir().unwrap();
    let (mut native, mut a, id) = large(&directory.path().join("native.sqlite"));
    let (mut original, mut b, _) = large(&directory.path().join("original.sqlite"));
    let before = image(&native);
    native.record_payment(&mut a, id).unwrap();
    original.record_payment_original_v2(&mut b, id).unwrap();
    assert_eq!(a.queries, b.queries);
    assert_eq!(a.queries.len(), 1);
    assert_eq!(image(&native), image(&original));
    assert_eq!(image(&native).2, before.2 + 1);
    assert_eq!(native.readback(id).unwrap(), original.readback(id).unwrap());
    let paid = image(&native);
    native.record_payment(&mut a, id).unwrap();
    assert_eq!(a.queries.len(), 1);
    assert_eq!(image(&native), paid);
}
