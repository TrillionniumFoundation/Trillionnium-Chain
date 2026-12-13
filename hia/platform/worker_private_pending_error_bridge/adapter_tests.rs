use super::*;
use crate::private_automatic_continuation::{LockObservation, Owner, Pending, ReleaseObservation};
use serde::Deserialize;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::cell::Cell;
use std::collections::BTreeSet;
use std::error::Error as _;
use std::ffi::OsStr;
use std::fs::{self, File, OpenOptions};
use std::io::{BufRead, BufReader, Read, Write};
use std::os::fd::AsRawFd;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::{symlink, FileTypeExt, MetadataExt, OpenOptionsExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use trnm_worker_task_state_boundary::private_owner::AutomaticSubmission;

static SERIAL: AtomicU64 = AtomicU64::new(0);
const HASH: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const SALT: &str = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const MAX_LOG: u64 = 64 * 1024 * 1024;
const ALT_SALT: &str = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";
const ALT_HASH: &str = "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd";

struct Scratch(PathBuf);
impl Scratch {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "trnm-private-pending-error-{}-{}",
            std::process::id(),
            SERIAL.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
    fn path(&self, name: &str) -> PathBuf {
        self.0.join(name)
    }
}
impl Drop for Scratch {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}
fn seed(path: &Path, history: &[u8]) {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)
        .unwrap();
    file.write_all(history).unwrap();
    file.sync_all().unwrap();
}
fn request() -> AutomaticSubmission<'static> {
    AutomaticSubmission {
        task_id: 7,
        worker: "worker",
        result_hash: HASH,
        proposed_salt: SALT,
    }
}
fn report(name: &str, observation: &Value) {
    let root = PathBuf::from(std::env::var_os("HIA_PRIVATE_PENDING_ERROR_OBSERVATIONS").unwrap());
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(name))
        .unwrap();
    serde_json::to_writer(&mut file, observation).unwrap();
    file.write_all(b"\n").unwrap();
}
fn serde_observation(error: &serde_json::Error) -> Value {
    json!({
        "display": error.to_string(),
        "debug": format!("{error:?}"),
        "category": format!("{:?}", error.classify()),
        "line": error.line(), "column": error.column(),
        "io_error_kind": error.io_error_kind().map(|kind| format!("{kind:?}")),
        "source": std::error::Error::source(error).map(ToString::to_string),
        "is_data": error.is_data(), "is_syntax": error.is_syntax(),
        "is_eof": error.is_eof(), "is_io": error.is_io(),
    })
}
fn mapped(address: u64, buffer: &mut [u8]) -> bool {
    let mut file = File::open("/proc/self/maps").unwrap();
    let mut used = 0;
    loop {
        assert!(used < buffer.len(), "mapping observation buffer exhausted");
        let count = file.read(&mut buffer[used..]).unwrap();
        if count == 0 {
            break;
        }
        used += count;
    }
    std::str::from_utf8(&buffer[..used])
        .unwrap()
        .lines()
        .any(|line| {
            let (begin, end) = line.split_once(' ').unwrap().0.split_once('-').unwrap();
            u64::from_str_radix(begin, 16).unwrap() <= address
                && address < u64::from_str_radix(end, 16).unwrap()
        })
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CorpusRow {
    name: String,
    request_hex: String,
}
struct Arguments<'a> {
    task: u64,
    worker: &'a str,
    result: &'a str,
    salt: &'a str,
    history: &'a [u8],
}
fn arguments(raw: &[u8]) -> Result<Arguments<'_>, &'static str> {
    if raw.len() < 48 || &raw[..8] != b"WARPQ001" {
        return Err("not a complete original-call frame");
    }
    let mut ranges = Vec::new();
    let mut at = 48usize;
    for offset in [16, 24, 32, 40] {
        let length = usize::try_from(word(raw, offset)).map_err(|_| "frame length exceeds host")?;
        let end = at.checked_add(length).ok_or("frame extent overflow")?;
        if end > raw.len() {
            return Err("truncated original-call frame");
        }
        ranges.push(at..end);
        at = end;
    }
    if at != raw.len() {
        return Err("frame has a trailing extent");
    }
    Ok(Arguments {
        task: word(raw, 8),
        worker: std::str::from_utf8(&raw[ranges[0].clone()])
            .map_err(|_| "worker is not a Rust string")?,
        result: std::str::from_utf8(&raw[ranges[1].clone()])
            .map_err(|_| "result is not a Rust string")?,
        salt: std::str::from_utf8(&raw[ranges[2].clone()])
            .map_err(|_| "salt is not a Rust string")?,
        history: &raw[ranges[3].clone()],
    })
}

