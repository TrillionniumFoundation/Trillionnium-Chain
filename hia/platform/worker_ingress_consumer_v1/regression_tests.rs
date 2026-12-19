//! Actual native/original Worker comparisons for the typed ownership adapter.
//! Every input is an ordinary caller-owned journal; no native image or pointer
//! is modified. The original journal helpers remain the independent reference.

use super::{adapter, rust_boundary};
use crate::{worker_journal, IngressSnapshot, LlmProvenanceRecord, MessageIngressRecord};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::ffi::OsString;
use std::fs;
use std::os::unix::ffi::OsStringExt as _;
use std::os::unix::fs::PermissionsExt as _;
use std::path::Path;

fn row(task_id: u64) -> MessageIngressRecord {
    MessageIngressRecord {
        request_id: "request\0链".into(),
        task_id,
        channel: "channel\n\r\t".into(),
        user_id: "user".into(),
        session_id: "session".into(),
        text: "text\n\r\t\"\\\0雪☃".into(),
        idempotency_key: "once".into(),
        status: "unknown-status\0链".into(),
        created_at_unix_ms: u128::MAX,
        assigned_worker: Some("worker".into()),
        assigned_at_unix_ms: Some(1_u128 << 127),
        model_output: Some("output\0".into()),
        provider_request_id: Some("provider".into()),
        provenance_schema_version: Some("v1".into()),
        llm_provenance: Some(LlmProvenanceRecord {
            provider: Some("p".into()),
            model: Some("m".into()),
            adapter: Some("a".into()),
            agent_protocol: Some("protocol".into()),
            compliance_profile: Some("policy".into()),
        }),
        result_hash: Some("result".into()),
        verifier_status: Some("verifier".into()),
        resolution_code: Some("resolution".into()),
        commit_tx_hash: Some("commit".into()),
        reveal_tx_hash: Some("reveal".into()),
        adapter_error: Some("error".into()),
        reputation_delta: Some(i32::MIN),
    }
}

fn write(path: &Path, bytes: &[u8]) {
    fs::write(path, bytes).unwrap();
    fs::set_permissions(path, fs::Permissions::from_mode(0o600)).unwrap();
}

fn lines(records: &[MessageIngressRecord]) -> Vec<u8> {
    let mut bytes = Vec::new();
    for record in records {
        bytes.extend_from_slice(&serde_json::to_vec(record).unwrap());
        bytes.push(b'\n');
    }
    bytes
}

fn values(records: &[MessageIngressRecord]) -> Vec<u8> {
    // Direct Serialize retains u128::MAX; conversion through JSON Value would
    // needlessly restrict this unchanged original DTO's integer domain.
    serde_json::to_vec(records).unwrap()
}

fn original(path: &Path) -> anyhow::Result<IngressSnapshot> {
    let raw = worker_journal::read_raw(path)?;
    Ok(IngressSnapshot {
        records: worker_journal::decode(&raw)?,
        digest: Sha256::digest(&raw).into(),
    })
}

fn compare(path: &Path, raw: &[u8]) {
    let expected = original(path).unwrap();
    let actual = adapter::load(path).unwrap();
    assert_eq!(values(&actual.records), values(&expected.records));
    assert_eq!(actual.digest, expected.digest);
    assert_eq!(actual.digest.as_slice(), Sha256::digest(raw).as_slice());
}

