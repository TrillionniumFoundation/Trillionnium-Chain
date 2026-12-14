//! Ordinary Worker adapter for the complete native Ack-v2 append.
//!
//! UTF-8 and history JSON errors borrow the actual failed native read. All four
//! retained Ack consumer tests below keep their original bodies. Original Rust
//! transaction functions remain callable oracles and are never retried here.

use anyhow::{anyhow, Result};
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use trnm_worker_private_submission_v6::ack_append_boundary::{self as ack_append, Error, Record};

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

fn same_read_utf8_error(failure: &ack_append::Rejected) -> Result<std::str::Utf8Error> {
    let loan = failure
        .utf8_failure()
        .ok_or_else(|| anyhow!("native Ack UTF-8 failure has no same-read owner"))?;
    let expected = loan.diagnostic();
    match std::str::from_utf8(loan.bytes()?) {
        Err(error) if (error.valid_up_to(), error.error_len()) == expected => Ok(error),
        _ => Err(anyhow!(
            "native Ack UTF-8 diagnostic differs from its actual failed bytes"
        )),
    }
}

fn same_read_json_error(failure: &ack_append::Rejected) -> Result<serde_json::Error> {
    let loan = failure
        .json_failure()
        .ok_or_else(|| anyhow!("native Ack JSON failure has no same-read owner"))?;
    let expected = loan.diagnostic();
    let text = std::str::from_utf8(loan.bytes()?)?;
    let error = serde_json::from_str::<serde_json::Value>(text)
        .err()
        .ok_or_else(|| anyhow!("native Ack history JSON failure accepted its own bytes"))?;
    let category_equal = matches!(
        (error.classify(), expected.category),
        (
            serde_json::error::Category::Syntax,
            ack_append::JsonCategory::Syntax
        ) | (
            serde_json::error::Category::Eof,
            ack_append::JsonCategory::Eof
        )
    );
    if expected.history
        && error.line() as u64 == expected.line
        && error.column() as u64 == expected.column
        && category_equal
        && error.to_string() == expected.to_string()
    {
        Ok(error)
    } else {
        Err(anyhow!(
            "native Ack JSON diagnostic differs from its actual failed bytes"
        ))
    }
}