const IO_CASES: &[&str] = &[
    "parent-file",
    "ancestor-file",
    "parent-link-file",
    "parent-link-missing",
    "parent-link-loop",
    "leaf-directory",
    "leaf-link",
    "leaf-link-missing",
    "leaf-link-loop",
    "leaf-too-long",
    "parent-too-long",
    "leaf-nul-new-parent",
    "parent-nul",
    "empty-path",
    "nonutf8-parent-file",
    "nonutf8-leaf-link",
];
fn raw_path(root: &Path, tail: &[u8]) -> PathBuf {
    root.join(OsStr::from_bytes(tail))
}
fn io_setup(root: &Path, case: &str) -> PathBuf {
    fs::create_dir(root).unwrap();
    let journal = root.join("journal");
    match case {
        "parent-file" => {
            seed_io(&root.join("blocked"));
            root.join("blocked/journal")
        }
        "ancestor-file" => {
            seed_io(&root.join("blocked"));
            root.join("blocked/child/journal")
        }
        "parent-link-file" => {
            seed_io(&root.join("target"));
            symlink("target", root.join("parent")).unwrap();
            root.join("parent/journal")
        }
        "parent-link-missing" => {
            symlink("missing", root.join("parent")).unwrap();
            root.join("parent/journal")
        }
        "parent-link-loop" => {
            symlink("parent", root.join("parent")).unwrap();
            root.join("parent/journal")
        }
        "leaf-directory" => {
            fs::create_dir(&journal).unwrap();
            fs::set_permissions(&journal, fs::Permissions::from_mode(0o700)).unwrap();
            journal
        }
        "leaf-link" => {
            seed_io(&root.join("target"));
            symlink("target", &journal).unwrap();
            journal
        }
        "leaf-link-missing" => {
            symlink("missing", &journal).unwrap();
            journal
        }
        "leaf-link-loop" => {
            symlink("journal", &journal).unwrap();
            journal
        }
        "leaf-too-long" => root.join("x".repeat(256)),
        "parent-too-long" => root.join("x".repeat(256)).join("journal"),
        "leaf-nul-new-parent" => raw_path(root, b"new/sub/jo\0urnal"),
        "parent-nul" => raw_path(root, b"new/pa\0rent/journal"),
        "empty-path" => PathBuf::new(),
        "nonutf8-parent-file" => {
            let parent = raw_path(root, b"blocked-\xff");
            seed_io(&parent);
            parent.join("journal")
        }
        "nonutf8-leaf-link" => {
            seed_io(&root.join("target"));
            let path = raw_path(root, b"journal-\xff");
            symlink("target", &path).unwrap();
            path
        }
        _ => panic!("unknown owned I/O fixture"),
    }
}
fn io_shape(root: &Path) -> Value {
    fn visit(root: &Path, path: &Path, rows: &mut Vec<Value>) {
        let metadata = fs::symlink_metadata(path).unwrap();
        let kind = if metadata.file_type().is_symlink() {
            "symlink"
        } else if metadata.is_dir() {
            "directory"
        } else {
            assert!(metadata.is_file());
            "file"
        };
        let mut row = json!({
            "path_hex": hex::encode(path.strip_prefix(root).unwrap().as_os_str().as_bytes()),
            "kind": kind, "mode": metadata.mode() & 0o7777, "nlink": metadata.nlink(),
            "uid": metadata.uid(), "gid": metadata.gid(),
        });
        if kind == "file" {
            row["bytes_hex"] = json!(hex::encode(fs::read(path).unwrap()));
            row["size"] = json!(metadata.len());
        } else if kind == "symlink" {
            row["target_hex"] = json!(hex::encode(
                fs::read_link(path).unwrap().as_os_str().as_bytes()
            ));
        }
        rows.push(row);
        if kind == "directory" {
            let mut children: Vec<_> = fs::read_dir(path)
                .unwrap()
                .map(|entry| entry.unwrap().path())
                .collect();
            children.sort();
            for child in children {
                visit(root, &child, rows);
            }
        }
    }
    let mut rows = Vec::new();
    visit(root, root, &mut rows);
    json!(rows)
}
fn seed_io(path: &Path) {
    let mut file = OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(path)
        .unwrap();
    file.write_all(b"fixture\n").unwrap();
    file.sync_all().unwrap();
}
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
fn domain_shape(root: &Path) -> Value {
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

fn utf8_observation(error: &std::str::Utf8Error) -> Value {
    json!({"display":error.to_string(),"debug":format!("{error:?}"),
           "valid_up_to":error.valid_up_to(),"error_len":error.error_len(),
           "source":error.source().map(ToString::to_string)})
}
fn std_observation(error: &std::io::Error) -> Value {
    json!({"display":error.to_string(),"debug":format!("{error:?}"),"kind":format!("{:?}",error.kind()),
           "raw_os_error":error.raw_os_error(),"source":error.source().map(ToString::to_string),
           "inner":error.get_ref().map(ToString::to_string)})
}
fn rustix_observation(error: &rustix::io::Errno) -> Value {
    json!({"display":error.to_string(),"debug":format!("{error:?}"),"raw_os_error":error.raw_os_error(),
           "source":error.source().map(ToString::to_string)})
}
fn observe(error: &anyhow::Error) -> Value {
    json!({
        "display":error.to_string(),"alternate_display":format!("{error:#}"),
        "debug":format!("{error:?}"),"alternate_debug":format!("{error:#?}"),
        "static_str_downcast":error.downcast_ref::<&'static str>().copied(),
        "String_downcast":error.downcast_ref::<String>(),
        "serde_downcast":error.downcast_ref::<serde_json::Error>().map(serde_observation),
        "utf8_downcast":error.downcast_ref::<std::str::Utf8Error>().map(utf8_observation),
        "std_downcast":error.downcast_ref::<std::io::Error>().map(std_observation),
        "rustix_downcast":error.downcast_ref::<rustix::io::Errno>().map(rustix_observation),
        "root_serde_downcast":error.root_cause().downcast_ref::<serde_json::Error>().map(serde_observation),
        "root_utf8_downcast":error.root_cause().downcast_ref::<std::str::Utf8Error>().map(utf8_observation),
        "root_std_downcast":error.root_cause().downcast_ref::<std::io::Error>().map(std_observation),
        "root_rustix_downcast":error.root_cause().downcast_ref::<rustix::io::Errno>().map(rustix_observation),
        "root_display":error.root_cause().to_string(),"root_debug":format!("{:?}",error.root_cause()),
        "chain":error.chain().map(|cause| json!({
            "display":cause.to_string(),"debug":format!("{cause:?}"),
            "source":cause.source().map(ToString::to_string),
            "serde":cause.downcast_ref::<serde_json::Error>().map(serde_observation),
            "utf8":cause.downcast_ref::<std::str::Utf8Error>().map(utf8_observation),
            "std":cause.downcast_ref::<std::io::Error>().map(std_observation),
            "rustix":cause.downcast_ref::<rustix::io::Errno>().map(rustix_observation),
        })).collect::<Vec<_>>(),
        "backtrace_status":format!("{:?}",error.backtrace().status()),
    })
}
fn pending_failure<'a>(
    path: &'a Path,
    submission: AutomaticSubmission<'_>,
    release: &'a Cell<Option<ReleaseObservation>>,
) -> Pending<'a> {
    let value = Owner::global()
        .prepare_automatic(path, submission, Some(release))
        .unwrap();
    let value = match value.phase() {
        Phase::NeedsResources => value.acquire().unwrap(),
        Phase::RequestError => value,
        other => panic!("error fixture reached {other:?} during preparation"),
    };
    assert!(matches!(
        value.phase(),
        Phase::RequestError | Phase::FailureHeld
    ));
    assert_eq!(value.sampled_clock_calls(), 0);
    value
}
fn held(pending: &Pending<'_>, release: &Cell<Option<ReleaseObservation>>) -> Value {
    let owner = Owner::global();
    assert!(release.get().is_none());
    let has_guard = pending.phase() == Phase::FailureHeld;
    if has_guard {
        assert_eq!(owner.lock_observation(), LockObservation::Held);
        assert_eq!(owner.is_poisoned(), Some(false));
        assert!(pending.native_context_held());
        assert_eq!(owner.native_context_state(), 1);
    } else {
        assert_eq!(pending.phase(), Phase::RequestError);
        assert!(matches!(
            owner.lock_observation(),
            LockObservation::Uninitialized | LockObservation::Available
        ));
        assert!(!pending.native_context_held());
        assert_eq!(owner.native_context_state(), 0);
    }
    let failure = pending.failure().unwrap();
    let history = failure.actual_history_bytes();
    let diagnostic = failure.actual_diagnostic();
    json!({
        "phase":format!("{:?}",failure.stage()),"operation_stage":failure.operation_stage(),
        "category":format!("{:?}",failure.status().category),"detail":failure.status().detail,
        "rust_lock":format!("{:?}",owner.lock_observation()),"rust_poison":owner.is_poisoned(),
        "native_context_state":owner.native_context_state(),"file_fd":pending.file().map(|fd|fd.as_raw_fd()),
        "history_bytes":history.map(<[u8]>::len),"history_sha256":history.map(|bytes|hex::encode(Sha256::digest(bytes))),
        "diagnostic_bytes":diagnostic.map(<[u8]>::len),
        "diagnostic_sha256":diagnostic.map(|bytes|hex::encode(Sha256::digest(bytes))),
        "diagnostic_decoded":diagnostic.map(|raw| checked_diagnostic(raw).unwrap().unexpected_str),
        "sampled_clock_calls":pending.sampled_clock_calls(),
    })
}
fn map_and_drop(
    pending: Pending<'_>,
    release: &Cell<Option<ReleaseObservation>>,
) -> (anyhow::Error, Value) {
    let before = held(&pending, release);
    let error = map_pending_failure(&pending.failure().unwrap()).unwrap();
    assert_eq!(held(&pending, release), before);
    let representation = observe(&error);
    let had_file = pending.file().is_some();
    let has_guard = pending.phase() == Phase::FailureHeld;
    drop(pending);
    let observed = release.get().expect("actual native destructor observation");
    assert!(!observed.during_unwind);
    assert_eq!(observed.native_status, 0);
    assert_eq!(observed.native.mapping_release_return, 0);
    assert_eq!(observed.native.context_after_release, 0);
    if has_guard {
        assert_eq!(
            observed.rust_lock_before_native_release,
            LockObservation::Held
        );
        assert_eq!(
            observed.rust_lock_after_native_release,
            LockObservation::Held
        );
        assert_eq!(observed.native.context_before_close, 1);
        assert_eq!(observed.native.context_after_close, 1);
    }
    if had_file {
        assert_eq!(observed.native.file_close_return, 0);
        assert_eq!(observed.native.fd_after_close, -9);
    }
    let owner = Owner::global();
    assert_eq!(owner.native_context_state(), 0);
    assert!(matches!(
        owner.lock_observation(),
        LockObservation::Uninitialized | LockObservation::Available
    ));
    assert_ne!(owner.is_poisoned(), Some(true));
    assert_eq!(observe(&error), representation);
    (
        error,
        json!({"before_mapper":before,"after_mapper_before_drop":before,
                 "native_release":format!("{observed:?}"),"error_survived_actual_drop":true}),
    )
}

