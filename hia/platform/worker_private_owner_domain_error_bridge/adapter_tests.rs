use super::*;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::error::Error as _;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::{FileTypeExt, MetadataExt, OpenOptionsExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use trnm_worker_task_state_boundary::private_owner::{
    AutomaticSubmission, SharedOwner, TypedSubmission,
};

const HASH: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const SALT: &str = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const LINE: &str = "{\"manual\":true}";
static NEXT: AtomicU64 = AtomicU64::new(0);

struct Temporary(PathBuf);
impl Temporary {
    fn new(label: &str) -> Self {
        let path = std::env::temp_dir().join(format!(
            "owned-domain-{label}-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
}
impl Drop for Temporary {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
fn save(name: &str, value: &Value) {
    let path = PathBuf::from(std::env::var_os("HIA_PRIVATE_OWNER_DOMAIN_OBSERVATIONS").unwrap());
    fs::write(path.join(name), serde_json::to_vec_pretty(value).unwrap()).unwrap();
}
fn open_owned_descriptors(root: &Path) -> usize {
    fs::read_dir("/proc/self/fd")
        .unwrap()
        .filter_map(|entry| fs::read_link(entry.ok()?.path()).ok())
        .filter(|target| target.starts_with(root))
        .count()
}
fn automatic() -> AutomaticSubmission<'static> {
    AutomaticSubmission {
        task_id: 9,
        worker: "worker",
        result_hash: HASH,
        proposed_salt: SALT,
    }
}
fn typed() -> TypedSubmission<'static> {
    TypedSubmission {
        task_id: 9,
        worker: "worker",
        commit_hash: HASH,
        result_hash: HASH,
        salt: SALT,
    }
}

const MAX_LOG: u64 = 64 * 1024 * 1024;
const ALT_SALT: &str = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";
const ALT_HASH: &str = "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd";
const RAW_CASES: &[&str] = &[
    "newline",
    "carriage",
    "privacy-mode",
    "hardlink",
    "fifo",
    "capacity",
    "incomplete",
];
const TYPED_CASES: &[&str] = &["privacy-mode", "hardlink", "fifo", "capacity", "incomplete"];
const AUTO_CASES: &[&str] = &[
    "worker-empty",
    "worker-wide",
    "result-short",
    "result-long",
    "result-invalid",
    "salt-short",
    "salt-long",
    "salt-invalid",
    "argument-precedence",
    "privacy-mode",
    "hardlink",
    "fifo",
    "capacity",
    "incomplete",
    "incomplete-invalid-utf8",
    "empty-row",
    "empty-crlf",
    "empty-after-record",
    "identity-worker",
    "identity-result",
    "tamper-nonce-none",
    "tamper-nonce-wide",
    "tamper-commit-command",
    "tamper-reveal-command",
    "tamper-salt-length",
    "tamper-salt-nonhex",
    "tamper-commit-hash",
    "duplicate-conflict",
];

fn seed_bytes(path: &Path, bytes: &[u8], capacity: Option<u64>) {
    let mut file = OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(path)
        .unwrap();
    file.write_all(bytes).unwrap();
    if let Some(length) = capacity {
        file.set_len(length).unwrap();
    }
    file.sync_all().unwrap();
}
fn shape(root: &Path) -> Value {
    fn visit(root: &Path, path: &Path, rows: &mut Vec<Value>, inodes: &mut Vec<(u64, u64)>) {
        let metadata = fs::symlink_metadata(path).unwrap();
        let key = (metadata.dev(), metadata.ino());
        let group = match inodes.iter().position(|value| *value == key) {
            Some(index) => index,
            None => {
                inodes.push(key);
                inodes.len() - 1
            }
        };
        let kind = if metadata.is_dir() {
            "directory"
        } else if metadata.is_file() {
            "file"
        } else if metadata.file_type().is_fifo() {
            "fifo"
        } else {
            panic!("unexpected task-owned fixture type")
        };
        let mut row = json!({
            "path_hex":hex::encode(path.strip_prefix(root).unwrap().as_os_str().as_bytes()),
            "kind":kind,"mode":metadata.mode() & 0o7777,"nlink":metadata.nlink(),
            "uid":metadata.uid(),"gid":metadata.gid(),"inode_group":group
        });
        if kind == "file" {
            let mut file = File::open(path).unwrap();
            let mut buffer = [0u8; 8192];
            let mut hash = Sha256::new();
            let mut bytes = 0u64;
            loop {
                let n = file.read(&mut buffer).unwrap();
                if n == 0 {
                    break;
                }
                hash.update(&buffer[..n]);
                bytes += n as u64;
            }
            assert_eq!(bytes, metadata.len());
            row["size"] = json!(bytes);
            row["full_sha256"] = json!(hex::encode(hash.finalize()));
            if bytes <= 4096 {
                row["bytes_hex"] = json!(hex::encode(fs::read(path).unwrap()));
            }
        }
        rows.push(row);
        if kind == "directory" {
            let mut children: Vec<_> = fs::read_dir(path)
                .unwrap()
                .map(|entry| entry.unwrap().path())
                .collect();
            children.sort();
            for child in children {
                visit(root, &child, rows, inodes);
            }
        }
    }
    let mut rows = Vec::new();
    visit(root, root, &mut rows, &mut Vec::new());
    json!(rows)
}
fn utf8(error: &std::str::Utf8Error) -> Value {
    json!({"display":error.to_string(),"debug":format!("{error:?}"),"valid_up_to":error.valid_up_to(),
           "error_len":error.error_len(),"source":error.source().map(ToString::to_string)})
}
fn observe(error: &anyhow::Error) -> Value {
    json!({
        "display":error.to_string(),"alternate_display":format!("{error:#}"),
        "debug":format!("{error:?}"),"alternate_debug":format!("{error:#?}"),
        "static_str_downcast":error.downcast_ref::<&'static str>().copied(),
        "String_downcast":error.downcast_ref::<String>(),
        "utf8_downcast":error.downcast_ref::<std::str::Utf8Error>().map(utf8),
        "root_utf8_downcast":error.root_cause().downcast_ref::<std::str::Utf8Error>().map(utf8),
        "root_display":error.root_cause().to_string(),"root_debug":format!("{:?}",error.root_cause()),
        "chain":error.chain().map(|cause|json!({"display":cause.to_string(),"debug":format!("{cause:?}"),
                    "source":cause.source().map(ToString::to_string),
                    "utf8":cause.downcast_ref::<std::str::Utf8Error>().map(utf8)})).collect::<Vec<_>>(),
        "backtrace_status":format!("{:?}",error.backtrace().status())
    })
}
fn private_failure(root: &Path, case: &str, automatic: bool) -> PathBuf {
    fs::create_dir(root).unwrap();
    let path = root.join("journal");
    match case {
        "privacy-mode" => {
            seed_bytes(&path, b"", None);
            fs::set_permissions(&path, fs::Permissions::from_mode(0o640)).unwrap();
        }
        "hardlink" => {
            seed_bytes(&path, b"", None);
            fs::hard_link(&path, root.join("alias")).unwrap();
        }
        "fifo" => {
            rustix::fs::mkfifoat(
                rustix::fs::CWD,
                &path,
                rustix::fs::Mode::RUSR | rustix::fs::Mode::WUSR,
            )
            .unwrap();
        }
        "capacity" => {
            seed_bytes(&path, b"", Some(MAX_LOG + u64::from(automatic)));
        }
        "incomplete" => {
            seed_bytes(&path, b"incomplete", None);
        }
        _ => panic!("unknown private domain fixture"),
    }
    path
}
fn raw_typed_original(kind: &str, path: &Path, line: &str) -> anyhow::Result<()> {
    match kind {
        "raw" => crate::append_private_manual_submission(path, line),
        "typed" => crate::append_submission(path, 9, "worker", HASH, HASH, SALT),
        _ => panic!("unknown manual entry"),
    }
}
fn raw_typed_native(
    kind: &str,
    path: &Path,
    line: &str,
) -> (anyhow::Error, NativeStatus, Vec<u64>) {
    let owner = SharedOwner::new();
    match kind {
        "raw" => {
            let out = owner.append_raw(path, line).unwrap();
            (from_raw(&out).unwrap(), out.status(), out.words().to_vec())
        }
        "typed" => {
            let out = owner.append_typed(path, typed()).unwrap();
            (
                from_typed(&out).unwrap(),
                out.status(),
                out.words().to_vec(),
            )
        }
        _ => panic!("unknown manual entry"),
    }
}
fn record(worker: &str, result: &str, salt: &str) -> crate::SubmissionRecord {
    let commit = crate::commitment(9, result, salt, worker);
    crate::SubmissionRecord {
        ts_unix_ms: u128::MAX,
        task_id: 9,
        worker: worker.into(),
        nonce: Some(9),
        commit_hash: commit.clone(),
        result_hash: result.into(),
        salt_hex: salt.into(),
        commit_cmd: crate::workflow_ops::commit_template(9, worker, &commit, 9),
        reveal_cmd: crate::workflow_ops::reveal_template(9, result, salt),
    }
}
fn encoded(record: &crate::SubmissionRecord) -> Vec<u8> {
    let mut row = serde_json::to_vec(record).unwrap();
    row.push(b'\n');
    row
}
#[derive(Debug, PartialEq, Eq)]
struct Input {
    worker: String,
    result: String,
    salt: String,
}
impl Input {
    fn new() -> Self {
        Self {
            worker: "worker".into(),
            result: HASH.into(),
            salt: SALT.into(),
        }
    }
    fn borrowed(&self) -> AutomaticSubmission<'_> {
        AutomaticSubmission {
            task_id: 9,
            worker: &self.worker,
            result_hash: &self.result,
            proposed_salt: &self.salt,
        }
    }
}
fn automatic_case(root: &Path, case: &str) -> (PathBuf, Input, u32) {
    let mut input = Input::new();
    if ["privacy-mode", "hardlink", "fifo", "capacity", "incomplete"].contains(&case) {
        let detail = match case {
            "privacy-mode" | "hardlink" | "fifo" => 4,
            "capacity" => 5,
            "incomplete" => 6,
            _ => unreachable!(),
        };
        return (private_failure(root, case, true), input, detail);
    }
    fs::create_dir(root).unwrap();
    let path = root.join("journal");
    let mut history = Vec::new();
    let detail = match case {
        "worker-empty" => {
            input.worker.clear();
            1
        }
        "worker-wide" => {
            input.worker = "w".repeat(4097);
            1
        }
        "result-short" => {
            input.result.pop();
            2
        }
        "result-long" => {
            input.result.push('a');
            2
        }
        "result-invalid" => {
            input.result = "g".repeat(64);
            2
        }
        "salt-short" => {
            input.salt.pop();
            3
        }
        "salt-long" => {
            input.salt.push('b');
            3
        }
        "salt-invalid" => {
            input.salt = "g".repeat(64);
            3
        }
        "argument-precedence" => {
            input.worker.clear();
            input.result.clear();
            input.salt.clear();
            1
        }
        "incomplete-invalid-utf8" => {
            history.extend_from_slice(b"prefix\xe1\x80");
            6
        }
        "empty-row" => {
            history.push(b'\n');
            8
        }
        "empty-crlf" => {
            history.extend_from_slice(b"\r\n");
            8
        }
        "empty-after-record" => {
            let mut prior = record("worker", HASH, SALT);
            prior.task_id = 8;
            history = encoded(&prior);
            history.push(b'\n');
            8
        }
        "identity-worker" => {
            history = encoded(&record("other", HASH, SALT));
            10
        }
        "identity-result" => {
            history = encoded(&record("worker", ALT_HASH, SALT));
            10
        }
        "duplicate-conflict" => {
            history = encoded(&record("worker", HASH, SALT));
            history.extend_from_slice(&encoded(&record("worker", HASH, ALT_SALT)));
            12
        }
        name if name.starts_with("tamper-") => {
            let mut prior = record("worker", HASH, SALT);
            match name {
                "tamper-nonce-none" => prior.nonce = None,
                "tamper-nonce-wide" => prior.nonce = Some(u64::MAX),
                "tamper-commit-command" => prior.commit_cmd.push('x'),
                "tamper-reveal-command" => prior.reveal_cmd.push('x'),
                "tamper-salt-length" => {
                    prior.salt_hex.pop();
                }
                "tamper-salt-nonhex" => prior.salt_hex = "g".repeat(64),
                "tamper-commit-hash" => prior.commit_hash = ALT_HASH.into(),
                _ => panic!("unknown tampered field"),
            }
            history = encoded(&prior);
            11
        }
        _ => panic!("unknown automatic domain fixture"),
    };
    if detail <= 3 {
        return (root.join("never-created/child/journal"), input, detail);
    }
    seed_bytes(&path, &history, None);
    (path, input, detail)
}

#[test]
fn complete_raw_and_typed_literal_domain_errors_match() {
    let temporary = Temporary::new("manual");
    let mut observations = Vec::new();
    for (kind, cases) in [("raw", RAW_CASES), ("typed", TYPED_CASES)] {
        for (index, case) in cases.iter().enumerate() {
            let pair = temporary.0.join(format!("{kind}-{index}"));
            fs::create_dir(&pair).unwrap();
            let left = pair.join("original");
            let right = pair.join("native");
            let line = match *case {
                "newline" => "one\ntwo",
                "carriage" => "one\rtwo",
                _ => LINE,
            };
            let (a, b) = if ["newline", "carriage"].contains(case) {
                fs::create_dir(&left).unwrap();
                fs::create_dir(&right).unwrap();
                (
                    left.join("never-created/journal"),
                    right.join("never-created/journal"),
                )
            } else {
                (
                    private_failure(&left, case, false),
                    private_failure(&right, case, false),
                )
            };
            let before = shape(&left);
            assert_eq!(before, shape(&right));
            let expected = raw_typed_original(kind, &a, line).unwrap_err();
            let (actual, status, words) = raw_typed_native(kind, &b, line);
            assert_eq!(observe(&expected), observe(&actual), "{kind}/{case}");
            assert!(expected.downcast_ref::<&'static str>().is_some());
            assert_eq!(expected.chain().count(), 1);
            assert_eq!(before, shape(&left));
            assert_eq!(before, shape(&right));
            assert_eq!(open_owned_descriptors(&pair), 0);
            observations.push(json!({"name":format!("{kind}/{case}"),"entry":kind,"case":case,
                "original":observe(&expected),"candidate":observe(&actual),"detail":status.detail,
                "native_words":words,"before":before,"File_effects_unchanged":true,"owned_descriptors":0}));
        }
    }
    save(
        "manual.json",
        &json!({"cases":observations,"pairs":12,"unchanged_complete_originals":true,
        "all_file_bytes_stream_hashed":true,"native_path_replacement_branch_executed":false}),
    );
}

#[test]
fn complete_automatic_literal_domain_errors_match() {
    let temporary = Temporary::new("automatic");
    let mut observations = Vec::new();
    for (index, case) in AUTO_CASES.iter().enumerate() {
        let pair = temporary.0.join(format!("case-{index}"));
        fs::create_dir(&pair).unwrap();
        let left = pair.join("original");
        let right = pair.join("native");
        let (a, input, detail) = automatic_case(&left, case);
        let (b, other, other_detail) = automatic_case(&right, case);
        assert_eq!(input, other);
        assert_eq!(detail, other_detail);
        let before = shape(&left);
        assert_eq!(before, shape(&right));
        let expected =
            crate::journal_automatic_submission(&a, 9, &input.worker, &input.result, &input.salt)
                .unwrap_err();
        let outcome = SharedOwner::new().automatic(&b, input.borrowed()).unwrap();
        assert_eq!(
            outcome.status(),
            NativeStatus {
                category: Category::Domain,
                detail
            }
        );
        let actual = from_automatic(&outcome).unwrap();
        assert_eq!(observe(&expected), observe(&actual), "{case}");
        assert!(expected.downcast_ref::<&'static str>().is_some());
        assert_eq!(before, shape(&left));
        assert_eq!(before, shape(&right));
        assert_eq!(open_owned_descriptors(&pair), 0);
        observations.push(
            json!({"name":case,"detail":detail,"original":observe(&expected),
            "candidate":observe(&actual),"native_words":outcome.words().to_vec(),
            "before":before,"File_effects_unchanged":true,"owned_descriptors":0}),
        );
    }
    save(
        "automatic.json",
        &json!({"cases":observations,"pairs":28,"unchanged_complete_original":true,
        "all_file_bytes_stream_hashed":true,"record_timestamp_fixture":u128::MAX.to_string(),
        "native_path_replacement_branches_executed":false,"post_encoding_capacity_history_executed":false}),
    );
}

#[test]
fn actual_complete_utf8_failures_retain_genuine_type_and_positions() {
    let temporary = Temporary::new("utf8");
    let mut observations = Vec::new();
    let prefixes = [
        Vec::new(),
        b"prefix".to_vec(),
        "界😀".as_bytes().to_vec(),
        vec![b'x'; 4096],
        vec![b'x'; 65537],
    ];
    let mut suffixes: Vec<Vec<u8>> = (0x80..=0xff).map(|value| vec![value]).collect();
    suffixes.push(vec![0xe1, 0x80, b'x']);
    suffixes.push(vec![0xf1, 0x80, 0x80, b'x']);
    let mut lengths = std::collections::BTreeSet::new();
    for (pi, prefix) in prefixes.iter().enumerate() {
        for (si, suffix) in suffixes.iter().enumerate() {
            let pair = temporary.0.join(format!("case-{pi}-{si}"));
            fs::create_dir(&pair).unwrap();
            let a = pair.join("original");
            let b = pair.join("native");
            let mut history = prefix.clone();
            history.extend_from_slice(suffix);
            history.push(b'\n');
            seed_bytes(&a, &history, None);
            seed_bytes(&b, &history, None);
            let expected =
                crate::journal_automatic_submission(&a, 9, "worker", HASH, SALT).unwrap_err();
            let original_utf8 = expected.downcast_ref::<std::str::Utf8Error>().unwrap();
            let outcome = SharedOwner::new().automatic(&b, automatic()).unwrap();
            assert_eq!(
                outcome.status(),
                NativeStatus {
                    category: Category::Domain,
                    detail: 7
                }
            );
            assert_eq!(outcome.words()[32], original_utf8.valid_up_to() as u64);
            assert_eq!(
                outcome.words()[33],
                original_utf8.error_len().unwrap() as u64
            );
            let actual = from_automatic(&outcome).unwrap();
            assert_eq!(
                observe(&expected),
                observe(&actual),
                "prefix {pi}/suffix {si}"
            );
            assert_eq!(original_utf8.valid_up_to(), prefix.len());
            lengths.insert(original_utf8.error_len().unwrap());
            assert_eq!(fs::read(&a).unwrap(), history);
            assert_eq!(fs::read(&b).unwrap(), history);
            assert_eq!(open_owned_descriptors(&pair), 0);
            let saved = observe(&actual);
            drop(outcome);
            assert_eq!(saved, observe(&actual));
            observations.push(json!({"name":format!("{pi}/{si}"),"history_bytes":history.len(),
                "history_sha256":hex::encode(Sha256::digest(&history)),"original":observe(&expected),
                "candidate":saved,"genuine_field_values_from_same_native_invocation":true,
                "journal_unchanged":true,"error_survived_outcome_drop":true}));
            fs::remove_dir_all(&pair).unwrap();
        }
    }
    assert_eq!(lengths, [1, 2, 3].into_iter().collect());
    save(
        "utf8.json",
        &json!({"cases":observations,"pairs":650,"error_lengths":lengths,
        "complete_original_function_used":true,"adapter_received_original_history":false,
        "position_construction_uses_classified_buffer":true,"allocator_time_equivalence":false}),
    );
}

#[test]
fn unknown_domains_and_unavailable_utf8_diagnostics_are_refused() {
    let mut controls = Vec::new();
    for (history, position, length) in [
        (0, 0, 1),
        (MAX_LOG + 1, 0, 1),
        (10, 0, 0),
        (10, 0, 4),
        (10, 10, 1),
        (10, 9, 1),
        (10, u64::MAX, 2),
        (MAX_LOG, MAX_LOG, 1),
        (10, 8, 2),
        (10, 7, 3),
    ] {
        let error = genuine_utf8_error(history, position, length).unwrap_err();
        controls.push(json!({"history":history,"position":position,"length":length,"reason":error.to_string()}));
    }
    for detail in [0, 3, 7, 99, u32::MAX] {
        assert!(raw_domain(NativeStatus {
            category: Category::Domain,
            detail
        })
        .is_err());
    }
    for category in [
        Category::StandardIo,
        Category::RustixIo,
        Category::Clock,
        Category::Allocation,
        Category::Abi,
        Category::Composition,
        Category::Success,
    ] {
        assert!(raw_domain(NativeStatus {
            category,
            detail: 1
        })
        .is_err());
    }
    let temporary = Temporary::new("refusals");
    let owner = SharedOwner::new();
    assert!(from_raw(&owner.append_raw(&temporary.0.join("raw"), LINE).unwrap()).is_err());
    assert!(from_typed(
        &owner
            .append_typed(&temporary.0.join("typed"), typed())
            .unwrap()
    )
    .is_err());
    assert!(from_automatic(
        &owner
            .automatic(&temporary.0.join("success"), automatic())
            .unwrap()
    )
    .is_err());
    let io_path = temporary.0.join("directory");
    fs::create_dir(&io_path).unwrap();
    let io = owner.automatic(&io_path, automatic()).unwrap();
    assert!(from_automatic(&io).is_err());
    let json_path = temporary.0.join("json");
    seed_bytes(&json_path, b"{\n", None);
    let mut json_outcome = owner.automatic(&json_path, automatic()).unwrap();
    assert_eq!(
        json_outcome.status(),
        NativeStatus {
            category: Category::Domain,
            detail: 9
        }
    );
    assert!(json_outcome.diagnostic().is_some());
    assert!(from_automatic(&json_outcome).is_err());
    json_outcome.try_release().unwrap();
    save(
        "refusals.json",
        &json!({"copied_utf8_controls":controls,"copied_manual_status_refusals":12,
        "actual_unrelated_refusals":5,"copied_native_record_executed":false,"owned_JSON_mapping_released":true,
        "unreachable_incomplete_utf8_None_refused":true}),
    );
}

#[test]
fn genuine_errors_outlive_outcomes_and_absent_journal_paths() {
    let temporary = Temporary::new("lifetime");
    let a = temporary.0.join("original");
    let b = temporary.0.join("native");
    seed_bytes(&a, b"prefix\xe1\x80x\n", None);
    seed_bytes(&b, b"prefix\xe1\x80x\n", None);
    let expected = crate::journal_automatic_submission(&a, 9, "worker", HASH, SALT).unwrap_err();
    let mut outcome = SharedOwner::new().automatic(&b, automatic()).unwrap();
    let fields = outcome.words().to_vec();
    fs::remove_file(&b).unwrap();
    let actual = from_automatic(&outcome).unwrap();
    assert_eq!(observe(&expected), observe(&actual));
    let before = observe(&actual);
    assert!(SharedOwner::new()
        .append_raw(&temporary.0.join("followup"), LINE)
        .unwrap()
        .status()
        .is_success());
    assert_eq!(fields, outcome.words().to_vec());
    outcome.try_release().unwrap();
    drop(outcome);
    assert_eq!(observe(&actual), before);
    assert!(!b.exists());
    let original_owned = expected.downcast::<std::str::Utf8Error>().unwrap();
    let actual_owned = actual.downcast::<std::str::Utf8Error>().unwrap();
    assert_eq!(original_owned, actual_owned);
    let raw_expected =
        crate::append_private_manual_submission(&temporary.0.join("bad-original"), "a\nb")
            .unwrap_err();
    let raw_outcome = SharedOwner::new()
        .append_raw(&temporary.0.join("bad-native"), "a\nb")
        .unwrap();
    let raw_actual = from_raw(&raw_outcome).unwrap();
    assert_eq!(
        raw_expected.downcast::<&'static str>().unwrap(),
        raw_actual.downcast::<&'static str>().unwrap()
    );
    assert_eq!(open_owned_descriptors(&temporary.0), 0);
    save(
        "lifetime.json",
        &json!({"utf8":utf8(&actual_owned),"path_absent_during_error_reconstruction":true,
        "error_survived_outcome_release_and_owner_reuse":true,"actual_owned_utf8_downcast_equal":true,
        "actual_owned_static_str_downcast_equal":true,"same_invocation_fields_unchanged":true,
        "journal_reread_by_adapter":false,"owned_descriptors":0}),
    );
}
