//! Complete native Ack records at the original ordinary Worker interface.
//! The parent adapter's exact same-read error conversion remains unchanged.

use super::original_error;
use anyhow::Result;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use trnm_worker_private_submission_v6::ack_lookup_boundary::{records, Outcome};

pub(crate) fn load_ack_records(path: &Path) -> Result<Vec<crate::AckRecord>> {
    match records::load(path.as_os_str().as_bytes())? {
        Outcome::Returned(mut owner) => {
            let view = owner.view()?;
            let mut result = Vec::with_capacity(view.len());
            for index in 0..view.len() {
                let row = view.record(index)?;
                result.push(crate::AckRecord {
                    ts_unix_ms: row.ts_unix_ms,
                    task_id: row.task_id,
                    status: row.status.to_owned(),
                    commit_tx_hash: row.commit_tx_hash.map(str::to_owned),
                    reveal_tx_hash: row.reveal_tx_hash.map(str::to_owned),
                    reason_code: row.reason_code.map(str::to_owned),
                    run_id: row.run_id.map(str::to_owned),
                });
            }
            owner.release()?;
            Ok(result)
        }
        Outcome::Rejected(failure) => Err(original_error(failure)),
    }
}

#[cfg(test)]
mod authentic_tests {
    use super::*;
    use std::fs;
    use std::os::unix::fs::PermissionsExt;

    fn write_bytes(path: &Path, bytes: &[u8]) {
        fs::write(path, bytes).unwrap();
        fs::set_permissions(path, fs::Permissions::from_mode(0o600)).unwrap();
    }

    fn row(task: u64, status: &str) -> crate::AckRecord {
        crate::AckRecord {
            ts_unix_ms: u128::MAX,
            task_id: task,
            status: status.to_owned(),
            commit_tx_hash: None,
            reveal_tx_hash: None,
            reason_code: None,
            run_id: None,
        }
    }

    fn write_rows(path: &Path, rows: &[crate::AckRecord]) {
        let mut raw = Vec::new();
        for record in rows {
            raw.extend(serde_json::to_vec(record).unwrap());
            raw.push(b'\n');
        }
        write_bytes(path, &raw);
    }

    fn compare_rows(original: &[crate::AckRecord], actual: &[crate::AckRecord]) {
        assert_eq!(actual.len(), original.len());
        for (expected, actual) in original.iter().zip(actual) {
            assert_eq!(actual.ts_unix_ms, expected.ts_unix_ms);
            assert_eq!(actual.task_id, expected.task_id);
            assert_eq!(actual.status, expected.status);
            assert_eq!(actual.commit_tx_hash, expected.commit_tx_hash);
            assert_eq!(actual.reveal_tx_hash, expected.reveal_tx_hash);
            assert_eq!(actual.reason_code, expected.reason_code);
            assert_eq!(actual.run_id, expected.run_id);
        }
    }

    fn compare(path: &Path) {
        compare_rows(
            &crate::load_ack_records_original(path).unwrap(),
            &load_ack_records(path).unwrap(),
        );
    }

    fn same_error(original: &anyhow::Error, actual: &anyhow::Error) {
        assert_eq!(format!("{actual:#}"), format!("{original:#}"));
        assert_eq!(
            actual.chain().map(ToString::to_string).collect::<Vec<_>>(),
            original
                .chain()
                .map(ToString::to_string)
                .collect::<Vec<_>>()
        );
        if let Some(expected) = original.downcast_ref::<serde_json::Error>() {
            let actual = actual.downcast_ref::<serde_json::Error>().unwrap();
            assert_eq!(
                (actual.line(), actual.column(), actual.classify()),
                (expected.line(), expected.column(), expected.classify())
            );
            assert_eq!(format!("{actual:?}"), format!("{expected:?}"));
        } else if let Some(expected) = original.downcast_ref::<std::str::Utf8Error>() {
            assert_eq!(
                actual.downcast_ref::<std::str::Utf8Error>().unwrap(),
                expected
            );
        } else if let Some(expected) = original.downcast_ref::<std::io::Error>() {
            let actual = actual.downcast_ref::<std::io::Error>().unwrap();
            assert_eq!(
                (actual.kind(), actual.raw_os_error()),
                (expected.kind(), expected.raw_os_error())
            );
        }
    }

