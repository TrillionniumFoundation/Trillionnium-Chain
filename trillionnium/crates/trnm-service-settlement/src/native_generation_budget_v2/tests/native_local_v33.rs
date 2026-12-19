//! Actual feature-selected public methods and physical journals, compared with
//! the retained original make closures. The separate a78 executable also runs
//! every complete typed fixture; this test never becomes a production fallback.
use super::*;
use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
use serde_json::Value;
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Arc,
};

#[derive(Clone)]
enum Action {
    Job(Hash, ProviderJobV2),
    Failure(Hash, FailureV2),
    Cancel(Hash, Hash),
}

fn call(store: &mut NativeGenerationStoreV2, action: &Action, original: bool) -> Result<()> {
    match action {
        Action::Job(id, job) => {
            let (id, job) = (*id, job.clone());
            if !original {
                return store.bind_job(id, job);
            }
            store.update(|state| {
                if let Some(prior) = &state.record(id)?.job {
                    require(prior == &job, "GENERATION_JOB_REPLAY")?;
                    return Ok(Update::Replay(()));
                }
                Ok(Update::append(Event::BindJob { id, job }, ()))
            })
        }
        Action::Failure(id, failure) => {
            let (id, failure) = (*id, failure.clone());
            if !original {
                return store.fail(id, failure);
            }
            store.update(|state| {
                if let Some(prior) = &state.record(id)?.failure {
                    require(prior == &failure, "GENERATION_FAILURE_REPLAY")?;
                    return Ok(Update::Replay(()));
                }
                Ok(Update::append(Event::Failure { id, failure }, ()))
            })
        }
        Action::Cancel(id, reason) => {
            let (id, reason) = (*id, *reason);
            if !original {
                return store.cancel(id, reason);
            }
            store.update(|state| {
                if state.record(id)?.cancel.is_some() {
                    return Ok(Update::Replay(()));
                }
                Ok(Update::append(Event::Cancel { id, reason }, ()))
            })
        }
    }
}

fn outcome(value: &Result<()>) -> String {
    match value {
        Ok(()) => "OK".into(),
        Err(error) => format!("{error:?}|{error}"),
    }
}

fn opened(path: &Path, configuration: ConfigurationV2, journal: Hash) -> NativeGenerationStoreV2 {
    let mut store = NativeGenerationStoreV2::open(path, configuration).unwrap();
    store.journal_identity = journal;
    store
        .connection
        .execute(
            "UPDATE native_generation_meta_v2 SET journal=?1",
            [journal.as_slice()],
        )
        .unwrap();
    store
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
            |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)),
        )
        .unwrap();
    let mut query = store
        .connection
        .prepare("SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence")
        .unwrap();
    let rows = query
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .unwrap()
        .collect::<rusqlite::Result<Vec<_>>>()
        .unwrap();
    Image { meta, rows }
}

fn unhex(text: &str) -> Vec<u8> {
    assert_eq!(text.len() % 2, 0);
    text.as_bytes()
        .chunks_exact(2)
        .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap())
        .collect()
}
fn hash_field(value: &Value, field: &str) -> Hash {
    unhex(value[field].as_str().unwrap()).try_into().unwrap()
}

fn reset(store: &mut NativeGenerationStoreV2, payloads: &[Vec<u8>]) {
    let journal = store.journal_identity;
    let tx = store.connection.transaction().unwrap();
    tx.execute("DELETE FROM native_generation_events_v2", [])
        .unwrap();
    let mut root = [0; 32];
    for (index, payload) in payloads.iter().enumerate() {
        let count = index as u64 + 1;
        root = event_root(journal, root, count, payload);
        tx.execute(
            "INSERT INTO native_generation_events_v2 VALUES(?1,?2,?3)",
            params![count, payload, root.as_slice()],
        )
        .unwrap();
    }
    tx.execute(
        "UPDATE native_generation_meta_v2 SET sequence=?1,root=?2",
        params![payloads.len() as u64, root.as_slice()],
    )
    .unwrap();
    tx.commit().unwrap();
}