#[test]
fn native_ingress_dto_preserves_all_fields_and_optional_values() {
    let directory = tempfile::tempdir_in("/tmp").unwrap();
    let path = directory.path().join("actual.jsonl");
    for bits in 0_u32..32 {
        let mut value = row(u64::MAX);
        let optional = |bit: u32| {
            (bits & (1_u32 << bit) != 0).then(|| {
                if bits & 1 == 0 {
                    String::new()
                } else {
                    "nested\0\n链".to_owned()
                }
            })
        };
        value.llm_provenance = Some(LlmProvenanceRecord {
            provider: optional(0),
            model: optional(1),
            adapter: optional(2),
            agent_protocol: optional(3),
            compliance_profile: optional(4),
        });
        value.assigned_worker = optional(0);
        value.assigned_at_unix_ms = (bits & 2 != 0).then_some(u128::MAX);
        value.model_output = optional(2);
        value.provider_request_id = optional(3);
        value.provenance_schema_version = optional(4);
        value.result_hash = optional(4);
        value.verifier_status = optional(3);
        value.resolution_code = optional(2);
        value.commit_tx_hash = optional(1);
        value.reveal_tx_hash = optional(0);
        value.adapter_error = optional(2);
        value.reputation_delta = Some(if bits & 1 == 0 { i32::MIN } else { i32::MAX });
        let mut absent = row(0);
        absent.created_at_unix_ms = 0;
        absent.assigned_worker = None;
        absent.assigned_at_unix_ms = None;
        absent.model_output = None;
        absent.provider_request_id = None;
        absent.provenance_schema_version = None;
        absent.llm_provenance = None;
        absent.result_hash = None;
        absent.verifier_status = None;
        absent.resolution_code = None;
        absent.commit_tx_hash = None;
        absent.reveal_tx_hash = None;
        absent.adapter_error = None;
        absent.reputation_delta = None;
        let mut empty = absent.clone();
        empty.assigned_worker = Some(String::new());
        empty.assigned_at_unix_ms = Some(0);
        empty.model_output = Some(String::new());
        empty.provider_request_id = Some(String::new());
        empty.provenance_schema_version = Some(String::new());
        empty.llm_provenance = Some(LlmProvenanceRecord {
            provider: Some(String::new()),
            model: Some(String::new()),
            adapter: Some(String::new()),
            agent_protocol: Some(String::new()),
            compliance_profile: Some(String::new()),
        });
        empty.result_hash = Some(String::new());
        empty.verifier_status = Some(String::new());
        empty.resolution_code = Some(String::new());
        empty.commit_tx_hash = Some(String::new());
        empty.reveal_tx_hash = Some(String::new());
        empty.adapter_error = Some(String::new());
        empty.reputation_delta = Some(0);
        let raw = lines(&[value, absent, empty, row(1)]);
        write(&path, &raw);
        compare(&path, &raw);
        assert_eq!(fs::read(&path).unwrap(), raw);
    }
}

#[test]
fn native_ingress_dto_keeps_raw_digest_missing_history_and_unix_path() {
    let directory = tempfile::tempdir_in("/tmp").unwrap();
    let path = directory
        .path()
        .join(OsString::from_vec(b"actual-\xff.jsonl".to_vec()));
    compare(&path, b"");
    assert!(!path.exists());
    for raw in [b"".as_slice(), b"\n \r\n\t\n".as_slice()] {
        write(&path, raw);
        compare(&path, raw);
    }
    // The original sequence defaults are independent of declaration-order
    // object serialization used in the previous test.
    let mut raw = b"\n \r\n[\"r\",18446744073709551615,\"c\",\"u\",\"s\",\"t\",\"i\",\"OPEN\",340282366920938463463374607431768211455]\r\n".to_vec();
    raw.extend_from_slice(&lines(&[row(42)]));
    raw.extend_from_slice(b"\t\r\n");
    write(&path, &raw);
    compare(&path, &raw);
    assert_eq!(fs::read(&path).unwrap(), raw);
}

#[test]
fn native_ingress_dto_owns_values_after_source_change_and_native_release() {
    let directory = tempfile::tempdir_in("/tmp").unwrap();
    let path = directory.path().join("actual.jsonl");
    let records = [row(u64::MAX), row(0)];
    let raw = lines(&records);
    write(&path, &raw);
    let mut native = match rust_boundary::read(&path).unwrap() {
        rust_boundary::ReadOutcome::Snapshot(snapshot) => snapshot,
        rust_boundary::ReadOutcome::Rejected(_) => panic!("valid source was rejected"),
    };
    let digest = native.digest().unwrap();
    write(&path, b"{}\n");
    fs::remove_file(&path).unwrap();
    let actual = adapter::from_snapshot(&native).unwrap();
    native.try_release().unwrap();
    assert_eq!(
        native.digest().unwrap_err(),
        rust_boundary::BoundaryError::Released
    );
    assert!(!path.exists());
    assert_eq!(values(&actual.records), values(&records));
    assert_eq!(actual.digest, digest);
    assert_eq!(actual.digest.as_slice(), Sha256::digest(&raw).as_slice());
    write(&path, &lines(&[row(7)]));
    let followup = adapter::load(&path).unwrap();
    assert_eq!(followup.records[0].task_id, 7);
    assert_eq!(values(&actual.records), values(&records));
}

