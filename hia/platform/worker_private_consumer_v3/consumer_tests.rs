//! These tests call the actual ordinary Worker dispatch sites in both profiles.
use crate::{append_submission, commit_salt, commitment, SubmissionRecord};
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;

const HASH: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const SALT: &str = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const OTHER_SALT: &str = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";

fn records(path: &Path) -> Vec<SubmissionRecord> {
    fs::read_to_string(path)
        .unwrap()
        .lines()
        .map(|line| serde_json::from_str(line).unwrap())
        .collect()
}

fn automatic(path: &Path, task: u64, salt: &str) -> anyhow::Result<String> {
    commit_salt::journal_automatic_submission(path, task, "worker", HASH, salt)
}

#[test]
fn private_consumer_typed_dispatch_preserves_complete_record_and_original_clock() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("nested/submissions.jsonl");
    let worker = "worker quoted \" 界\nnext";
    let hash = commitment(u64::MAX, HASH, SALT, worker);
    let before = crate::now_ms();
    append_submission(&path, u64::MAX, worker, &hash, HASH, SALT).unwrap();
    let after = crate::now_ms();
    let values = records(&path);
    assert_eq!(values.len(), 1);
    let value = &values[0];
    assert!(before <= value.ts_unix_ms && value.ts_unix_ms <= after);
    assert_eq!(value.task_id, u64::MAX);
    assert_eq!(value.worker, worker);
    assert_eq!(value.nonce, Some(u64::MAX));
    assert_eq!(value.commit_hash, hash);
    assert_eq!(value.result_hash, HASH);
    assert_eq!(value.salt_hex, SALT);
    assert_eq!(
        value.commit_cmd,
        crate::workflow_ops::commit_template(u64::MAX, worker, &hash, u64::MAX)
    );
    assert_eq!(
        value.reveal_cmd,
        crate::workflow_ops::reveal_template(u64::MAX, HASH, SALT)
    );
    assert_eq!(
        fs::metadata(&path).unwrap().permissions().mode() & 0o777,
        0o600
    );
}

#[test]
fn private_consumer_automatic_dispatch_retains_the_original_owned_salt_and_bytes() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("submissions.jsonl");
    assert_eq!(automatic(&path, 17, SALT).unwrap(), SALT);
    let first = fs::read(&path).unwrap();
    assert_eq!(automatic(&path, 17, OTHER_SALT).unwrap(), SALT);
    assert_eq!(fs::read(&path).unwrap(), first);
    assert_eq!(
        records(&path)[0].commit_hash,
        commitment(17, HASH, SALT, "worker")
    );
}

#[test]
fn private_consumer_raw_typed_and_automatic_share_one_complete_journal() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("submissions.jsonl");
    let hash = commitment(7, HASH, SALT, "worker");
    append_submission(&path, 7, "worker", &hash, HASH, SALT).unwrap();
    let retained = fs::read(&path).unwrap();
    assert_eq!(automatic(&path, 7, OTHER_SALT).unwrap(), SALT);
    assert_eq!(fs::read(&path).unwrap(), retained);
    let raw = serde_json::json!({
        "ts_unix_ms": 17, "task_id": 8, "worker": "worker", "nonce": 8,
        "commit_hash": commitment(8, HASH, SALT, "worker"), "result_hash": HASH,
        "salt_hex": SALT,
        "commit_cmd": crate::workflow_ops::commit_template(8, "worker", &commitment(8, HASH, SALT, "worker"), 8),
        "reveal_cmd": crate::workflow_ops::reveal_template(8, HASH, SALT),
    }).to_string();
    commit_salt::append_private_manual_submission(&path, &raw).unwrap();
    assert_eq!(automatic(&path, 8, OTHER_SALT).unwrap(), SALT);
    assert_eq!(automatic(&path, 9, SALT).unwrap(), SALT);
    assert_eq!(
        records(&path)
            .iter()
            .map(|record| record.task_id)
            .collect::<Vec<_>>(),
        vec![7, 8, 9]
    );
}

#[test]
fn private_consumer_raw_rejects_line_breaks_before_creating_a_parent() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("absent/submissions.jsonl");
    for line in ["one\ntwo", "one\rtwo"] {
        let error = commit_salt::append_private_manual_submission(&path, line).unwrap_err();
        assert_eq!(
            error.to_string(),
            "manual submission requires one complete JSON line"
        );
        assert_eq!(error.chain().count(), 1);
        assert!(!path.parent().unwrap().exists());
    }
}

#[test]
fn private_consumer_automatic_rejects_arguments_before_creating_a_parent() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("absent/submissions.jsonl");
    let error = commit_salt::journal_automatic_submission(&path, 7, "", HASH, SALT).unwrap_err();
    assert_eq!(error.to_string(), "invalid worker identity");
    assert_eq!(error.chain().count(), 1);
    assert!(!path.parent().unwrap().exists());
}

#[test]
fn private_consumer_automatic_keeps_the_real_serde_error_and_decoded_string() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("submissions.jsonl");
    let raw = r#"{"ts_unix_ms":"\u96ea \"quoted\"","task_id":7}"#;
    commit_salt::append_private_manual_submission(&path, raw).unwrap();
    let before = fs::read(&path).unwrap();
    let expected = serde_json::from_str::<SubmissionRecord>(raw).unwrap_err();
    let error = automatic(&path, 7, SALT).unwrap_err();
    assert_eq!(error.to_string(), "invalid submission log row");
    assert_eq!(error.chain().count(), 2);
    let actual = error.downcast_ref::<serde_json::Error>().unwrap();
    assert_eq!(actual.to_string(), expected.to_string());
    assert_eq!(format!("{actual:?}"), format!("{expected:?}"));
    assert_eq!(actual.classify(), expected.classify());
    assert_eq!(
        (actual.line(), actual.column()),
        (expected.line(), expected.column())
    );
    assert_eq!(fs::read(&path).unwrap(), before);
}

#[test]
fn private_consumer_success_remains_available_after_a_genuine_operation_error() {
    let root = tempfile::tempdir().unwrap();
    let blocked = root.path().join("file-parent");
    fs::write(&blocked, b"ordinary file").unwrap();
    let error = automatic(&blocked.join("submissions.jsonl"), 7, SALT).unwrap_err();
    assert!(error.downcast_ref::<std::io::Error>().is_some());
    assert_eq!(error.chain().count(), 1);
    let path = root.path().join("working/submissions.jsonl");
    assert_eq!(automatic(&path, 7, SALT).unwrap(), SALT);
    commit_salt::append_private_manual_submission(&path, "{}").unwrap();
    assert_eq!(fs::read_to_string(&path).unwrap().lines().count(), 2);
}

#[cfg(worker_private_submission_v6_hia)]
#[test]
fn private_consumer_three_entry_calls_retain_one_actual_custodian_identity() {
    use trnm_worker_private_submission_v6::custody_boundary::Owner;
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("submissions.jsonl");
    commit_salt::append_private_manual_submission(&path, "{}").unwrap();
    let identity = Owner::global()
        .mutex_identity()
        .expect("raw call initializes custodian");
    let typed = root.path().join("typed.jsonl");
    let hash = commitment(7, HASH, SALT, "worker");
    append_submission(&typed, 7, "worker", &hash, HASH, SALT).unwrap();
    assert_eq!(Owner::global().mutex_identity(), Some(identity));
    let auto = root.path().join("automatic.jsonl");
    automatic(&auto, 7, SALT).unwrap();
    assert_eq!(Owner::global().mutex_identity(), Some(identity));
    assert_eq!(Owner::global().is_poisoned(), Some(false));
}
