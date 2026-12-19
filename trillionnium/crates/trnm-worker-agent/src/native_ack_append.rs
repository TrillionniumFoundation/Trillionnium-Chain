//! Candidate Rust error/panic boundary for one complete native Ack append.
//!
//! The explicit native profile selects this module in the ordinary flush call.
//! Native failure fields become original errors through diagnostic-only constructors.
//! Neither the journal nor the original append operation is read/replayed.

use anyhow::{anyhow, Result};
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use trnm_worker_task_state_boundary::ack_append::{self, Error, Record};

#[path = "native_ack_json_error.rs"]
mod native_ack_json_error;

// Retain the original callable for the paired harness; this is not a runtime
// retry path and does not change the source-bound original declaration.
#[allow(clippy::type_complexity)]
const _: fn(
    &Path,
    u64,
    &str,
    Option<String>,
    Option<String>,
    Option<String>,
    Option<String>,
) -> Result<()> = crate::append_ack;

fn clock_result(error: Error) -> std::io::Result<()> {
    match error {
        Error::ClockIo(errno) => Err(std::io::Error::from_raw_os_error(errno)),
        _ => Ok(()),
    }
}

fn utf8_error(valid_up_to: usize, error_len: Option<usize>) -> anyhow::Error {
    // Public Rust APIs expose no Utf8Error constructor. Decode a diagnostic
    // witness, never the file or caller data, to recover the exact standard
    // error type and its two fields. The retained native reader bound is 64 MiB.
    let suffix: &[u8] = match error_len {
        None => b"\xc2",
        Some(1) => b"\xff",
        Some(2) => b"\xe1\x80x",
        Some(3) => b"\xf1\x80\x80x",
        _ => return anyhow!("invalid native Worker Ack UTF-8 diagnostic"),
    };
    let Some(length) = valid_up_to.checked_add(suffix.len()) else {
        return anyhow!("invalid native Worker Ack UTF-8 diagnostic");
    };
    if valid_up_to > 64 * 1024 * 1024 {
        return anyhow!("invalid native Worker Ack UTF-8 diagnostic");
    }
    let mut witness = vec![b' '; length];
    witness[valid_up_to..].copy_from_slice(suffix);
    match std::str::from_utf8(&witness) {
        Err(error) if error.valid_up_to() == valid_up_to && error.error_len() == error_len => {
            error.into()
        }
        _ => anyhow!("invalid native Worker Ack UTF-8 diagnostic"),
    }
}

pub(crate) fn original_error(error: Error) -> anyhow::Error {
    // Rust 1.95 Timespec::now unwraps the original cvt/Timespec::new result.
    // Unwrap after the native frame has returned: no unwind crosses assembly,
    // and the real caller's task-lock guard remains subject to normal Drop.
    // The original std panic source location is not reproduced by this bridge.
    if error == Error::ClockInvalidTimestamp {
        // Timespec::new uses a private constant io::Error, whose Debug form is
        // different from io::Error::new. Keep its pinned Rust 1.95 String
        // panic payload explicitly; the actual original is exercised in tests.
        std::panic::panic_any(String::from(
            "called `Result::unwrap()` on an `Err` value: Error { kind: InvalidData, message: \"invalid timestamp\" }",
        ));
    }
    clock_result(error).unwrap();
    match error {
        Error::StandardIo(errno) => std::io::Error::from_raw_os_error(errno).into(),
        Error::WriteZero => {
            // Obtain std's exact public WriteZero error without opening or
            // writing any file; this fixed empty-memory writer cannot succeed.
            let mut empty: &mut [u8] = &mut [];
            std::io::Write::write_all(&mut empty, b"x")
                .expect_err("a zero-length memory writer cannot accept a byte")
                .into()
        }
        Error::RustixIo(errno) => rustix::io::Errno::from_raw_os_error(errno).into(),
        Error::Journal(1) => anyhow!("worker journal requires a regular file"),
        Error::Journal(2) => {
            anyhow!("worker journal must be owned locally and not writable by other users")
        }
        Error::Journal(3) => anyhow!("worker journal path was replaced"),
        Error::Journal(4) => anyhow!("worker journal inode was replaced"),
        Error::Journal(5) => anyhow!("worker journal lock deadline"),
        Error::Journal(6) => {
            // Rust 1.95 small_c_string::run_with_cstr_stack rejects this
            // fixed one-byte NUL before invoking its filesystem closure and
            // returns the genuine NUL_ERR. No journal path enters the witness.
            std::fs::metadata("\0")
                .expect_err("the fixed NUL diagnostic cannot name a file")
                .into()
        }
        Error::Journal(8) => anyhow!("worker journal byte capacity"),
        Error::Journal(9) => anyhow!("incomplete worker journal record"),
        Error::Journal(10) => anyhow!("worker journal record capacity"),
        Error::Journal(12) => anyhow!("worker journal length overflow"),
        Error::Json(diagnostic) => {
            // Fixed negative diagnostic fragments construct the real public
            // Serde error. They never contain or decode the journal bytes.
            match native_ack_json_error::original_json_error(&diagnostic) {
                Ok(error) => anyhow::Error::new(error).context("invalid worker journal record"),
                Err(reason) => anyhow!("invalid native Worker Ack JSON diagnostic: {reason}"),
            }
        }
        Error::Utf8 {
            valid_up_to,
            error_len,
        } => utf8_error(valid_up_to, error_len),
        Error::Allocation(errno) => anyhow!(
            "native Worker Ack allocation failed: {}",
            std::io::Error::from_raw_os_error(errno)
        ),
        Error::Journal(_)
        | Error::InvalidResponse
        | Error::ClockIo(_)
        | Error::ClockInvalidTimestamp => anyhow!("invalid native Worker Ack response"),
    }
}

