//! Exercise the real feature-selected M12 verify route and borrowed caller state.
//! The owner is a test fixture; these tests do not establish cryptographic proof validity.
use super::*;
use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
use std::{
    fmt, io,
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc,
    },
};

struct TraceOwner {
    inner: MockOwner,
    calls: Vec<&'static str>,
    fail: Option<(usize, NativeBudgetErrorV1)>,
    expected_evidence: Option<[(usize, usize); 3]>,
    change_verdict: Option<fn(&mut IndependentFullVerdictV2)>,
    during_verify: Option<Box<dyn FnOnce()>>,
}

impl TraceOwner {
    fn new(statement: &GenerationStatementV2) -> Self {
        Self {
            inner: MockOwner::new(statement),
            calls: Vec::new(),
            fail: None,
            expected_evidence: None,
            change_verdict: None,
            during_verify: None,
        }
    }
    fn enter(&mut self, stage: &'static str) -> Result<()> {
        self.calls.push(stage);
        if self
            .fail
            .as_ref()
            .is_some_and(|(index, _)| *index == self.calls.len())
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
        self.enter("funding")?;
        self.inner.observe_funding(source)
    }
}

impl NativeGenerationOwnerV2 for TraceOwner {
    fn clock_checkpoint(&mut self) -> Result<ClockCheckpointV2> {
        self.enter("clock")?;
        self.inner.clock_checkpoint()
    }
    fn claim_generation_task(&mut self, _: &GenerationStatementV2, _: Hash) -> Result<()> {
        panic!("verify must not claim a generation task")
    }
    fn check_settlement_wire(
        &mut self,
        _: &GenerationStatementV2,
        _: &[u8],
    ) -> Result<NativePaymentQueryV1> {
        panic!("verify must not check settlement wire")
    }
    fn verify_full_generation(
        &mut self,
        statement: &GenerationStatementV2,
        job: &ProviderJobV2,
        evidence: &GenerationEvidenceV2<'_>,
    ) -> Result<IndependentFullVerdictV2> {
        self.enter("verify")?;
        if let Some(expected) = self.expected_evidence {
            assert_eq!(
                [
                    evidence.receipt,
                    evidence.header,
                    evidence.expected_artifacts
                ]
                .map(|slice| (slice.as_ptr() as usize, slice.len())),
                expected
            );
        }
        assert_eq!(job.provider_namespace, statement.provider_namespace);
        assert_eq!(job.operation, statement.provider_operation);
        assert_eq!(job.request_digest, statement.request_digest);
        if let Some(action) = self.during_verify.take() {
            action();
        }
        let mut verdict = self
            .inner
            .verify_full_generation(statement, job, evidence)?;
        if let Some(change) = self.change_verdict {
            change(&mut verdict);
        }
        Ok(verdict)
    }
}

type EventRow = (u64, Vec<u8>, Vec<u8>);
type MetaRow = (Vec<u8>, Vec<u8>, u64, Vec<u8>);
#[derive(Debug, Eq, PartialEq)]
struct Image {
    meta: MetaRow,
    rows: Vec<EventRow>,
}

fn image(store: &NativeGenerationStoreV2) -> Image {
    let meta = store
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
    Image { meta, rows }
}

fn ready(path: &Path, statement: &GenerationStatementV2) -> (NativeGenerationStoreV2, Hash) {
    let mut setup = MockOwner::new(statement);
    started(path, statement, &mut setup)
}

fn invalid(result: Result<()>, reason: &'static str) {
    assert!(matches!(result, Err(NativeBudgetErrorV1::Invalid(actual)) if actual == reason));
}

