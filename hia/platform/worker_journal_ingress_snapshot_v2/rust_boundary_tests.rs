//! Ordinary original/native comparisons. Only this observer reads corpus data;
//! the error factory receives a sealed loan from the actual native read.

use crate::rust_boundary::{self, BoundaryError, ReadOutcome};
use crate::serde_error::{original_ingress_error, original_journal_error};
use crate::{worker_journal, MessageIngressRecord};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::BTreeSet;
use std::path::{Path, PathBuf};

fn output(name: &str) -> PathBuf {
    let root = PathBuf::from(std::env::var_os("TRNM_INGRESS_BOUNDARY_OBSERVATIONS").unwrap());
    let directory = root.join(name);
    std::fs::create_dir(&directory).unwrap();
    directory
}

fn write(path: &Path, bytes: &[u8]) {
    use std::os::unix::fs::PermissionsExt as _;
    std::fs::write(path, bytes).unwrap();
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600)).unwrap();
}

fn save(path: &Path, value: &Value) {
    std::fs::write(path, serde_json::to_vec_pretty(value).unwrap()).unwrap();
}

fn serde_observation(error: &serde_json::Error) -> Value {
    json!({
        "display": error.to_string(), "debug": format!("{error:?}"),
        "category": format!("{:?}", error.classify()),
        "line": error.line(), "column": error.column(),
        "io_error_kind": format!("{:?}", error.io_error_kind()),
        "is_data": error.is_data(), "is_syntax": error.is_syntax(),
        "is_eof": error.is_eof(), "is_io": error.is_io(),
        "source_display": std::error::Error::source(error).map(ToString::to_string),
        "source_debug": std::error::Error::source(error).map(|source| format!("{source:?}")),
    })
}

fn observation(error: &anyhow::Error) -> Value {
    let concrete = error
        .downcast_ref::<serde_json::Error>()
        .expect("concrete original Serde error");
    let chain = error
        .chain()
        .map(|item| {
            json!({
                "display": item.to_string(), "debug": format!("{item:?}"),
                "source_display": item.source().map(ToString::to_string),
                "source_debug": item.source().map(|source| format!("{source:?}")),
            })
        })
        .collect::<Vec<_>>();
    json!({
        "display": error.to_string(), "alternate_display": format!("{error:#}"),
        "debug": format!("{error:?}"), "alternate_debug": format!("{error:#?}"),
        "chain": chain, "downcast_serde": serde_observation(concrete),
        "is_serde": error.is::<serde_json::Error>(),
        "root_display": error.root_cause().to_string(),
        "root_debug": format!("{:?}", error.root_cause()),
    })
}

fn mapped(path: &Path) -> crate::rust_boundary::Rejected {
    match rust_boundary::read(path).unwrap() {
        ReadOutcome::Rejected(failure) => failure,
        ReadOutcome::Snapshot(_) => panic!("ordinary failing fixture unexpectedly admitted"),
    }
}

fn mapped_at(address: usize) -> bool {
    std::fs::read_to_string("/proc/self/maps")
        .unwrap()
        .lines()
        .any(|line| {
            let extent = line.split_whitespace().next().unwrap();
            let (begin, end) = extent.split_once('-').unwrap();
            let begin = usize::from_str_radix(begin, 16).unwrap();
            let end = usize::from_str_radix(end, 16).unwrap();
            begin <= address && address < end
        })
}

