//! GR43 versus the retained original shared read method on independent SQLite
//! journals. Owners are explicit trusted-boundary fixtures; actual canonical
//! payment and signed recovery are exercised separately in Node integration.
use super::*;
use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Arc, Mutex,
};

type Query = (NativeFundingSourceV1, Hash, Hash, Hash, u64);
type EventRow = (u64, Vec<u8>, Vec<u8>);
type JournalImage = (Vec<u8>, Vec<u8>, u64, Vec<u8>, Vec<EventRow>);

// Deliberately does not implement NativeGenerationOwnerV2. The selected
// public payment method must preserve the original weaker capability bound.
struct PaymentOwner {
    inner: MockOwner,
    queries: Vec<Query>,
    failure: Option<NativeBudgetErrorV1>,
    variant: usize,
}

impl NativeFundingOwnerV1 for PaymentOwner {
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
            6 | 18 | 35 | 39 => {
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
            47 => {
                observed.anchor.generation = u64::MAX;
                observed.anchor.height = u64::MAX;
            }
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

fn base_fixture(path: &Path, stage: usize) -> (NativeGenerationStoreV2, PaymentOwner, Hash) {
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
            .prepare_settlement(&mut owner, id, b"GR43-EXACT-HISTORICAL-WIRE".to_vec())
            .unwrap();
    }
    owner.paid = true;
    (
        store,
        PaymentOwner {
            inner: owner,
            queries: Vec::new(),
            failure: None,
            variant: 0,
        },
        id,
    )
}

fn fixture(path: &Path, stage: usize) -> (NativeGenerationStoreV2, PaymentOwner, Hash) {
    let (mut store, mut owner, id) = base_fixture(path, stage);
    if stage >= 4 {
        store.record_payment_original_v2(&mut owner, id).unwrap();
    }
    owner.queries.clear();
    (store, owner, id)
}

fn outcome(result: &Result<NativePaymentObservationV1>) -> std::result::Result<Vec<u8>, String> {
    result
        .as_ref()
        .map(|value| encode(value).unwrap())
        .map_err(|error| format!("{error:?}|{error}"))
}

fn configure(case: usize, store: &mut NativeGenerationStoreV2, owner: &mut PaymentOwner) {
    owner.variant = case;
    match case {
        7 => owner.inner.paid = false,
        8 | 32..=34 => {
            owner.failure = Some(NativeBudgetErrorV1::Invalid("GR43_EXACT_OWNER_INVALID"))
        }
        9 => owner.failure = Some(NativeBudgetErrorV1::Owner("GR43_EXACT_OWNER_ERROR".into())),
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
        46 => {
            store
                .connection
                .execute(
                    "UPDATE native_generation_events_v2 SET payload=?1 WHERE sequence=1",
                    [[255u8].as_slice()],
                )
                .unwrap();
        }
        _ => {}
    }
    if matches!(case, 34 | 36 | 43..=45) {
        let correct = store.recovery_checkpoint_v3().unwrap();
        let mut stale = correct;
        stale.root[0] ^= 1;
        match case {
            34 => store.recovery_expected_v3 = Some(stale),
            36 => {
                store.recovery_expected_v3 = Some(correct);
                store.recovery_committed_v3 = Some(stale);
            }
            43 => store.recovery_expected_v3 = Some(correct),
            44 => {
                store.recovery_expected_v3 = Some(stale);
                store.recovery_committed_v3 = Some(correct);
            }
            45 => {
                let mut wrong = correct;
                wrong.sequence += 1;
                store.recovery_expected_v3 = Some(wrong);
            }
            _ => unreachable!(),
        }
    }
}

#[test]
fn native_v43_original_results_queries_error_precedence_and_unchanged_journals_match() {
    for case in 0..48 {
        let directory = tempfile::tempdir().unwrap();
        let stage = match case {
            2 => 0,
            3 => 1,
            4 => 2,
            5 | 33 => 3,
            _ => 4,
        };
        let (mut native, mut a, id) = fixture(&directory.path().join("native.sqlite"), stage);
        let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), stage);
        configure(case, &mut native, &mut a);
        configure(case, &mut original, &mut b);
        let before = image(&native);
        let expected = native.recovery_expected_v3;
        let committed = native.recovery_committed_v3;
        let requested = if matches!(case, 1 | 32) { [0; 32] } else { id };
        let n = native.reobserve_payment(&mut a, requested);
        let o = original.reobserve_payment_original_v2(&mut b, requested);
        assert_eq!(outcome(&n), outcome(&o), "reobserve result case {case}");
        assert_eq!(a.queries, b.queries, "exact historical query case {case}");
        assert_eq!(image(&native), before, "native changed journal case {case}");
        assert_eq!(
            image(&original),
            before,
            "original changed journal case {case}"
        );
        assert_eq!(native.recovery_expected_v3, expected);
        assert_eq!(native.recovery_committed_v3, committed);
        assert_eq!(original.recovery_expected_v3, expected);
        assert_eq!(original.recovery_committed_v3, committed);
        assert!(native.connection.is_autocommit() && original.connection.is_autocommit());
        if matches!(case, 1..=5 | 32..=34 | 36..=38 | 45..=46) {
            assert!(
                a.queries.is_empty(),
                "owner preceded complete snapshot in case {case}"
            );
        } else {
            assert_eq!(a.queries.len(), 1, "owner retried in case {case}");
            assert_eq!(
                a.queries[0],
                (
                    NativeFundingSourceV1::Task(statement().task),
                    id,
                    statement().provider,
                    sha256(b"GR43-EXACT-HISTORICAL-WIRE"),
                    100
                )
            );
        }
        if matches!(case, 0 | 6 | 18 | 39 | 43 | 44 | 47) {
            assert!(
                n.is_ok(),
                "valid observation rejected in case {case}: {n:?}"
            );
        } else {
            assert!(n.is_err(), "invalid observation accepted in case {case}");
        }
    }
}

