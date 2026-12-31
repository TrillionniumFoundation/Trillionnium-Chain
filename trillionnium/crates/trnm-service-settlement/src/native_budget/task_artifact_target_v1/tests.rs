use super::*;

fn configuration() -> NativeTaskArtifactTargetConfigV1 {
    NativeTaskArtifactTargetConfigV1 {
        journal: NativeBudgetConfigV1 {
            network: [1; 32],
            parameters: [2; 32],
            genesis: [3; 32],
            max_records: 4096,
        },
        target: [4; 32],
        max_artifacts: 2,
    }
}
fn binding(value: u8) -> NativeTaskOperationBindingV2 {
    NativeTaskOperationBindingV2 {
        claim: [value; 32],
        task: [value + 1; 32],
        contract_digest: [value + 2; 32],
        operation: [value + 3; 32],
        beneficiary: [value + 4; 32],
        target_scope: [value + 5; 32],
        resource_cap: super::super::NativeBudgetResourcesV1::Evaluation {
            evaluation_cpu_ns: 100,
            evaluated_examples: 2,
        },
    }
}

#[test]
fn acceptance_cold_readback_and_replay_preserve_exact_bytes_without_callback() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("target.sqlite");
    let mut target = NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap();
    let mut calls = 0;
    let first = target
        .accept(binding(10), b"actual-result", || {
            calls += 1;
            true
        })
        .unwrap();
    assert_eq!(calls, 2);
    assert_eq!(first.artifact(), b"actual-result");
    drop(target);
    let mut reopened = NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap();
    assert_eq!(
        reopened.query(binding(10).claim).unwrap(),
        Some(first.clone())
    );
    assert_eq!(
        reopened
            .accept(binding(10), b"actual-result", || panic!(
                "replay is historical"
            ))
            .unwrap(),
        first
    );
    assert!(reopened.accept(binding(10), b"changed", || true).is_err());
    assert_eq!(reopened.query(binding(10).claim).unwrap(), Some(first));
}

#[test]
fn revocation_before_commit_rolls_back_the_entire_target_effect() {
    for allowed_calls in [0, 1] {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("target.sqlite");
        let mut target = NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap();
        let mut calls = 0;
        let error = target
            .accept(binding(10), b"result", || {
                calls += 1;
                calls <= allowed_calls
            })
            .unwrap_err();
        assert!(error.to_string().contains("TASK_ARTIFACT_CURRENT_V1"));
        drop(target);
        let reopened = NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap();
        assert_eq!(reopened.query(binding(10).claim).unwrap(), None);
    }
}

#[test]
fn binding_reuse_target_rebind_and_capacity_are_rejected_without_overwrite() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("target.sqlite");
    let mut target = NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap();
    let first = target.accept(binding(10), b"one", || true).unwrap();
    for mutate in [0, 1] {
        let mut other = binding(20);
        if mutate == 0 {
            other.task = first.binding().task;
        } else {
            other.operation = first.binding().operation;
        }
        assert!(target.accept(other, b"other", || true).is_err());
    }
    target.accept(binding(20), b"two", || true).unwrap();
    assert!(target.accept(binding(30), b"three", || true).is_err());
    assert_eq!(target.query(binding(10).claim).unwrap(), Some(first));
    drop(target);
    let mut changed = configuration();
    changed.target[0] ^= 1;
    assert!(NativeTaskArtifactTargetV1::open(&path, changed).is_err());
}

#[test]
fn oversize_and_empty_payloads_are_rejected_before_guard_or_commit() {
    let dir = tempfile::tempdir().unwrap();
    let mut target =
        NativeTaskArtifactTargetV1::open(&dir.path().join("target.sqlite"), configuration())
            .unwrap();
    for bytes in [vec![], vec![0; MAX_ARTIFACT_BYTES + 1]] {
        assert!(target
            .accept(binding(10), &bytes, || panic!("must reject before guard"))
            .is_err());
    }
    assert_eq!(target.query(binding(10).claim).unwrap(), None);
    assert_eq!(
        target
            .accept(binding(10), &vec![3; MAX_ARTIFACT_BYTES], || true)
            .unwrap()
            .artifact()
            .len(),
        MAX_ARTIFACT_BYTES
    );
}

#[test]
fn tampered_payload_missing_entry_and_additional_schema_fail_cold_open() {
    for sql in [
        "UPDATE task_artifact_records_v1 SET payload=zeroblob(20)",
        "DELETE FROM task_artifact_records_v1",
        "CREATE TABLE unauthorized(value BLOB)",
    ] {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("target.sqlite");
        let mut target = NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap();
        target.accept(binding(10), b"one", || true).unwrap();
        drop(target);
        let writer = Connection::open(&path).unwrap();
        writer.execute_batch(sql).unwrap();
        drop(writer);
        assert!(NativeTaskArtifactTargetV1::open(&path, configuration()).is_err());
    }
}

#[test]
fn post_open_owner_corruption_is_rechecked_before_replay() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("target.sqlite");
    let mut target = NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap();
    target.accept(binding(10), b"one", || true).unwrap();
    let writer = Connection::open(&path).unwrap();
    writer
        .execute_batch("DELETE FROM task_artifact_records_v1")
        .unwrap();
    assert!(target.query(binding(10).claim).is_err());
    assert!(target.accept(binding(10), b"one", || true).is_err());
}

