//! Compare the selected safe save path with the actual original transaction.
//! Every filesystem fixture is owned by a TempDir; no syscall substitution or
//! error normalization is used to produce the original observations.

use super::{adapter, replace_boundary};
use crate::{worker_journal, IngressSnapshot, LlmProvenanceRecord, MessageIngressRecord};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::ffi::{OsStr, OsString};
use std::fs;
use std::os::unix::ffi::OsStringExt;
use std::os::unix::fs::{MetadataExt, PermissionsExt};
use std::path::{Path, PathBuf};

fn empty_row(task_id: u64) -> MessageIngressRecord {
    MessageIngressRecord {
        request_id: String::new(),
        task_id,
        channel: String::new(),
        user_id: String::new(),
        session_id: String::new(),
        text: String::new(),
        idempotency_key: String::new(),
        status: String::new(),
        created_at_unix_ms: 0,
        assigned_worker: None,
        assigned_at_unix_ms: None,
        model_output: None,
        provider_request_id: None,
        provenance_schema_version: None,
        llm_provenance: None,
        result_hash: None,
        verifier_status: None,
        resolution_code: None,
        commit_tx_hash: None,
        reveal_tx_hash: None,
        adapter_error: None,
        reputation_delta: None,
    }
}

fn row(task_id: u64) -> MessageIngressRecord {
    MessageIngressRecord {
        request_id: "request-雪\0\n\"\\".into(),
        task_id,
        channel: "channel-α".into(),
        user_id: "user-🦀".into(),
        session_id: "session\t\r".into(),
        text: "text\0\u{1}\u{8}\u{c}\n\r\t雪🦀\"\\".into(),
        idempotency_key: "idempotency-key".into(),
        status: "ready".into(),
        created_at_unix_ms: u128::MAX,
        assigned_worker: Some("worker".into()),
        assigned_at_unix_ms: Some(u128::MAX),
        model_output: Some("model\noutput".into()),
        provider_request_id: Some("provider-request".into()),
        provenance_schema_version: Some("schema".into()),
        llm_provenance: Some(LlmProvenanceRecord {
            provider: Some("provider".into()),
            model: Some("model".into()),
            adapter: Some("adapter".into()),
            agent_protocol: Some("protocol".into()),
            compliance_profile: Some("profile".into()),
        }),
        result_hash: Some("result".into()),
        verifier_status: Some("verified".into()),
        resolution_code: Some("resolution".into()),
        commit_tx_hash: Some("commit".into()),
        reveal_tx_hash: Some("reveal".into()),
        adapter_error: Some("adapter-error\0\n雪".into()),
        reputation_delta: Some(i32::MIN),
    }
}

fn digest(bytes: &[u8]) -> [u8; 32] {
    Sha256::digest(bytes).into()
}

fn lines(records: &[MessageIngressRecord]) -> Vec<u8> {
    let mut result = Vec::new();
    for record in records {
        result.extend(serde_json::to_vec(record).unwrap());
        result.push(b'\n');
    }
    result
}

fn write(path: &Path, bytes: &[u8]) {
    fs::create_dir_all(path.parent().unwrap()).unwrap();
    fs::write(path, bytes).unwrap();
    fs::set_permissions(path, fs::Permissions::from_mode(0o600)).unwrap();
}

fn sidecar(path: &Path) -> PathBuf {
    let mut name = OsString::from(".");
    name.push(path.file_name().unwrap());
    name.push(".snapshot.lock");
    path.parent().unwrap().join(name)
}

fn entries(parent: &Path) -> Vec<OsString> {
    let mut names: Vec<_> = fs::read_dir(parent)
        .unwrap()
        .map(|entry| entry.unwrap().file_name())
        .collect();
    names.sort();
    names
}

fn original(path: &Path, snapshot: &IngressSnapshot) -> anyhow::Result<()> {
    worker_journal::replace(path, &snapshot.records, snapshot.digest)
}

