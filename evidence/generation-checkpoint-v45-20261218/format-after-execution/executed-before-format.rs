//! Actual borrowed HIA checkpoint execution against the retained original method.
//! MockOwner remains the explicit trusted application-boundary test fixture.
use super::*;
use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Arc, Mutex,
};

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

fn fixture(path: &Path, stage: usize) -> (NativeGenerationStoreV2, MockOwner, Hash) {
    let s = statement();
    let mut store = NativeGenerationStoreV2::open(path, cfg()).unwrap();
    store.journal_identity = [95; 32];
    store
        .connection
        .execute(
            "UPDATE native_generation_meta_v2 SET journal=?1",
            [[95u8; 32].as_slice()],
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
        let mut job = job(&s);
        job.job_id = "checkpoint-45-实际任务-🦀".into();
        store.bind_job(id, job).unwrap();
    }
    if stage >= 3 {
        store.verify(&mut owner, id, &evidence()).unwrap();
    }
    if stage >= 4 {
        owner.receipt(&s);
        store
            .prepare_settlement(&mut owner, id, vec![45; 4096])
            .unwrap();
    }
    if stage >= 5 {
        owner.paid = true;
        store.record_payment(&mut owner, id).unwrap();
    }
    (store, owner, id)
}

fn outcome(
    result: &Result<GenerationRecoveryCheckpointV3>,
) -> std::result::Result<GenerationRecoveryCheckpointV3, String> {
    result
        .as_ref()
        .copied()
        .map_err(|error| format!("{error:?}|{error}"))
}

fn equal_checkpoint(store: &NativeGenerationStoreV2) -> Result<GenerationRecoveryCheckpointV3> {
    let before = image(store);
    let expected = store.recovery_expected_v3;
    let committed = store.recovery_committed_v3;
    let original = store.recovery_checkpoint_original_v3();
    let actual = store.recovery_checkpoint_v3();
    assert_eq!(outcome(&actual), outcome(&original));
    assert_eq!(image(store), before);
    assert_eq!(store.recovery_expected_v3, expected);
    assert_eq!(store.recovery_committed_v3, committed);
    assert!(store.connection.is_autocommit());
    actual
}

fn require_actual_commit_mapping() {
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
            TransactionOperation::Rollback,
        ]
    );
}

#[test]
fn native_v45_empty_journal_has_sequence_one_and_binds_actual_journal_identity() {
    let directory = tempfile::tempdir().unwrap();
    let mut points = Vec::new();
    for journal in [94u8, 95u8] {
        let path = directory.path().join(format!("empty-{journal}.sqlite"));
        let mut store = NativeGenerationStoreV2::open(&path, cfg()).unwrap();
        store.journal_identity = [journal; 32];
        store
            .connection
            .execute(
                "UPDATE native_generation_meta_v2 SET journal=?1",
                [[journal; 32].as_slice()],
            )
            .unwrap();
        let point = equal_checkpoint(&store).unwrap();
        assert_eq!(point.sequence, 1);
        points.push(point);
        drop(store);
        let cold = NativeGenerationStoreV2::open(&path, cfg()).unwrap();
        assert_eq!(equal_checkpoint(&cold).unwrap(), point);
    }
    assert_ne!(points[0].root, points[1].root);
}

#[test]
fn native_v45_all_six_history_prefixes_keep_original_checkpoint_after_cold_open() {
    for stage in 0..6 {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("history.sqlite");
        let (store, _, _) = fixture(&path, stage);
        let point = equal_checkpoint(&store).unwrap();
        assert_eq!(point.sequence, stage as u64 + 2);
        drop(store);
        let cold = NativeGenerationStoreV2::open(&path, cfg()).unwrap();
        assert_eq!(equal_checkpoint(&cold).unwrap(), point);
    }
}