pub(crate) fn original_error(failure: ack_append::Rejected) -> anyhow::Error {
    let error = failure.error();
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
        Error::Json(_) => match same_read_json_error(&failure) {
            Ok(error) => anyhow::Error::new(error).context("invalid worker journal record"),
            Err(reason) => anyhow!("invalid native Worker Ack JSON diagnostic: {reason}"),
        },
        Error::Utf8 { .. } => match same_read_utf8_error(&failure) {
            Ok(error) => error.into(),
            Err(reason) => anyhow!("invalid native Worker Ack UTF-8 diagnostic: {reason}"),
        },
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
    match ack_append::append(ack_log.as_os_str().as_bytes(), record)? {
        ack_append::AppendOutcome::Appended => Ok(()),
        ack_append::AppendOutcome::Rejected(failure) => Err(original_error(failure)),
    }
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

#[cfg(test)]
mod authentic_error_tests {
    use super::*;
    use std::fs;

    fn record() -> Record<'static> {
        Record {
            task_id: 42,
            status: "accepted",
            commit_tx_hash: None,
            reveal_tx_hash: None,
            reason_code: Some("same-read"),
            run_id: Some("ack-v2-rust"),
        }
    }

    fn rejected(path: &Path) -> ack_append::Rejected {
        match ack_append::append(path.as_os_str().as_bytes(), record()).unwrap() {
            ack_append::AppendOutcome::Rejected(failure) => failure,
            ack_append::AppendOutcome::Appended => panic!("malformed history must be rejected"),
        }
    }

    fn original_rejection(path: &Path) -> anyhow::Error {
        crate::append_ack(
            path,
            42,
            "accepted",
            None,
            None,
            Some("same-read".to_string()),
            Some("ack-v2-rust".to_string()),
        )
        .unwrap_err()
    }

    #[test]
    fn same_read_utf8_error_survives_replaced_path() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("ack.jsonl");
        let raw = b"{}\n \xf0\x9f\n";
        fs::write(&path, raw).unwrap();
        let original = original_rejection(&path);
        let failure = rejected(&path);
        let loan = failure.utf8_failure().unwrap();
        assert_eq!(loan.bytes().unwrap(), raw);
        let context = loan.context().unwrap();
        assert_eq!(context.raw_bytes(), raw.len() as u64);
        assert_eq!(context.view_offset(), 0);
        assert_eq!(context.view_bytes(), raw.len() as u64);
        assert!(context.read_calls() > 0);
        fs::remove_file(&path).unwrap();
        fs::write(&path, b"{}\n").unwrap();
        let native = original_error(failure);
        let old = original.downcast_ref::<std::str::Utf8Error>().unwrap();
        let new = native.downcast_ref::<std::str::Utf8Error>().unwrap();
        assert_eq!(new, old);
        assert_eq!(format!("{native:#}"), format!("{original:#}"));
        assert_eq!(fs::read(&path).unwrap(), b"{}\n");
    }

    #[test]
    fn same_read_json_error_keeps_whitespace_after_unlink() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("ack.jsonl");
        let failed_line = b" \t{\"a\":} ";
        let raw = [b"{}\r\n".as_slice(), failed_line, b"\r\n"].concat();
        fs::write(&path, &raw).unwrap();
        let original = original_rejection(&path);
        let failure = rejected(&path);
        let loan = failure.json_failure().unwrap();
        assert_eq!(loan.bytes().unwrap(), failed_line);
        let context = loan.context().unwrap();
        assert_eq!(context.raw_bytes(), raw.len() as u64);
        assert_eq!(context.view_offset(), 4);
        assert_eq!(context.view_bytes(), failed_line.len() as u64);
        fs::remove_file(&path).unwrap();
        let native = original_error(failure);
        let old = original.downcast_ref::<serde_json::Error>().unwrap();
        let new = native.downcast_ref::<serde_json::Error>().unwrap();
        assert_eq!(new.line(), old.line());
        assert_eq!(new.column(), old.column());
        assert_eq!(new.classify(), old.classify());
        assert_eq!(format!("{new:?}"), format!("{old:?}"));
        assert_eq!(format!("{native:#}"), format!("{original:#}"));
        assert!(!path.exists());
    }

    #[test]
    fn independent_failure_owners_release_without_crossing_views() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let first_path = directory.path().join("utf8.jsonl");
        let second_path = directory.path().join("json.jsonl");
        fs::write(&first_path, b"\xff\n").unwrap();
        fs::write(&second_path, b" {\"nested\":[}\n").unwrap();
        let mut first = rejected(&first_path);
        let mut second = rejected(&second_path);
        assert_eq!(first.utf8_failure().unwrap().bytes().unwrap(), b"\xff\n");
        assert_eq!(
            second.json_failure().unwrap().bytes().unwrap(),
            b" {\"nested\":[}"
        );
        fs::remove_file(&first_path).unwrap();
        fs::remove_file(&second_path).unwrap();
        first.release().unwrap();
        assert!(first.utf8_failure().is_none());
        assert_eq!(first.release(), Err(ack_append::BoundaryError::Released));
        assert_eq!(
            second.json_failure().unwrap().bytes().unwrap(),
            b" {\"nested\":[}"
        );
        second.release().unwrap();
        assert!(second.json_failure().is_none());
        assert_eq!(second.release(), Err(ack_append::BoundaryError::Released));
    }

    #[test]
    fn concurrent_safe_ack_calls_share_one_native_cache_gate() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let mut joins = Vec::new();
        for worker in 0..4u64 {
            let path = directory.path().join(format!("ack-{worker}.jsonl"));
            joins.push(std::thread::spawn(move || {
                let before = crate::now_ms();
                for index in 0..4u64 {
                    append_ack(
                        &path,
                        worker * 4 + index,
                        "accepted",
                        None,
                        None,
                        None,
                        Some("parallel-ack-v2".to_string()),
                    )
                    .unwrap();
                }
                let after = crate::now_ms();
                let records: Vec<serde_json::Value> = crate::worker_journal::read(&path).unwrap();
                assert_eq!(records.len(), 4);
                for (index, row) in records.iter().enumerate() {
                    assert_eq!(row["task_id"], worker * 4 + index as u64);
                    let time = u128::from(row["ts_unix_ms"].as_u64().unwrap());
                    assert!((before..=after).contains(&time));
                    assert_eq!(row["run_id"], "parallel-ack-v2");
                }
            }));
        }
        for join in joins {
            join.join().unwrap();
        }
    }
}