fn fixture_action(value: &Value) -> Action {
    let id = hash_field(value, "record_hex");
    let argument = &value["argument"];
    match value["method"].as_str().unwrap() {
        "bind_job" => Action::Job(
            id,
            ProviderJobV2 {
                provider_namespace: hash_field(argument, "provider_namespace"),
                operation: hash_field(argument, "operation"),
                request_digest: hash_field(argument, "request_digest"),
                job_id: argument["job_id"].as_str().unwrap().to_owned(),
            },
        ),
        "fail" => Action::Failure(
            id,
            FailureV2 {
                kind: match argument["kind"].as_u64().unwrap() {
                    0 => FailureKindV2::InvalidProof,
                    1 => FailureKindV2::Failed,
                    2 => FailureKindV2::Unknown,
                    3 => FailureKindV2::ResourceOverrun,
                    _ => panic!("fixture kind"),
                },
                evidence_digest: hash_field(argument, "evidence_digest"),
                consumed: argument["consumed"]
                    .as_array()
                    .map(|v| GenerationResourcesV2 {
                        cpu_ns: v[0].as_u64().unwrap(),
                        gpu_ns: v[1].as_u64().unwrap(),
                        memory_peak_upper_bound_bytes: v[2].as_u64().unwrap(),
                        receipt_bytes: v[3].as_u64().unwrap(),
                    }),
            },
        ),
        "cancel" => Action::Cancel(id, hash_field(argument, "reason")),
        _ => panic!("fixture method"),
    }
}

#[test]
fn native_v33_original_local_results_and_physical_journals_match() {
    const INPUT: &str = include_str!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../../hia/platform/generation_streaming_local_mutation_v33/local-fixtures.jsonl"
    ));
    let configuration = ConfigurationV2 {
        network: sha256(b"network"),
        parameters: sha256(b"parameters"),
        genesis: sha256(b"genesis"),
        max_records: 4096,
    };
    let directory = tempfile::tempdir().unwrap();
    let mut native = opened(
        &directory.path().join("native.sqlite"),
        configuration.clone(),
        sha256(b"journal"),
    );
    let mut original = opened(
        &directory.path().join("original.sqlite"),
        configuration,
        sha256(b"journal"),
    );
    let mut cases = 0;
    for line in INPUT.lines() {
        let value: Value = serde_json::from_str(line).unwrap();
        let name = value["name"].as_str().unwrap();
        let history: Vec<_> = value["history_hex"]
            .as_array()
            .unwrap()
            .iter()
            .map(|raw| unhex(raw.as_str().unwrap()))
            .collect();
        reset(&mut native, &history);
        reset(&mut original, &history);
        let action = fixture_action(&value);
        let mut results = Vec::new();
        let mut committed = Vec::new();
        for (store, reference) in [(&mut native, false), (&mut original, true)] {
            if let Some(mode) = value["fence_mode"].as_str() {
                let mut expected = store.recovery_checkpoint_v3().unwrap();
                if mode == "wrong-root" {
                    expected.root[0] ^= 1;
                } else {
                    assert_eq!(mode, "current");
                }
                let result =
                    store.with_recovery_fence_v3(expected, |store| call(store, &action, reference));
                committed.push(result.as_ref().ok().map(|(_, point)| *point));
                results.push(result.map(|((), _)| ()));
            } else {
                committed.push(None);
                results.push(call(store, &action, reference));
            }
        }
        assert_eq!(outcome(&results[0]), outcome(&results[1]), "{name}");
        assert_eq!(committed[0], committed[1], "{name}");
        assert!(
            image(&native) == image(&original),
            "physical journal: {name}"
        );
        assert!(
            native.connection.is_autocommit() && original.connection.is_autocommit(),
            "{name}"
        );
        cases += 1;
    }
    assert_eq!(cases, 58);
}