    #[test]
    fn complete_fields_options_and_original_record_order_match() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("fields.jsonl");
        let rows: Vec<_> = (0u64..16)
            .map(|mask| {
                let mut record = row(
                    u64::MAX - mask,
                    if mask % 2 == 0 { "accepted" } else { "Failed" },
                );
                record.ts_unix_ms = u128::MAX - u128::from(mask);
                record.commit_tx_hash = (mask & 1 != 0).then(String::new);
                record.reveal_tx_hash = (mask & 2 != 0).then(|| "λ🪐\0\t".to_owned());
                record.reason_code = (mask & 4 != 0).then(|| " duplicate ".to_owned());
                record.run_id = (mask & 8 != 0).then(|| "run\nnext".to_owned());
                record
            })
            .collect();
        write_rows(&path, &rows);
        compare(&path);
        compare_rows(&rows, &crate::load_ack_records(&path).unwrap());
    }

    #[test]
    fn original_sequence_unknown_and_line_domains_have_no_fixture_caps() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("domains.jsonl");
        let long = "λ".repeat(8193);
        let mut raw = format!(
            "\u{2003}\r\n[{},18446744073709551615,\"sequence\",null,\"\",null,\"run\"]\r\n",
            u128::MAX
        )
        .into_bytes();
        raw.extend(
            format!(
                "{{\"status\":{},\"task_id\":0,\"ts_unix_ms\":1,\"extra\":{}0{}}}\n",
                serde_json::to_string(&long).unwrap(),
                "[".repeat(300),
                "]".repeat(300)
            )
            .as_bytes(),
        );
        write_bytes(&path, &raw);
        compare(&path);
        for raw in [b"".as_slice(), " \t\r\n\u{2003}\n".as_bytes()] {
            write_bytes(&path, raw);
            compare(&path);
            assert!(load_ack_records(&path).unwrap().is_empty());
        }
        compare(&directory.path().join("missing.jsonl"));
    }

    #[test]
    fn full_original_limits_allow_a_decoded_view_larger_than_raw_limit() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("capacity.jsonl");
        let mut record = row(42, &"x".repeat(480));
        record.ts_unix_ms = 1;
        let mut line = serde_json::to_vec(&record).unwrap();
        line.push(b'\n');
        let raw = line.repeat(100_000);
        assert!(raw.len() <= 64 * 1024 * 1024);
        write_bytes(&path, &raw);
        let Outcome::Returned(mut owner) = records::load(path.as_os_str().as_bytes()).unwrap()
        else {
            panic!("complete native capacity read was refused");
        };
        let view = owner.view().unwrap();
        assert_eq!(view.len(), 100_000);
        assert!(view.encoded_bytes() > 64 * 1024 * 1024);
        assert_eq!(view.record(99_999).unwrap().status, record.status);
        owner.release().unwrap();
        compare(&path);
        let mut excess = raw;
        excess.extend_from_slice(&line);
        write_bytes(&path, &excess);
        same_error(
            &crate::load_ack_records_original(&path).unwrap_err(),
            &load_ack_records(&path).unwrap_err(),
        );
        drop(excess);
        let mut exact = vec![b' '; 64 * 1024 * 1024 - line.len()];
        exact.extend_from_slice(&line);
        write_bytes(&path, &exact);
        compare(&path);
        exact.push(b'\n');
        write_bytes(&path, &exact);
        same_error(
            &crate::load_ack_records_original(&path).unwrap_err(),
            &load_ack_records(&path).unwrap_err(),
        );
    }

    #[test]
    fn late_typed_failure_precedes_complete_persisted_hash_resolution() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("late.jsonl");
        let mut complete = row(42, "failed");
        complete.commit_tx_hash = Some("commit-opaque".to_owned());
        complete.reveal_tx_hash = Some("reveal-opaque".to_owned());
        let mut raw = serde_json::to_vec(&complete).unwrap();
        raw.extend_from_slice(b"\n  {\"task_id\":1}\r\n");
        write_bytes(&path, &raw);
        same_error(
            &crate::load_ack_records_original(&path).unwrap_err(),
            &load_ack_records(&path).unwrap_err(),
        );
        same_error(
            &crate::persisted_ack_hashes_for_task_original(&path, 42).unwrap_err(),
            &crate::persisted_ack_hashes_for_task(&path, 42).unwrap_err(),
        );
    }

    #[test]
    fn actual_failed_read_errors_survive_path_change_and_owner_release() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("failure.jsonl");
        for raw in [b"  {\"task_id\":1}\r\n".as_slice(), b"\xff\n".as_slice()] {
            write_bytes(&path, raw);
            let original = crate::load_ack_records_original(&path).unwrap_err();
            let Outcome::Rejected(failure) = records::load(path.as_os_str().as_bytes()).unwrap()
            else {
                panic!("invalid original row was accepted");
            };
            fs::remove_file(&path).unwrap();
            write_rows(&path, &[row(9, "accepted")]);
            let actual = original_error(failure);
            same_error(&original, &actual);
            assert_eq!(load_ack_records(&path).unwrap()[0].task_id, 9);
            same_error(&original, &actual);
        }
    }

    #[test]
    fn record_set_and_failure_owners_keep_independent_lifetimes() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("owners.jsonl");
        write_rows(&path, &[row(7, "accepted"), row(1, "rejected")]);
        let Outcome::Returned(mut records_owner) =
            records::load(path.as_os_str().as_bytes()).unwrap()
        else {
            panic!("valid records refused");
        };
        let Outcome::Returned(mut set) =
            super::super::lookup::load(path.as_os_str().as_bytes()).unwrap()
        else {
            panic!("valid set refused");
        };
        write_bytes(&path, b"{\n");
        let Outcome::Rejected(mut failure) = records::load(path.as_os_str().as_bytes()).unwrap()
        else {
            panic!("invalid row accepted");
        };
        fs::remove_file(&path).unwrap();
        assert_eq!(records_owner.view().unwrap().record(0).unwrap().task_id, 7);
        assert_eq!(
            records_owner.view().unwrap().record(1).unwrap().status,
            "rejected"
        );
        assert_eq!(set.view().unwrap().ids().collect::<Vec<_>>(), vec![7]);
        assert_eq!(failure.bytes().unwrap(), b"{");
        records_owner.release().unwrap();
        assert!(matches!(
            records_owner.view(),
            Err(super::super::lookup::BoundaryError::Released)
        ));
        assert!(set.contains(7).unwrap());
        set.release().unwrap();
        assert_eq!(failure.bytes().unwrap(), b"{");
        failure.release().unwrap();
    }

    #[test]
    fn persisted_reverse_resolution_matches_the_independent_original() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("persisted.jsonl");
        let mut old = row(42, "accepted");
        old.commit_tx_hash = Some("old-commit".to_owned());
        old.reveal_tx_hash = Some("old-reveal".to_owned());
        let mut ignored = row(999, "accepted");
        ignored.commit_tx_hash = Some("different-task".to_owned());
        let mut next = row(42, "rejected");
        next.commit_tx_hash = Some(format!(" \u{feff}{} \t", "opaque-λ".repeat(2000)));
        next.reveal_tx_hash = Some(" \u{200b}\t ".to_owned());
        let mut last = row(42, "pending");
        last.reveal_tx_hash = Some(" \\\"new-opaque-reveal\\\" ".to_owned());
        write_rows(&path, &[old, ignored, next, last]);
        for task in [42, 999, 0, u64::MAX] {
            let expected = crate::persisted_ack_hashes_for_task_original(&path, task).unwrap();
            let actual = crate::persisted_ack_hashes_for_task(&path, task).unwrap();
            assert_eq!(actual.commit_tx_hash, expected.commit_tx_hash);
            assert_eq!(actual.reveal_tx_hash, expected.reveal_tx_hash);
        }
        let expected = crate::persisted_ack_hashes_for_task(&path, 42).unwrap();
        assert!(expected.commit_tx_hash.unwrap().len() > 8192);
        assert_eq!(
            expected.reveal_tx_hash.as_deref(),
            Some("new-opaque-reveal")
        );
    }

    #[test]
    fn concurrent_complete_reads_share_the_existing_lookup_image_gate() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("concurrent.jsonl");
        write_rows(&path, &[row(u64::MAX, "accepted"), row(0, "rejected")]);
        std::thread::scope(|scope| {
            for _ in 0..4 {
                let path = &path;
                scope.spawn(move || {
                    for _ in 0..4 {
                        compare(path);
                        assert!(super::super::is_task_acked(path, u64::MAX).unwrap());
                        assert!(!super::super::is_task_acked(path, 0).unwrap());
                        assert_eq!(super::super::load_acked(path).unwrap().len(), 1);
                    }
                });
            }
        });
    }
}
