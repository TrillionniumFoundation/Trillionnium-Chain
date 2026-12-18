//! Public HIA readback versus the retained original method on actual SQLite.
//! The generation owner/verifier is the explicit trusted-boundary test fixture.
use super::*;
use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Arc, Mutex,
};

type EventRow = (u64, Vec<u8>, Vec<u8>);
type JournalImage = (Vec<u8>, Vec<u8>, u64, Vec<u8>, Vec<EventRow>);

fn require_actual_commit_mapping() {
    // The locked rusqlite 0.41.1 maps SQLite COMMIT to Unknown. Check that
    // mapping using actual SQL before treating it as the read-commit event.
    let mut connection = Connection::open_in_memory().unwrap();
    let seen = Arc::new(Mutex::new(Vec::new()));
    let actual = seen.clone();
    connection
        .authorizer(Some(move |context: AuthContext<'_>| {
            if let AuthAction::Transaction { operation } = context.action {
                actual.lock().unwrap().push(operation);
            }
            Authorization::Allow
        }))
        .unwrap();
    connection
        .execute_batch("BEGIN DEFERRED; COMMIT; BEGIN DEFERRED; ROLLBACK")
        .unwrap();
    assert_eq!(
        *seen.lock().unwrap(),
        vec![
            TransactionOperation::Begin,
            TransactionOperation::Unknown,
            TransactionOperation::Begin,
            TransactionOperation::Rollback
        ]
    );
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

fn fixture(
    path: &Path,
    stage: usize,
    job_id: &str,
    wire: &[u8],
) -> (NativeGenerationStoreV2, MockOwner, Hash) {
    let s = statement();
    let mut store = NativeGenerationStoreV2::open(path, cfg()).unwrap();
    store.journal_identity = [94; 32];
    store
        .connection
        .execute(
            "UPDATE native_generation_meta_v2 SET journal=?1",
            [[94u8; 32].as_slice()],
        )
        .unwrap();
    let mut owner = MockOwner::new(&s);
    let id = store.prepare(&mut owner, s.clone()).unwrap();
    if stage >= 1 {
        assert!(matches!(
            store.begin(&mut owner, id).unwrap(),
            DispatchDecisionV2::New
        ));
    }
    if stage >= 2 {
        let mut actual = job(&s);
        actual.job_id = job_id.into();
        store.bind_job(id, actual).unwrap();
    }
    if stage >= 3 {
        store.verify(&mut owner, id, &evidence()).unwrap();
    }
    if stage >= 4 {
        owner.receipt(&s);
        store
            .prepare_settlement(&mut owner, id, wire.to_vec())
            .unwrap();
    }
    if stage >= 5 {
        owner.paid = true;
        store.record_payment(&mut owner, id).unwrap();
    }
    (store, owner, id)
}

fn outcome(
    result: &Result<GenerationReadbackV2>,
) -> std::result::Result<GenerationReadbackV2, String> {
    result
        .as_ref()
        .cloned()
        .map_err(|error| format!("{error:?}|{error}"))
}

fn equal_read(store: &NativeGenerationStoreV2, id: Hash) -> Result<GenerationReadbackV2> {
    let before = image(store);
    let expected = store.recovery_expected_v3;
    let committed = store.recovery_committed_v3;
    let original = store.readback_original_v2(id);
    let actual = store.readback(id);
    assert_eq!(outcome(&actual), outcome(&original));
    assert_eq!(image(store), before);
    assert_eq!(store.recovery_expected_v3, expected);
    assert_eq!(store.recovery_committed_v3, committed);
    assert!(store.connection.is_autocommit());
    actual
}

#[test]
fn native_v44_all_six_history_prefixes_keep_all_nine_original_public_fields() {
    for stage in 0..6 {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("history.sqlite");
        let (store, _, id) = fixture(&path, stage, "V44-EXACT-JOB", b"V44-EXACT-WIRE");
        let value = equal_read(&store, id).unwrap();
        assert_eq!(value.statement, statement());
        assert_eq!(value.dispatch_intent, stage >= 1);
        assert_eq!(value.job.is_some(), stage >= 2);
        assert_eq!(value.verified.is_some(), stage >= 3);
        assert!(value.failure.is_none() && value.cancellation.is_none());
        assert_eq!(value.settlement.is_some(), stage >= 4);
        assert_eq!(value.historical_payment.is_some(), stage >= 5);
        assert_eq!(
            value.resource_charge,
            if stage >= 3 {
                value.verified.as_ref().unwrap().consumed.clone()
            } else {
                statement().resource_cap
            }
        );
        drop(store);
        let cold = NativeGenerationStoreV2::open(&path, cfg()).unwrap();
        assert_eq!(equal_read(&cold, id).unwrap(), value);
    }
}

