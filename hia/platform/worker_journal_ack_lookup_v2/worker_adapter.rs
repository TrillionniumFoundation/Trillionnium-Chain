//! Ordinary Worker accepted-set and fresh membership adapters.
//!
//! Native code performs the full typed read and accepted projection. HashSet
//! conversion preserves the original Rust interface, not its randomized order.
//! JSON and UTF-8 errors are the concrete original types from the sealed bytes
//! of the actual failed native read. Neither path retries filesystem access.

use anyhow::{anyhow, Result};
use std::collections::HashSet;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use trnm_worker_private_submission_v6::ack_lookup_boundary::{self as lookup, Error, Outcome};

fn same_read_utf8_error(failure: &lookup::Rejected) -> Result<std::str::Utf8Error> {
    let Error::Utf8 {
        valid_up_to,
        error_len,
    } = failure.error()
    else {
        return Err(anyhow!("native lookup did not return a UTF-8 rejection"));
    };
    match std::str::from_utf8(failure.bytes()?) {
        Err(error) if error.valid_up_to() == valid_up_to && error.error_len() == error_len => {
            Ok(error)
        }
        _ => Err(anyhow!(
            "native lookup UTF-8 diagnostic differs from its actual failed bytes"
        )),
    }
}

fn reason_matches(reason: u32, error: &serde_json::Error) -> bool {
    let rendered = error.to_string();
    let suffix = format!(" at line {} column {}", error.line(), error.column());
    let Some(message) = rendered.strip_suffix(&suffix) else {
        return false;
    };
    let fixed = match reason {
        1 => "EOF while parsing a list",
        2 => "EOF while parsing an object",
        3 => "EOF while parsing a string",
        4 => "EOF while parsing a value",
        5 => "expected `:`",
        6 => "expected `,` or `]`",
        7 => "expected `,` or `}`",
        8 => "expected ident",
        9 => "expected value",
        10 => "invalid escape",
        11 => "invalid number",
        12 => "number out of range",
        13 => "invalid unicode code point",
        14 => "control character (\\u0000-\\u001F) found while parsing a string",
        15 => "key must be a string",
        16 => "lone leading surrogate in hex escape",
        17 => "trailing comma",
        18 => "trailing characters",
        19 => "unexpected end of hex escape",
        40 => return message.starts_with("missing field `") && message.ends_with('`'),
        41 => return message.starts_with("duplicate field `") && message.ends_with('`'),
        42 => {
            return message.starts_with("invalid length ")
                && message.ends_with("expected struct AckRecord with 7 elements")
        }
        43 => {
            return message.starts_with("invalid type: ")
                && message.ends_with("expected struct AckRecord")
        }
        44 => return message.starts_with("invalid type: ") && message.ends_with("expected u64"),
        45 => return message.starts_with("invalid value: ") && message.ends_with("expected u64"),
        46 => {
            return message.starts_with("invalid type: ") && message.ends_with("expected a string")
        }
        _ => return false,
    };
    message == fixed
}

fn same_read_json_error(failure: &lookup::Rejected) -> Result<serde_json::Error> {
    let Error::Json(expected) = failure.error() else {
        return Err(anyhow!(
            "native lookup did not return a typed JSON rejection"
        ));
    };
    let line = std::str::from_utf8(failure.bytes()?)?;
    let error = serde_json::from_str::<crate::AckRecord>(line)
        .err()
        .ok_or_else(|| anyhow!("native lookup typed failure accepted its own failed row"))?;
    let category_equal = matches!(
        (error.classify(), expected.category),
        (
            serde_json::error::Category::Syntax,
            lookup::JsonCategory::Syntax
        ) | (
            serde_json::error::Category::Data,
            lookup::JsonCategory::Data
        ) | (serde_json::error::Category::Eof, lookup::JsonCategory::Eof)
    );
    if error.line() as u64 == expected.line
        && error.column() as u64 == expected.column
        && category_equal
        && reason_matches(expected.reason, &error)
    {
        Ok(error)
    } else {
        Err(anyhow!(
            "native lookup typed diagnostic differs from its actual failed row"
        ))
    }
}

fn original_error(failure: lookup::Rejected) -> anyhow::Error {
    match failure.error() {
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
            // Pinned Rust rejects this fixed NUL before entering the filesystem
            // closure. The failed journal pathname is never used as a witness.
            std::fs::metadata("\0")
                .expect_err("a fixed NUL cannot name a file")
                .into()
        }
        Error::Journal(8) => anyhow!("worker journal byte capacity"),
        Error::Journal(9) => anyhow!("incomplete worker journal record"),
        Error::Journal(10) => anyhow!("worker journal record capacity"),
        Error::Utf8 { .. } => match same_read_utf8_error(&failure) {
            Ok(error) => error.into(),
            Err(reason) => anyhow!("invalid native Worker Ack lookup UTF-8 diagnostic: {reason}"),
        },
        Error::Json(_) => match same_read_json_error(&failure) {
            Ok(error) => anyhow::Error::new(error).context("invalid worker journal record"),
            Err(reason) => anyhow!("invalid native Worker Ack lookup typed diagnostic: {reason}"),
        },
        Error::Native(status) => {
            anyhow!("native Worker Ack lookup resource/protocol status {status:#x}")
        }
        Error::Journal(_) => anyhow!("invalid native Worker Ack lookup journal status"),
    }
}