struct DuringPayment<'a, F> {
    inner: &'a mut PaymentOwner,
    action: F,
}
impl<F: FnMut() -> Result<()>> NativeFundingOwnerV1 for DuringPayment<'_, F> {
    fn observe_funding(&mut self, _: NativeFundingSourceV1) -> Result<NativeFundingObservationV1> {
        panic!("readback requested funding")
    }
    fn observe_payment(&mut self, q: &NativePaymentQueryV1) -> Result<NativePaymentObservationV1> {
        let observed = self.inner.observe_payment(q)?;
        (self.action)()?;
        Ok(observed)
    }
}

#[test]
fn native_v43_owned_callback_errors_move_once_without_retry_or_checkpoint() {
    let directory = tempfile::tempdir().unwrap();
    let (store, mut owner, id) = fixture(&directory.path().join("native.sqlite"), 4);
    let before = image(&store);
    let message = String::from("GR43_OWNED_CALLBACK_ERROR");
    let pointer = message.as_ptr();
    owner.failure = Some(NativeBudgetErrorV1::Owner(message));
    match store.reobserve_payment(&mut owner, id) {
        Err(NativeBudgetErrorV1::Owner(actual)) => assert_eq!(actual.as_ptr(), pointer),
        other => panic!("original owned callback error changed: {other:?}"),
    }
    #[derive(Debug)]
    struct Marker(Box<[u8; 19]>);
    impl std::fmt::Display for Marker {
        fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
            write!(f, "GR43_MARKER_{}", self.0[0])
        }
    }
    impl std::error::Error for Marker {}
    let marker = Marker(Box::new([41; 19]));
    let address = marker.0.as_ptr();
    owner.failure = Some(NativeBudgetErrorV1::Io(std::io::Error::other(marker)));
    match store.reobserve_payment(&mut owner, id) {
        Err(NativeBudgetErrorV1::Io(error)) => {
            let actual = error.get_ref().unwrap().downcast_ref::<Marker>().unwrap();
            assert_eq!(actual.0.as_ptr(), address);
        }
        other => panic!("original typed I/O error changed: {other:?}"),
    }
    let marker = Marker(Box::new([42; 19]));
    let address = marker.0.as_ptr();
    owner.failure = Some(NativeBudgetErrorV1::Store(
        rusqlite::Error::ToSqlConversionFailure(Box::new(marker)),
    ));
    match store.reobserve_payment(&mut owner, id) {
        Err(NativeBudgetErrorV1::Store(rusqlite::Error::ToSqlConversionFailure(error))) => {
            let actual = error.downcast_ref::<Marker>().unwrap();
            assert_eq!(actual.0.as_ptr(), address);
        }
        other => panic!("original owned Store error changed: {other:?}"),
    }
    assert_eq!(owner.queries.len(), 3);
    assert_eq!(image(&store), before);
    assert!(store.recovery_expected_v3.is_none() && store.recovery_committed_v3.is_none());
    assert!(store.connection.is_autocommit());
}