fn compare_success(
    root: &Path,
    label: &str,
    filename: &OsStr,
    history: Option<&[u8]>,
    records: Vec<MessageIngressRecord>,
) {
    let snapshot = IngressSnapshot {
        records,
        digest: digest(history.unwrap_or_default()),
    };
    let expected = lines(&snapshot.records);
    let input = serde_json::to_vec(&snapshot.records).unwrap();
    let mut observations = Vec::new();
    for native in [false, true] {
        let path = root
            .join(label)
            .join(if native { "native" } else { "original" })
            .join(filename);
        if let Some(history) = history {
            write(&path, history);
        }
        let old_inode = fs::metadata(&path).ok().map(|metadata| metadata.ino());
        if native {
            adapter::save(&path, &snapshot).unwrap();
        } else {
            original(&path, &snapshot).unwrap();
        }
        assert_eq!(fs::read(&path).unwrap(), expected);
        let metadata = fs::metadata(&path).unwrap();
        assert!(old_inode.is_none_or(|inode| inode != metadata.ino()));
        let lock = sidecar(&path);
        assert_eq!(fs::read(&lock).unwrap(), b"");
        let mut expected_entries = vec![filename.to_os_string(), lock.file_name().unwrap().into()];
        expected_entries.sort();
        let actual_entries = entries(path.parent().unwrap());
        assert_eq!(actual_entries, expected_entries);
        observations.push((metadata.mode() & 0o777, metadata.nlink(), actual_entries));
    }
    assert_eq!(observations[0], observations[1]);
    assert_eq!(snapshot.digest, digest(history.unwrap_or_default()));
    assert_eq!(serde_json::to_vec(&snapshot.records).unwrap(), input);
}

fn error_observation(error: &anyhow::Error) -> Value {
    json!({
        "display": error.to_string(),
        "alternate": format!("{error:#}"),
        "chain": error.chain().map(|cause| json!({
            "display": cause.to_string(),
            "debug": format!("{cause:?}"),
        })).collect::<Vec<_>>(),
        "io": error.downcast_ref::<std::io::Error>().map(|cause| json!({
            "kind": format!("{:?}", cause.kind()),
            "raw": cause.raw_os_error(),
            "inner": cause.get_ref().map(|inner| json!({
                "display": inner.to_string(),
                "debug": format!("{inner:?}"),
            })),
        })),
        "rustix": error.downcast_ref::<rustix::io::Errno>()
            .map(|cause| cause.raw_os_error()),
        "utf8": error.downcast_ref::<std::str::Utf8Error>().map(|cause| json!({
            "valid_up_to": cause.valid_up_to(),
            "error_len": cause.error_len(),
        })),
        "static_string": error.is::<&'static str>(),
        "owned_string": error.is::<String>(),
    })
}

fn compare_error(path: &Path, snapshot: &IngressSnapshot) -> anyhow::Error {
    let expected = original(path, snapshot).unwrap_err();
    let actual = adapter::save(path, snapshot).unwrap_err();
    assert_eq!(error_observation(&actual), error_observation(&expected));
    actual
}

#[test]
fn native_ingress_save_marshals_all_fields_and_options() {
    let directory = tempfile::tempdir().unwrap();
    let mut records = vec![row(u64::MAX), empty_row(0)];
    let mut present_empty = row(0);
    present_empty.created_at_unix_ms = 0;
    present_empty.assigned_at_unix_ms = Some(0);
    present_empty.reputation_delta = Some(0);
    for value in [
        &mut present_empty.assigned_worker,
        &mut present_empty.model_output,
        &mut present_empty.provider_request_id,
        &mut present_empty.provenance_schema_version,
        &mut present_empty.result_hash,
        &mut present_empty.verifier_status,
        &mut present_empty.resolution_code,
        &mut present_empty.commit_tx_hash,
        &mut present_empty.reveal_tx_hash,
        &mut present_empty.adapter_error,
    ] {
        *value = Some(String::new());
    }
    present_empty.llm_provenance = Some(LlmProvenanceRecord {
        provider: Some(String::new()),
        model: Some(String::new()),
        adapter: Some(String::new()),
        agent_protocol: Some(String::new()),
        compliance_profile: Some(String::new()),
    });
    records.push(present_empty);
    for flags in 0..32 {
        let mut record = row(flags);
        record.reputation_delta = Some(i32::MAX);
        record.llm_provenance = Some(LlmProvenanceRecord {
            provider: (flags & 1 != 0).then(|| "provider\0".into()),
            model: (flags & 2 != 0).then(|| "model\n".into()),
            adapter: (flags & 4 != 0).then(|| "adapter雪".into()),
            agent_protocol: (flags & 8 != 0).then(|| "protocol\"".into()),
            compliance_profile: (flags & 16 != 0).then(|| "profile\\".into()),
        });
        records.push(record);
    }
    compare_success(
        directory.path(),
        "full",
        OsStr::new("journal"),
        Some(b"unparsed old record\n"),
        records,
    );
}

