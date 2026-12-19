//! Actual original read_raw errors paired with the retained same-read mmap.

use crate::rust_boundary::{self, BoundaryError, ReadOutcome};
use crate::utf8_error::{original_journal_error, original_utf8_error};
use crate::worker_journal;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::BTreeSet;
use std::path::{Path, PathBuf};

const MAX_RAW: usize = 64 * 1024 * 1024;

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

fn utf8_observation(error: &std::str::Utf8Error) -> Value {
    json!({
        "display": error.to_string(), "debug": format!("{error:?}"),
        "valid_up_to": error.valid_up_to(), "error_len": error.error_len(),
        "source_display": std::error::Error::source(error).map(ToString::to_string),
        "source_debug": std::error::Error::source(error).map(|source| format!("{source:?}")),
    })
}

fn observation(error: &anyhow::Error) -> Value {
    let concrete = error
        .downcast_ref::<std::str::Utf8Error>()
        .expect("genuine concrete Utf8Error");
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
        "chain": chain, "downcast_utf8": utf8_observation(concrete),
        "is_utf8": error.is::<std::str::Utf8Error>(),
        "is_serde": error.is::<serde_json::Error>(), "is_io": error.is::<std::io::Error>(),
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

fn descriptor_count() -> usize {
    std::fs::read_dir("/proc/self/fd").unwrap().count()
}

fn mapping(address: usize) -> Option<String> {
    std::fs::read_to_string("/proc/self/maps")
        .unwrap()
        .lines()
        .find_map(|line| {
            let mut fields = line.split_whitespace();
            let (begin, end) = fields.next().unwrap().split_once('-').unwrap();
            let begin = usize::from_str_radix(begin, 16).unwrap();
            let end = usize::from_str_radix(end, 16).unwrap();
            (begin <= address && address < end).then(|| fields.next().unwrap().to_owned())
        })
}

fn pair(path: &Path, raw: &[u8]) -> (Value, u64) {
    write(path, raw);
    let original = worker_journal::read_raw(path).unwrap_err();
    let expected = observation(&original);
    let before_fds = descriptor_count();
    let mut failure = mapped(path);
    assert_eq!(
        descriptor_count(),
        before_fds,
        "the actual File must close before publication"
    );
    assert!(failure.diagnostic().is_none());
    let loan = failure.utf8_failure().unwrap();
    assert_eq!(loan.status(), 6u64 << 32);
    let context = loan.context().unwrap();
    assert_eq!(loan.bytes().unwrap(), raw);
    assert_eq!(context.raw_bytes, raw.len() as u64);
    assert_eq!(context.metadata_length, raw.len() as u64);
    assert!(context.read_calls >= 1);
    let address = loan.bytes().unwrap().as_ptr() as usize;
    assert_eq!(mapping(address).as_deref(), Some("r--p"));
    let actual = original_journal_error(&loan).unwrap();
    let concrete = original_utf8_error(&loan).unwrap();
    assert_eq!(observation(&actual), expected);
    assert_eq!(utf8_observation(&concrete), expected["downcast_utf8"]);
    assert_eq!(loan.bytes().unwrap(), raw);
    failure.try_release().unwrap();
    assert!(failure.utf8_failure().is_none());
    assert!(mapping(address).is_none());
    assert_eq!(failure.try_release().unwrap_err(), BoundaryError::Released);
    assert_eq!(observation(&actual), expected);
    assert_eq!(utf8_observation(&concrete), expected["downcast_utf8"]);
    let result = json!({
        "raw_bytes": raw.len(), "raw_sha256": format!("{:x}", Sha256::digest(raw)),
        "valid_up_to": context.valid_up_to, "error_len": context.error_len,
        "read_calls": context.read_calls, "allocation_bytes": context.allocation_bytes,
        "original": expected, "actual_after_release": observation(&actual),
        "actual_file_closed_before_publication": true, "actual_raw_bytes_equal": true,
        "read_only_non_executable": true, "actual_mapping_released": true,
    });
    (result, context.error_len)
}

#[test]
fn original_utf8_widths_offsets_and_chunk_boundaries_match_owned_errors() {
    let directory = output("utf8_pairs");
    let path = directory.join("actual.jsonl");
    let prefixes = [
        ("empty", Vec::new()),
        ("json-row", b"{}\n".to_vec()),
        ("unicode", "雪☃\r\n".as_bytes().to_vec()),
        ("chunk-before", vec![b'a'; 65_535]),
        ("chunk-at", vec![b'a'; 65_536]),
        ("chunk-after", vec![b'a'; 65_537]),
    ];
    let mut suffixes = (128u8..=255)
        .map(|byte| vec![byte, b'\n'])
        .collect::<Vec<_>>();
    suffixes.extend([
        vec![0xe0, 0xa0, b'\n'],
        vec![0xed, 0x9f, b'\n'],
        vec![0xf0, 0x90, b'\n'],
        vec![0xf4, 0x8f, b'\n'],
        vec![0xf0, 0x90, 0x80, b'\n'],
        vec![0xf4, 0x8f, 0xbf, b'\n'],
        vec![0xed, 0xa0, 0x80, b'\n'],
        vec![0xf4, 0x90, 0x80, 0x80, b'\n'],
    ]);
    let mut rows = Vec::new();
    let mut widths = BTreeSet::new();
    for (prefix_name, prefix) in prefixes {
        for (index, suffix) in suffixes.iter().enumerate() {
            let mut raw = prefix.clone();
            raw.extend_from_slice(suffix);
            assert!(std::str::from_utf8(&raw).is_err());
            let (mut result, width) = pair(&path, &raw);
            result["prefix"] = json!({"name": prefix_name, "bytes": prefix.len()});
            result["suffix"] = json!(suffix);
            result["suffix_index"] = json!(index);
            rows.push(result);
            widths.insert(width);
        }
    }
    assert_eq!(widths, BTreeSet::from([1, 2, 3]));
    assert_eq!(rows.len(), 816);
    save(
        &directory.join("observations.json"),
        &json!({"pairs": rows.len(), "widths": widths, "cases": rows}),
    );
}

#[test]
fn actual_utf8_owner_survives_source_unlink_and_errors_survive_release_reuse() {
    let directory = output("utf8_lifetime");
    let mut rows = Vec::new();
    for (index, suffix) in [
        vec![0xff, b'\n'],
        vec![0xe2, 0x82, b'\n'],
        vec![0xf0, 0x90, 0x80, b'\n'],
    ]
    .iter()
    .enumerate()
    {
        let mut raw = b"{}\r\n".to_vec();
        raw.extend_from_slice(suffix);
        let mut path = directory.join(format!("{index}.jsonl"));
        write(&path, &raw);
        std::fs::write(directory.join(format!("{index}.original.raw")), &raw).unwrap();
        let original = worker_journal::read_raw(&path).unwrap_err();
        let expected = observation(&original);
        let mut failure = mapped(&path);
        let loan = failure.utf8_failure().unwrap();
        let context = loan.context().unwrap();
        let address = loan.bytes().unwrap().as_ptr() as usize;
        write(&path, b"replacement\n");
        std::fs::remove_file(&path).unwrap();
        path.set_file_name(format!("{index}-different-unopened.jsonl"));
        assert!(!path.exists());
        assert_eq!(loan.bytes().unwrap(), raw);
        let actual = original_journal_error(&loan).unwrap();
        let concrete = original_utf8_error(&loan).unwrap();
        failure.try_release().unwrap();
        assert!(mapping(address).is_none());
        write(&path, b"{}\n");
        let mut next = mapped(&path);
        assert!(next.utf8_failure().is_none());
        assert_eq!(next.status(), 9u64 << 32 | 40);
        let json = crate::serde_error::original_journal_error(&next.diagnostic().unwrap()).unwrap();
        assert!(json.is::<serde_json::Error>());
        next.try_release().unwrap();
        assert_eq!(observation(&actual), expected);
        assert_eq!(utf8_observation(&concrete), expected["downcast_utf8"]);
        rows.push(
            json!({"case": index, "raw_bytes": context.raw_bytes, "error_len": context.error_len,
            "path_removed_before_factory": true, "actual_mapping_released": true,
            "subsequent_json_owner_reused_native_image": true, "original": expected,
            "actual_after_release_and_reuse": observation(&actual)}),
        );
    }
    save(
        &directory.join("observations.json"),
        &json!({"cases": rows}),
    );
}

#[test]
fn admitted_maximum_raw_history_and_original_failure_precedence_remain_intact() {
    let directory = output("utf8_capacity");
    let mut raw = vec![b'a'; MAX_RAW - 2];
    raw.extend_from_slice(&[0xff, b'\n']);
    assert_eq!(raw.len(), MAX_RAW);
    let (maximum, width) = pair(&directory.join("exact-64mib.jsonl"), &raw);
    assert_eq!(width, 1);
    assert_eq!(maximum["valid_up_to"], json!(MAX_RAW - 2));
    drop(raw);
    let mut beyond_records = b"{}\n".repeat(100_001);
    beyond_records.extend_from_slice(&[0xe2, 0x82, b'\n']);
    let (utf8_before_capacity, _) = pair(
        &directory.join("utf8-before-record-limit.jsonl"),
        &beyond_records,
    );
    let mut refusals = Vec::new();
    for (name, raw, detail, message) in [
        (
            "incomplete",
            vec![0xff],
            9,
            "incomplete worker journal record",
        ),
        (
            "record-capacity",
            b"{}\n".repeat(100_001),
            10,
            "worker journal record capacity",
        ),
    ] {
        let path = directory.join(format!("{name}.jsonl"));
        write(&path, &raw);
        let original = worker_journal::read_raw(&path).unwrap_err();
        assert_eq!(original.to_string(), message);
        assert!(!original.is::<std::str::Utf8Error>());
        let failure = mapped(&path);
        assert_eq!(failure.status(), 3u64 << 32 | detail);
        assert!(failure.utf8_failure().is_none() && failure.diagnostic().is_none());
        refusals.push(
            json!({"name": name, "status": failure.status(), "original": message,
            "no_utf8_owner_published": true}),
        );
    }
    let path = directory.join("metadata-one-over-limit.jsonl");
    write(&path, b"");
    std::fs::OpenOptions::new()
        .write(true)
        .open(&path)
        .unwrap()
        .set_len(MAX_RAW as u64 + 1)
        .unwrap();
    let original = worker_journal::read_raw(&path).unwrap_err();
    assert_eq!(original.to_string(), "worker journal byte capacity");
    let failure = mapped(&path);
    assert_eq!(failure.status(), 3u64 << 32 | 8);
    assert!(failure.utf8_failure().is_none() && failure.diagnostic().is_none());
    refusals.push(
        json!({"name": "metadata-one-over-limit", "status": failure.status(),
        "actual_sparse_file_length": MAX_RAW + 1, "metadata_precedes_seek_and_data_read": true,
        "no_utf8_owner_published": true}),
    );
    save(
        &directory.join("observations.json"),
        &json!({
            "exact_64mib": maximum, "utf8_before_record_capacity": utf8_before_capacity,
            "original_precedence_refusals": refusals, "per_syscall_buffer_equivalence_claimed": false,
        }),
    );
}