fn assert_sqlite_transaction_authorizer_mapping() {
    let mut connection = rusqlite::Connection::open_in_memory().unwrap();
    let operations = Arc::new(Mutex::new(Vec::new()));
    let observed = operations.clone();
    connection
        .authorizer(Some(move |context: AuthContext<'_>| {
            if let AuthAction::Transaction { operation } = context.action {
                observed.lock().unwrap().push(operation);
            }
            Authorization::Allow
        }))
        .unwrap();
    connection
        .execute_batch("BEGIN; COMMIT; BEGIN; ROLLBACK;")
        .unwrap();
    connection
        .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
        .unwrap();
    assert!(connection.is_autocommit());
    // The locked rusqlite 0.41.1 maps SQLite's COMMIT event to Unknown.
    // Observe the real SQLite sequence before using that mapping in either test.
    assert_eq!(
        *operations.lock().unwrap(),
        [
            TransactionOperation::Begin,
            TransactionOperation::Unknown,
            TransactionOperation::Begin,
            TransactionOperation::Rollback,
        ]
    );
}

#[test]
fn native_v43_physical_read_begin_and_commit_refusals_preserve_order_and_retry() {
    assert_sqlite_transaction_authorizer_mapping();
    for point in 0..6 {
        let directory = tempfile::tempdir().unwrap();
        let (mut native, mut a, id) = fixture(&directory.path().join("native.sqlite"), 4);
        let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), 4);
        let before = image(&native);
        for store in [&mut native, &mut original] {
            let begins = Arc::new(AtomicUsize::new(0));
            let denied = Arc::new(AtomicUsize::new(0));
            store
                .connection
                .authorizer(Some(move |context: AuthContext<'_>| {
                    let current = if matches!(
                        context.action,
                        AuthAction::Transaction {
                            operation: TransactionOperation::Begin
                        }
                    ) {
                        begins.fetch_add(1, Ordering::SeqCst) + 1
                    } else {
                        begins.load(Ordering::SeqCst)
                    };
                    let selected = current == point / 3 + 1
                        && match point % 3 {
                            0 => matches!(
                                context.action,
                                AuthAction::Transaction {
                                    operation: TransactionOperation::Begin
                                }
                            ),
                            1 => matches!(
                                context.action,
                                AuthAction::Read {
                                    table_name: "native_generation_meta_v2",
                                    ..
                                }
                            ),
                            // The helper observes COMMIT as Unknown in the locked API.
                            2 => matches!(
                                context.action,
                                AuthAction::Transaction {
                                    operation: TransactionOperation::Unknown
                                }
                            ),
                            _ => unreachable!(),
                        };
                    if selected && denied.fetch_add(1, Ordering::SeqCst) == 0 {
                        Authorization::Deny
                    } else {
                        Authorization::Allow
                    }
                }))
                .unwrap();
        }
        let n = native.reobserve_payment(&mut a, id);
        let o = original.reobserve_payment_original_v2(&mut b, id);
        assert!(
            matches!(n, Err(NativeBudgetErrorV1::Store(_))),
            "point {point}: {n:?}"
        );
        assert_eq!(outcome(&n), outcome(&o), "physical refusal point {point}");
        assert_eq!(a.queries, b.queries);
        assert_eq!(a.queries.len(), usize::from(point >= 3));
        for store in [&mut native, &mut original] {
            store
                .connection
                .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
                .unwrap();
            assert!(store.connection.is_autocommit());
            assert!(store.recovery_committed_v3.is_none());
            assert_eq!(image(store), before);
        }
        assert_eq!(
            native.reobserve_payment(&mut a, id).unwrap(),
            original.reobserve_payment_original_v2(&mut b, id).unwrap()
        );
        assert_eq!(a.queries.len(), usize::from(point >= 3) + 1);
        assert_eq!(image(&native), before);
    }
}