#[test]
fn live_borrowed_json_matches_the_complete_original_corpus() {
    let corpus = File::open(std::env::var_os("HIA_PRIVATE_PENDING_ERROR_CORPUS").unwrap()).unwrap();
    let mut total = 0;
    let mut pairs = 0;
    let mut exclusions = 0;
    let mut codes = BTreeSet::new();
    for (index, line) in BufReader::new(corpus).lines().enumerate() {
        let row: CorpusRow = serde_json::from_str(&line.unwrap()).unwrap();
        let raw = hex::decode(&row.request_hex).unwrap();
        total += 1;
        let args = match arguments(&raw) {
            Ok(value) => value,
            Err(reason) => {
                exclusions += 1;
                report(
                    &format!("json-case-{index:04}.json"),
                    &json!({"name":row.name,
                    "scope":"not representable by original Rust arguments","reason":reason,
                    "native_executed":false}),
                );
                continue;
            }
        };
        let scratch = Scratch::new();
        let old = scratch.path("original");
        seed(&old, args.history);
        let original = crate::journal_automatic_submission(
            &old,
            args.task,
            args.worker,
            args.result,
            args.salt,
        );
        let expected = match original {
            Err(error) if error.is::<serde_json::Error>() => error,
            other => {
                exclusions += 1;
                report(
                    &format!("json-case-{index:04}.json"),
                    &json!({"name":row.name,
                    "scope":"original complete operation has no Serde JSON error",
                    "original_success":other.is_ok(),"original_error":other.err().as_ref().map(observe),
                    "native_executed":false}),
                );
                continue;
            }
        };
        let path = scratch.path("native");
        seed(&path, args.history);
        let release = Cell::new(None);
        let pending = pending_failure(
            &path,
            AutomaticSubmission {
                task_id: args.task,
                worker: args.worker,
                result_hash: args.result,
                proposed_salt: args.salt,
            },
            &release,
        );
        let failure = pending.failure().unwrap();
        assert_eq!(
            failure.status(),
            NativeStatus {
                category: Category::Domain,
                detail: 9
            }
        );
        assert_eq!(failure.actual_history_bytes().unwrap(), args.history);
        let code = word(failure.actual_diagnostic().unwrap(), 104);
        codes.insert(code);
        let (actual, custody) = map_and_drop(pending, &release);
        let expected_observation = observe(&expected);
        let actual_observation = observe(&actual);
        assert_eq!(actual_observation, expected_observation, "{}", row.name);
        assert_eq!(fs::read(&old).unwrap(), args.history);
        assert_eq!(fs::read(&path).unwrap(), args.history);
        let owned = actual.downcast::<serde_json::Error>().unwrap();
        assert_eq!(
            serde_observation(&owned),
            serde_observation(expected.downcast_ref().unwrap())
        );
        report(
            &format!("json-case-{index:04}.json"),
            &json!({"name":row.name,
            "scope":"same-invocation borrowed JSON error","native_executed":true,"code":code,
            "original":expected_observation,"candidate":actual_observation,"custody":custody,
            "journal_unchanged":true,"owned_downcast_after_actual_drop":true,"equal":true}),
        );
        pairs += 1;
    }
    let required: BTreeSet<_> = (1..=19).filter(|code| *code != 13).chain(40..=46).collect();
    assert_eq!(codes, required);
    assert_eq!(total, pairs + exclusions);
    report(
        "json-coverage.json",
        &json!({"total":total,"pairs":pairs,"exclusions":exclusions,"codes":codes,
        "complete_original_function_used":true,"all_corpus_rows_accounted":true,"same_live_pending":true}),
    );
}