#[test]
fn native_v39_borrows_complete_evidence_across_page_boundaries_in_original_order() {
    for length in [0usize, 65_535, 65_536, 65_537, 1_048_577] {
        let directory = tempfile::tempdir().unwrap();
        let mut s = statement();
        s.resource_cap.receipt_bytes = length as u64;
        let (mut store, id) = ready(&directory.path().join("journal.sqlite"), &s);
        let bytes = (0..length)
            .map(|index| (index % 251) as u8)
            .collect::<Vec<_>>();
        let e = GenerationEvidenceV2 {
            receipt: &bytes,
            ..evidence()
        };
        let before = image(&store);
        let mut owner = TraceOwner::new(&s);
        owner.expected_evidence = Some(
            [e.receipt, e.header, e.expected_artifacts]
                .map(|slice| (slice.as_ptr() as usize, slice.len())),
        );
        store.verify(&mut owner, id, &e).unwrap();
        assert_eq!(owner.calls, ["clock", "verify", "clock", "funding"]);
        assert_eq!(owner.inner.verify_calls, 1);
        let after = image(&store);
        assert_eq!(&after.rows[..before.rows.len()], before.rows.as_slice());
        assert_eq!(after.rows.len(), before.rows.len() + 1);
        let event: Event = borsh::from_slice(&after.rows.last().unwrap().1).unwrap();
        let Event::Verified {
            id: actual,
            verdict,
            ..
        } = event
        else {
            panic!("verify appended another event")
        };
        assert_eq!(actual, id);
        assert_eq!(verdict.receipt_sha256, sha256(&bytes));
        assert_eq!(verdict.consumed.receipt_bytes, length as u64);
        assert!(store.connection.is_autocommit());
    }
}

#[test]
fn native_v39_initial_verified_replay_keeps_rows_and_never_calls_owner() {
    let directory = tempfile::tempdir().unwrap();
    let s = statement();
    let (mut store, id) = ready(&directory.path().join("journal.sqlite"), &s);
    store
        .verify(&mut TraceOwner::new(&s), id, &evidence())
        .unwrap();
    let before = image(&store);
    let mut unavailable = TraceOwner::new(&s);
    unavailable.fail = Some((1, NativeBudgetErrorV1::Owner("unavailable owner".into())));
    store.verify(&mut unavailable, id, &evidence()).unwrap();
    assert!(unavailable.calls.is_empty());
    assert!(unavailable.fail.is_some());
    assert_eq!(image(&store), before);
    let wrong = GenerationEvidenceV2 {
        receipt: b"different receipt",
        ..evidence()
    };
    invalid(
        store.verify(&mut unavailable, id, &wrong),
        "GENERATION_VERDICT_REPLAY",
    );
    assert!(unavailable.calls.is_empty());
    assert_eq!(image(&store), before);
}

#[test]
fn native_v39_every_callback_moves_original_owner_allocation_without_reconstruction() {
    for stage in 1..=4 {
        let directory = tempfile::tempdir().unwrap();
        let s = statement();
        let (mut store, id) = ready(&directory.path().join("journal.sqlite"), &s);
        let before = image(&store);
        let message = "original owner error with unicode 字节 and no small limit;".repeat(4096);
        let (pointer, length, capacity) = (message.as_ptr(), message.len(), message.capacity());
        let mut owner = TraceOwner::new(&s);
        owner.fail = Some((stage, NativeBudgetErrorV1::Owner(message)));
        let NativeBudgetErrorV1::Owner(actual) =
            store.verify(&mut owner, id, &evidence()).unwrap_err()
        else {
            panic!("original owner error changed variant")
        };
        assert_eq!(
            (actual.as_ptr(), actual.len(), actual.capacity()),
            (pointer, length, capacity)
        );
        assert_eq!(
            owner.calls,
            ["clock", "verify", "clock", "funding"][..stage]
        );
        assert!(owner.fail.is_none());
        assert_eq!(image(&store), before);
        assert!(store.connection.is_autocommit());
    }
}

#[derive(Debug)]
struct Cause(Arc<String>);
impl fmt::Display for Cause {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.0)
    }
}
impl std::error::Error for Cause {}

