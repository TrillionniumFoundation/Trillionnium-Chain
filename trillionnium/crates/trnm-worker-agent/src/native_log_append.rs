//! The real Event/Progress consumer boundary. Every native call borrows the
//! original typed record and uses its supplied timestamp without reading one.

#[cfg(worker_log_append_hia)]
use anyhow::{anyhow, Result};
#[cfg(worker_log_append_hia)]
use std::os::unix::ffi::OsStrExt;
#[cfg(worker_log_append_hia)]
use std::path::Path;
#[cfg(worker_log_append_hia)]
use trnm_worker_task_state_boundary::log_append::{self, Error, Event, Progress};

// Retain the original complete Rust functions as paired source oracles. These
// compile-time types never select a fallback or replay a failed append.
#[cfg(worker_log_append_hia)]
const _: fn(&Path, &crate::WorkerEvent) -> Result<()> = crate::append_event;
#[cfg(worker_log_append_hia)]
const _: fn(&Path, &crate::ProgressRecord) -> Result<()> = crate::append_progress;

#[cfg(worker_log_append_hia)]
fn original_error(error: Error) -> anyhow::Error {
    match error {
        Error::Allocation(errno) => anyhow!(
            "native Worker Log allocation failed: {}",
            std::io::Error::from_raw_os_error(errno)
        ),
        Error::InvalidResponse | Error::ClockIo(_) | Error::ClockInvalidTimestamp => {
            // The Log API has no clock operation. Its decoder cannot produce
            // either clock variant; refuse that impossible internal value.
            anyhow!("invalid native Worker Log response")
        }
        ordinary => super::native_ack_append::original_error(ordinary),
    }
}

#[cfg(worker_log_append_hia)]
pub(crate) fn append_event(path: &Path, record: &crate::WorkerEvent) -> Result<()> {
    log_append::append_event(
        path.as_os_str().as_bytes(),
        Event {
            ts_unix_ms: record.ts_unix_ms,
            run_id: &record.run_id,
            event_type: &record.event_type,
            task_id: record.task_id,
            status: &record.status,
            reason_code: &record.reason_code,
            commit_rc: record.commit_rc,
            reveal_rc: record.reveal_rc,
        },
    )
    .map_err(original_error)
}

#[cfg(worker_log_append_hia)]
pub(crate) fn append_progress(path: &Path, record: &crate::ProgressRecord) -> Result<()> {
    log_append::append_progress(
        path.as_os_str().as_bytes(),
        Progress {
            ts_unix_ms: record.ts_unix_ms,
            run_id: &record.run_id,
            task_id: record.task_id,
            state: &record.state,
            note: &record.note,
        },
    )
    .map_err(original_error)
}

#[cfg(all(test, worker_log_consumer_tests))]
mod consumer_tests {
    use anyhow::Result;
    use std::cell::Cell;
    use std::collections::HashSet;
    use std::fs;
    use std::os::unix::fs::PermissionsExt;
    use std::path::Path;

    const TIME: u128 = (1u128 << 96) + 7;
    const RUN: &str = "log-run\"\\\n汉\0";
    thread_local! { static CLOCK_CALLS: Cell<u64> = const { Cell::new(0) }; }

    fn now() -> u128 {
        CLOCK_CALLS.with(|calls| {
            calls.set(calls.get() + 1);
            TIME + u128::from(calls.get())
        })
    }

    fn submission() -> crate::SubmissionRecord {
        crate::SubmissionRecord {
            ts_unix_ms: 0,
            task_id: 42,
            worker: "worker".into(),
            nonce: Some(42),
            commit_hash: "commit".into(),
            result_hash: "result".into(),
            salt_hex: "private-fixture-salt".into(),
            commit_cmd: "display only".into(),
            reveal_cmd: "display only".into(),
        }
    }