#[test]
fn native_v44_utf8_jobs_and_maximum_binary_settlement_retain_exact_public_bytes() {
    for job_id in [
        "a".to_string(),
        "a".repeat(512),
        "界".repeat(170) + "ab",
        "é".repeat(256),
        "a\u{301}".repeat(170) + "ab",
    ] {
        for wire in [vec![0], (0..4096).map(|n| (n % 256) as u8).collect()] {
            let directory = tempfile::tempdir().unwrap();
            let (store, _, id) =
                fixture(&directory.path().join("variable.sqlite"), 5, &job_id, &wire);
            let value = equal_read(&store, id).unwrap();
            assert_eq!(value.job.unwrap().job_id, job_id);
            assert_eq!(value.settlement.unwrap().exact_wire, wire);
            assert!(value.historical_payment.is_some());
        }
    }
}

#[test]
fn native_v44_absent_zero_and_overrun_measurements_keep_original_charge_and_cancellation() {
    for kind in [
        FailureKindV2::InvalidProof,
        FailureKindV2::Failed,
        FailureKindV2::Unknown,
        FailureKindV2::ResourceOverrun,
    ] {
        for measured in [None, Some(0), Some(u64::MAX)] {
            let directory = tempfile::tempdir().unwrap();
            let (mut store, _, id) =
                fixture(&directory.path().join("failure.sqlite"), 2, "job", b"wire");
            let consumed = measured.map(|n| GenerationResourcesV2 {
                cpu_ns: n,
                gpu_ns: n,
                memory_peak_upper_bound_bytes: n,
                receipt_bytes: n,
            });
            let failure = FailureV2 {
                kind: kind.clone(),
                evidence_digest: [73; 32],
                consumed: consumed.clone(),
            };
            let before = image(&store);
            if matches!(kind, FailureKindV2::Unknown) && consumed.is_some() {
                assert!(matches!(
                    store.fail(id, failure),
                    Err(NativeBudgetErrorV1::Invalid(
                        "GENERATION_UNKNOWN_FULL_RESERVATION"
                    ))
                ));
                assert_eq!(image(&store), before);
                equal_read(&store, id).unwrap();
                continue;
            }
            store.fail(id, failure.clone()).unwrap();
            let value = equal_read(&store, id).unwrap();
            assert_eq!(value.failure, Some(failure));
            assert_eq!(
                value.resource_charge,
                consumed.unwrap_or(statement().resource_cap)
            );
            store.cancel(id, [72; 32]).unwrap();
            let cancelled = equal_read(&store, id).unwrap();
            assert_eq!(cancelled.cancellation, Some([72; 32]));
            assert_eq!(cancelled.failure, value.failure);
            assert_eq!(cancelled.resource_charge, value.resource_charge);
            assert_eq!(cancelled.job, value.job);
        }
    }
    for stage in 0..4 {
        let directory = tempfile::tempdir().unwrap();
        let (mut store, _, id) = fixture(
            &directory.path().join("cancel.sqlite"),
            stage,
            "job",
            b"wire",
        );
        let before = equal_read(&store, id).unwrap();
        store.cancel(id, [71; 32]).unwrap();
        let after = equal_read(&store, id).unwrap();
        assert_eq!(after.verified, before.verified);
        assert_eq!(after.resource_charge, before.resource_charge);
        assert_eq!(after.cancellation, Some([71; 32]));
    }
}