#[test]
fn genuine_utf8_uses_actual_held_history_for_all_error_widths() {
    let scratch = Scratch::new();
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
    let mut rows = Vec::new();
    let mut lengths = BTreeSet::new();
    for (pi, prefix) in prefixes.iter().enumerate() {
        for (si, suffix) in suffixes.iter().enumerate() {
            let a = scratch.path(&format!("original-{pi}-{si}"));
            let b = scratch.path(&format!("native-{pi}-{si}"));
            let mut history = prefix.clone();
            history.extend_from_slice(suffix);
            history.push(b'\n');
            seed(&a, &history);
            seed(&b, &history);
            let expected =
                crate::journal_automatic_submission(&a, 7, "worker", HASH, SALT).unwrap_err();
            let original = expected.downcast_ref::<std::str::Utf8Error>().unwrap();
            let release = Cell::new(None);
            let pending = pending_failure(&b, request(), &release);
            let failure = pending.failure().unwrap();
            assert_eq!(
                failure.status(),
                NativeStatus {
                    category: Category::Domain,
                    detail: 7
                }
            );
            assert_eq!(failure.actual_history_bytes().unwrap(), history);
            assert_eq!(
                failure.utf8_diagnostic(),
                Some((prefix.len() as u64, original.error_len().unwrap() as u64))
            );
            let (actual, custody) = map_and_drop(pending, &release);
            assert_eq!(observe(&actual), observe(&expected));
            lengths.insert(original.error_len().unwrap());
            let saved = observe(&actual);
            let owned = actual.downcast::<std::str::Utf8Error>().unwrap();
            assert_eq!(utf8_observation(&owned), utf8_observation(original));
            assert_eq!(fs::read(&a).unwrap(), history);
            assert_eq!(fs::read(&b).unwrap(), history);
            rows.push(json!({"name":format!("{pi}/{si}"),"history_bytes":history.len(),
                "history_sha256":hex::encode(Sha256::digest(&history)),"original":observe(&expected),
                "candidate":saved,"custody":custody,"owned_downcast_after_actual_drop":true}));
            fs::remove_file(a).unwrap();
            fs::remove_file(b).unwrap();
        }
    }
    assert_eq!(lengths, [1, 2, 3].into_iter().collect());
    assert_eq!(rows.len(), 650);
    report(
        "utf8.json",
        &json!({"pairs":rows.len(),"cases":rows,"error_lengths":lengths,
        "actual_same_invocation_bytes":true,"synthetic_position_buffer":false,"journal_reread_in_mapper":false}),
    );
}

