use super::*;
use crate::private_manual_continuation::{Owner, Pending, ReleaseObservation};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::cell::Cell;
use std::collections::BTreeSet;
use std::error::Error as _;
use std::ffi::OsStr;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::os::fd::AsRawFd;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::{symlink, FileTypeExt, MetadataExt, OpenOptionsExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use trnm_worker_task_state_boundary::private_owner::TypedSubmission;

static SERIAL: AtomicU64 = AtomicU64::new(0);
const HASH: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const SALT: &str = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const MAX_LOG: u64 = 64 * 1024 * 1024;
const RAW_LINE: &str = r#"{"task_id":7}"#;
const WORKER: &str = "worker \"quoted\" 界\nnext\r";

struct Scratch(PathBuf);
impl Scratch {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "trnm-private-manual-pending-error-{}-{}",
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
fn report(name: &str, observation: &Value) {
    let root =
        PathBuf::from(std::env::var_os("HIA_PRIVATE_MANUAL_PENDING_ERROR_OBSERVATIONS").unwrap());
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(name))
        .unwrap();
    serde_json::to_writer(&mut file, observation).unwrap();
    file.write_all(b"\n").unwrap();
}
fn request() -> TypedSubmission<'static> {
    TypedSubmission {
        task_id: 7,
        worker: WORKER,
        commit_hash: HASH,
        result_hash: HASH,
        salt: SALT,
    }
}
fn original(role: Role, path: &Path, line: &str) -> anyhow::Result<()> {
    match role {
        Role::Raw => crate::append_private_manual_submission(path, line),
        Role::Typed => crate::append_submission(path, 7, WORKER, HASH, HASH, SALT),
    }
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

fn prepare<'a>(
    role: Role,
    path: &'a Path,
    line: &'a str,
    release: &'a Cell<Option<ReleaseObservation>>,
) -> Pending<'a> {
    let owner = Owner::global();
    let pending = match role {
        Role::Raw => owner.prepare_raw(path, line, Some(release)).unwrap(),
        Role::Typed => {
            let pending = owner.prepare_typed(path, request(), Some(release)).unwrap();
            assert_eq!(pending.phase(), Phase::AwaitClock);
            assert!(pending.templates_completed());
            assert_eq!(pending.sampled_clock_calls(), 0);
            assert!(!pending.native_context_held());
            assert!(pending.file().is_none());
            assert!(pending.failure().is_none());
            let mut actual_calls = 0;
            let resumed = pending
                .sample_and_prepare(|| {
                    actual_calls += 1;
                    crate::now_ms()
                })
                .unwrap();
            assert_eq!(actual_calls, 1);
            resumed
        }
    };
    assert_eq!(pending.role(), role);
    assert_eq!(
        pending.sampled_clock_calls(),
        u64::from(role == Role::Typed)
    );
    pending
}
fn pending_failure<'a>(
    role: Role,
    path: &'a Path,
    line: &'a str,
    release: &'a Cell<Option<ReleaseObservation>>,
) -> Pending<'a> {
    let pending = prepare(role, path, line, release);
    let pending = match pending.phase() {
        Phase::NeedsResources => pending.acquire().unwrap(),
        Phase::RequestError => pending,
        other => panic!("error fixture reached {other:?} during preparation"),
    };
    assert!(matches!(
        pending.phase(),
        Phase::RequestError | Phase::FailureHeld
    ));
    let failure = pending.failure().unwrap();
    assert_eq!(failure.role(), role);
    assert_eq!(failure.typed_stage(), (role == Role::Typed).then_some(6));
    pending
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
        assert!(pending.file().is_none());
    }
    let failure = pending.failure().unwrap();
    json!({
        "role":format!("{:?}",failure.role()),"phase":format!("{:?}",failure.stage()),
        "operation_stage":failure.operation_stage(),"typed_stage":failure.typed_stage(),
        "category":format!("{:?}",failure.status().category),"detail":failure.status().detail,
        "rust_lock":format!("{:?}",owner.lock_observation()),"rust_poison":owner.is_poisoned(),
        "native_context_state":owner.native_context_state(),
        "file_fd":pending.file().map(|fd|fd.as_raw_fd()),
        "file_name_hex":pending.file().map(|fd|hex::encode(fs::read_link(format!("/proc/self/fd/{}",fd.as_raw_fd())).unwrap().as_os_str().as_bytes())),
        "sampled_clock_calls":pending.sampled_clock_calls(),"templates_completed":pending.templates_completed()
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
    assert_eq!(observed.destroy_status, 0);
    assert_eq!(observed.mapping_release_return, 0);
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
        assert_eq!(
            observed.rust_lock_after_guard_drop,
            LockObservation::Available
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
fn raw_and_typed_io_errors_match_complete_original_calls_in_live_custody() {
    let scratch = Scratch::new();
    let mut rows = Vec::new();
    let mut categories = BTreeSet::new();
    for role in [Role::Raw, Role::Typed] {
        for (index, case) in IO_CASES.iter().enumerate() {
            let old = scratch.path(&format!("original-{role:?}-{index}"));
            let new = scratch.path(&format!("native-{role:?}-{index}"));
            let a = io_setup(&old, case);
            let b = io_setup(&new, case);
            assert_eq!(io_shape(&old), io_shape(&new));
            let expected = original(role, &a, RAW_LINE).unwrap_err();
            let release = Cell::new(None);
            let pending = pending_failure(role, &b, RAW_LINE, &release);
            let status = pending.failure().unwrap().status();
            assert!(matches!(
                status.category,
                Category::StandardIo | Category::RustixIo
            ));
            let (actual, custody) = map_and_drop(pending, &release);
            assert_eq!(observe(&actual), observe(&expected), "{role:?}/{case}");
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
            rows.push(
                json!({"name":case,"role":format!("{role:?}"),"original":observe(&expected),
                "candidate":saved,"custody":custody,"filesystem":io_shape(&new),
                "same_real_type":true,"owned_downcast_after_actual_drop":true}),
            );
        }
    }
    assert_eq!(rows.len(), 32);
    report(
        "io.json",
        &json!({"pairs":rows.len(),"cases":rows,"categories":categories,
        "complete_raw_and_typed_originals_used":true}),
    );
}

const DOMAIN_CASES: &[&str] = &[
    "privacy-mode",
    "hardlink",
    "fifo",
    "capacity",
    "incomplete",
    "tail-cr",
    "privacy-precedes-capacity",
    "capacity-precedes-tail",
];
fn domain_case(root: &Path, case: &str) -> (PathBuf, u32, u64) {
    match case {
        "privacy-mode" | "hardlink" | "fifo" | "capacity" | "incomplete" => {
            let (detail, stage) = match case {
                "privacy-mode" | "hardlink" | "fifo" => (2, 7),
                "capacity" => (4, 8),
                "incomplete" => (5, 11),
                _ => unreachable!(),
            };
            (private_failure(root, case, false), detail, stage)
        }
        _ => {
            fs::create_dir(root).unwrap();
            let path = root.join("journal");
            match case {
                "tail-cr" => {
                    seed_bytes(&path, b"incomplete\r", None);
                    (path, 5, 11)
                }
                "privacy-precedes-capacity" => {
                    seed_bytes(&path, b"incomplete", Some(MAX_LOG + 1));
                    fs::set_permissions(&path, fs::Permissions::from_mode(0o640)).unwrap();
                    (path, 2, 7)
                }
                "capacity-precedes-tail" => {
                    seed_bytes(&path, b"incomplete", Some(MAX_LOG));
                    (path, 4, 8)
                }
                _ => panic!("unknown manual domain case"),
            }
        }
    }
}
#[test]
fn literal_domains_preserve_original_static_payloads_and_branch_order() {
    let scratch = Scratch::new();
    let mut rows = Vec::new();
    for (index, line) in ["\n", "\r", "\r\n", "x\nx", "x\rx", "界\r\nx"]
        .into_iter()
        .enumerate()
    {
        let old = scratch.path(&format!("admission-original-{index}"));
        let new = scratch.path(&format!("admission-native-{index}"));
        fs::create_dir(&old).unwrap();
        fs::create_dir(&new).unwrap();
        if index >= 3 {
            seed_io(&old.join("blocked"));
            seed_io(&new.join("blocked"));
        }
        let a = old.join(if index >= 3 {
            "blocked/journal"
        } else {
            "new/sub/journal"
        });
        let b = new.join(if index >= 3 {
            "blocked/journal"
        } else {
            "new/sub/journal"
        });
        let expected = original(Role::Raw, &a, line).unwrap_err();
        let release = Cell::new(None);
        let pending = pending_failure(Role::Raw, &b, line, &release);
        assert_eq!(pending.phase(), Phase::RequestError);
        assert_eq!(pending.failure().unwrap().operation_stage(), 1);
        let (actual, custody) = map_and_drop(pending, &release);
        assert_eq!(observe(&actual), observe(&expected));
        let saved = observe(&actual);
        assert_eq!(
            actual.downcast::<&'static str>().unwrap(),
            *expected.downcast_ref::<&'static str>().unwrap()
        );
        assert_eq!(io_shape(&old), io_shape(&new));
        rows.push(json!({"name":format!("raw-admission-{index}"),"role":"Raw","detail":1,
            "original":observe(&expected),"candidate":saved,"custody":custody,"filesystem":io_shape(&new),
            "owned_static_payload_after_drop":true}));
    }
    for role in [Role::Raw, Role::Typed] {
        for (index, case) in DOMAIN_CASES.iter().enumerate() {
            let old = scratch.path(&format!("original-{role:?}-{index}"));
            let new = scratch.path(&format!("native-{role:?}-{index}"));
            let (a, detail, stage) = domain_case(&old, case);
            let (b, native_detail, native_stage) = domain_case(&new, case);
            assert_eq!((detail, stage), (native_detail, native_stage));
            assert_eq!(domain_shape(&old), domain_shape(&new));
            let expected = original(role, &a, RAW_LINE).unwrap_err();
            let release = Cell::new(None);
            let pending = pending_failure(role, &b, RAW_LINE, &release);
            assert_eq!(
                pending.failure().unwrap().status(),
                NativeStatus {
                    category: Category::Domain,
                    detail
                }
            );
            assert_eq!(pending.failure().unwrap().operation_stage(), stage);
            let (actual, custody) = map_and_drop(pending, &release);
            assert_eq!(observe(&actual), observe(&expected), "{role:?}/{case}");
            let saved = observe(&actual);
            assert_eq!(
                actual.downcast::<&'static str>().unwrap(),
                *expected.downcast_ref::<&'static str>().unwrap()
            );
            assert_eq!(domain_shape(&old), domain_shape(&new));
            rows.push(json!({"name":case,"role":format!("{role:?}"),"detail":detail,
                "original":observe(&expected),"candidate":saved,"custody":custody,"filesystem":domain_shape(&new),
                "owned_static_payload_after_drop":true}));
        }
    }
    assert_eq!(rows.len(), 22);
    report(
        "domains.json",
        &json!({"pairs":rows.len(),"cases":rows,
        "length_overflow_not_executed":true,"path_replacement_domain_6_source_bound_only":true}),
    );
}

#[test]
fn errors_survive_absent_paths_actual_release_and_shared_owner_reuse() {
    let scratch = Scratch::new();
    let mut rows = Vec::new();
    for role in [Role::Raw, Role::Typed] {
        for case in ["privacy-mode", "leaf-link"] {
            let old = scratch.path(&format!("original-{role:?}-{case}"));
            let new = scratch.path(&format!("native-{role:?}-{case}"));
            let a = if case == "leaf-link" {
                io_setup(&old, case)
            } else {
                private_failure(&old, case, false)
            };
            let b = if case == "leaf-link" {
                io_setup(&new, case)
            } else {
                private_failure(&new, case, false)
            };
            let expected = original(role, &a, RAW_LINE).unwrap_err();
            let release = Cell::new(None);
            let pending = pending_failure(role, &b, RAW_LINE, &release);
            assert_eq!(pending.phase(), Phase::FailureHeld);
            assert_eq!(pending.file().is_some(), case == "privacy-mode");
            fs::rename(&a, old.join("renamed")).unwrap();
            fs::rename(&b, new.join("renamed")).unwrap();
            assert!(!a.exists() && !b.exists());
            let (actual, custody) = map_and_drop(pending, &release);
            let saved = observe(&actual);
            assert_eq!(saved, observe(&expected));
            let old_followup = old.join("fresh/journal");
            let new_followup = new.join("fresh/journal");
            crate::append_private_manual_submission(&old_followup, RAW_LINE).unwrap();
            let reused = Owner::global()
                .prepare_raw(&new_followup, RAW_LINE, None)
                .unwrap()
                .acquire()
                .unwrap();
            assert_eq!(reused.phase(), Phase::SuccessHeld);
            assert!(reused.failure().is_none());
            drop(reused);
            assert_eq!(observe(&actual), saved);
            assert_eq!(io_shape(&old), io_shape(&new));
            match case {
                "privacy-mode" => assert_eq!(
                    actual.downcast::<&'static str>().unwrap(),
                    *expected.downcast_ref::<&'static str>().unwrap()
                ),
                "leaf-link" => assert_eq!(
                    rustix_observation(&actual.downcast::<rustix::io::Errno>().unwrap()),
                    rustix_observation(expected.downcast_ref().unwrap())
                ),
                _ => unreachable!(),
            }
            rows.push(json!({"role":format!("{role:?}"),"name":case,"original":observe(&expected),
                "candidate":saved,"custody":custody,"path_absent_during_factory":true,
                "same_owner_followup_succeeded":true,"owned_error_survived_actual_drop_and_reuse":true,
                "filesystem":io_shape(&new)}));
        }
    }
    report(
        "lifetime.json",
        &json!({"histories":rows.len(),"cases":rows,
        "ordinary_shared_owner_followup_pairs":4,"journal_reread_in_factory":false}),
    );
}

#[test]
fn copied_status_stage_controls_refuse_unproven_errors_without_forging_views() {
    let mut rows = Vec::new();
    let mut refused = |category: Category, detail: u32, stage: u64| {
        assert!(
            original_error(NativeStatus { category, detail }, stage).is_err(),
            "{category:?}/{detail}/{stage}"
        );
        rows.push(json!({"category":format!("{category:?}"),"detail":detail,"stage":stage,"refused":true}));
    };
    for (detail, admitted) in [(1, 1), (2, 7), (4, 8), (5, 11), (6, 17)] {
        for stage in 0..=21 {
            if stage != admitted {
                refused(Category::Domain, detail, stage);
            }
        }
    }
    for detail in [0, 3, 7, 8, u32::MAX] {
        for stage in 0..=21 {
            refused(Category::Domain, detail, stage);
        }
    }
    for detail in [0, 4096, u32::MAX] {
        for stage in [4, 5] {
            refused(Category::RustixIo, detail, stage);
        }
    }
    for stage in 0..=21 {
        if !matches!(stage, 4 | 5) {
            refused(Category::RustixIo, 13, stage);
        }
    }
    for detail in [0, 4096, 65535, 65539, u32::MAX] {
        refused(Category::StandardIo, detail, 2);
    }
    for stage in 0..=21 {
        if !matches!(stage, 2 | 6 | 9 | 10 | 12..=16 | 18 | 19) {
            refused(Category::StandardIo, 13, stage);
        }
        if !matches!(stage, 13 | 14) {
            refused(Category::StandardIo, 65536, stage);
        }
        if stage != 10 {
            refused(Category::StandardIo, 65537, stage);
        }
        if !matches!(stage, 2 | 16 | 18) {
            refused(Category::StandardIo, 65538, stage);
        }
    }
    for stage in [0, 20] {
        refused(Category::Success, 0, stage);
    }
    for category in [
        Category::Abi,
        Category::Allocation,
        Category::Clock,
        Category::Composition,
    ] {
        refused(category, 1, 1);
    }
    assert_eq!(rows.len(), 323);
    report(
        "controls.json",
        &json!({"copied_status_stage_refusals":rows.len(),"controls":rows,
        "forged_live_pending_views":0,"actual_native_failure_branches_executed_by_these_controls":false}),
    );
}

#[test]
fn special_std_constructors_retain_actual_static_error_representations() {
    let mut empty: &mut [u8] = &mut [];
    let zero = empty.write_all(&[1]).unwrap_err();
    let eof = std::io::empty().read_exact(&mut [0]).unwrap_err();
    let nul = fs::metadata("\0").unwrap_err();
    let mut rows = Vec::new();
    for (detail, stage, original) in [(65536, 13, zero), (65537, 10, eof), (65538, 2, nul)] {
        let mut actual = original_error(
            NativeStatus {
                category: Category::StandardIo,
                detail,
            },
            stage,
        )
        .unwrap();
        let expected = anyhow::Error::new(original);
        assert_eq!(observe(&actual), observe(&expected));
        assert!(actual
            .downcast_mut::<std::io::Error>()
            .unwrap()
            .get_mut()
            .is_none());
        let saved = observe(&actual);
        assert!(actual
            .downcast::<std::io::Error>()
            .unwrap()
            .into_inner()
            .is_none());
        rows.push(json!({"detail":detail,"stage":stage,"original":observe(&expected),"candidate":saved,
            "real_standard_public_constructor":true,"native_zero_write_or_eof_branch_executed":false}));
    }
    report(
        "constructor-controls.json",
        &json!({"constructors":rows,
        "direct_standard_type_controls_only":true,"native_zero_write_eof_not_executed":true}),
    );
}

#[test]
fn actual_non_failure_phases_do_not_publish_a_borrowed_error() {
    let scratch = Scratch::new();
    let mut rows = Vec::new();
    for role in [Role::Raw, Role::Typed] {
        let path = scratch.path(&format!("{role:?}/journal"));
        let release = Cell::new(None);
        let pending = match role {
            Role::Raw => Owner::global()
                .prepare_raw(&path, RAW_LINE, Some(&release))
                .unwrap(),
            Role::Typed => {
                let pending = Owner::global()
                    .prepare_typed(&path, request(), Some(&release))
                    .unwrap();
                assert_eq!(pending.phase(), Phase::AwaitClock);
                assert!(pending.failure().is_none());
                assert!(pending.poisoned_owner().is_none());
                rows.push(
                    json!({"role":"Typed","phase":"AwaitClock","actual_failure_view_absent":true}),
                );
                pending.sample_and_prepare(crate::now_ms).unwrap()
            }
        };
        assert_eq!(pending.phase(), Phase::NeedsResources);
        assert!(pending.failure().is_none());
        assert!(pending.poisoned_owner().is_none());
        rows.push(json!({"role":format!("{role:?}"),"phase":"NeedsResources","actual_failure_view_absent":true}));
        let pending = pending.acquire().unwrap();
        assert_eq!(pending.phase(), Phase::SuccessHeld);
        assert!(pending.failure().is_none());
        assert!(pending.poisoned_owner().is_none());
        assert!(pending.native_context_held());
        assert_eq!(
            pending.sampled_clock_calls(),
            u64::from(role == Role::Typed)
        );
        rows.push(json!({"role":format!("{role:?}"),"phase":"SuccessHeld","actual_failure_view_absent":true}));
        drop(pending);
        let observed = release.get().unwrap();
        assert_eq!(observed.native_status, 0);
        assert_eq!(observed.destroy_status, 0);
        assert_eq!(observed.mapping_release_return, 0);
        let actual = fs::read(&path).unwrap();
        if role == Role::Raw {
            assert_eq!(actual, format!("{RAW_LINE}\n").as_bytes());
        } else {
            let record: crate::SubmissionRecord = serde_json::from_slice(&actual).unwrap();
            assert_eq!(record.worker, WORKER);
            assert_eq!(record.nonce, Some(7));
            assert_eq!(record.commit_hash, HASH);
            assert_eq!(record.result_hash, HASH);
            assert_eq!(record.salt_hex, SALT);
        }
    }
    assert_eq!(rows.len(), 5);
    report(
        "nonfailure.json",
        &json!({"actual_non_failure_phases":rows,"ordinary_success_controls":2,
        "complete_original_success_equivalence_claimed":false}),
    );
}

#[test]
fn poisoned_owner_factory_keeps_the_authentic_poison_error_guard_live() {
    const CHILD: &str = "HIA_MANUAL_PENDING_POISON_FACTORY_CHILD";
    const TEST: &str =
        "adapter::tests::poisoned_owner_factory_keeps_the_authentic_poison_error_guard_live";
    let selected = std::env::var_os(CHILD);
    if selected.is_none() {
        let executable = std::env::current_exe().unwrap();
        let before = Owner::global().lock_observation();
        let output = std::process::Command::new(&executable)
            .args(["--exact", TEST, "--test-threads=1", "--nocapture"])
            .env(CHILD, "1")
            .output()
            .unwrap();
        report(
            "poison-process.json",
            &json!({
                "executable_sha256":hex::encode(Sha256::digest(fs::read(executable).unwrap())),
                "args":["--exact",TEST,"--test-threads=1","--nocapture"],
                "exit_code":output.status.code(),"stdout_hex":hex::encode(&output.stdout),
                "stderr_hex":hex::encode(&output.stderr),"fresh_process":true,
                "parent_lock_before":format!("{before:?}"),
                "parent_lock_after":format!("{:?}",Owner::global().lock_observation())
            }),
        );
        assert!(
            output.status.success(),
            "poisoned-owner child failed: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert_eq!(Owner::global().lock_observation(), before);
        return;
    }
    assert_eq!(selected.as_deref(), Some(OsStr::new("1")));
    let scratch = Scratch::new();
    // This is an explicit primitive fixture: natural Rust guard unwinding in
    // both independent owners. It is not an original clock-error history.
    let original_unwind = std::panic::catch_unwind(|| {
        let _guard = crate::LOCAL_OWNER
            .get_or_init(|| std::sync::Mutex::new(()))
            .lock()
            .unwrap();
        panic!("qualification original guard unwind");
    });
    assert!(original_unwind.is_err());
    assert!(crate::LOCAL_OWNER.get().unwrap().is_poisoned());
    let native_path = scratch.path("native-poison-seed/journal");
    let seed_release = Cell::new(None);
    let pending = Owner::global()
        .prepare_raw(&native_path, RAW_LINE, Some(&seed_release))
        .unwrap()
        .acquire()
        .unwrap();
    assert_eq!(pending.phase(), Phase::SuccessHeld);
    let native_unwind = std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || {
        assert!(pending.file().is_some());
        panic!("qualification native guard unwind");
    }));
    assert!(native_unwind.is_err());
    let seed_observed = seed_release.get().unwrap();
    assert!(seed_observed.during_unwind);
    assert_eq!(seed_observed.native_status, 0);
    assert_eq!(seed_observed.destroy_status, 0);
    assert_eq!(seed_observed.mapping_release_return, 0);
    assert_eq!(
        Owner::global().lock_observation(),
        LockObservation::Poisoned
    );
    assert_eq!(Owner::global().native_context_state(), 0);
    let mut rows = Vec::new();
    for role in [Role::Raw, Role::Typed] {
        let old = scratch.path(&format!("original-{role:?}"));
        let new = scratch.path(&format!("native-{role:?}"));
        fs::create_dir(&old).unwrap();
        fs::create_dir(&new).unwrap();
        let a = old.join("parent/journal");
        let b = new.join("parent/journal");
        let expected = original(role, &a, RAW_LINE).unwrap_err();
        let release = Cell::new(None);
        let pending = prepare(role, &b, RAW_LINE, &release).acquire().unwrap();
        assert_eq!(pending.phase(), Phase::PoisonedHeld);
        assert!(pending.failure().is_none());
        assert!(pending.file().is_none());
        assert!(!pending.native_context_held());
        let view = pending.poisoned_owner().unwrap();
        assert_eq!(view.role(), role);
        assert_eq!(view.operation_stage(), 3);
        assert_eq!(view.typed_stage(), (role == Role::Typed).then_some(6));
        assert_eq!(view.rust_lock_observation(), LockObservation::Held);
        assert!(view.owner_is_poisoned());
        let actual = map_poisoned_owner(&view).unwrap();
        assert_eq!(view.rust_lock_observation(), LockObservation::Held);
        assert!(view.owner_is_poisoned());
        assert!(release.get().is_none());
        let saved = observe(&actual);
        assert_eq!(saved, observe(&expected));
        drop(pending);
        let dropped = release.get().unwrap();
        assert!(!dropped.during_unwind);
        assert_eq!(dropped.native_status, 0);
        assert_eq!(dropped.destroy_status, 0);
        assert_eq!(dropped.mapping_release_return, 0);
        assert_eq!(
            dropped.rust_lock_before_native_release,
            LockObservation::Held
        );
        assert_eq!(
            dropped.rust_lock_after_native_release,
            LockObservation::Held
        );
        assert_eq!(
            dropped.rust_lock_after_guard_drop,
            LockObservation::Poisoned
        );
        assert_eq!(dropped.native.context_before_close, 0);
        assert_eq!(dropped.native.context_after_release, 0);
        assert_eq!(
            Owner::global().lock_observation(),
            LockObservation::Poisoned
        );
        assert_eq!(observe(&actual), saved);
        assert_eq!(
            actual.downcast::<&'static str>().unwrap(),
            "submission owner lock poisoned"
        );
        assert_eq!(io_shape(&old), io_shape(&new));
        rows.push(json!({"role":format!("{role:?}"),"original":observe(&expected),"candidate":saved,
            "real_poison_error_guard_held_during_factory":true,"native_status_forged":false,
            "error_survived_actual_guard_drop":true,"release":format!("{dropped:?}"),"filesystem":io_shape(&new)}));
    }
    report(
        "poison.json",
        &json!({"pairs":rows.len(),"cases":rows,"actual_rust_guard_unwind_setup":true,
        "original_business_bodies_unchanged":true,"actual_original_clock_error_history":false,
        "allocator_event_count_observed_by_this_test":false,"old_native_entries_use_this_custodian":false}),
    );
}