#[test]
fn native_ingress_save_hashes_raw_bytes_without_typed_decoding() {
    let directory = tempfile::tempdir().unwrap();
    let filename = OsString::from_vec(b"journal-\xff-\xfe".to_vec());
    let histories: &[Option<&[u8]>] = &[
        None,
        Some(b""),
        Some(b"not JSON but valid journal framing\n"),
        Some(b"{broken}\n"),
        Some("\r\n\u{2003}\r\nnot JSON\r\n".as_bytes()),
        Some(b"\0\n"),
    ];
    for (index, history) in histories.iter().enumerate() {
        for empty in [false, true] {
            compare_success(
                directory.path(),
                &format!("raw-{index}-{empty}"),
                &filename,
                *history,
                if empty {
                    Vec::new()
                } else {
                    vec![row(u64::MAX)]
                },
            );
        }
    }
}

#[test]
fn native_ingress_save_preserves_stale_digest_and_input() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("journal");
    let old = b"old raw\n";
    let current = b"old raw \n";
    write(&path, current);
    let inode = fs::metadata(&path).unwrap().ino();
    let snapshot = IngressSnapshot {
        records: vec![row(7)],
        digest: digest(old),
    };
    let input = serde_json::to_vec(&snapshot.records).unwrap();
    let error = compare_error(&path, &snapshot);
    assert_eq!(
        error.to_string(),
        "ingress snapshot changed; reload before retry"
    );
    assert_eq!(fs::read(&path).unwrap(), current);
    assert_eq!(fs::metadata(&path).unwrap().ino(), inode);
    assert_eq!(snapshot.digest, digest(old));
    assert_eq!(serde_json::to_vec(&snapshot.records).unwrap(), input);
    let lock = sidecar(&path);
    let lock_inode = fs::metadata(&lock).unwrap().ino();
    write(&lock, b"persistent lock bytes");
    let refreshed = IngressSnapshot {
        records: vec![row(8)],
        digest: digest(current),
    };
    adapter::save(&path, &refreshed).unwrap();
    assert_eq!(fs::read(&path).unwrap(), lines(&refreshed.records));
    assert_eq!(fs::metadata(&lock).unwrap().ino(), lock_inode);
    assert_eq!(fs::read(&lock).unwrap(), b"persistent lock bytes");
    assert_eq!(refreshed.digest, digest(current));
    assert_eq!(
        compare_error(&path, &refreshed).to_string(),
        error.to_string()
    );
}