#[test]
fn native_v45_failure_measurements_and_cancellation_are_replayed_before_checkpoint() {
    for measured in [None, Some(0), Some(u64::MAX)] {
        let directory = tempfile::tempdir().unwrap();
        let (mut store, _, id) = fixture(&directory.path().join("failure.sqlite"), 2);
        let before = equal_checkpoint(&store).unwrap();
        store
            .fail(
                id,
                FailureV2 {
                    kind: FailureKindV2::ResourceOverrun,
                    evidence_digest: [45; 32],
                    consumed: measured.map(|n| GenerationResourcesV2 {
                        cpu_ns: n,
                        gpu_ns: n,
                        memory_peak_upper_bound_bytes: n,
                        receipt_bytes: n,
                    }),
                },
            )
            .unwrap();
        let failed = equal_checkpoint(&store).unwrap();
        assert_eq!(failed.sequence, before.sequence + 1);
        assert_ne!(failed.root, before.root);
        store.cancel(id, [45; 32]).unwrap();
        let cancelled = equal_checkpoint(&store).unwrap();
        assert_eq!(cancelled.sequence, failed.sequence + 1);
        assert_ne!(cancelled.root, failed.root);
    }
}

#[test]
fn native_v45_checkpoint_ignores_stale_and_foreign_fences_without_advancing_them() {
    let directory = tempfile::tempdir().unwrap();
    let (mut store, _, id) = fixture(&directory.path().join("fences.sqlite"), 5);
    let correct = equal_checkpoint(&store).unwrap();
    let mut stale = correct;
    stale.root[0] ^= 1;
    let foreign = GenerationRecoveryCheckpointV3 {
        sequence: 1,
        root: [1; 64],
    };
    for (expected, committed) in [
        (Some(stale), None),
        (Some(foreign), None),
        (Some(correct), Some(stale)),
        (Some(stale), Some(correct)),
    ] {
        store.recovery_expected_v3 = expected;
        store.recovery_committed_v3 = committed;
        assert_eq!(equal_checkpoint(&store).unwrap(), correct);
        assert_eq!(store.recovery_expected_v3, expected);
        assert_eq!(store.recovery_committed_v3, committed);
    }
    store.recovery_expected_v3 = None;
    store.recovery_committed_v3 = None;
    for expected in [stale, foreign] {
        let (point, retained) = store
            .with_recovery_fence_v3(expected, |store| {
                let point = equal_checkpoint(store)?;
                assert!(store.recovery_committed_v3.is_none());
                assert!(matches!(
                    store.readback(id),
                    Err(NativeBudgetErrorV1::Invalid(
                        "GENERATION_RECOVERY_TRANSACTION_HEAD"
                    ))
                ));
                Ok(point)
            })
            .unwrap();
        assert_eq!(point, correct);
        assert_eq!(retained, expected);
        assert!(store.recovery_expected_v3.is_none() && store.recovery_committed_v3.is_none());
    }
}

#[test]
fn native_v45_checkpoint_preserves_the_real_write_fence_and_committed_head() {
    let directory = tempfile::tempdir().unwrap();
    let (mut store, mut owner, id) = fixture(&directory.path().join("write-fence.sqlite"), 4);
    let expected = equal_checkpoint(&store).unwrap();
    owner.paid = true;
    let (point, committed) = store
        .with_recovery_fence_v3(expected, |store| {
            store.record_payment(&mut owner, id)?;
            let actual_write = store.recovery_committed_v3.unwrap();
            let point = equal_checkpoint(store)?;
            assert_eq!(point, actual_write);
            assert_eq!(store.recovery_expected_v3, Some(expected));
            assert_eq!(store.recovery_committed_v3, Some(actual_write));
            Ok(point)
        })
        .unwrap();
    assert_eq!(point, committed);
    assert_eq!(committed.sequence, expected.sequence + 1);
    assert_eq!(equal_checkpoint(&store).unwrap(), committed);
}