fn prepared(path: &Path, intent: bool) -> (NativeGenerationStoreV2, GenerationStatementV2, Hash) {
    let s = statement();
    let mut owner = MockOwner::new(&s);
    let mut store = opened(path, cfg(), [91; 32]);
    let id = store.prepare(&mut owner, s.clone()).unwrap();
    if intent {
        assert!(matches!(
            store.begin(&mut owner, id).unwrap(),
            DispatchDecisionV2::New
        ));
    }
    (store, s, id)
}

fn valid_actions(s: &GenerationStatementV2, id: Hash) -> [Action; 3] {
    [
        Action::Job(id, job(s)),
        Action::Failure(
            id,
            FailureV2 {
                kind: FailureKindV2::Unknown,
                evidence_digest: [61; 32],
                consumed: None,
            },
        ),
        Action::Cancel(id, [62; 32]),
    ]
}

#[test]
fn native_v33_long_input_path_and_cold_local_replays_preserve_full_values() {
    let directory = tempfile::tempdir().unwrap();
    let path = PathBuf::from(format!(
        "{}/{}generation.sqlite",
        directory.path().display(),
        "./".repeat(300)
    ));
    assert!(path.as_os_str().len() > 512);
    let (mut store, s, id) = prepared(&path, true);
    let mut bound = job(&s);
    bound.job_id = "€".repeat(170) + "ab";
    store.bind_job(id, bound.clone()).unwrap();
    store.cancel(id, [63; 32]).unwrap();
    let failure = FailureV2 {
        kind: FailureKindV2::ResourceOverrun,
        evidence_digest: [0; 32],
        consumed: Some(GenerationResourcesV2 {
            cpu_ns: u64::MAX,
            gpu_ns: 501,
            memory_peak_upper_bound_bytes: 1001,
            receipt_bytes: 1001,
        }),
    };
    store.fail(id, failure.clone()).unwrap();
    let before = image(&store);
    drop(store);
    let mut cold = NativeGenerationStoreV2::open(&path, cfg()).unwrap();
    cold.bind_job(id, bound.clone()).unwrap();
    cold.fail(id, failure.clone()).unwrap();
    cold.cancel(id, [0; 32]).unwrap();
    assert!(image(&cold) == before);
    let observed = cold.readback(id).unwrap();
    assert_eq!(observed.job, Some(bound));
    assert_eq!(observed.failure, Some(failure));
    assert_eq!(observed.cancellation, Some([63; 32]));
}

#[test]
fn native_v33_held_writer_fence_rejects_a_real_suffix_before_local_append() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("generation.sqlite");
    let (mut store, s, id) = prepared(&path, true);
    let expected = store.recovery_checkpoint_v3().unwrap();
    NativeGenerationStoreV2::open(&path, cfg())
        .unwrap()
        .cancel(id, [64; 32])
        .unwrap();
    let before = image(&store);
    let result = store.with_recovery_fence_v3(expected, |store| store.bind_job(id, job(&s)));
    assert!(matches!(
        result,
        Err(NativeBudgetErrorV1::Invalid(
            "GENERATION_RECOVERY_TRANSACTION_HEAD"
        ))
    ));
    assert!(image(&store) == before);
    assert!(store.connection.is_autocommit());
}

#[test]
fn native_v33_postcommit_store_error_retains_each_original_invocation_checkpoint() {
    for selected in 0..3 {
        let directory = tempfile::tempdir().unwrap();
        let (mut native, s, id) = prepared(&directory.path().join("native.sqlite"), true);
        let (mut original, _, _) = prepared(&directory.path().join("original.sqlite"), true);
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
        let action = valid_actions(&s, id)[selected].clone();
        let n = call(&mut native, &action, false);
        let o = call(&mut original, &action, true);
        assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
        assert_eq!(outcome(&n), outcome(&o));
        assert!(image(&native) == image(&original));
        assert_eq!(image(&native).meta.2, 3);
        assert_eq!(native.recovery_committed_v3, original.recovery_committed_v3);
        let committed = native.recovery_committed_v3.unwrap();
        assert_eq!(committed.sequence, 4);
        assert_ne!(Some(committed), native.recovery_expected_v3);
        assert!(native.connection.is_autocommit());
    }
}

