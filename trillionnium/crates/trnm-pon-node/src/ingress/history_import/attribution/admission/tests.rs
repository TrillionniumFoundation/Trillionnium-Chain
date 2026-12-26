use super::*;
use std::time::Instant;

#[test]
fn unfinished_admission_and_clone_share_only_bounded_diagnostics() {
    let recorder = NativeAttribution::new(Instant::now());
    let clone = recorder.clone();
    assert!(clone.snapshot().0.is_none());
    let guard = AdmissionGuard::new(&recorder, HistoryAdmissionSubstep::BeginImmediate);
    let before = clone.snapshot().0.unwrap().admission_persistence.unwrap();
    assert_eq!(before.substeps.len(), 1);
    let row = before.substeps[0];
    assert!(row.entered && !row.returned && !row.span.completed);
    assert_eq!(row.span.accepted, None);
    assert_eq!(row.span.wall_ns, None);
    assert_eq!(row.span.thread_cpu_ns, None);
    drop(guard);
    let after = clone.snapshot().0.unwrap().admission_persistence.unwrap();
    let row = after.substeps[0];
    assert!(row.span.unwound && !row.returned);
    assert_eq!(row.span.accepted, None);
    assert_eq!(clone.snapshot().1, 0);
}

#[test]
fn duplicate_and_contended_capture_do_not_replace_first_outcome() {
    let recorder = NativeAttribution::new(Instant::now());
    AdmissionGuard::new(&recorder, HistoryAdmissionSubstep::NativeCompletion)
        .finish(&Err::<(), _>("PUBLIC_REQUEST_CANCELLED".into()));
    AdmissionGuard::new(&recorder, HistoryAdmissionSubstep::NativeCompletion)
        .finish(&Ok::<(), crate::Error>(()));
    {
        let _lock = recorder.shared.slots.lock().unwrap();
        AdmissionGuard::new(&recorder, HistoryAdmissionSubstep::SqliteCommit)
            .finish_sql_result(&Ok::<(), rusqlite::Error>(()));
    }
    let (snapshot, failures) = recorder.snapshot();
    let rows = snapshot.unwrap().admission_persistence.unwrap().substeps;
    assert_eq!(rows.len(), 1);
    assert_eq!(rows[0].span.accepted, Some(false));
    assert_eq!(rows[0].span.error_code, Some("PUBLIC_REQUEST_CANCELLED"));
    assert_eq!(rows[0].error_source, Some("native"));
    assert_eq!(failures, 2);
}

#[test]
fn actual_sql_commit_error_retains_native_failure_and_rollback() {
    let recorder = NativeAttribution::new(Instant::now());
    let mut db = rusqlite::Connection::open_in_memory().unwrap();
    db.execute_batch(
        "PRAGMA foreign_keys=ON;
         CREATE TABLE parent(id INTEGER PRIMARY KEY);
         CREATE TABLE child(parent_id INTEGER REFERENCES parent(id) DEFERRABLE INITIALLY DEFERRED);"
    ).unwrap();
    let tx = db.transaction().unwrap();
    tx.execute("INSERT INTO child VALUES(7)", []).unwrap();
    let guard = AdmissionGuard::new(&recorder, HistoryAdmissionSubstep::SqliteCommit);
    let result = tx.commit();
    guard.finish_sql_result(&result);
    assert!(matches!(result, Err(rusqlite::Error::SqliteFailure(_, _))));
    let count: u64 = db
        .query_row("SELECT COUNT(*) FROM child", [], |row| row.get(0))
        .unwrap();
    assert_eq!(count, 0);
    let row = recorder
        .snapshot()
        .0
        .unwrap()
        .admission_persistence
        .unwrap()
        .substeps[0];
    assert!(row.entered && row.returned && row.span.completed && !row.span.unwound);
    assert_eq!(row.span.accepted, Some(false));
    assert_eq!(row.span.error_code, None);
    assert_eq!(row.error_source, Some("sqlite"));
    let native_code = match result {
        Err(rusqlite::Error::SqliteFailure(error, _)) => error.extended_code,
        _ => unreachable!("the actual commit failed above"),
    };
    assert_eq!(row.sqlite_extended_error_code, Some(native_code));
}

