//! Actual flush-consumer adapter for the explicit native task-lock candidate.
//!
//! Domain decisions and filesystem lifetime belong to the linked HIA owner.
//! This module preserves the original anyhow error classes and holds that
//! native guard over the unchanged complete process_submission_record body.

use anyhow::{anyhow, Result};
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use trnm_worker_private_submission_v6::task_lock_boundary::{self as task_lock, Error, TaskLock};

// Retain the exact original callable/type for the paired tests without adding
// a runtime fallback or editing its source-owned main.rs declaration. This
// compile-time reference also records why the original owner remains present
// in strict non-test builds of the migration candidate.
const _: fn(&Path, u64) -> Result<Option<crate::TaskExecutionLock>> = crate::try_acquire_task_lock;

fn original_error(error: Error) -> anyhow::Error {
    match error {
        Error::StandardIo(errno) => std::io::Error::from_raw_os_error(errno).into(),
        Error::RustixIo(errno) => rustix::io::Errno::from_raw_os_error(errno).into(),
        Error::Journal(1) => anyhow!("worker journal requires a regular file"),
        Error::Journal(2) => {
            anyhow!("worker journal must be owned locally and not writable by other users")
        }
        Error::Journal(3) => anyhow!("worker journal path was replaced"),
        Error::Journal(4) => anyhow!("worker journal inode was replaced"),
        Error::Journal(5) => anyhow!("worker journal lock deadline"),
        Error::Journal(6) => {
            // Pinned Rust 1.95 small_c_string::run_with_cstr_stack returns
            // NUL_ERR before its filesystem closure. The actual journal path
            // is never passed to this fixed diagnostic or replayed.
            std::fs::metadata("\0")
                .expect_err("the fixed NUL diagnostic cannot name a file")
                .into()
        }
        Error::InvalidInput => anyhow!("invalid native Worker task-lock input"),
        Error::Allocation(errno) => anyhow!(
            "native Worker task-lock allocation failed: {}",
            std::io::Error::from_raw_os_error(errno)
        ),
        Error::Journal(_) | Error::InvalidResponse => {
            anyhow!("invalid native Worker task-lock response")
        }
    }
}