pub(crate) fn load_acked(path: &Path) -> Result<HashSet<u64>> {
    match lookup::load(path.as_os_str().as_bytes())? {
        Outcome::Returned(mut owner) => {
            let ids = owner.view()?.ids().collect();
            owner.release()?;
            Ok(ids)
        }
        Outcome::Rejected(failure) => Err(original_error(failure)),
    }
}

pub(crate) fn is_task_acked(path: &Path, task: u64) -> Result<bool> {
    match lookup::is_task_acked(path.as_os_str().as_bytes(), task)? {
        Outcome::Returned(present) => Ok(present),
        Outcome::Rejected(failure) => Err(original_error(failure)),
    }
}

#[cfg(test)]
mod authentic_tests {
    use super::*;
    use std::fs;
    use std::os::unix::fs::PermissionsExt;

    fn write_rows(path: &Path, rows: &[(u64, &str)]) {
        let mut bytes = Vec::new();
        for &(task_id, status) in rows {
            let record = crate::AckRecord {
                ts_unix_ms: u128::MAX,
                task_id,
                status: status.to_owned(),
                commit_tx_hash: None,
                reveal_tx_hash: None,
                reason_code: None,
                run_id: None,
            };
            bytes.extend(serde_json::to_vec(&record).unwrap());
            bytes.push(b'\n');
        }
        fs::write(path, bytes).unwrap();
        fs::set_permissions(path, fs::Permissions::from_mode(0o600)).unwrap();
    }

    fn assert_same_error(original: &anyhow::Error, native: &anyhow::Error) {
        assert_eq!(format!("{native:#}"), format!("{original:#}"));
        let original_chain: Vec<_> = original.chain().map(ToString::to_string).collect();
        let native_chain: Vec<_> = native.chain().map(ToString::to_string).collect();
        assert_eq!(native_chain, original_chain);
        if let Some(original) = original.downcast_ref::<serde_json::Error>() {
            let native = native.downcast_ref::<serde_json::Error>().unwrap();
            assert_eq!(
                (native.line(), native.column(), native.classify()),
                (original.line(), original.column(), original.classify())
            );
            assert_eq!(format!("{native:?}"), format!("{original:?}"));
        } else if let Some(original) = original.downcast_ref::<std::str::Utf8Error>() {
            assert_eq!(
                native.downcast_ref::<std::str::Utf8Error>().unwrap(),
                original
            );
        } else if let Some(original) = original.downcast_ref::<std::io::Error>() {
            let native = native.downcast_ref::<std::io::Error>().unwrap();
            assert_eq!(
                (native.kind(), native.raw_os_error()),
                (original.kind(), original.raw_os_error())
            );
            assert_eq!(format!("{native:?}"), format!("{original:?}"));
        }
    }