#[test]
fn native_v44_effective_recovery_fence_precedes_unknown_record_and_never_advances() {
    for case in 0..6 {
        let directory = tempfile::tempdir().unwrap();
        let (mut store, _, id) = fixture(&directory.path().join("fence.sqlite"), 5, "job", b"wire");
        let correct = store.recovery_checkpoint_v3().unwrap();
        let mut stale = correct;
        stale.root[0] ^= 1;
        match case {
            0 => store.recovery_expected_v3 = Some(correct),
            1 => store.recovery_expected_v3 = Some(stale),
            2 => {
                store.recovery_expected_v3 = Some(stale);
                store.recovery_committed_v3 = Some(correct);
            }
            3 => {
                store.recovery_expected_v3 = Some(correct);
                store.recovery_committed_v3 = Some(stale);
            }
            4 => {
                stale.sequence += 1;
                store.recovery_expected_v3 = Some(stale);
            }
            5 => {}
            _ => unreachable!(),
        }
        let result = equal_read(&store, id);
        assert_eq!(result.is_ok(), matches!(case, 0 | 2 | 5));
        let unknown = equal_read(&store, [99; 32]);
        assert!(unknown.is_err());
        if matches!(case, 1 | 3 | 4) {
            assert!(matches!(
                unknown,
                Err(NativeBudgetErrorV1::Invalid(
                    "GENERATION_RECOVERY_TRANSACTION_HEAD"
                ))
            ));
        }
    }
}

#[test]
fn native_v44_real_write_fence_has_priority_without_a_read_checkpoint_update() {
    let directory = tempfile::tempdir().unwrap();
    let (mut store, mut owner, id) = fixture(
        &directory.path().join("write-fence.sqlite"),
        4,
        "job",
        b"wire",
    );
    owner.paid = true;
    let expected = store.recovery_checkpoint_v3().unwrap();
    let (value, final_point) = store
        .with_recovery_fence_v3(expected, |store| {
            store.record_payment(&mut owner, id)?;
            let committed = store.recovery_committed_v3.unwrap();
            assert_ne!(committed, expected);
            let read = equal_read(store, id)?;
            assert!(read.historical_payment.is_some());
            assert_eq!(store.recovery_expected_v3, Some(expected));
            assert_eq!(store.recovery_committed_v3, Some(committed));
            Ok(read)
        })
        .unwrap();
    assert_eq!(final_point.sequence, expected.sequence + 1);
    assert_eq!(store.recovery_checkpoint_v3().unwrap(), final_point);
    assert_eq!(equal_read(&store, id).unwrap(), value);
}

#[test]
fn native_v44_physical_read_refusals_keep_original_errors_before_record_lookup() {
    require_actual_commit_mapping();
    for point in 0..5 {
        for known in [false, true] {
            let directory = tempfile::tempdir().unwrap();
            let mut observed = Vec::new();
            for native in [false, true] {
                let path = directory.path().join(if native {
                    "native.sqlite"
                } else {
                    "original.sqlite"
                });
                let (mut store, _, id) = fixture(&path, 5, "job", b"wire");
                let before = image(&store);
                let denied = Arc::new(AtomicUsize::new(0));
                let hit = denied.clone();
                store
                    .connection
                    .authorizer(Some(move |context: AuthContext<'_>| {
                        let selected = match point {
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
                            2 => matches!(
                                context.action,
                                AuthAction::Read {
                                    table_name: "native_generation_events_v2",
                                    ..
                                }
                            ),
                            3 => matches!(
                                context.action,
                                AuthAction::Transaction {
                                    operation: TransactionOperation::Unknown
                                }
                            ),
                            4 => matches!(
                                context.action,
                                AuthAction::Read {
                                    table_name: "sqlite_master",
                                    ..
                                }
                            ),
                            _ => unreachable!(),
                        };
                        if selected && hit.fetch_add(1, Ordering::SeqCst) == 0 {
                            Authorization::Deny
                        } else {
                            Authorization::Allow
                        }
                    }))
                    .unwrap();
                let record = if known { id } else { [99; 32] };
                let result = if native {
                    store.readback(record)
                } else {
                    store.readback_original_v2(record)
                };
                assert!(
                    matches!(result, Err(NativeBudgetErrorV1::Store(_))),
                    "point {point}: {result:?}"
                );
                assert!(denied.load(Ordering::SeqCst) > 0);
                store
                    .connection
                    .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
                    .unwrap();
                assert_eq!(image(&store), before);
                assert!(store.connection.is_autocommit());
                assert!(store.recovery_committed_v3.is_none());
                observed.push(outcome(&result));
                equal_read(&store, id).unwrap();
            }
            assert_eq!(
                observed[0], observed[1],
                "physical refusal point {point}, known {known}"
            );
        }
    }
}