#[test]
fn native_ingress_save_preserves_original_errors_and_precedence() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("journal");
    let snapshot = IngressSnapshot {
        records: vec![row(1)],
        digest: digest(b""),
    };
    for raw in [
        b"incomplete".as_slice(),
        b"\xff".as_slice(),
        b"\xff\n".as_slice(),
        b"ok\xe1\x80\n".as_slice(),
        b"ok\xf1\x80\x80\n".as_slice(),
    ] {
        write(&path, raw);
        let inode = fs::metadata(&path).unwrap().ino();
        compare_error(&path, &snapshot);
        assert_eq!(fs::read(&path).unwrap(), raw);
        assert_eq!(fs::metadata(&path).unwrap().ino(), inode);
    }
    let mut full = b"{}\n".repeat(worker_journal::MAX_LOG_RECORDS + 1);
    write(&path, &full);
    assert_eq!(
        compare_error(&path, &snapshot).to_string(),
        "worker journal record capacity"
    );
    full.extend_from_slice(b"\xff\n");
    write(&path, &full);
    assert!(compare_error(&path, &snapshot).is::<std::str::Utf8Error>());
    for invalid in ["", ".", "\0"] {
        compare_error(Path::new(invalid), &snapshot);
    }
    let nonregular = directory.path().join("nonregular");
    fs::create_dir(&nonregular).unwrap();
    compare_error(&nonregular, &snapshot);
    compare_error(&path.join("child"), &snapshot);
    let link = directory.path().join("symlink");
    std::os::unix::fs::symlink(&path, &link).unwrap();
    compare_error(&link, &snapshot);
    write(&path, b"valid\n");
    fs::set_permissions(&path, fs::Permissions::from_mode(0o622)).unwrap();
    compare_error(&path, &snapshot);
    fs::set_permissions(&path, fs::Permissions::from_mode(0o600)).unwrap();
    let hardlink = directory.path().join("hardlink");
    fs::hard_link(&path, &hardlink).unwrap();
    compare_error(&path, &snapshot);
    fs::remove_file(&hardlink).unwrap();
    let guard = worker_journal::try_lock_path(&sidecar(&path))
        .unwrap()
        .unwrap();
    assert_eq!(
        compare_error(&path, &snapshot).to_string(),
        "worker journal lock deadline"
    );
    drop(guard);
}

#[test]
fn native_ingress_save_capacity_refuses_before_sidecar_creation() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("must-not-exist/deeper/journal");
    {
        let snapshot = IngressSnapshot {
            records: vec![empty_row(0); worker_journal::MAX_LOG_RECORDS + 1],
            digest: digest(b""),
        };
        assert_eq!(
            compare_error(&path, &snapshot).to_string(),
            "worker journal record capacity"
        );
        assert!(!directory.path().join("must-not-exist").exists());
        assert_eq!(
            compare_error(Path::new("\0"), &snapshot).to_string(),
            "worker journal record capacity"
        );
        assert_eq!(snapshot.records.len(), worker_journal::MAX_LOG_RECORDS + 1);
    }
    let mut large = empty_row(0);
    large.text = "x".repeat(worker_journal::MAX_LOG_BYTES as usize + 1);
    let snapshot = IngressSnapshot {
        records: vec![large],
        digest: digest(b""),
    };
    assert_eq!(
        compare_error(&path, &snapshot).to_string(),
        "worker journal byte capacity"
    );
    assert!(!directory.path().join("must-not-exist").exists());
    assert_eq!(
        snapshot.records[0].text.len(),
        worker_journal::MAX_LOG_BYTES as usize + 1
    );
    assert_eq!(snapshot.digest, digest(b""));
}

#[test]
fn native_ingress_save_utf8_error_owns_same_read_after_path_change() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("journal");
    let mut raw = vec![b'a'; 70_003];
    raw.extend_from_slice(b"\xf1\x80\x80\n");
    write(&path, &raw);
    let snapshot = IngressSnapshot {
        records: vec![row(1)],
        digest: digest(b""),
    };
    let expected = original(&path, &snapshot).unwrap_err();
    let wire = adapter::typed_wire(&snapshot.records);
    let outcome = replace_boundary::replace(&path, &wire, &snapshot.digest).unwrap();
    let replace_boundary::ReplaceOutcome::Rejected(mut failure) = outcome else {
        panic!("invalid original UTF-8 must retain a failed owner");
    };
    assert_eq!(failure.status(), 6_u64 << 32);
    assert_eq!(failure.observation().stage(), 3);
    assert_eq!(failure.observation().current_bytes(), raw.len() as u64);
    let lock = sidecar(&path);
    let lock_inode = fs::metadata(&lock).unwrap().ino();
    let guard = worker_journal::try_lock_path(&lock).unwrap().unwrap();
    drop(guard);
    write(&path, b"different valid bytes\n");
    fs::remove_file(&path).unwrap();
    let loan = failure.utf8_failure().unwrap();
    assert_eq!(loan.bytes().unwrap(), raw);
    assert_eq!(loan.context().unwrap().raw_bytes, raw.len() as u64);
    let utf8 = loan.original_error().unwrap();
    assert_eq!(utf8.valid_up_to(), 70_003);
    assert_eq!(utf8.error_len(), Some(3));
    let owned = adapter::original_failure(&failure).unwrap();
    failure.try_release().unwrap();
    assert_eq!(
        failure.try_release(),
        Err(replace_boundary::BoundaryError::Released)
    );
    assert!(failure.utf8_failure().is_none());
    assert_eq!(error_observation(&owned), error_observation(&expected));
    assert!(!path.exists());
    assert_eq!(fs::metadata(&lock).unwrap().ino(), lock_inode);
    write(&path, b"valid raw bytes\n");
    let refreshed = IngressSnapshot {
        records: vec![row(9)],
        digest: digest(b"valid raw bytes\n"),
    };
    adapter::save(&path, &refreshed).unwrap();
    assert_eq!(fs::read(&path).unwrap(), lines(&refreshed.records));
    assert_eq!(error_observation(&owned), error_observation(&expected));
}