#[test]
fn native_v39_every_callback_retains_actual_boxed_io_source_identity() {
    for stage in 1..=4 {
        let directory = tempfile::tempdir().unwrap();
        let s = statement();
        let (mut store, id) = ready(&directory.path().join("journal.sqlite"), &s);
        let before = image(&store);
        let identity = Arc::new("original borrowed callback source".repeat(1024));
        let error = io::Error::new(io::ErrorKind::BrokenPipe, Cause(identity.clone()));
        let pointer = std::ptr::from_ref(error.get_ref().unwrap());
        let mut owner = TraceOwner::new(&s);
        owner.fail = Some((stage, NativeBudgetErrorV1::Io(error)));
        let NativeBudgetErrorV1::Io(actual) =
            store.verify(&mut owner, id, &evidence()).unwrap_err()
        else {
            panic!("original Io error changed variant")
        };
        assert_eq!(actual.kind(), io::ErrorKind::BrokenPipe);
        assert!(std::ptr::eq(
            pointer,
            std::ptr::from_ref(actual.get_ref().unwrap())
        ));
        assert!(Arc::ptr_eq(
            &actual.get_ref().unwrap().downcast_ref::<Cause>().unwrap().0,
            &identity
        ));
        assert_eq!(owner.calls.len(), stage);
        assert_eq!(image(&store), before);
        assert!(store.connection.is_autocommit());
    }
}

#[test]
fn native_v39_every_callback_retains_boxed_store_conversion_source_identity() {
    for stage in 1..=4 {
        let directory = tempfile::tempdir().unwrap();
        let s = statement();
        let (mut store, id) = ready(&directory.path().join("journal.sqlite"), &s);
        let before = image(&store);
        let identity = Arc::new("original store conversion".repeat(1024));
        let boxed: Box<dyn std::error::Error + Send + Sync> = Box::new(Cause(identity.clone()));
        let pointer = std::ptr::from_ref(boxed.as_ref());
        let original =
            rusqlite::Error::FromSqlConversionFailure(7, rusqlite::types::Type::Blob, boxed);
        let mut owner = TraceOwner::new(&s);
        owner.fail = Some((stage, NativeBudgetErrorV1::Store(original)));
        let NativeBudgetErrorV1::Store(rusqlite::Error::FromSqlConversionFailure(
            column,
            kind,
            cause,
        )) = store.verify(&mut owner, id, &evidence()).unwrap_err()
        else {
            panic!("original Store error changed variant")
        };
        assert_eq!((column, kind), (7, rusqlite::types::Type::Blob));
        assert!(std::ptr::eq(pointer, std::ptr::from_ref(cause.as_ref())));
        assert!(Arc::ptr_eq(
            &cause.downcast_ref::<Cause>().unwrap().0,
            &identity
        ));
        assert_eq!(owner.calls.len(), stage);
        assert_eq!(image(&store), before);
        assert!(store.connection.is_autocommit());
    }
}

#[test]
fn native_v39_verifier_allows_concurrent_cancel_then_rechecks_original_fence() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("journal.sqlite");
    let s = statement();
    let (mut store, id) = ready(&path, &s);
    let before = image(&store);
    let mut owner = TraceOwner::new(&s);
    owner.inner.cancel_during_verify = Some((path.clone(), id));
    invalid(
        store.verify(&mut owner, id, &evidence()),
        "GENERATION_VERIFICATION_FENCE",
    );
    assert_eq!(owner.calls, ["clock", "verify", "clock", "funding"]);
    let after = image(&store);
    assert_eq!(after.rows.len(), before.rows.len() + 1);
    assert_eq!(&after.rows[..before.rows.len()], before.rows.as_slice());
    let event: Event = borsh::from_slice(&after.rows.last().unwrap().1).unwrap();
    assert!(
        matches!(event, Event::Cancel { id: actual, reason } if actual == id && reason == [99; 32])
    );
    assert!(store.readback(id).unwrap().verified.is_none());
    assert!(store.connection.is_autocommit());
}

