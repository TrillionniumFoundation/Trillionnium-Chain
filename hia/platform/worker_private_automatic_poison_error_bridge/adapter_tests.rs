use crate::poison_adapter::map_poisoned_owner;
use crate::private_automatic_continuation::{LockObservation, Owner, Phase};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::cell::Cell;
use std::collections::BTreeMap;
use std::ffi::OsStr;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};
use trnm_worker_task_state_boundary::private_owner::AutomaticSubmission;

const HASH: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const SALT: &str = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
struct Scratch(PathBuf);
impl Scratch {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "trnm-automatic-poison-factory-{}",
            std::process::id()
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
fn request() -> AutomaticSubmission<'static> {
    AutomaticSubmission {
        task_id: 7,
        worker: "worker",
        result_hash: HASH,
        proposed_salt: SALT,
    }
}
fn report(name: &str, value: &Value) {
    let root = PathBuf::from(std::env::var_os("HIA_PRIVATE_PENDING_ERROR_OBSERVATIONS").unwrap());
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(name))
        .unwrap();
    serde_json::to_writer(&mut file, value).unwrap();
    file.write_all(b"\n").unwrap();
}
fn observe(error: &anyhow::Error) -> Value {
    json!({"display":error.to_string(),"alternate_display":format!("{error:#}"),
        "debug":format!("{error:?}"),"alternate_debug":format!("{error:#?}"),
        "static_str_downcast":error.downcast_ref::<&'static str>().copied(),
        "string_downcast":error.downcast_ref::<String>(),
        "serde_downcast":error.is::<serde_json::Error>(),"utf8_downcast":error.is::<std::str::Utf8Error>(),
        "std_downcast":error.is::<std::io::Error>(),"rustix_downcast":error.is::<rustix::io::Errno>(),
        "root_display":error.root_cause().to_string(),"root_debug":format!("{:?}",error.root_cause()),
        "chain":error.chain().map(|cause|json!({"display":cause.to_string(),"debug":format!("{cause:?}"),
            "source":cause.source().map(ToString::to_string)})).collect::<Vec<_>>(),
        "backtrace_status":format!("{:?}",error.backtrace().status())})
}
fn io_shape(root: &Path) -> BTreeMap<String, Value> {
    fn walk(root: &Path, at: &Path, result: &mut BTreeMap<String, Value>) {
        for item in fs::read_dir(at).unwrap() {
            let path = item.unwrap().path();
            let info = fs::symlink_metadata(&path).unwrap();
            assert!(
                info.is_dir(),
                "poisoned acquisition unexpectedly created a journal or link"
            );
            result.insert(path.strip_prefix(root).unwrap().to_str().unwrap().into(),
                json!({"kind":"directory","mode":info.mode(),"uid":info.uid(),"gid":info.gid(),"links":info.nlink()}));
            walk(root, &path, result);
        }
    }
    let mut result = BTreeMap::new();
    walk(root, root, &mut result);
    result
}

#[test]
fn actual_poison_error_survives_guard_drop_in_a_fresh_process() {
    const CHILD: &str = "HIA_AUTOMATIC_V5_POISON_FACTORY_CHILD";
    const TEST: &str =
        "poison_factory_tests::actual_poison_error_survives_guard_drop_in_a_fresh_process";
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
        .prepare_automatic_v5(&native_path, request(), Some(&seed_release))
        .unwrap()
        .acquire()
        .unwrap();
    assert_eq!(pending.phase(), Phase::AwaitClock);
    assert_eq!(pending.sampled_clock_calls(), 0);
    let native_unwind = std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || {
        assert!(pending.file().is_some());
        panic!("qualification native guard unwind");
    }));
    assert!(native_unwind.is_err());
    let seed_observed = seed_release.get().unwrap();
    assert!(seed_observed.during_unwind);
    assert_eq!(seed_observed.native_status, 0);
    assert_eq!(seed_observed.native.mapping_release_return, 0);
    assert_eq!(
        Owner::global().lock_observation(),
        LockObservation::Poisoned
    );
    assert_eq!(Owner::global().native_context_state(), 0);
    let mut rows = Vec::new();
    for index in 0..3 {
        let old = scratch.path(&format!("original-{index}"));
        let new = scratch.path(&format!("native-{index}"));
        fs::create_dir(&old).unwrap();
        fs::create_dir(&new).unwrap();
        let a = old.join("parent/journal");
        let b = new.join("parent/journal");
        let expected =
            crate::journal_automatic_submission(&a, 7, "worker", HASH, SALT).unwrap_err();
        let release = Cell::new(None);
        let pending = Owner::global()
            .prepare_automatic_v5(&b, request(), Some(&release))
            .unwrap()
            .acquire()
            .unwrap();
        assert_eq!(pending.phase(), Phase::PoisonedHeld);
        assert!(pending.failure().is_none());
        assert!(pending.file().is_none());
        assert!(!pending.native_context_held());
        let view = pending.poisoned_owner().unwrap();
        assert_eq!(view.operation_stage(), 3);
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
        assert_eq!(dropped.native.mapping_release_return, 0);
        assert_eq!(
            dropped.rust_lock_before_native_release,
            LockObservation::Held
        );
        assert_eq!(
            dropped.rust_lock_after_native_release,
            LockObservation::Held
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
        rows.push(json!({"index":index,"original":observe(&expected),"candidate":saved,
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