#[test]
fn automatic_io_types_match_while_its_actual_guard_remains_live() {
    let scratch = Scratch::new();
    let mut rows = Vec::new();
    let mut categories = BTreeSet::new();
    for (index, case) in IO_CASES.iter().enumerate() {
        let old = scratch.path(&format!("original-{index}"));
        let new = scratch.path(&format!("native-{index}"));
        let a = io_setup(&old, case);
        let b = io_setup(&new, case);
        assert_eq!(io_shape(&old), io_shape(&new));
        let expected =
            crate::journal_automatic_submission(&a, 7, "worker", HASH, SALT).unwrap_err();
        let release = Cell::new(None);
        let pending = pending_failure(&b, request(), &release);
        let status = pending.failure().unwrap().status();
        assert!(matches!(
            status.category,
            Category::StandardIo | Category::RustixIo
        ));
        let (actual, custody) = map_and_drop(pending, &release);
        assert_eq!(observe(&actual), observe(&expected), "{case}");
        let saved = observe(&actual);
        if actual.is::<std::io::Error>() {
            assert_eq!(
                std_observation(&actual.downcast::<std::io::Error>().unwrap()),
                std_observation(expected.downcast_ref().unwrap())
            );
        } else {
            assert_eq!(
                rustix_observation(&actual.downcast::<rustix::io::Errno>().unwrap()),
                rustix_observation(expected.downcast_ref().unwrap())
            );
        }
        assert_eq!(io_shape(&old), io_shape(&new));
        categories.insert(format!("{:?}/{}", status.category, status.detail));
        rows.push(json!({"name":case,"original":observe(&expected),"candidate":saved,"custody":custody,
            "filesystem":io_shape(&new),"same_real_type":true,"owned_downcast_after_actual_drop":true}));
    }
    report(
        "io.json",
        &json!({"pairs":rows.len(),"cases":rows,"categories":categories,
        "complete_automatic_original_used":true,"raw_and_typed_continuations_not_implemented_here":true}),
    );
}