#[allow(clippy::too_many_arguments)]
pub(crate) fn append_ack(
    ack_log: &Path,
    task_id: u64,
    status: &str,
    commit_tx_hash: Option<String>,
    reveal_tx_hash: Option<String>,
    reason_code: Option<String>,
    run_id: Option<String>,
) -> Result<()> {
    let record = Record {
        task_id,
        status,
        commit_tx_hash: commit_tx_hash.as_deref(),
        reveal_tx_hash: reveal_tx_hash.as_deref(),
        reason_code: reason_code.as_deref(),
        run_id: run_id.as_deref(),
    };
    ack_append::append(ack_log.as_os_str().as_bytes(), record).map_err(original_error)
}

#[cfg(test)]
mod error_tests {
    use super::*;

    #[test]
    fn nul_path_error_preserves_all_original_standard_observations() {
        let path = Path::new("\0");
        let original = crate::append_ack(path, 1, "accepted", None, None, None, None).unwrap_err();
        let native = append_ack(path, 1, "accepted", None, None, None, None).unwrap_err();
        assert_eq!(format!("{native:#}"), format!("{original:#}"));
        let mut original = original.downcast::<std::io::Error>().unwrap();
        let mut native = native.downcast::<std::io::Error>().unwrap();
        assert_eq!(native.kind(), original.kind());
        assert_eq!(native.raw_os_error(), original.raw_os_error());
        assert_eq!(format!("{native:?}"), format!("{original:?}"));
        assert!(original.get_ref().is_none() && native.get_ref().is_none());
        assert!(original.get_mut().is_none() && native.get_mut().is_none());
        assert!(std::error::Error::source(&original).is_none());
        assert!(std::error::Error::source(&native).is_none());
        assert!(original.into_inner().is_none() && native.into_inner().is_none());
    }
}

#[cfg(all(test, worker_ack_append_hia))]
mod consumer_tests {
    use super::*;
    use std::collections::HashSet;
    use std::fs;
    use std::os::unix::fs::PermissionsExt;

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

    fn process(
        root: &Path,
        update_ingress: bool,
        acked: &mut HashSet<u64>,
    ) -> Result<super::super::FlushRecordOutcome> {
        // Only the owned external-command fixture supplies receipts. The Ack
        // itself uses the real clock, HIA encoder and complete journal owner.
        let adapter = root.join("receipt-fixture");
        fs::write(&adapter, b"#!/bin/sh\ncase \"$1\" in\ncommit) printf 'tx_hash=0xc0ffee01\\n';;\nreveal) printf 'tx_hash=0xdecaf001\\n';;\n*) exit 2;;\nesac\n").unwrap();
        fs::set_permissions(&adapter, fs::Permissions::from_mode(0o700)).unwrap();
        super::super::process_submission_record(
            &record(),
            &root.join("ingress.jsonl"),
            update_ingress,
            true,
            adapter.to_str().unwrap(),
            0,
            0,
            1000,
            &root.join("ack.jsonl"),
            &root.join("events.jsonl"),
            &root.join("progress.jsonl"),
            "native-ack-consumer",
            || 7,
            acked,
        )
    }