    fn process(
        root: &Path,
        execute: bool,
        update: bool,
        acked: &mut HashSet<u64>,
    ) -> Result<super::super::FlushRecordOutcome> {
        CLOCK_CALLS.with(|calls| calls.set(0));
        super::super::process_submission_record(
            &submission(),
            &root.join("ingress.jsonl"),
            update,
            execute,
            root.join("adapter").to_str().unwrap(),
            0,
            0,
            1000,
            &root.join("ack.jsonl"),
            &root.join("events.jsonl"),
            &root.join("progress.jsonl"),
            RUN,
            now,
            acked,
        )
    }

    fn progress(timestamp: u128, state: &str, note: &str) -> crate::ProgressRecord {
        crate::ProgressRecord {
            ts_unix_ms: timestamp,
            run_id: RUN.into(),
            task_id: 42,
            state: state.into(),
            note: note.into(),
        }
    }

    fn original_progress_bytes(root: &Path, records: &[crate::ProgressRecord]) -> Vec<u8> {
        let oracle = root.join("original-progress.jsonl");
        for record in records {
            crate::append_progress(&oracle, record).unwrap();
        }
        fs::read(oracle).unwrap()
    }

    fn processing_note(root: &Path) -> String {
        format!(
            "adapter={} retries=0 backoff_ms=0",
            root.join("adapter").display()
        )
    }

    fn unlocked(root: &Path) {
        assert!(crate::try_acquire_task_lock(&root.join("ack.jsonl"), 42)
            .unwrap()
            .is_some());
    }

    fn observation(case: &str, root: &Path, count: u64, acked: &HashSet<u64>) {
        assert_eq!(CLOCK_CALLS.with(Cell::get), count);
        let bytes = |name| match fs::read(root.join(name)) {
            Ok(raw) => Some(
                String::from_utf8(raw)
                    .unwrap()
                    .replace(root.to_str().unwrap(), "$OWNED"),
            ),
            Err(error) if matches!(error.raw_os_error(), Some(2 | 21)) => None,
            Err(error) => panic!("unexpected owned observation read: {error}"),
        };
        let mut acknowledged: Vec<u64> = acked.iter().copied().collect();
        acknowledged.sort_unstable();
        println!(
            "TRNM_LOG_FLUSH_OBSERVATION {}",
            serde_json::json!({
                "case":case, "now_calls":count, "acked":acknowledged,
                "progress":bytes("progress.jsonl"), "event":bytes("events.jsonl"),
                "ingress":bytes("ingress.jsonl"), "commands":bytes("commands"),
                "ack_exists":root.join("ack.jsonl").exists(),
            })
        );
    }

    fn assert_io(actual: anyhow::Error, expected: anyhow::Error) {
        assert_eq!(format!("{actual:#}"), format!("{expected:#}"));
        let actual = actual.downcast::<std::io::Error>().unwrap();
        let expected = expected.downcast::<std::io::Error>().unwrap();
        assert_eq!(actual.raw_os_error(), expected.raw_os_error());
        assert_eq!(actual.kind(), expected.kind());
        assert_eq!(format!("{actual:?}"), format!("{expected:?}"));
    }

    fn assert_json(actual: &anyhow::Error, expected: &anyhow::Error) {
        assert_eq!(format!("{actual:#}"), format!("{expected:#}"));
        let actual = actual.downcast_ref::<serde_json::Error>().unwrap();
        let expected = expected.downcast_ref::<serde_json::Error>().unwrap();
        assert_eq!(actual.classify(), expected.classify());
        assert_eq!(
            (actual.line(), actual.column()),
            (expected.line(), expected.column())
        );
    }