fn error_observation(error: &anyhow::Error) -> Value {
    let standard = error.downcast_ref::<std::io::Error>().map(|error| {
        json!({
            "kind": format!("{:?}", error.kind()),
            "raw_errno": error.raw_os_error(),
            "inner_display": error.get_ref().map(ToString::to_string),
            "inner_debug": error.get_ref().map(|inner| format!("{inner:?}")),
        })
    });
    let rustix = error
        .downcast_ref::<rustix::io::Errno>()
        .map(|error| error.raw_os_error());
    let utf8 = error
        .downcast_ref::<std::str::Utf8Error>()
        .map(|error| json!({"valid_up_to": error.valid_up_to(), "error_len": error.error_len()}));
    let serde = error.downcast_ref::<serde_json::Error>().map(|error| {
        json!({
            "line": error.line(), "column": error.column(),
            "category": format!("{:?}", error.classify()),
            "io_kind": format!("{:?}", error.io_error_kind()),
            "display": error.to_string(), "debug": format!("{error:?}"),
        })
    });
    json!({
        "display": error.to_string(), "alternate": format!("{error:#}"),
        "chain": error.chain().map(|error| json!({
            "display": error.to_string(), "debug": format!("{error:?}"),
            "source_display": error.source().map(ToString::to_string),
            "source_debug": error.source().map(|source| format!("{source:?}")),
        })).collect::<Vec<_>>(),
        "standard": standard, "rustix": rustix, "utf8": utf8, "serde": serde,
        "static_str": error.is::<&'static str>(), "string": error.is::<String>(),
    })
}

fn compare_error(path: &Path) {
    let expected = original(path).err().expect("original fixture must fail");
    let actual = adapter::load(path).err().expect("native fixture must fail");
    assert_eq!(error_observation(&actual), error_observation(&expected));
}

#[test]
fn native_ingress_dto_preserves_original_errors_and_failure_precedence() {
    let directory = tempfile::tempdir_in("/tmp").unwrap();
    let path = directory.path().join("actual.jsonl");
    for raw in [
        b"{}\n".as_slice(),
        b"\n \r\n{\"request_id\":0}\r\n".as_slice(),
        b"\"bad\\u0000\"\n".as_slice(),
        b"{\n".as_slice(),
        b"{\xff}\n".as_slice(),
        b"\xc2\n".as_slice(),
        b"\xe1\x80\n".as_slice(),
        b"\xf1\x80\x80\n".as_slice(),
        b"\xff".as_slice(),
        b"{}".as_slice(),
    ] {
        write(&path, raw);
        compare_error(&path);
        assert_eq!(fs::read(&path).unwrap(), raw);
    }
    // Complete read admission precedes typed decoding: the first row is bad
    // JSON data, but the actual reader must report the record limit first.
    write(&path, &b"{}\n".repeat(worker_journal::MAX_LOG_RECORDS + 1));
    compare_error(&path);
    compare_error(Path::new("\0"));
    compare_error(directory.path());
    write(&path, b"{}\n");
    compare_error(&path.join("not-a-directory.jsonl"));
    let link = directory.path().join("link.jsonl");
    std::os::unix::fs::symlink(&path, &link).unwrap();
    compare_error(&link);
    fs::set_permissions(&path, fs::Permissions::from_mode(0o622)).unwrap();
    compare_error(&path);
    fs::set_permissions(&path, fs::Permissions::from_mode(0o600)).unwrap();
    let second_name = directory.path().join("second-name.jsonl");
    fs::hard_link(&path, &second_name).unwrap();
    compare_error(&path);
}

#[test]
fn native_ingress_dto_preserves_existing_snapshot_save_and_stale_cas() {
    let directory = tempfile::tempdir_in("/tmp").unwrap();
    let path = directory.path().join("actual.jsonl");
    let mut raw = b"\n \r\n".to_vec();
    raw.extend_from_slice(&lines(&[row(9)]));
    write(&path, &raw);
    let mut snapshot = adapter::load(&path).unwrap();
    snapshot.records[0].text = "changed\0\n雪".into();
    crate::save_ingress_snapshot(&path, &snapshot).unwrap();
    let saved: Vec<MessageIngressRecord> = worker_journal::read(&path).unwrap();
    assert_eq!(values(&saved), values(&snapshot.records));
    let stale = adapter::load(&path).unwrap();
    let replacement = lines(&[row(10)]);
    write(&path, &replacement);
    let error = crate::save_ingress_snapshot(&path, &stale).unwrap_err();
    assert_eq!(
        error.to_string(),
        "ingress snapshot changed; reload before retry"
    );
    assert_eq!(fs::read(&path).unwrap(), replacement);
    let current = adapter::load(&path).unwrap();
    crate::save_ingress_snapshot(&path, &current).unwrap();
}

#[test]
fn native_ingress_dto_parallel_calls_keep_each_original_snapshot() {
    let directory = tempfile::tempdir_in("/tmp").unwrap();
    let fixtures = (0..8)
        .map(|index| {
            let path = directory.path().join(format!("{index}.jsonl"));
            let raw = lines(&[row(index)]);
            write(&path, &raw);
            (path, raw)
        })
        .collect::<Vec<_>>();
    std::thread::scope(|scope| {
        for (path, raw) in &fixtures {
            scope.spawn(move || {
                for _ in 0..4 {
                    compare(path, raw);
                }
            });
        }
    });
}