    fn ack_record(root: &Path) -> serde_json::Value {
        let rows: Vec<serde_json::Value> =
            crate::worker_journal::read(&root.join("ack.jsonl")).unwrap();
        assert_eq!(rows.len(), 1);
        let row = rows.into_iter().next().unwrap();
        assert_eq!(row["task_id"], 42);
        assert_eq!(row["status"], "accepted");
        assert_eq!(row["commit_tx_hash"], "c0ffee01");
        assert_eq!(row["reveal_tx_hash"], "decaf001");
        assert_eq!(row["reason_code"], "idempotent_ok");
        assert_eq!(row["run_id"], "native-ack-consumer");
        assert_eq!(row.as_object().unwrap().len(), 7);
        row
    }

    fn original_can_reacquire(root: &Path) {
        assert!(crate::try_acquire_task_lock(&root.join("ack.jsonl"), 42)
            .unwrap()
            .is_some());
        assert!(crate::task_lock_path(&root.join("ack.jsonl"), 42).exists());
    }

    #[test]
    fn actual_flush_writes_complete_native_ack_before_followup_effects() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let root = directory.path();
        let mut acked = HashSet::new();
        let before = crate::now_ms();
        let outcome = process(root, false, &mut acked).unwrap();
        let after = crate::now_ms();
        assert!(matches!(
            outcome,
            super::super::FlushRecordOutcome::Processed
        ));
        let row = ack_record(root);
        let timestamp = u128::from(row["ts_unix_ms"].as_u64().unwrap());
        assert!((before..=after).contains(&timestamp));
        assert_eq!(acked, HashSet::from([42]));
        let events: Vec<serde_json::Value> =
            crate::worker_journal::read(&root.join("events.jsonl")).unwrap();
        assert_eq!(events.len(), 1);
        assert_eq!(events[0]["event_type"], "ack_written");
        let progress: Vec<serde_json::Value> =
            crate::worker_journal::read(&root.join("progress.jsonl")).unwrap();
        assert_eq!(progress.len(), 2);
        assert_eq!(progress[0]["state"], "processing");
        assert_eq!(progress[1]["state"], "done");
        original_can_reacquire(root);
    }

    #[test]
    fn actual_flush_ack_deadline_preserves_history_and_releases_outer_lock() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let root = directory.path();
        let ack = root.join("ack.jsonl");
        fs::write(&ack, b"").unwrap();
        fs::write(
            root.join("ingress.jsonl"),
            b"must not be parsed before Ack succeeds",
        )
        .unwrap();
        let shared = fs::File::open(&ack).unwrap();
        rustix::fs::flock(&shared, rustix::fs::FlockOperation::NonBlockingLockShared).unwrap();
        let mut acked = HashSet::new();
        let error = process(root, true, &mut acked).unwrap_err();
        assert_eq!(error.to_string(), "worker journal lock deadline");
        assert_eq!(fs::read(&ack).unwrap(), b"");
        assert_eq!(
            fs::read(root.join("ingress.jsonl")).unwrap(),
            b"must not be parsed before Ack succeeds"
        );
        assert!(acked.is_empty());
        assert!(!root.join("events.jsonl").exists());
        let progress: Vec<serde_json::Value> =
            crate::worker_journal::read(&root.join("progress.jsonl")).unwrap();
        assert_eq!(progress.len(), 1);
        assert_eq!(progress[0]["state"], "processing");
        original_can_reacquire(root);
        drop(shared);
    }

    #[test]
    fn actual_flush_followup_failure_retains_the_completed_native_ack() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let root = directory.path();
        fs::create_dir(root.join("events.jsonl")).unwrap();
        let mut acked = HashSet::new();
        let error = process(root, false, &mut acked).unwrap_err();
        assert_eq!(
            error
                .downcast_ref::<std::io::Error>()
                .unwrap()
                .raw_os_error(),
            Some(21)
        );
        ack_record(root);
        assert!(acked.is_empty());
        let progress: Vec<serde_json::Value> =
            crate::worker_journal::read(&root.join("progress.jsonl")).unwrap();
        assert_eq!(progress.len(), 1);
        assert_eq!(progress[0]["state"], "processing");
        original_can_reacquire(root);
    }
}