#[test]
fn foreign_thread_finish_keeps_cpu_unknown_and_never_grants_authority() {
    let recorder = NativeAttribution::new(Instant::now());
    std::thread::scope(|scope| {
        let guard = AdmissionGuard::new(&recorder, HistoryAdmissionSubstep::NativeCompletion);
        scope
            .spawn(move || guard.finish(&Ok::<(), crate::Error>(())))
            .join()
            .unwrap();
    });
    let snapshot = recorder
        .snapshot()
        .0
        .unwrap()
        .admission_persistence
        .unwrap();
    assert!(!snapshot.observation_has_consensus_authority);
    assert_eq!(snapshot.substeps[0].span.thread_cpu_ns, None);
    assert_eq!(snapshot.substeps[0].span.accepted, Some(true));
}

#[cfg(target_os = "linux")]
#[test]
fn binding_never_changes_original_cpu_account_or_creates_another_operation() {
    use crate::ingress::public_v3::ServiceMutationCpuDomain;
    let domain = ServiceMutationCpuDomain::standalone();
    let operation = domain.begin().unwrap();
    let recorder = NativeAttribution::new(Instant::now());
    let before = domain.observe().unwrap();
    operation.bind_history_attribution(&recorder);
    operation.bind_history_attribution(&recorder);
    let after = domain.observe().unwrap();
    assert_eq!(before, after);
    assert_eq!(
        recorder
            .shared
            .failures
            .load(std::sync::atomic::Ordering::Acquire),
        1
    );
    assert!(recorder.snapshot().0.is_none());
    assert!(!operation.finish().accounting_unavailable);
    assert_eq!(domain.observe().unwrap().in_flight, 0);
    assert!(
        domain
            .observe_actual_flow()
            .unwrap()
            .unwrap()
            .balance_identity_verified
    );
}

#[test]
fn bounded_four_guard_recording_cost_is_observed_separately() {
    const ITERATIONS: usize = 1024;
    let mut samples = Vec::new();
    for block in 0..4 {
        let order = if block % 2 == 0 {
            [false, true, true, false]
        } else {
            [true, false, false, true]
        };
        for recorded in order {
            let cpu = super::super::ThreadCpuStamp::start();
            let started = Instant::now();
            for _ in 0..ITERATIONS {
                // Both arms allocate the same optional record. This isolates
                // four guards plus their populated snapshot, not Arc migration
                // or the complete History observer and its existing phases.
                let recorder = NativeAttribution::new(Instant::now());
                for step in [
                    HistoryAdmissionSubstep::BeginImmediate,
                    HistoryAdmissionSubstep::TransactionBodyReadback,
                    HistoryAdmissionSubstep::NativeCompletion,
                    HistoryAdmissionSubstep::SqliteCommit,
                ] {
                    let result = std::hint::black_box(Ok::<(), crate::Error>(()));
                    if recorded {
                        AdmissionGuard::new(&recorder, step).finish(&result);
                    }
                    std::hint::black_box(result).unwrap();
                }
                let (snapshot, failures) = recorder.snapshot();
                assert_eq!(failures, 0);
                assert_eq!(snapshot.is_some(), recorded);
                std::hint::black_box(snapshot);
            }
            let wall = u64::try_from(started.elapsed().as_nanos()).ok();
            let cpu = cpu.and_then(super::super::ThreadCpuStamp::finish);
            samples.push(serde_json::json!({
                "block": block, "recorded": recorded, "iterations": ITERATIONS,
                "wall_ns": wall, "thread_cpu_ns": cpu
            }));
        }
    }
    println!(
        "ADMISSION_ATTRIBUTION_RECORDING_COST {}",
        serde_json::json!({
            "schema": "pon-local-admission-attribution-recording-cost-v1",
            "scope": "equal record allocation in both arms; four guard/result/snapshot operations versus absent guards; no SQLite, Host, real admission, Arc migration or page-observer construction; shared nonexclusive host; engineering instrumentation-only observation",
            "original_fixed_window_cost_gate": false,
            "observation_has_consensus_authority": false,
            "samples": samples
        })
    );
}