#[test]
fn native_v39_concurrent_equal_verdict_replays_before_second_owner_even_after_cancel() {
    for cancel_after in [false, true] {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("journal.sqlite");
        let s = statement();
        let (mut store, id) = ready(&path, &s);
        let before = image(&store);
        let mut owner = TraceOwner::new(&s);
        let other_path = path.clone();
        let other_statement = s.clone();
        owner.during_verify = Some(Box::new(move || {
            let mut other = NativeGenerationStoreV2::open(&other_path, cfg()).unwrap();
            other
                .verify(&mut TraceOwner::new(&other_statement), id, &evidence())
                .unwrap();
            if cancel_after {
                other.cancel(id, [87; 32]).unwrap();
            }
        }));
        store.verify(&mut owner, id, &evidence()).unwrap();
        assert_eq!(owner.calls, ["clock", "verify"]);
        let after = image(&store);
        assert_eq!(
            after.rows.len(),
            before.rows.len() + 1 + usize::from(cancel_after)
        );
        assert_eq!(&after.rows[..before.rows.len()], before.rows.as_slice());
        let record = store.readback(id).unwrap();
        assert!(record.verified.is_some());
        assert_eq!(record.cancellation, cancel_after.then_some([87; 32]));
        assert!(store.connection.is_autocommit());
    }
}

#[test]
fn native_v39_public_fence_rejects_concurrent_suffix_before_second_owner() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("journal.sqlite");
    let s = statement();
    let (mut store, id) = ready(&path, &s);
    let point = store.recovery_checkpoint_v3().unwrap();
    let mut owner = TraceOwner::new(&s);
    owner.inner.cancel_during_verify = Some((path, id));
    let result =
        store.with_recovery_fence_v3(point, |store| store.verify(&mut owner, id, &evidence()));
    assert!(matches!(
        result,
        Err(NativeBudgetErrorV1::Invalid(
            "GENERATION_RECOVERY_TRANSACTION_HEAD"
        ))
    ));
    assert_eq!(owner.calls, ["clock", "verify"]);
    assert!(store.recovery_expected_v3.is_none() && store.recovery_committed_v3.is_none());
    assert_eq!(store.readback(id).unwrap().cancellation, Some([99; 32]));
    assert!(store.readback(id).unwrap().verified.is_none());
}

#[test]
fn native_v39_caller_busy_timeout_and_primary_owner_survive_one_failed_rollback() {
    let directory = tempfile::tempdir().unwrap();
    let s = statement();
    let (mut store, id) = ready(&directory.path().join("journal.sqlite"), &s);
    let before = image(&store);
    store
        .connection
        .busy_timeout(Duration::from_millis(253))
        .unwrap();
    let attempts = Arc::new(AtomicUsize::new(0));
    let seen = attempts.clone();
    store
        .connection
        .authorizer(Some(move |context: AuthContext<'_>| {
            if matches!(
                context.action,
                AuthAction::Transaction {
                    operation: TransactionOperation::Rollback
                }
            ) {
                seen.fetch_add(1, Ordering::SeqCst);
                return Authorization::Deny;
            }
            Authorization::Allow
        }))
        .unwrap();
    let original = "funding error before rollback".repeat(4096);
    let pointer = original.as_ptr();
    let mut owner = TraceOwner::new(&s);
    owner.fail = Some((4, NativeBudgetErrorV1::Owner(original)));
    let NativeBudgetErrorV1::Owner(actual) = store.verify(&mut owner, id, &evidence()).unwrap_err()
    else {
        panic!("cleanup replaced the original funding error")
    };
    assert_eq!(actual.as_ptr(), pointer);
    assert_eq!(attempts.load(Ordering::SeqCst), 1);
    assert!(!store.connection.is_autocommit());
    store
        .connection
        .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
        .unwrap();
    store.connection.execute_batch("ROLLBACK").unwrap();
    let timeout: u64 = store
        .connection
        .pragma_query_value(None, "busy_timeout", |row| row.get(0))
        .unwrap();
    assert_eq!(timeout, 253);
    assert_eq!(image(&store), before);
}