#[test]
fn native_v44_shared_read_has_one_commit_and_no_write_or_rollback_attempt() {
    require_actual_commit_mapping();
    let directory = tempfile::tempdir().unwrap();
    let (mut store, _, id) = fixture(&directory.path().join("readonly.sqlite"), 5, "job", b"wire");
    let before = image(&store);
    let original = store.readback_original_v2(id).unwrap();
    for record in [id, [99; 32]] {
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
        let result = shared.readback(record);
        if record == id {
            assert_eq!(result.unwrap(), original);
        } else {
            assert!(result.is_err());
        }
        store
            .connection
            .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
            .unwrap();
        assert_eq!(*trace.lock().unwrap(), vec!["begin", "commit"]);
        assert_eq!(writes.load(Ordering::SeqCst), 0);
        assert_eq!(image(&store), before);
        assert!(store.connection.is_autocommit() && store.recovery_committed_v3.is_none());
    }
}

#[test]
fn native_v44_nested_read_failure_preserves_the_callers_live_transaction() {
    let directory = tempfile::tempdir().unwrap();
    let mut observed = Vec::new();
    for native in [false, true] {
        let path = directory.path().join(if native {
            "native.sqlite"
        } else {
            "original.sqlite"
        });
        let (store, _, id) = fixture(&path, 5, "job", b"wire");
        store.connection.execute_batch("CREATE TEMP TABLE v44_owner_note(value INTEGER); BEGIN DEFERRED; INSERT INTO v44_owner_note VALUES(44)").unwrap();
        let result = if native {
            store.readback(id)
        } else {
            store.readback_original_v2(id)
        };
        assert!(matches!(result, Err(NativeBudgetErrorV1::Store(_))));
        observed.push(outcome(&result));
        assert!(!store.connection.is_autocommit());
        let count: u64 = store
            .connection
            .query_row("SELECT count(*) FROM v44_owner_note", [], |row| row.get(0))
            .unwrap();
        assert_eq!(count, 1);
        store.connection.execute_batch("ROLLBACK").unwrap();
        let count: u64 = store
            .connection
            .query_row("SELECT count(*) FROM v44_owner_note", [], |row| row.get(0))
            .unwrap();
        assert_eq!(count, 0);
        equal_read(&store, id).unwrap();
    }
    assert_eq!(observed[0], observed[1]);
}

#[test]
fn native_v44_complete_public_read_crosses_the_first_record_bank() {
    let directory = tempfile::tempdir().unwrap();
    let mut configuration = cfg();
    configuration.max_records = 200;
    let mut store =
        NativeGenerationStoreV2::open(&directory.path().join("banks.sqlite"), configuration)
            .unwrap();
    let mut records = Vec::new();
    for number in 0u64..181 {
        let mut s = statement();
        s.task[..8].copy_from_slice(&number.to_le_bytes());
        s.provider_operation[..8].copy_from_slice(&number.to_le_bytes());
        s.request_digest[..8].copy_from_slice(&number.to_le_bytes());
        let mut owner = MockOwner::new(&s);
        let id = store.prepare(&mut owner, s.clone()).unwrap();
        records.push((s, owner, id));
    }
    let (s, mut owner, id) = records.pop().unwrap();
    store.begin(&mut owner, id).unwrap();
    store.bind_job(id, job(&s)).unwrap();
    store.verify(&mut owner, id, &evidence()).unwrap();
    owner.receipt(&s);
    store
        .prepare_settlement(&mut owner, id, vec![44; 4096])
        .unwrap();
    owner.paid = true;
    store.record_payment(&mut owner, id).unwrap();
    for record in [records[0].2, records[178].2, records[179].2, id] {
        equal_read(&store, record).unwrap();
    }
    let complete = equal_read(&store, id).unwrap();
    assert_eq!(complete.settlement.unwrap().exact_wire, vec![44; 4096]);
    assert!(complete.historical_payment.is_some());
}