#[test]
fn complete_original_serde_errors_from_live_native_failures() {
    let directory = output("pairs");
    let corpus =
        std::fs::read_to_string(std::env::var_os("TRNM_INGRESS_BOUNDARY_CORPUS").unwrap()).unwrap();
    let mut observations = Vec::new();
    let mut codes = BTreeSet::new();
    let mut pairs = 0;
    let mut successes = 0;
    let path = directory.join("actual.jsonl");
    for (index, line) in corpus.lines().enumerate() {
        let row: Value = serde_json::from_str(line).unwrap();
        let bytes = row["input"].as_str().unwrap().as_bytes();
        write(&path, bytes);
        // The exact unchanged original read/decode bodies, declarations, and
        // locked Serde graph provide the reference independently of native.
        let original = worker_journal::read::<MessageIngressRecord>(&path);
        let native = rust_boundary::read(&path).unwrap();
        match (original, native) {
            (Ok(original), ReadOutcome::Snapshot(mut snapshot)) => {
                let metadata = snapshot.metadata().unwrap();
                assert_eq!(
                    metadata.record_count,
                    original.len() as u64,
                    "{}",
                    row["name"]
                );
                assert_eq!(
                    snapshot.digest().unwrap().as_slice(),
                    Sha256::digest(bytes).as_slice()
                );
                assert_eq!(snapshot.view().unwrap().len() as u64, metadata.blob_bytes);
                snapshot.try_release().unwrap();
                assert_eq!(snapshot.view().unwrap_err(), BoundaryError::Released);
                successes += 1;
                observations.push(json!({"index": index, "name": row["name"], "kind": "success"}));
            }
            (Err(original), ReadOutcome::Rejected(mut failure)) => {
                let expected = observation(&original);
                let loan = failure
                    .diagnostic()
                    .expect("actual typed failure retains its diagnostic");
                let before = loan.bytes().unwrap().to_vec();
                let status = loan.status();
                let actual = original_journal_error(&loan).unwrap_or_else(|error| {
                    panic!(
                        "{} code {} original {original:?}: {error}",
                        row["name"], status as u32
                    )
                });
                let concrete = original_ingress_error(&loan).unwrap();
                assert_eq!(
                    serde_observation(&concrete),
                    expected["downcast_serde"],
                    "{}",
                    row["name"]
                );
                assert_eq!(loan.bytes().unwrap(), before, "{}", row["name"]);
                let before_release = observation(&actual);
                assert_eq!(before_release, expected, "{}", row["name"]);
                failure.try_release().unwrap();
                assert!(failure.diagnostic().is_none());
                assert_eq!(
                    observation(&actual),
                    expected,
                    "{} after release",
                    row["name"]
                );
                assert_eq!(serde_observation(&concrete), expected["downcast_serde"]);
                codes.insert(status as u32);
                pairs += 1;
                observations.push(json!({"index": index, "name": row["name"], "kind": "error",
                    "code": status as u32, "before_release": before_release, "after_release": expected,
                    "decoded_payload_unchanged": true, "genuine_errors_survived_release": true}));
            }
            (original, _) => panic!(
                "{} original/native outcome differs: {original:?}",
                row["name"]
            ),
        }
        assert_eq!(std::fs::read(&path).unwrap(), bytes, "{}", row["name"]);
    }
    let expected_codes = (1..=12)
        .chain(14..=19)
        .chain(40..=49)
        .collect::<BTreeSet<_>>();
    assert_eq!(codes, expected_codes);
    assert!(pairs > 1000 && successes > 20);
    save(
        &directory.join("observations.json"),
        &json!({
            "pairs": pairs, "successes": successes, "codes": codes, "cases": observations,
            "backtrace_positions_compared": false, "original_journal_bodies_unchanged": true,
        }),
    );
}

#[test]
fn genuine_errors_survive_source_removal_native_release_and_reuse() {
    let directory = output("lifetime");
    let cases = [
        ("absent", "null".to_owned()),
        ("empty", "\"\"".to_owned()),
        ("unicode", "\"\\u0000quote\\\"\\n雪\"".to_owned()),
        (
            "long",
            serde_json::to_string(&("a".repeat(1 << 20) + "☃")).unwrap(),
        ),
        (
            "nested",
            "{\"llm_provenance\":\"nested\\u0000雪\"}".to_owned(),
        ),
    ];
    let mut rows = Vec::new();
    for (name, row) in cases {
        let bytes = format!("\n \r\n{row}\r\n{{}}\n").into_bytes();
        let original = worker_journal::decode::<MessageIngressRecord>(&bytes).unwrap_err();
        let expected = observation(&original);
        let mut path = directory.join(format!("{name}.jsonl"));
        write(&path, &bytes);
        std::fs::write(directory.join(format!("{name}.original.raw")), &bytes).unwrap();
        let mut failure = mapped(&path);
        let loan = failure.diagnostic().unwrap();
        let context = loan.context().unwrap();
        assert_eq!(context.physical_line, 3);
        let address = loan.bytes().unwrap().as_ptr() as usize;
        assert!(mapped_at(address));
        // This is a normal caller-owned journal lifecycle. Mapping/factory
        // values must continue to come only from the first native invocation.
        write(&path, b"{}\n");
        std::fs::remove_file(&path).unwrap();
        path.set_file_name(format!("{name}-different-unopened-source.jsonl"));
        assert!(!path.exists());
        let actual = original_journal_error(&loan).unwrap();
        let concrete = original_ingress_error(&loan).unwrap();
        let bytes_before = loan.bytes().unwrap().len();
        let string_present = u64::from_le_bytes(loan.bytes().unwrap()[16..24].try_into().unwrap());
        failure.try_release().unwrap();
        assert!(
            !mapped_at(address),
            "actual native diagnostic allocation was not released"
        );
        assert_eq!(failure.try_release().unwrap_err(), BoundaryError::Released);
        write(&path, b"{}\n");
        let followup = mapped(&path);
        assert_eq!(followup.status() as u32, 40);
        drop(followup);
        assert_eq!(observation(&actual), expected);
        assert_eq!(serde_observation(&concrete), expected["downcast_serde"]);
        rows.push(json!({"name": name, "diagnostic_bytes": bytes_before, "string_present": string_present,
            "path_absent_during_factory": true, "actual_mapping_released": true,
            "followup_same_native_image_succeeded": true, "owned_error_after_release": observation(&actual),
            "original": expected, "physical_line": context.physical_line}));
    }
    save(
        &directory.join("observations.json"),
        &json!({"cases": rows}),
    );
}