#[test]
fn native_v43_shared_readonly_connection_ends_both_snapshots_without_write_attempts() {
    assert_sqlite_transaction_authorizer_mapping();
    let directory = tempfile::tempdir().unwrap();
    let (mut store, mut owner, id) = fixture(&directory.path().join("native.sqlite"), 4);
    let before = image(&store);
    let trace = Arc::new(Mutex::new(Vec::new()));
    let actual = trace.clone();
    let writes = Arc::new(AtomicUsize::new(0));
    let attempted = writes.clone();
    store
        .connection
        .authorizer(Some(move |context: AuthContext<'_>| {
            match context.action {
                AuthAction::Transaction {
                    operation: TransactionOperation::Begin,
                } => actual.lock().unwrap().push("begin"),
                // The helper observes COMMIT as Unknown in the locked API.
                AuthAction::Transaction {
                    operation: TransactionOperation::Unknown,
                } => actual.lock().unwrap().push("commit"),
                AuthAction::Transaction {
                    operation: TransactionOperation::Rollback,
                } => actual.lock().unwrap().push("rollback"),
                AuthAction::Insert { .. }
                | AuthAction::Update { .. }
                | AuthAction::Delete { .. } => {
                    attempted.fetch_add(1, Ordering::SeqCst);
                    return Authorization::Deny;
                }
                _ => {}
            }
            Authorization::Allow
        }))
        .unwrap();
    let shared: &NativeGenerationStoreV2 = &store;
    let observed = shared
        .reobserve_payment(
            &mut DuringPayment {
                inner: &mut owner,
                action: || {
                    assert!(shared.connection.is_autocommit());
                    trace.lock().unwrap().push("owner");
                    Ok(())
                },
            },
            id,
        )
        .unwrap();
    assert_eq!(observed.operation, sha256(b"GR43-EXACT-HISTORICAL-WIRE"));
    assert_eq!(
        *trace.lock().unwrap(),
        ["begin", "commit", "owner", "begin", "commit"]
    );
    assert_eq!(writes.load(Ordering::SeqCst), 0);
    store
        .connection
        .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
        .unwrap();
    assert_eq!(image(&store), before);
    assert!(store.recovery_committed_v3.is_none());
}