#[test]
fn automatic_literal_errors_keep_original_static_payloads_in_custody() {
    let scratch = Scratch::new();
    let mut rows = Vec::new();
    for (index, case) in AUTO_CASES.iter().enumerate() {
        let old = scratch.path(&format!("original-{index}"));
        let new = scratch.path(&format!("native-{index}"));
        let (a, original_input, detail) = automatic_case(&old, case);
        let (b, native_input, native_detail) = automatic_case(&new, case);
        assert_eq!(original_input, native_input);
        assert_eq!(detail, native_detail);
        assert_eq!(domain_shape(&old), domain_shape(&new));
        let expected = crate::journal_automatic_submission(
            &a,
            9,
            &original_input.worker,
            &original_input.result,
            &original_input.salt,
        )
        .unwrap_err();
        let release = Cell::new(None);
        let pending = pending_failure(&b, native_input.borrowed(), &release);
        assert_eq!(
            pending.failure().unwrap().status(),
            NativeStatus {
                category: Category::Domain,
                detail
            }
        );
        let (actual, custody) = map_and_drop(pending, &release);
        assert_eq!(observe(&actual), observe(&expected), "{case}");
        let saved = observe(&actual);
        assert_eq!(
            actual.downcast::<&'static str>().unwrap(),
            *expected.downcast_ref::<&'static str>().unwrap()
        );
        assert_eq!(domain_shape(&old), domain_shape(&new));
        rows.push(json!({"name":case,"detail":detail,"original":observe(&expected),"candidate":saved,
            "custody":custody,"filesystem":domain_shape(&new),"owned_static_payload_after_drop":true}));
    }
    assert_eq!(rows.len(), 28);
    report(
        "domains.json",
        &json!({"pairs":rows.len(),"cases":rows,
        "path_replacement_domains_13_14_source_bound_only":true,"post_encoding_capacity_executed":false}),
    );
}

