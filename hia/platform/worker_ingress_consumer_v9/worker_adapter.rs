//! Persisted values are resolved by HIA while one complete typed owner is live.
//! The parent adapter retains its exact same-read error conversion.

use super::original_error;
use anyhow::Result;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use trnm_worker_private_submission_v6::ack_lookup_boundary::{persisted, records, Outcome};

pub(crate) fn persisted_ack_hashes_for_task(
    path: &Path,
    task_id: u64,
) -> Result<crate::PersistedAckHashes> {
    match records::load(path.as_os_str().as_bytes())? {
        Outcome::Returned(mut owner) => {
            let view = owner.view()?;
            let hashes = persisted::for_task(&view, task_id)?;
            owner.release()?;
            Ok(crate::PersistedAckHashes {
                commit_tx_hash: hashes.commit_tx_hash,
                reveal_tx_hash: hashes.reveal_tx_hash,
            })
        }
        Outcome::Rejected(failure) => Err(original_error(failure)),
    }
}

#[cfg(test)]
mod authentic_tests {
    use super::*;
    use std::fs;
    use std::os::unix::fs::PermissionsExt;

    fn row(
        task: u64,
        status: &str,
        commit: Option<&str>,
        reveal: Option<&str>,
    ) -> crate::AckRecord {
        crate::AckRecord {
            ts_unix_ms: u128::MAX,
            task_id: task,
            status: status.to_owned(),
            commit_tx_hash: commit.map(str::to_owned),
            reveal_tx_hash: reveal.map(str::to_owned),
            reason_code: None,
            run_id: Some("run-雪".to_owned()),
        }
    }

    fn write_rows(path: &Path, rows: &[crate::AckRecord]) {
        let mut raw = Vec::new();
        for record in rows {
            raw.extend(serde_json::to_vec(record).unwrap());
            raw.push(b'\n');
        }
        fs::write(path, raw).unwrap();
        fs::set_permissions(path, fs::Permissions::from_mode(0o600)).unwrap();
    }

    fn compare(path: &Path, queries: &[u64]) {
        for task in queries {
            let expected = crate::persisted_ack_hashes_for_task_original(path, *task).unwrap();
            let actual = crate::persisted_ack_hashes_for_task(path, *task).unwrap();
            assert_eq!(actual.commit_tx_hash, expected.commit_tx_hash);
            assert_eq!(actual.reveal_tx_hash, expected.reveal_tx_hash);
        }
    }