#[test]
fn retained_artifact_length_is_checked_before_payload_decode() {
    for length in [0, MAX_ARTIFACT_BYTES as u32 + 1, u32::MAX] {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("target.sqlite");
        let mut target = NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap();
        target.accept(binding(10), b"one", || true).unwrap();
        let mut payload = encoded(&binding(10)).unwrap();
        payload.extend_from_slice(&length.to_le_bytes());
        let root = digest(b"entry", &[&[0; 32], &1_u64.to_le_bytes(), &payload]);
        target
            .connection
            .execute(
                "UPDATE task_artifact_records_v1 SET payload=?1,root=?2",
                params![payload, root.as_slice()],
            )
            .unwrap();
        target
            .connection
            .execute(
                "UPDATE task_artifact_meta_v1 SET root=?1",
                [root.as_slice()],
            )
            .unwrap();
        let error = target.query(binding(10).claim).unwrap_err();
        assert!(error.to_string().contains("TASK_ARTIFACT_BYTES_V1"));
    }
}

#[test]
fn target_durability_regression_refuses_memory_and_temporary_databases() {
    let mut admitted = Vec::new();
    for path in ["", ":memory:", "file::memory:?cache=private"] {
        admitted.push(NativeTaskArtifactTargetV1::open(Path::new(path), configuration()).is_ok());
    }
    assert_eq!(admitted, [false, false, false]);
}

#[test]
fn target_durability_regression_rejects_an_additional_metadata_row() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("target.sqlite");
    let target = NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap();
    target
        .connection
        .pragma_update(None, "ignore_check_constraints", true)
        .unwrap();
    target
        .connection
        .execute(
            "INSERT INTO task_artifact_meta_v1 VALUES(2,?1,0,?2)",
            params![encoded(&configuration()).unwrap(), [0_u8; 32].as_slice()],
        )
        .unwrap();
    target
        .connection
        .pragma_update(None, "ignore_check_constraints", false)
        .unwrap();
    let query_rejected = target.query(binding(10).claim).is_err();
    drop(target);
    let reopen_rejected = NativeTaskArtifactTargetV1::open(&path, configuration()).is_err();
    assert_eq!([query_rejected, reopen_rejected], [true, true]);
}

#[test]
fn target_durability_regression_rechecks_effective_synchronous_mode() {
    let dir = tempfile::tempdir().unwrap();
    let mut target =
        NativeTaskArtifactTargetV1::open(&dir.path().join("target.sqlite"), configuration())
            .unwrap();
    let journal: String = target
        .connection
        .pragma_query_value(None, "journal_mode", |r| r.get(0))
        .unwrap();
    let synchronous: i64 = target
        .connection
        .pragma_query_value(None, "synchronous", |r| r.get(0))
        .unwrap();
    assert_eq!((journal.as_str(), synchronous), ("wal", 2));
    target
        .connection
        .pragma_update(None, "synchronous", "OFF")
        .unwrap();
    assert!(target.accept(binding(10), b"result", || true).is_err());
}

#[cfg(unix)]
#[test]
fn target_symlink_is_not_opened_or_rebound() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("original.sqlite");
    drop(NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap());
    let alias = dir.path().join("alias.sqlite");
    std::os::unix::fs::symlink(&path, &alias).unwrap();
    assert!(NativeTaskArtifactTargetV1::open(&alias, configuration()).is_err());
}

#[cfg(unix)]
pub(super) fn crash_cut(phase: &str) {
    if std::env::var("TRNM_TARGET_TEST_CRASH_PHASE")
        .ok()
        .as_deref()
        == Some(phase)
    {
        let _ = std::process::Command::new("/bin/kill")
            .args(["-KILL", &std::process::id().to_string()])
            .status();
        panic!("SIGKILL did not terminate crash worker");
    }
}

#[cfg(unix)]
#[test]
#[ignore = "subprocess crash worker, called by the parent test"]
fn artifact_target_crash_worker() {
    let path = std::path::PathBuf::from(std::env::var_os("TRNM_TARGET_TEST_CRASH_PATH").unwrap());
    let mut target = NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap();
    target
        .accept(binding(10), b"crash-result", || true)
        .unwrap();
    panic!("crash cut did not execute");
}

#[cfg(unix)]
#[test]
fn real_process_loss_before_commit_or_lost_ack_is_reconciled_from_original_target() {
    use std::os::unix::process::ExitStatusExt;
    for phase in ["before-commit", "after-commit"] {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("crashed.sqlite");
        let status = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "native_budget::task_artifact_target_v1::tests::artifact_target_crash_worker",
                "--ignored",
                "--nocapture",
            ])
            .env("TRNM_TARGET_TEST_CRASH_PATH", &path)
            .env("TRNM_TARGET_TEST_CRASH_PHASE", phase)
            .status()
            .unwrap();
        assert_eq!(status.signal(), Some(9));
        let mut target = NativeTaskArtifactTargetV1::open(&path, configuration()).unwrap();
        let recovered = target.query(binding(10).claim).unwrap();
        if phase == "before-commit" {
            assert!(recovered.is_none());
        } else {
            let recovered = recovered.unwrap();
            assert_eq!(recovered.artifact(), b"crash-result");
            assert_eq!(
                target
                    .accept(binding(10), b"crash-result", || panic!(
                        "retained replay must not grant permission"
                    ))
                    .unwrap(),
                recovered
            );
        }
    }
}