#[test]
fn actual_payloads_and_owned_errors_survive_absent_paths_and_drop() {
    let mut maps = vec![0u8; 256 * 1024];
    let mut rows = Vec::new();
    for (index, source, decoded) in [
        (0, r#"{"task_id":"abc\u0000界"}"#, Some("abc\0界")),
        (1, r#"{"task_id":""}"#, Some("")),
        (2, r#"{"task_id":null}"#, None),
    ] {
        let scratch = Scratch::new();
        let a = scratch.path("original");
        let b = scratch.path("native");
        let history = format!("{source}\n").into_bytes();
        seed(&a, &history);
        seed(&b, &history);
        let expected =
            crate::journal_automatic_submission(&a, 7, "worker", HASH, SALT).unwrap_err();
        let release = Cell::new(None);
        let pending = pending_failure(&b, request(), &release);
        let view = pending.failure().unwrap();
        let raw = view.actual_diagnostic().unwrap();
        let raw_address = raw.as_ptr() as u64;
        let history_address = view.actual_history_bytes().unwrap().as_ptr() as u64;
        assert_eq!(checked_diagnostic(raw).unwrap().unexpected_str, decoded);
        assert!(mapped(raw_address, &mut maps));
        assert!(mapped(history_address, &mut maps));
        fs::rename(&b, scratch.path("renamed")).unwrap();
        assert!(!b.exists());
        let before = held(&pending, &release);
        let actual = map_pending_failure(&pending.failure().unwrap()).unwrap();
        assert_eq!(held(&pending, &release), before);
        let saved = observe(&actual);
        assert_eq!(saved, observe(&expected));
        drop(pending);
        assert!(!mapped(raw_address, &mut maps));
        assert!(!mapped(history_address, &mut maps));
        assert_eq!(release.get().unwrap().native_status, 0);
        assert_eq!(
            Owner::global().lock_observation(),
            LockObservation::Available
        );
        assert_eq!(Owner::global().native_context_state(), 0);
        let follow = scratch.path("followup");
        seed(&follow, b"{\"task_id\":null}\n");
        let follow_release = Cell::new(None);
        let next = pending_failure(&follow, request(), &follow_release);
        let _ = map_and_drop(next, &follow_release);
        assert_eq!(observe(&actual), saved);
        assert_eq!(
            serde_observation(&actual.downcast::<serde_json::Error>().unwrap()),
            serde_observation(expected.downcast_ref().unwrap())
        );
        rows.push(json!({"case":index,"decoded_utf8":decoded,"before_mapper":before,"original":observe(&expected),
            "candidate":saved,"path_absent_during_mapper":true,"both_mappings_actually_released":true,
            "same_owner_followup_succeeded":true,"genuine_error_survived_drop_and_reuse":true}));
    }
    report(
        "lifetime.json",
        &json!({"cases":rows,"none_and_some_empty_distinct":true}),
    );
}

#[test]
fn copied_diagnostic_controls_do_not_forge_or_mutate_a_pending() {
    let scratch = Scratch::new();
    let path = scratch.path("native.jsonl");
    seed(&path, b"{\"task_id\":\"abc\"}\n");
    let release = Cell::new(None);
    let pending = pending_failure(&path, request(), &release);
    let original = pending
        .failure()
        .unwrap()
        .actual_diagnostic()
        .unwrap()
        .to_vec();
    let mut controls = Vec::new();
    let mutations = [
        ("total", 8, original.len() as u64 + 1),
        ("row-number-zero", 16, 0),
        ("first-row-offset", 16, 2),
        ("row-empty", 32, 0),
        ("row-overflow", 24, u64::MAX),
        ("history-zero", 40, 0),
        ("history-cap", 40, MAX_HISTORY + 1),
        ("payload-extent", 48, u64::MAX),
        ("active-field", 56, 2),
        ("decoder-extent", 72, 255),
        ("line", 80, 2),
        ("column-zero", 88, 0),
        ("column-overflow", 88, u64::MAX),
        ("category", 96, 1),
        ("code", 104, 0),
        ("non-string-kind", 112, 7),
        ("string-length", 120, 4),
        ("token-begin", 128, u64::MAX),
        ("token-end", 136, u64::MAX),
        ("reserved-word", 160, 1),
    ];
    for (name, offset, value) in mutations {
        let mut changed = original.clone();
        changed[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        let error = checked_diagnostic(&changed).unwrap_err();
        controls.push(json!({"name": name, "refused": true, "reason": error.to_string()}));
    }
    for (name, offset) in [
        ("outer-magic", 0),
        ("decoder-magic", 64),
        ("decoded-utf8", 320),
    ] {
        let mut changed = original.clone();
        changed[offset] = 0xff;
        let error = checked_diagnostic(&changed).unwrap_err();
        controls.push(json!({"name": name, "refused": true, "reason": error.to_string()}));
    }
    for length in [0, 7, 63, 255, 319] {
        let error = checked_diagnostic(&original[..length]).unwrap_err();
        controls.push(json!({"name": format!("truncated-{length}"), "refused": true, "reason": error.to_string()}));
    }
    assert_eq!(
        pending.failure().unwrap().actual_diagnostic().unwrap(),
        original
    );
    assert!(map_pending_failure(&pending.failure().unwrap())
        .unwrap()
        .is::<serde_json::Error>());
    let _ = map_and_drop(pending, &release);
    report(
        "controls.json",
        &json!({
            "controls": controls, "live_owned_payload_unchanged": true,
            "actual_owner_released": true, "mutated_native_record_executed": false,
        }),
    );
}

#[test]
fn standard_constructor_and_copied_status_refusals_remain_explicit_controls() {
    let mut rows = Vec::new();
    for (detail, kind) in [
        (65536, std::io::ErrorKind::WriteZero),
        (65537, std::io::ErrorKind::UnexpectedEof),
        (65538, std::io::ErrorKind::InvalidInput),
    ] {
        let error = standard_error(detail).unwrap();
        assert_eq!(error.kind(), kind);
        assert_eq!(error.raw_os_error(), None);
        rows.push(json!({"detail":detail,"error":std_observation(&error),
            "factory_control_only":true,"actual_native_zero_write_or_eof_not_claimed":true}));
    }
    let mut refusals = 0;
    for category in [
        Category::Success,
        Category::Domain,
        Category::Abi,
        Category::Allocation,
        Category::Clock,
        Category::Composition,
    ] {
        assert!(original_io_error(NativeStatus {
            category,
            detail: 1
        })
        .is_err());
        refusals += 1;
    }
    for category in [Category::StandardIo, Category::RustixIo] {
        for detail in [0, 4096, 65535, 65539, u32::MAX] {
            assert!(original_io_error(NativeStatus { category, detail }).is_err());
            refusals += 1;
        }
    }
    report(
        "constructor-controls.json",
        &json!({"constructors":rows,"copied_status_refusals":refusals,
        "forged_pending_views":0,"normal_complete_function_evidence_separate":true}),
    );
}