#[test]
fn native_v45_five_physical_read_refusals_keep_original_errors_and_cleanup() {
    require_actual_commit_mapping();
    for point in 0..5 {
        let directory = tempfile::tempdir().unwrap();
        let mut observed = Vec::new();
        for native in [false, true] {
            let path = directory.path().join(if native {
                "native.sqlite"
            } else {
                "original.sqlite"
            });
            let (mut store, _, _) = fixture(&path, 5);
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
            let result = if native {
                store.recovery_checkpoint_v3()
            } else {
                store.recovery_checkpoint_original_v3()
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
            assert!(store.connection.is_autocommit());
            assert_eq!(image(&store), before);
            assert!(store.recovery_committed_v3.is_none());
            observed.push(outcome(&result));
            equal_checkpoint(&store).unwrap();
        }
        assert_eq!(observed[0], observed[1], "physical refusal point {point}");
    }
}

#[test]
fn native_v45_shared_checkpoint_has_one_commit_and_no_writes_or_rollback() {
    require_actual_commit_mapping();
    let directory = tempfile::tempdir().unwrap();
    let (mut store, _, _) = fixture(&directory.path().join("readonly.sqlite"), 5);
    let expected = store.recovery_checkpoint_original_v3().unwrap();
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
    assert_eq!(shared.recovery_checkpoint_v3().unwrap(), expected);
    store
        .connection
        .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
        .unwrap();
    assert_eq!(*trace.lock().unwrap(), vec!["begin", "commit"]);
    assert_eq!(writes.load(Ordering::SeqCst), 0);
    assert_eq!(image(&store), before);
    assert!(store.connection.is_autocommit() && store.recovery_committed_v3.is_none());
}

#[test]
fn native_v45_nested_checkpoint_refusal_preserves_the_callers_live_transaction() {
    let directory = tempfile::tempdir().unwrap();
    let mut observed = Vec::new();
    for native in [false, true] {
        let path = directory.path().join(if native {
            "native.sqlite"
        } else {
            "original.sqlite"
        });
        let (store, _, _) = fixture(&path, 5);
        store.connection.execute_batch("CREATE TEMP TABLE v45_owner_note(value INTEGER); BEGIN DEFERRED; INSERT INTO v45_owner_note VALUES(45)").unwrap();
        let result = if native {
            store.recovery_checkpoint_v3()
        } else {
            store.recovery_checkpoint_original_v3()
        };
        assert!(matches!(result, Err(NativeBudgetErrorV1::Store(_))));
        observed.push(outcome(&result));
        assert!(!store.connection.is_autocommit());
        let count: u64 = store
            .connection
            .query_row("SELECT count(*) FROM v45_owner_note", [], |row| row.get(0))
            .unwrap();
        assert_eq!(count, 1);
        store.connection.execute_batch("ROLLBACK").unwrap();
        let count: u64 = store
            .connection
            .query_row("SELECT count(*) FROM v45_owner_note", [], |row| row.get(0))
            .unwrap();
        assert_eq!(count, 0);
        equal_checkpoint(&store).unwrap();
    }
    assert_eq!(observed[0], observed[1]);
}

#[test]
fn native_v45_complete_checkpoint_crosses_the_first_record_bank_and_rejects_corruption() {
    let directory = tempfile::tempdir().unwrap();
    let mut configuration = cfg();
    configuration.max_records = 200;
    let mut store = NativeGenerationStoreV2::open(
        &directory.path().join("banks.sqlite"),
        configuration,
    )
    .unwrap();
    for number in 0u64..181 {
        let mut s = statement();
        s.task[..8].copy_from_slice(&number.to_le_bytes());
        s.provider_operation[..8].copy_from_slice(&number.to_le_bytes());
        s.request_digest[..8].copy_from_slice(&number.to_le_bytes());
        let mut owner = MockOwner::new(&s);
        store.prepare(&mut owner, s).unwrap();
    }
    assert_eq!(equal_checkpoint(&store).unwrap().sequence, 182);
    store
        .connection
        .execute(
            "UPDATE native_generation_events_v2 SET payload=?1 WHERE sequence=1",
            [[255u8].as_slice()],
        )
        .unwrap();
    assert!(matches!(
        equal_checkpoint(&store),
        Err(NativeBudgetErrorV1::Invalid(_))
    ));
}