#[test]
fn native_v39_failed_write_commit_does_not_acknowledge_a_recovery_successor() {
    let directory = tempfile::tempdir().unwrap();
    let s = statement();
    let (mut store, id) = ready(&directory.path().join("journal.sqlite"), &s);
    let before = image(&store);
    store.recovery_expected_v3 = Some(store.recovery_checkpoint_v3().unwrap());
    let commits = Arc::new(AtomicUsize::new(0));
    let seen = commits.clone();
    // rusqlite 0.41.1 maps SQLite's COMMIT authorizer event to Unknown.
    // Count the first read COMMIT, then deny the following write COMMIT.
    store
        .connection
        .authorizer(Some(move |context: AuthContext<'_>| {
            if matches!(
                context.action,
                AuthAction::Transaction {
                    operation: TransactionOperation::Unknown
                }
            ) && seen.fetch_add(1, Ordering::SeqCst) == 1
            {
                return Authorization::Deny;
            }
            Authorization::Allow
        }))
        .unwrap();
    assert!(matches!(
        store.verify(&mut TraceOwner::new(&s), id, &evidence()),
        Err(NativeBudgetErrorV1::Store(_))
    ));
    assert_eq!(commits.load(Ordering::SeqCst), 2);
    assert!(store.recovery_committed_v3.is_none());
    assert!(store.connection.is_autocommit());
    store
        .connection
        .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
        .unwrap();
    store.recovery_expected_v3 = None;
    assert_eq!(image(&store), before);
}

#[test]
fn native_v39_postcommit_read_failure_retains_actual_local_successor() {
    let directory = tempfile::tempdir().unwrap();
    let s = statement();
    let (mut store, id) = ready(&directory.path().join("journal.sqlite"), &s);
    let before = image(&store);
    let point = store.recovery_checkpoint_v3().unwrap();
    store.recovery_expected_v3 = Some(point);
    let begins = Arc::new(AtomicUsize::new(0));
    let seen = begins.clone();
    store
        .connection
        .authorizer(Some(move |context: AuthContext<'_>| {
            if matches!(
                context.action,
                AuthAction::Transaction {
                    operation: TransactionOperation::Begin
                }
            ) && seen.fetch_add(1, Ordering::SeqCst) == 2
            {
                return Authorization::Deny;
            }
            Authorization::Allow
        }))
        .unwrap();
    let mut owner = TraceOwner::new(&s);
    assert!(matches!(
        store.verify(&mut owner, id, &evidence()),
        Err(NativeBudgetErrorV1::Store(_))
    ));
    assert_eq!(owner.calls, ["clock", "verify", "clock", "funding"]);
    assert_eq!(begins.load(Ordering::SeqCst), 3);
    assert_eq!(
        store.recovery_committed_v3.unwrap().sequence,
        point.sequence + 1
    );
    assert!(store.connection.is_autocommit());
    store
        .connection
        .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
        .unwrap();
    assert_eq!(
        store.recovery_committed_v3.unwrap(),
        store.recovery_checkpoint_v3().unwrap()
    );
    let after = image(&store);
    assert_eq!(after.rows.len(), before.rows.len() + 1);
    assert_eq!(&after.rows[..before.rows.len()], before.rows.as_slice());
    store.recovery_expected_v3 = None;
    store.recovery_committed_v3 = None;
    let mut unavailable = TraceOwner::new(&s);
    unavailable.fail = Some((
        1,
        NativeBudgetErrorV1::Owner("offline after actual commit".into()),
    ));
    store.verify(&mut unavailable, id, &evidence()).unwrap();
    assert!(unavailable.calls.is_empty());
    assert_eq!(image(&store), after);
}