#[test]
fn native_v43_same_connection_owner_transactions_survive_callback_and_second_begin_errors() {
    for owner_error in [false, true] {
        let directory = tempfile::tempdir().unwrap();
        let mut outcomes = Vec::new();
        for native_path in [false, true] {
            let path = directory.path().join(if native_path {
                "native.sqlite"
            } else {
                "original.sqlite"
            });
            let (store, mut owner, id) = fixture(&path, 4);
            let before = image(&store);
            store
                .connection
                .execute_batch("CREATE TEMP TABLE gr43_owner_note(value INTEGER)")
                .unwrap();
            let shared = &store;
            let mut callback = DuringPayment {
                inner: &mut owner,
                action: || {
                    assert!(shared.connection.is_autocommit());
                    shared.connection.execute_batch("BEGIN DEFERRED")?;
                    shared
                        .connection
                        .execute("INSERT INTO gr43_owner_note VALUES(1)", [])?;
                    if owner_error {
                        Err(NativeBudgetErrorV1::Invalid("GR43_OWNER_AFTER_BEGIN"))
                    } else {
                        Ok(())
                    }
                },
            };
            let result = if native_path {
                shared.reobserve_payment(&mut callback, id)
            } else {
                shared.reobserve_payment_original_v2(&mut callback, id)
            };
            if owner_error {
                assert!(matches!(
                    result,
                    Err(NativeBudgetErrorV1::Invalid("GR43_OWNER_AFTER_BEGIN"))
                ));
            } else {
                assert!(matches!(result, Err(NativeBudgetErrorV1::Store(_))));
            }
            outcomes.push(outcome(&result));
            assert_eq!(owner.queries.len(), 1);
            assert!(
                !store.connection.is_autocommit(),
                "read cleanup rolled back an owner-created transaction"
            );
            assert_eq!(
                store
                    .connection
                    .query_row("SELECT count(*) FROM gr43_owner_note", [], |row| row
                        .get::<_, u64>(0))
                    .unwrap(),
                1
            );
            assert_eq!(image(&store), before);
            assert!(store.recovery_committed_v3.is_none());
            // Only the actual owner ends its still-live transaction.
            store.connection.execute_batch("ROLLBACK").unwrap();
            assert_eq!(
                store
                    .connection
                    .query_row("SELECT count(*) FROM gr43_owner_note", [], |row| row
                        .get::<_, u64>(0))
                    .unwrap(),
                0
            );
            assert!(store.connection.is_autocommit());
            assert_eq!(image(&store), before);
        }
        assert_eq!(outcomes[0], outcomes[1]);
    }
}

#[test]
fn native_v43_second_connection_append_refuses_current_and_fenced_heads_after_owner() {
    for advance in [false, true] {
        for fenced in [false, true] {
            let directory = tempfile::tempdir().unwrap();
            let mut observations = Vec::new();
            for native_path in [false, true] {
                let path = directory.path().join(if native_path {
                    "native.sqlite"
                } else {
                    "original.sqlite"
                });
                let (mut store, mut owner, id) = fixture(&path, 4);
                let history = store.readback(id).unwrap();
                let checkpoint = store.recovery_checkpoint_v3().unwrap();
                if fenced {
                    store.recovery_expected_v3 = Some(checkpoint);
                }
                let mut next = statement();
                next.task = [44; 32];
                next.provider_operation = [45; 32];
                next.request_digest = [46; 32];
                let mut next_owner = MockOwner::new(&next);
                next_owner.anchor = owner.inner.anchor;
                if advance {
                    next_owner.anchor.generation += 1;
                    next_owner.anchor.height += 1;
                    next_owner.anchor.block[0] += 1;
                }
                let mut writer = NativeGenerationStoreV2::open(&path, cfg()).unwrap();
                let mut callback = DuringPayment {
                    inner: &mut owner,
                    action: || {
                        writer.prepare(&mut next_owner, next.clone())?;
                        Ok(())
                    },
                };
                let result = if native_path {
                    store.reobserve_payment(&mut callback, id)
                } else {
                    store.reobserve_payment_original_v2(&mut callback, id)
                };
                let expected = if fenced {
                    "GENERATION_RECOVERY_TRANSACTION_HEAD"
                } else {
                    "GENERATION_PAYMENT_JOURNAL_CHANGED"
                };
                assert!(
                    matches!(&result, Err(NativeBudgetErrorV1::Invalid(code)) if *code == expected)
                );
                assert_eq!(owner.queries.len(), 1);
                assert!(store.recovery_committed_v3.is_none());
                assert!(store.connection.is_autocommit());
                store.recovery_expected_v3 = None;
                assert_eq!(store.readback(id).unwrap(), history);
                let after = image(&store);
                observations.push((outcome(&result), after.clone()));
                drop(writer);
                drop(store);
                let cold = NativeGenerationStoreV2::open(&path, cfg()).unwrap();
                owner.inner.anchor = next_owner.anchor;
                assert_eq!(
                    cold.reobserve_payment(&mut owner, id).unwrap().anchor,
                    next_owner.anchor
                );
                assert_eq!(image(&cold), after);
                assert_eq!(cold.readback(id).unwrap(), history);
            }
            assert_eq!(observations[0], observations[1]);
        }
    }
}