fn cleanup_case(store_primary: bool) {
    for selected in 0..3 {
        let directory = tempfile::tempdir().unwrap();
        let (mut native, s, id) = prepared(&directory.path().join("native.sqlite"), false);
        let (mut original, _, _) = prepared(&directory.path().join("original.sqlite"), false);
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
                    if store_primary
                        && matches!(
                            context.action,
                            AuthAction::Read {
                                table_name: "native_generation_meta_v2",
                                ..
                            }
                        )
                    {
                        return Authorization::Deny;
                    }
                    Authorization::Allow
                }))
                .unwrap();
            attempts.push(calls);
        }
        let mut bad_job = job(&s);
        bad_job.job_id.clear();
        let actions = [
            Action::Job(id, bad_job),
            Action::Failure(
                id,
                FailureV2 {
                    kind: FailureKindV2::Unknown,
                    evidence_digest: [0; 32],
                    consumed: Some(s.resource_cap.clone()),
                },
            ),
            Action::Cancel([0; 32], [0; 32]),
        ];
        let n = call(&mut native, &actions[selected], false);
        let o = call(&mut original, &actions[selected], true);
        if store_primary {
            assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
        } else {
            assert!(matches!(n, Err(NativeBudgetErrorV1::Invalid(_))));
        }
        assert_eq!(outcome(&n), outcome(&o));
        assert!(!native.connection.is_autocommit() && !original.connection.is_autocommit());
        assert_eq!(attempts[0].load(Ordering::SeqCst), 1);
        assert_eq!(attempts[1].load(Ordering::SeqCst), 1);
        for store in [&mut native, &mut original] {
            store
                .connection
                .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
                .unwrap();
            store.connection.execute_batch("ROLLBACK").unwrap();
        }
        assert!(image(&native) == image(&original));
    }
}

#[test]
fn native_v33_semantic_primary_survives_one_failed_rollback_without_retry() {
    cleanup_case(false);
}
#[test]
fn native_v33_store_primary_survives_one_failed_rollback_without_retry() {
    cleanup_case(true);
}

#[test]
fn native_v33_original_codec_failure_precedes_all_argument_decisions() {
    let directory = tempfile::tempdir().unwrap();
    let mut native = opened(&directory.path().join("native.sqlite"), cfg(), [91; 32]);
    let mut original = opened(&directory.path().join("original.sqlite"), cfg(), [91; 32]);
    let s = statement();
    let mut bound = job(&s);
    bound.job_id = "€".repeat(349_526);
    let actions = [
        Action::Job([0; 32], bound),
        Action::Failure(
            [0; 32],
            FailureV2 {
                kind: FailureKindV2::Unknown,
                evidence_digest: [0; 32],
                consumed: Some(s.resource_cap),
            },
        ),
        Action::Cancel([0; 32], [0; 32]),
    ];
    for action in actions {
        reset(&mut native, &[vec![2]]);
        reset(&mut original, &[vec![2]]);
        let n = call(&mut native, &action, false);
        let o = call(&mut original, &action, true);
        assert!(matches!(n, Err(NativeBudgetErrorV1::Io(_))));
        assert_eq!(outcome(&n), outcome(&o));
        assert!(image(&native) == image(&original));
        assert!(native.connection.is_autocommit());
    }
}

#[test]
fn native_v33_full_original_record_operation_and_history_domain_replays() {
    let directory = tempfile::tempdir().unwrap();
    let mut configuration = cfg();
    configuration.max_records = 4096;
    let mut store = opened(
        &directory.path().join("generation.sqlite"),
        configuration.clone(),
        [91; 32],
    );
    let mut state = State::default();
    let mut last_statement = None;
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
        last_statement = Some(s.clone());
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
    let s = last_statement.unwrap();
    store.bind_job(s.id().unwrap(), job(&s)).unwrap();
    let (replayed, next_count, next_root) = store.snapshot_with_head().unwrap();
    assert!(replayed == state);
    assert_eq!((next_count, next_root), (count, root));
}