#[test]
fn native_ingress_save_concurrent_original_and_native_cas() {
    let directory = tempfile::tempdir().unwrap();
    for (index, choices) in [[false, false], [true, true], [false, true]]
        .into_iter()
        .enumerate()
    {
        let path = directory.path().join(format!("journal-{index}"));
        write(&path, b"same raw history\n");
        let barrier = std::sync::Barrier::new(2);
        let results = std::thread::scope(|scope| {
            let handles: Vec<_> = choices
                .into_iter()
                .enumerate()
                .map(|(task, native)| {
                    let path = &path;
                    let barrier = &barrier;
                    scope.spawn(move || {
                        let snapshot = IngressSnapshot {
                            records: vec![row(task as u64)],
                            digest: digest(b"same raw history\n"),
                        };
                        barrier.wait();
                        if native {
                            adapter::save(path, &snapshot)
                        } else {
                            original(path, &snapshot)
                        }
                    })
                })
                .collect();
            handles
                .into_iter()
                .map(|handle| handle.join().unwrap())
                .collect::<Vec<_>>()
        });
        assert_eq!(results.iter().filter(|result| result.is_ok()).count(), 1);
        let error = results.into_iter().find_map(Result::err).unwrap();
        assert_eq!(
            error.to_string(),
            "ingress snapshot changed; reload before retry"
        );
        let stored: Vec<MessageIngressRecord> = worker_journal::read(&path).unwrap();
        assert_eq!(stored.len(), 1);
        assert!(stored[0].task_id <= 1);
        assert!(sidecar(&path).is_file());
    }
}

#[test]
fn native_ingress_save_preserves_failure_after_rename() {
    // Mode 0300 permits the actual create/rename operations while refusing
    // the parent's final read-open. The selected gate runs as an ordinary uid.
    assert_ne!(rustix::process::geteuid().as_raw(), 0);
    let directory = tempfile::tempdir().unwrap();
    let snapshot = IngressSnapshot {
        records: vec![row(5)],
        digest: digest(b"old raw\n"),
    };
    let mut errors = Vec::new();
    for native in [false, true] {
        let parent = directory
            .path()
            .join(if native { "native" } else { "original" });
        let path = parent.join("journal");
        write(&path, b"old raw\n");
        let inode = fs::metadata(&path).unwrap().ino();
        fs::set_permissions(&parent, fs::Permissions::from_mode(0o300)).unwrap();
        let result = if native {
            adapter::save(&path, &snapshot)
        } else {
            original(&path, &snapshot)
        };
        fs::set_permissions(&parent, fs::Permissions::from_mode(0o700)).unwrap();
        let error = result.unwrap_err();
        assert_eq!(
            error.downcast_ref::<std::io::Error>().unwrap().kind(),
            std::io::ErrorKind::PermissionDenied
        );
        assert_eq!(fs::read(&path).unwrap(), lines(&snapshot.records));
        assert_ne!(fs::metadata(&path).unwrap().ino(), inode);
        assert_eq!(
            entries(&parent),
            vec![
                OsString::from(".journal.snapshot.lock"),
                OsString::from("journal")
            ]
        );
        errors.push(error_observation(&error));
    }
    assert_eq!(errors[0], errors[1]);
    assert_eq!(snapshot.digest, digest(b"old raw\n"));
}