pub(super) fn try_acquire_task_lock(ack_log: &Path, task_id: u64) -> Result<Option<TaskLock>> {
    task_lock::acquire(ack_log.as_os_str().as_bytes(), task_id).map_err(original_error)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashSet;
    use std::fs;
    use std::os::unix::fs::{MetadataExt, PermissionsExt};

    #[test]
    fn native_and_original_owners_share_one_inode_lock() {
        let directory = tempfile::tempdir().unwrap();
        let ack = directory.path().join("ack.jsonl");
        for task in [0, 42, u64::MAX] {
            let native = try_acquire_task_lock(&ack, task).unwrap().unwrap();
            let sidecar = crate::task_lock_path(&ack, task);
            let inode = fs::metadata(&sidecar).unwrap().ino();
            assert!(crate::try_acquire_task_lock(&ack, task).unwrap().is_none());
            drop(native);
            let original = crate::try_acquire_task_lock(&ack, task).unwrap().unwrap();
            assert!(try_acquire_task_lock(&ack, task).unwrap().is_none());
            drop(original);
            let reopened = try_acquire_task_lock(&ack, task).unwrap().unwrap();
            assert_eq!(fs::metadata(sidecar).unwrap().ino(), inode);
            drop(reopened);
        }
    }

    #[test]
    fn native_guard_releases_during_caller_unwind() {
        let directory = tempfile::tempdir().unwrap();
        let ack = directory.path().join("ack.jsonl");
        let unwind = std::panic::catch_unwind(|| {
            let _guard = try_acquire_task_lock(&ack, 7).unwrap().unwrap();
            assert!(crate::try_acquire_task_lock(&ack, 7).unwrap().is_none());
            panic!("ordinary caller unwinds after acquiring native ownership");
        });
        assert!(unwind.is_err());
        assert!(crate::try_acquire_task_lock(&ack, 7).unwrap().is_some());
        assert!(crate::task_lock_path(&ack, 7).exists());
    }

    #[test]
    fn native_failure_preserves_original_io_and_domain_errors() {
        let directory = tempfile::tempdir().unwrap();
        let ack = directory.path().join("ack.jsonl");
        fs::create_dir(crate::task_lock_path(&ack, 3)).unwrap();
        let native = try_acquire_task_lock(&ack, 3).unwrap_err();
        let original = crate::try_acquire_task_lock(&ack, 3).err().unwrap();
        assert_eq!(native.to_string(), original.to_string());
        assert_eq!(
            native
                .downcast_ref::<std::io::Error>()
                .map(|e| e.raw_os_error()),
            original
                .downcast_ref::<std::io::Error>()
                .map(|e| e.raw_os_error())
        );

        let shared = directory.path().join("shared.jsonl");
        let shared_sidecar = crate::task_lock_path(&shared, 5);
        fs::write(&shared_sidecar, b"retained").unwrap();
        fs::set_permissions(&shared_sidecar, fs::Permissions::from_mode(0o666)).unwrap();
        let native = try_acquire_task_lock(&shared, 5).unwrap_err();
        let original = crate::try_acquire_task_lock(&shared, 5).err().unwrap();
        assert_eq!(native.to_string(), original.to_string());
        assert!(native.downcast_ref::<std::io::Error>().is_none());
        assert_eq!(fs::read(&shared_sidecar).unwrap(), b"retained");

        let nul = directory.path().join("invalid\0ack.jsonl");
        let native = try_acquire_task_lock(&nul, 4).unwrap_err();
        let original = crate::try_acquire_task_lock(&nul, 4).err().unwrap();
        assert_eq!(native.to_string(), original.to_string());
        assert_eq!(
            native.downcast_ref::<std::io::Error>().unwrap().kind(),
            original.downcast_ref::<std::io::Error>().unwrap().kind()
        );
        let mut native = native.downcast::<std::io::Error>().unwrap();
        let mut original = original.downcast::<std::io::Error>().unwrap();
        assert_eq!(format!("{native:?}"), format!("{original:?}"));
        assert_eq!(native.raw_os_error(), original.raw_os_error());
        assert!(original.get_ref().is_none() && native.get_ref().is_none());
        assert!(original.get_mut().is_none() && native.get_mut().is_none());
        assert!(std::error::Error::source(&original).is_none());
        assert!(std::error::Error::source(&native).is_none());
        assert!(original.into_inner().is_none() && native.into_inner().is_none());
    }

    fn record() -> crate::SubmissionRecord {
        crate::SubmissionRecord {
            ts_unix_ms: 1,
            task_id: 42,
            worker: "worker".to_string(),
            nonce: Some(42),
            commit_hash: "commit".to_string(),
            result_hash: "result".to_string(),
            salt_hex: "salt".to_string(),
            commit_cmd: "display only".to_string(),
            reveal_cmd: "display only".to_string(),
        }
    }

    #[test]
    fn actual_flush_consumer_observes_original_lock_contention() {
        let directory = tempfile::tempdir().unwrap();
        let ack = directory.path().join("ack.jsonl");
        let events = directory.path().join("events.jsonl");
        let progress = directory.path().join("progress.jsonl");
        let _original = crate::try_acquire_task_lock(&ack, 42).unwrap().unwrap();
        let outcome = super::super::process_submission_record(
            &record(),
            &directory.path().join("ingress.jsonl"),
            false,
            true,
            "/this-adapter-must-never-be-executed",
            0,
            0,
            1,
            &ack,
            &events,
            &progress,
            "native-lock-test",
            || 1,
            &mut HashSet::new(),
        )
        .unwrap();
        assert!(matches!(outcome, super::super::FlushRecordOutcome::Skipped));
        let rows: Vec<serde_json::Value> = crate::worker_journal::read(&progress).unwrap();
        assert_eq!(rows.len(), 1);
        assert_eq!(rows[0]["note"], "concurrent_replay_skip");
        assert_eq!(rows[0]["task_id"], 42);
        assert_eq!(rows[0]["run_id"], "native-lock-test");
        assert!(!ack.exists());
        assert!(!events.exists());
    }

    #[test]
    fn actual_flush_error_drops_native_guard_before_return() {
        let directory = tempfile::tempdir().unwrap();
        let ack = directory.path().join("ack.jsonl");
        let progress = directory.path().join("progress-directory");
        fs::create_dir(&progress).unwrap();
        let outcome = super::super::process_submission_record(
            &record(),
            &directory.path().join("ingress.jsonl"),
            false,
            true,
            "/this-adapter-must-never-be-executed",
            0,
            0,
            1,
            &ack,
            &directory.path().join("events.jsonl"),
            &progress,
            "native-lock-test",
            || 1,
            &mut HashSet::new(),
        );
        assert!(outcome.is_err());
        assert!(crate::try_acquire_task_lock(&ack, 42).unwrap().is_some());
        assert!(crate::task_lock_path(&ack, 42).exists());
    }
}