    #[test]
    fn accepted_projection_preserves_exact_status_and_unsigned_ids() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("ack.jsonl");
        write_rows(
            &path,
            &[
                (u64::MAX, "accepted"),
                (0, "accepted"),
                (1 << 63, "accepted"),
                (3, "Accepted"),
                (4, "accepted "),
                (7, "rejected"),
                (u64::MAX, "rejected"),
                (0, "accepted"),
            ],
        );
        assert_eq!(
            load_acked(&path).unwrap(),
            crate::load_acked_original(&path).unwrap()
        );
        assert_eq!(
            load_acked(&path).unwrap(),
            HashSet::from([0, 1 << 63, u64::MAX])
        );
        let Outcome::Returned(mut owner) = lookup::load(path.as_os_str().as_bytes()).unwrap()
        else {
            panic!("valid typed journal was rejected");
        };
        let context = owner.view().unwrap().context();
        assert_eq!(
            (
                context.input_records,
                context.accepted_occurrences,
                context.unique_ids
            ),
            (8, 4, 3)
        );
        assert_eq!(
            owner.view().unwrap().ids().collect::<Vec<_>>(),
            vec![0, 1 << 63, u64::MAX]
        );
        for id in [0, 3, 4, 7, 1 << 63, u64::MAX] {
            let original = crate::is_task_acked_original(&path, id).unwrap();
            assert_eq!(owner.contains(id).unwrap(), original);
            assert_eq!(is_task_acked(&path, id).unwrap(), original);
        }
        owner.release().unwrap();
        assert!(matches!(owner.view(), Err(lookup::BoundaryError::Released)));
        assert_eq!(owner.release(), Err(lookup::BoundaryError::Released));
    }

    #[test]
    fn direct_membership_rereads_and_rejects_late_malformed_records() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("ack.jsonl");
        write_rows(&path, &[(42, "rejected")]);
        assert!(!is_task_acked(&path, 42).unwrap());
        write_rows(&path, &[(42, "accepted"), (42, "rejected")]);
        assert!(is_task_acked(&path, 42).unwrap());
        let mut bytes = fs::read(&path).unwrap();
        bytes.extend_from_slice(
            b"{\"ts_unix_ms\":1,\"task_id\":\"not-u64\",\"status\":\"rejected\"}\n",
        );
        fs::write(&path, bytes).unwrap();
        assert_same_error(
            &crate::is_task_acked_original(&path, 42).unwrap_err(),
            &is_task_acked(&path, 42).unwrap_err(),
        );
        assert_same_error(
            &crate::load_acked_original(&path).unwrap_err(),
            &load_acked(&path).unwrap_err(),
        );
    }

    #[test]
    fn same_read_typed_errors_survive_unlinked_original_path() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("ack.jsonl");
        let rows = [
            "  {\"ts_unix_ms\":1,\"task_id\":\"☃\",\"status\":\"accepted\"}  ",
            "{\"ts_unix_ms\":1,\"task_id\":1}",
            "{\"ts_unix_ms\":1,\"task_id\":1,\"task_id\":2,\"status\":\"accepted\"}",
            "{\"ts_unix_ms\":1,\"task_id\":-1,\"status\":\"accepted\"}",
            "{\"ts_unix_ms\":1,\"task_id\":1,\"status\":17}",
            "[1]",
            "null",
            "{\"ts_unix_ms\":1,",
        ];
        for row in rows {
            let bytes = format!(" \r\n{row}\r\n");
            fs::write(&path, bytes.as_bytes()).unwrap();
            fs::set_permissions(&path, fs::Permissions::from_mode(0o600)).unwrap();
            let original = crate::load_acked_original(&path).unwrap_err();
            let Outcome::Rejected(failure) = lookup::load(path.as_os_str().as_bytes()).unwrap()
            else {
                panic!("malformed typed row was accepted");
            };
            assert_eq!(failure.bytes().unwrap(), row.as_bytes());
            assert_eq!(failure.context().unwrap().words()[9], 2);
            assert_eq!(failure.context().unwrap().raw_bytes(), bytes.len() as u64);
            fs::remove_file(&path).unwrap();
            assert_eq!(failure.bytes().unwrap(), row.as_bytes());
            assert_same_error(&original, &original_error(failure));
        }
    }

    #[test]
    fn same_read_utf8_error_survives_replaced_original_path() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("ack.jsonl");
        let replacement = directory.path().join("replacement.jsonl");
        let bytes = b"{}\n \xf0\x9f\n";
        fs::write(&path, bytes).unwrap();
        fs::set_permissions(&path, fs::Permissions::from_mode(0o600)).unwrap();
        let original = crate::load_acked_original(&path).unwrap_err();
        let Outcome::Rejected(failure) =
            lookup::is_task_acked(path.as_os_str().as_bytes(), 42).unwrap()
        else {
            panic!("invalid UTF-8 was accepted");
        };
        assert_eq!(failure.bytes().unwrap(), bytes);
        write_rows(&replacement, &[(42, "accepted")]);
        fs::rename(&replacement, &path).unwrap();
        assert!(is_task_acked(&path, 42).unwrap());
        assert_eq!(failure.bytes().unwrap(), bytes);
        assert_same_error(&original, &original_error(failure));
    }

    #[test]
    fn interleaved_set_and_failure_owners_keep_independent_views() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let valid = directory.path().join("valid.jsonl");
        let malformed = directory.path().join("malformed.jsonl");
        let invalid_utf8 = directory.path().join("utf8.jsonl");
        write_rows(&valid, &[(99, "accepted")]);
        let Outcome::Returned(mut set) = lookup::load(valid.as_os_str().as_bytes()).unwrap() else {
            panic!("valid set was rejected");
        };
        fs::write(&malformed, b"{}\n").unwrap();
        fs::set_permissions(&malformed, fs::Permissions::from_mode(0o600)).unwrap();
        let Outcome::Rejected(mut json) = lookup::load(malformed.as_os_str().as_bytes()).unwrap()
        else {
            panic!("missing required fields were accepted");
        };
        fs::write(&invalid_utf8, b"\xff\n").unwrap();
        fs::set_permissions(&invalid_utf8, fs::Permissions::from_mode(0o600)).unwrap();
        let Outcome::Rejected(mut utf8) =
            lookup::load(invalid_utf8.as_os_str().as_bytes()).unwrap()
        else {
            panic!("invalid UTF-8 was accepted");
        };
        fs::remove_file(&valid).unwrap();
        fs::remove_file(&malformed).unwrap();
        fs::remove_file(&invalid_utf8).unwrap();
        assert_eq!(json.bytes().unwrap(), b"{}");
        assert_eq!(utf8.bytes().unwrap(), b"\xff\n");
        assert!(set.contains(99).unwrap());
        json.release().unwrap();
        assert_eq!(json.bytes(), Err(lookup::BoundaryError::Released));
        assert_eq!(utf8.bytes().unwrap(), b"\xff\n");
        set.release().unwrap();
        assert_eq!(utf8.bytes().unwrap(), b"\xff\n");
        utf8.release().unwrap();
        assert_eq!(utf8.context(), Err(lookup::BoundaryError::Released));
    }

    #[test]
    fn ordinary_reader_errors_preserve_original_types_and_context() {
        let nul = Path::new("\0");
        assert_same_error(
            &crate::load_acked_original(nul).unwrap_err(),
            &load_acked(nul).unwrap_err(),
        );
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("ack.jsonl");
        for bytes in [b"{}".as_slice(), b"{}\n", b"\xff\n"] {
            fs::write(&path, bytes).unwrap();
            fs::set_permissions(&path, fs::Permissions::from_mode(0o600)).unwrap();
            assert_same_error(
                &crate::load_acked_original(&path).unwrap_err(),
                &load_acked(&path).unwrap_err(),
            );
            assert_same_error(
                &crate::is_task_acked_original(&path, 1).unwrap_err(),
                &is_task_acked(&path, 1).unwrap_err(),
            );
        }
        write_rows(&path, &[(1, "accepted")]);
        fs::set_permissions(&path, fs::Permissions::from_mode(0o666)).unwrap();
        assert_same_error(
            &crate::load_acked_original(&path).unwrap_err(),
            &load_acked(&path).unwrap_err(),
        );
        let missing = directory.path().join("missing.jsonl");
        assert_eq!(
            load_acked(&missing).unwrap(),
            crate::load_acked_original(&missing).unwrap()
        );
    }

    #[test]
    fn concurrent_load_and_direct_queries_share_lookup_image_gate() {
        std::thread::scope(|scope| {
            let handles: Vec<_> = (0..4u64)
                .map(|index| {
                    scope.spawn(move || {
                        let directory = tempfile::tempdir_in("/tmp").unwrap();
                        let path = directory.path().join("ack.jsonl");
                        let id = u64::MAX - index;
                        write_rows(&path, &[(id, "accepted"), (index, "rejected")]);
                        for _ in 0..12 {
                            assert_eq!(load_acked(&path).unwrap(), HashSet::from([id]));
                            assert!(is_task_acked(&path, id).unwrap());
                            assert!(!is_task_acked(&path, index).unwrap());
                        }
                    })
                })
                .collect();
            for handle in handles {
                handle.join().unwrap();
            }
        });
    }

    #[test]
    fn actual_flush_lock_after_query_observes_new_accepted_ack() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let root = directory.path();
        let ack = root.join("ack.jsonl");
        write_rows(&ack, &[]);
        let mut initial = load_acked(&ack).unwrap();
        assert!(initial.is_empty());
        // Another completed append occurs after the initial load. The actual
        // flush consumer must acquire its task lock and then perform a new read.
        crate::append_ack(&ack, 42, "accepted", None, None, None, None).unwrap();
        let record = crate::SubmissionRecord {
            ts_unix_ms: 1,
            task_id: 42,
            worker: "worker".into(),
            nonce: Some(42),
            commit_hash: "commit".into(),
            result_hash: "result".into(),
            salt_hex: "salt".into(),
            commit_cmd: "display only".into(),
            reveal_cmd: "display only".into(),
        };
        let outcome = crate::flush_submission::process_submission_record(
            &record,
            &root.join("ingress.jsonl"),
            false,
            true,
            "/a-not-invoked-adapter",
            0,
            0,
            1000,
            &ack,
            &root.join("events.jsonl"),
            &root.join("progress.jsonl"),
            "native-ack-lookup",
            || 7,
            &mut initial,
        )
        .unwrap();
        assert!(matches!(
            outcome,
            crate::flush_submission::FlushRecordOutcome::Skipped
        ));
        assert_eq!(initial, HashSet::from([42]));
        assert!(crate::try_acquire_task_lock(&ack, 42).unwrap().is_some());
    }
}