#[test]
fn native_v43_actual_first_write_checkpoint_takes_precedence_without_read_checkpoint_update() {
    let directory = tempfile::tempdir().unwrap();
    let mut observed = Vec::new();
    for native_path in [false, true] {
        let path = directory.path().join(if native_path {
            "native.sqlite"
        } else {
            "original.sqlite"
        });
        let (mut store, mut owner, id) = fixture(&path, 3);
        let expected = store.recovery_checkpoint_v3().unwrap();
        let (payment, committed) = store
            .with_recovery_fence_v3(expected, |store| {
                if native_path {
                    store.record_payment(&mut owner, id)?;
                } else {
                    store.record_payment_original_v2(&mut owner, id)?;
                }
                let actual = store.recovery_committed_v3.unwrap();
                assert_ne!(actual, expected);
                let before = image(store);
                let result = if native_path {
                    store.reobserve_payment(&mut owner, id)?
                } else {
                    store.reobserve_payment_original_v2(&mut owner, id)?
                };
                assert_eq!(store.recovery_expected_v3, Some(expected));
                assert_eq!(store.recovery_committed_v3, Some(actual));
                assert_eq!(image(store), before);
                Ok(result)
            })
            .unwrap();
        assert_eq!(committed.sequence, expected.sequence + 1);
        assert_eq!(store.recovery_checkpoint_v3().unwrap(), committed);
        assert!(store.recovery_expected_v3.is_none() && store.recovery_committed_v3.is_none());
        assert_eq!(owner.queries.len(), 2);
        observed.push((payment, committed, image(&store)));
    }
    assert_eq!(observed[0], observed[1]);
}

#[test]
fn native_v43_two_complete_snapshots_replay_across_the_first_private_record_bank() {
    fn large(path: &Path) -> (NativeGenerationStoreV2, PaymentOwner, Hash) {
        let mut config = cfg();
        config.max_records = 200;
        let mut store = NativeGenerationStoreV2::open(path, config).unwrap();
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
        let (s, mut inner, id) = last.unwrap();
        store.begin(&mut inner, id).unwrap();
        store.bind_job(id, job(&s)).unwrap();
        store.verify(&mut inner, id, &evidence()).unwrap();
        inner.receipt(&s);
        store
            .prepare_settlement(&mut inner, id, b"GR43-BANK-181".to_vec())
            .unwrap();
        inner.paid = true;
        let mut owner = PaymentOwner {
            inner,
            queries: vec![],
            failure: None,
            variant: 0,
        };
        store.record_payment_original_v2(&mut owner, id).unwrap();
        owner.queries.clear();
        (store, owner, id)
    }
    let directory = tempfile::tempdir().unwrap();
    let (native, mut a, id) = large(&directory.path().join("native.sqlite"));
    let (original, mut b, _) = large(&directory.path().join("original.sqlite"));
    let before = image(&native);
    assert_eq!(
        native.reobserve_payment(&mut a, id).unwrap(),
        original.reobserve_payment_original_v2(&mut b, id).unwrap()
    );
    assert_eq!(a.queries, b.queries);
    assert_eq!(a.queries.len(), 1);
    assert_eq!(image(&native), before);
    assert_eq!(image(&original), before);
    assert!(native.connection.is_autocommit() && native.recovery_committed_v3.is_none());
}