#[test]
fn snapshot_borrows_and_copied_metadata_digest_survive_source_change() {
    let directory = output("snapshot");
    let path = directory.join("actual.jsonl");
    let bytes = b"\n{\"request_id\":\"r\",\"task_id\":18446744073709551615,\"channel\":\"c\",\"user_id\":\"u\",\"session_id\":\"s\",\"text\":\"x\\u0000\",\"idempotency_key\":\"i\",\"status\":\"accepted\",\"created_at_unix_ms\":340282366920938463463374607431768211455}\r\n";
    write(&path, bytes);
    let mut snapshot = match rust_boundary::read(&path).unwrap() {
        ReadOutcome::Snapshot(snapshot) => snapshot,
        ReadOutcome::Rejected(_) => panic!("valid snapshot rejected"),
    };
    let metadata = snapshot.metadata().unwrap();
    let digest = snapshot.digest().unwrap();
    let view = snapshot.view().unwrap().to_vec();
    let record = snapshot.record(0).unwrap();
    let packet = record.encoded.to_vec();
    assert_eq!((record.physical_line, record.raw_offset), (2, 1));
    assert_eq!(record.raw_length as usize + 3, bytes.len());
    assert_eq!(&packet[..8], b"WJINGD01");
    assert_eq!(&packet[256..264], b"WJINGE01");
    assert!(matches!(snapshot.record(1), Err(BoundaryError::Native(_))));
    write(&path, b"{}\n");
    std::fs::remove_file(&path).unwrap();
    assert_eq!(snapshot.view().unwrap(), view);
    assert_eq!(snapshot.record(0).unwrap().encoded, packet);
    assert_eq!(snapshot.metadata().unwrap(), metadata);
    assert_eq!(snapshot.digest().unwrap(), digest);
    let address = snapshot.view().unwrap().as_ptr() as usize;
    snapshot.try_release().unwrap();
    assert!(!mapped_at(address));
    assert_eq!(snapshot.metadata().unwrap_err(), BoundaryError::Released);
    assert_eq!(snapshot.digest().unwrap_err(), BoundaryError::Released);
    assert_eq!(snapshot.try_release().unwrap_err(), BoundaryError::Released);
    assert_eq!(digest.as_slice(), Sha256::digest(bytes).as_slice());
    assert_eq!(metadata.raw_bytes, bytes.len() as u64);
    save(
        &directory.join("observations.json"),
        &json!({
            "raw_bytes": metadata.raw_bytes, "records": metadata.record_count,
            "digest": digest.to_vec(), "record_bytes": packet.len(),
            "actual_mapping_released": true, "snapshot_source_independent": true,
        }),
    );
}

#[test]
fn raw_utf8_and_reader_refusals_remain_explicitly_unmapped() {
    let directory = output("reader");
    let mut rows = Vec::new();
    for (name, bytes) in [
        ("utf8", b"{}\n\xff\n".as_slice()),
        ("incomplete", b"{}\n\xff".as_slice()),
    ] {
        let path = directory.join(format!("{name}.jsonl"));
        write(&path, bytes);
        let original = worker_journal::read::<MessageIngressRecord>(&path).unwrap_err();
        let mut failure = mapped(&path);
        assert_ne!(failure.status() >> 32, 9);
        assert_eq!(failure.error().phase(), 1);
        assert!(failure.diagnostic().is_none());
        assert_eq!(failure.try_release().unwrap_err(), BoundaryError::Released);
        rows.push(json!({"name": name, "native_status": failure.status(),
            "original_display": original.to_string(), "diagnostic_available": false,
            "original_error_factory_qualified": false}));
    }
    save(
        &directory.join("observations.json"),
        &json!({"cases": rows, "raw_utf8_ownership_closed": false}),
    );
}

#[test]
fn safe_parallel_reads_share_the_native_cache_gate() {
    let directory = output("parallel");
    let paths = (0..8)
        .map(|index| {
            let path = directory.join(format!("{index}.jsonl"));
            write(&path, format!("\"caller-{index}\"\n").as_bytes());
            path
        })
        .collect::<Vec<_>>();
    std::thread::scope(|scope| {
        for (index, path) in paths.iter().enumerate() {
            scope.spawn(move || {
                for _ in 0..8 {
                    let mut failure = mapped(path);
                    let error = original_ingress_error(&failure.diagnostic().unwrap()).unwrap();
                    assert!(error.to_string().contains(&format!("caller-{index}")));
                    failure.try_release().unwrap();
                }
            });
        }
    });
    save(
        &directory.join("observations.json"),
        &json!({
            "threads": 8, "reads_per_thread": 8, "all_actual_error_tokens_preserved": true,
            "safe_read_gate_serializes_shared_native_cache": true,
        }),
    );
}