    fn early_branch(error: bool) {
        for (index, note, state) in [
            (0, "already_acked_skip", "done"),
            (1, "dry_run_only", "pending"),
            (2, "concurrent_replay_skip", "pending"),
            (3, "already_acked_after_lock", "done"),
        ] {
            let directory = tempfile::tempdir_in("/tmp").unwrap();
            let root = directory.path();
            let ack = root.join("ack.jsonl");
            fs::write(root.join("ingress.jsonl"), b"must remain unread\n").unwrap();
            let mut acked = if index == 0 {
                HashSet::from([42])
            } else {
                HashSet::new()
            };
            let held =
                (index == 2).then(|| crate::try_acquire_task_lock(&ack, 42).unwrap().unwrap());
            if index == 3 {
                crate::append_ack(&ack, 42, "accepted", None, None, None, None).unwrap();
            }
            let prior_ack = fs::read(&ack).ok();
            if error {
                fs::create_dir(root.join("progress.jsonl")).unwrap();
            }
            let result = process(root, index != 1, true, &mut acked);
            let record = progress(TIME + 1, state, note);
            if error {
                let expected =
                    crate::append_progress(&root.join("progress.jsonl"), &record).unwrap_err();
                assert_io(result.unwrap_err(), expected);
            } else {
                assert!(matches!(
                    (index, result.unwrap()),
                    (1, super::super::FlushRecordOutcome::Processed)
                        | (0 | 2 | 3, super::super::FlushRecordOutcome::Skipped)
                ));
                assert_eq!(
                    fs::read(root.join("progress.jsonl")).unwrap(),
                    original_progress_bytes(root, &[record])
                );
            }
            assert_eq!(fs::read(&ack).ok(), prior_ack);
            assert_eq!(
                fs::read(root.join("ingress.jsonl")).unwrap(),
                b"must remain unread\n"
            );
            assert!(!root.join("events.jsonl").exists());
            assert!(!root.join("commands").exists());
            assert_eq!(acked.contains(&42), matches!(index, 0 | 3));
            if index < 2 {
                assert!(!crate::task_lock_path(&ack, 42).exists());
            } else {
                assert!(crate::task_lock_path(&ack, 42).exists());
            }
            if held.is_some() {
                assert!(crate::try_acquire_task_lock(&ack, 42).unwrap().is_none());
            }
            drop(held);
            if index >= 2 {
                unlocked(root);
            }
            observation(
                &format!("{note}-{}", if error { "error" } else { "success" }),
                root,
                1,
                &acked,
            );
        }
    }

    #[test]
    fn flush_all_early_progress_branches_match_original_bytes_and_clock_counts() {
        early_branch(false);
    }

    #[test]
    fn flush_all_early_progress_errors_preserve_original_effect_order() {
        early_branch(true);
    }