    #[test]
    fn reverse_independent_slots_match_the_original_resolver() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("reverse.jsonl");
        write_rows(
            &path,
            &[
                row(7, "accepted", Some("11111111"), Some("22222222")),
                row(u64::MAX, "rejected", Some("opaque-λ"), None),
                row(9, "accepted", Some("33333333"), Some("44444444")),
                row(7, "pending", Some("ABCD1234"), None),
                row(7, "rejected", None, Some("0XABCDEF12")),
                row(7, "", Some(" \u{200b}\t "), Some("")),
                row(u64::MAX, "", None, Some("( 1234ABCD )")),
            ],
        );
        compare(&path, &[0, 7, 9, 1 << 63, u64::MAX]);
        let actual = crate::persisted_ack_hashes_for_task(&path, 7).unwrap();
        assert_eq!(actual.commit_tx_hash.as_deref(), Some("abcd1234"));
        assert_eq!(actual.reveal_tx_hash.as_deref(), Some("abcdef12"));
    }

    #[test]
    fn unicode_receipts_and_full_opaque_values_match_original() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("unicode.jsonl");
        for value in [
            "opaque-λ-🙂\0inside",
            "\u{2003}\u{2060} ABCD1234 \u{feff}",
            "( \u{2003}ABCD1234\u{2003} )",
            "“tx_hash” ： “0XABCDEF12”",
            "tx—hash＝ABCD1234",
            "transaction\u{2003}hash : ABCD1234",
            "tx_\u{200b}hash=ABCD1234",
            "tx_hash=bad tx_hash=ABCD1234",
            "\\\"ABCD1234\\\"",
        ] {
            write_rows(&path, &[row(7, "rejected", Some(value), Some(value))]);
            compare(&path, &[7, 0]);
        }
    }

    #[test]
    fn dynamic_lengths_exceed_the_old_fixed_span_domains() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("lengths.jsonl");
        let values = [
            "opaque-".to_owned() + &"z".repeat(8193),
            "opaque-".to_owned() + &"λ".repeat(32769),
            "tx_hash=ABCD1234 ".to_owned() + &"z".repeat(131073),
        ];
        let rows: Vec<_> = values
            .iter()
            .enumerate()
            .map(|(index, value)| row(index as u64, "pending", Some(value), Some(value)))
            .collect();
        write_rows(&path, &rows);
        compare(&path, &[0, 1, 2, 3]);
    }

    #[test]
    fn measurement_ignores_unrelated_fields_and_other_tasks() {
        unsafe extern "C" {
            fn trnm_worker_persisted_ack_measure_hia_v2(
                input: *const u8,
                input_bytes: u64,
                output: *mut u8,
                output_bytes: u64,
                workspace: *mut u8,
                workspace_bytes: u64,
            ) -> u64;
        }
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("measure.jsonl");
        let mut relevant = row(7, "rejected", Some("ABCD1234"), None);
        relevant.reason_code = Some("z".repeat(131072));
        let unrelated = "opaque-".to_owned() + &"z".repeat(65537);
        write_rows(
            &path,
            &[relevant, row(9, "accepted", Some(&unrelated), None)],
        );
        let Outcome::Returned(mut owner) = records::load(path.as_os_str().as_bytes()).unwrap()
        else {
            panic!("valid measured record owner was refused");
        };
        let view = owner.view().unwrap();
        let wire = view.as_wire();
        assert!(wire.len() > 131072);
        let mut measured = [0u8; 32];
        measured[..8].copy_from_slice(&7u64.to_le_bytes());
        let mut unused = [0xa7u8; 1];
        // SAFETY: one admitted immutable owner and disjoint fixed output;
        // the workspace allocation is live and its admitted length is zero.
        let status = unsafe {
            trnm_worker_persisted_ack_measure_hia_v2(
                wire.as_ptr(),
                wire.len() as u64,
                measured.as_mut_ptr(),
                measured.len() as u64,
                unused.as_mut_ptr(),
                0,
            )
        };
        assert_eq!(status, 0);
        assert_eq!(&measured[..8], &7u64.to_le_bytes());
        assert_eq!(&measured[8..16], b"WJPAM02\0");
        assert_eq!(&measured[16..24], &8u64.to_le_bytes());
        assert_eq!(&measured[24..32], &2472u64.to_le_bytes());
        assert_eq!(unused, [0xa7]);
        let hashes = persisted::for_task(&view, 7).unwrap();
        owner.release().unwrap();
        assert_eq!(hashes.commit_tx_hash.as_deref(), Some("abcd1234"));
        assert!(hashes.reveal_tx_hash.is_none());
        compare(&path, &[7, 9, 0]);
    }

    #[test]
    fn owned_results_survive_the_actual_input_owner_release() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("owned.jsonl");
        let opaque = "opaque-雪-🙂".repeat(8193);
        write_rows(
            &path,
            &[row(7, "pending", Some(&opaque), Some("0XABCDEF12"))],
        );
        let expected = crate::persisted_ack_hashes_for_task_original(&path, 7).unwrap();
        let Outcome::Returned(mut owner) = records::load(path.as_os_str().as_bytes()).unwrap()
        else {
            panic!("valid owned record view was refused");
        };
        let view = owner.view().unwrap();
        let actual = persisted::for_task(&view, 7).unwrap();
        owner.release().unwrap();
        fs::remove_file(&path).unwrap();
        assert_eq!(actual.commit_tx_hash, expected.commit_tx_hash);
        assert_eq!(actual.reveal_tx_hash, expected.reveal_tx_hash);
        assert_eq!(actual.commit_tx_hash.as_deref(), Some(opaque.as_str()));
    }

    #[test]
    fn missing_empty_and_ordinary_read_errors_match_original() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("empty.jsonl");
        compare(&path, &[0, 7, u64::MAX]);
        write_rows(&path, &[]);
        compare(&path, &[0, 7, u64::MAX]);
        let expected =
            crate::persisted_ack_hashes_for_task_original(directory.path(), 7).unwrap_err();
        let actual = crate::persisted_ack_hashes_for_task(directory.path(), 7).unwrap_err();
        assert_eq!(format!("{actual:#}"), format!("{expected:#}"));
        assert_eq!(
            actual.chain().map(ToString::to_string).collect::<Vec<_>>(),
            expected
                .chain()
                .map(ToString::to_string)
                .collect::<Vec<_>>()
        );
        if let Some(expected) = expected.downcast_ref::<std::io::Error>() {
            let actual = actual.downcast_ref::<std::io::Error>().unwrap();
            assert_eq!(
                (actual.kind(), actual.raw_os_error()),
                (expected.kind(), expected.raw_os_error())
            );
        }
    }

    #[test]
    fn concurrent_resolution_keeps_independent_owners_and_workspace() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let path = directory.path().join("concurrent.jsonl");
        write_rows(
            &path,
            &[
                row(7, "accepted", Some("ABCD1234"), None),
                row(9, "rejected", Some("opaque-λ-🙂"), Some("0X1234ABCD")),
                row(7, "pending", None, Some("tx_hash=ABCDEF12")),
            ],
        );
        std::thread::scope(|scope| {
            for _ in 0..8 {
                scope.spawn(|| {
                    for _ in 0..8 {
                        compare(&path, &[7, 9, u64::MAX]);
                    }
                });
            }
        });
    }
}