    #[test]
    fn flush_processing_error_prevents_command_ack_and_later_timestamps() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let root = directory.path();
        let path = root.join("progress.jsonl");
        fs::write(&path, b"x\n").unwrap();
        let mut acked = HashSet::new();
        let actual = process(root, true, false, &mut acked).unwrap_err();
        let expected = crate::append_progress(
            &path,
            &progress(TIME + 1, "processing", &processing_note(root)),
        )
        .unwrap_err();
        assert_json(&actual, &expected);
        assert_eq!(fs::read(path).unwrap(), b"x\n");
        assert!(!root.join("commands").exists());
        assert!(!root.join("ack.jsonl").exists());
        assert!(!root.join("events.jsonl").exists());
        assert!(acked.is_empty());
        unlocked(root);
        observation("processing-error", root, 1, &acked);
    }

    fn adapter(root: &Path, mode: &str) {
        let commit = if mode == "reject" {
            "exit 10"
        } else if mode == "nohash" {
            ":"
        } else {
            "printf 'tx_hash=0xc0ffee01\\n'"
        };
        let reveal = if mode == "nohash" {
            ":"
        } else if mode == "corrupt-progress" {
            "printf 'x\\n' > \"$root/progress.jsonl\"; printf 'tx_hash=0xdecaf001\\n'"
        } else {
            "printf 'tx_hash=0xdecaf001\\n'"
        };
        let text = format!("#!/bin/sh\nroot=${{0%/*}}\nprintf '%s\\n' \"$1\" >> \"$root/commands\"\ncase \"$1\" in\ncommit) {commit};;\nreveal) {reveal};;\n*) exit 2;;\nesac\n");
        fs::write(root.join("adapter"), text).unwrap();
        fs::set_permissions(root.join("adapter"), fs::Permissions::from_mode(0o700)).unwrap();
    }

    fn ingress(root: &Path) {
        let record = serde_json::json!({
            "request_id":"log-request", "task_id":42, "channel":"fixture", "user_id":"u",
            "session_id":"s", "text":"owned fixture", "idempotency_key":"once",
            "status":"COMMIT_QUEUED", "created_at_unix_ms":0,
        });
        fs::write(root.join("ingress.jsonl"), format!("{record}\n")).unwrap();
    }

    fn assert_ack(root: &Path, status: &str, reason: &str) {
        let rows: Vec<serde_json::Value> =
            crate::worker_journal::read(&root.join("ack.jsonl")).unwrap();
        assert_eq!(rows.len(), 1);
        assert_eq!(rows[0]["task_id"], 42);
        assert_eq!(rows[0]["status"], status);
        assert_eq!(rows[0]["reason_code"], reason);
        assert_eq!(rows[0]["run_id"], RUN);
        if status == "accepted" {
            assert_eq!(rows[0]["commit_tx_hash"], "c0ffee01");
            assert_eq!(rows[0]["reveal_tx_hash"], "decaf001");
        }
    }

    fn assert_ingress(root: &Path, status: &str, verifier: &str, reason: &str) {
        let rows = crate::load_ingress_snapshot(&root.join("ingress.jsonl")).unwrap();
        assert_eq!(rows.len(), 1);
        assert_eq!(rows[0].status, status);
        assert_eq!(rows[0].verifier_status.as_deref(), Some(verifier));
        assert_eq!(rows[0].resolution_code.as_deref(), Some(reason));
        if verifier == "accepted" {
            assert_eq!(rows[0].commit_tx_hash.as_deref(), Some("c0ffee01"));
            assert_eq!(rows[0].reveal_tx_hash.as_deref(), Some("decaf001"));
        }
    }

    fn assert_event(root: &Path, status: &str, reason: &str, rc: (i32, i32)) {
        let expected = root.join("original-event.jsonl");
        crate::append_event(
            &expected,
            &crate::WorkerEvent {
                ts_unix_ms: TIME + 2,
                run_id: RUN.into(),
                event_type: "ack_written".into(),
                task_id: 42,
                status: status.into(),
                reason_code: reason.into(),
                commit_rc: rc.0,
                reveal_rc: rc.1,
            },
        )
        .unwrap();
        assert_eq!(
            fs::read(root.join("events.jsonl")).unwrap(),
            fs::read(expected).unwrap()
        );
    }

    #[test]
    fn flush_terminal_states_write_event_final_progress_and_three_original_timestamps() {
        for (mode, status, state, reason, ingress_state, rc) in [
            (
                "ok",
                "accepted",
                "done",
                "idempotent_ok",
                "REVEAL_SUBMITTED",
                (0, 0),
            ),
            (
                "reject",
                "rejected",
                "rejected",
                "commit_rejected_skip_reveal",
                "REJECTED",
                (10, -1),
            ),
            (
                "nohash",
                "failed",
                "failed",
                "missing_tx_hash_receipt",
                "FAILED_SUBMISSION",
                (0, 0),
            ),
        ] {
            let directory = tempfile::tempdir_in("/tmp").unwrap();
            let root = directory.path();
            adapter(root, mode);
            ingress(root);
            let mut acked = HashSet::new();
            assert!(matches!(
                process(root, true, true, &mut acked).unwrap(),
                super::super::FlushRecordOutcome::Processed
            ));
            assert_ack(root, status, reason);
            assert_ingress(root, ingress_state, status, reason);
            assert_event(root, status, reason, rc);
            let expected = original_progress_bytes(
                root,
                &[
                    progress(TIME + 1, "processing", &processing_note(root)),
                    progress(TIME + 3, state, reason),
                ],
            );
            assert_eq!(fs::read(root.join("progress.jsonl")).unwrap(), expected);
            assert_eq!(
                fs::read(root.join("commands")).unwrap(),
                if mode == "reject" {
                    b"commit\n".as_slice()
                } else {
                    b"commit\nreveal\n"
                }
            );
            assert_eq!(acked.contains(&42), status == "accepted");
            unlocked(root);
            observation(&format!("terminal-{mode}"), root, 3, &acked);
        }
    }

    #[test]
    fn flush_ingress_failure_keeps_ack_and_prevents_event_and_final_progress() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let root = directory.path();
        adapter(root, "ok");
        fs::write(root.join("ingress.jsonl"), b"x\n").unwrap();
        let mut acked = HashSet::new();
        let error = process(root, true, true, &mut acked).unwrap_err();
        assert!(
            error.downcast_ref::<serde_json::Error>().is_some(),
            "{error:#}"
        );
        assert_ack(root, "accepted", "idempotent_ok");
        assert!(!root.join("events.jsonl").exists());
        assert_eq!(fs::read(root.join("ingress.jsonl")).unwrap(), b"x\n");
        assert_eq!(
            fs::read(root.join("progress.jsonl")).unwrap(),
            original_progress_bytes(
                root,
                &[progress(TIME + 1, "processing", &processing_note(root))]
            )
        );
        assert!(acked.is_empty());
        unlocked(root);
        observation("ingress-error", root, 1, &acked);
    }

    #[test]
    fn flush_event_failure_keeps_ack_and_ingress_before_final_progress() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let root = directory.path();
        adapter(root, "ok");
        ingress(root);
        fs::create_dir(root.join("events.jsonl")).unwrap();
        let mut acked = HashSet::new();
        let actual = process(root, true, true, &mut acked).unwrap_err();
        assert!(
            actual.downcast_ref::<std::io::Error>().is_some(),
            "{actual:#}"
        );
        assert_eq!(
            actual
                .downcast_ref::<std::io::Error>()
                .unwrap()
                .raw_os_error(),
            Some(21)
        );
        assert_ack(root, "accepted", "idempotent_ok");
        assert_ingress(root, "REVEAL_SUBMITTED", "accepted", "idempotent_ok");
        assert_eq!(
            fs::read(root.join("progress.jsonl")).unwrap(),
            original_progress_bytes(
                root,
                &[progress(TIME + 1, "processing", &processing_note(root))]
            )
        );
        assert!(acked.is_empty());
        unlocked(root);
        observation("event-error", root, 2, &acked);
    }

    #[test]
    fn flush_final_progress_failure_keeps_ack_ingress_event_and_three_calls() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let root = directory.path();
        adapter(root, "corrupt-progress");
        ingress(root);
        let mut acked = HashSet::new();
        let actual = process(root, true, true, &mut acked).unwrap_err();
        assert!(
            actual.downcast_ref::<serde_json::Error>().is_some(),
            "{actual:#}"
        );
        let expected = crate::append_progress(
            &root.join("progress.jsonl"),
            &progress(TIME + 3, "done", "idempotent_ok"),
        )
        .unwrap_err();
        assert_json(&actual, &expected);
        assert_ack(root, "accepted", "idempotent_ok");
        assert_ingress(root, "REVEAL_SUBMITTED", "accepted", "idempotent_ok");
        assert_event(root, "accepted", "idempotent_ok", (0, 0));
        assert_eq!(fs::read(root.join("progress.jsonl")).unwrap(), b"x\n");
        assert!(acked.is_empty());
        unlocked(root);
        observation("final-progress-error", root, 3, &acked);
    }
}
