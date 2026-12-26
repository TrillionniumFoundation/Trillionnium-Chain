//! Apply the verified AArch64 TaskLock layout to the ordinary Worker executable.
use std::ffi::OsStr;
use std::path::Path;

const PROFILE: &str = "TRNM_WORKER_TASK_LOCK_PROFILE";
const SCRIPT: &[u8] =
    include_bytes!("../../../hia/platform/worker_task_lock_aarch64_v1/owner_sections.ld");

#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
fn verify_script(path: &Path) {
    use std::fs;
    use std::io::Read;
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};

    let named = fs::symlink_metadata(path).expect("inspect staged AArch64 TaskLock script");
    assert!(
        named.is_file(),
        "TaskLock linker script must be a regular file"
    );
    let mut held = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o4000 | 0o100000)
        .open(path)
        .expect("hold staged AArch64 TaskLock script");
    let before = held
        .metadata()
        .expect("inspect held TaskLock linker script");
    assert!(
        before.is_file()
            && before.nlink() == 1
            && before.dev() == named.dev()
            && before.ino() == named.ino()
            && before.len() == named.len()
            && before.len() == SCRIPT.len() as u64,
        "staged TaskLock linker script is aliased, replaced or has a wrong extent"
    );
    let mut raw = Vec::new();
    (&mut held)
        .take(SCRIPT.len() as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read held AArch64 TaskLock script");
    assert_eq!(
        raw, SCRIPT,
        "staged TaskLock layout differs from its source"
    );
    let after = held
        .metadata()
        .expect("reinspect held TaskLock linker script");
    assert!(
        after.dev() == before.dev()
            && after.ino() == before.ino()
            && after.len() == before.len()
            && after.mtime() == before.mtime()
            && after.mtime_nsec() == before.mtime_nsec()
            && after.ctime() == before.ctime()
            && after.ctime_nsec() == before.ctime_nsec(),
        "staged TaskLock linker script changed during verification"
    );
}

#[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
fn verify_script(_: &Path) {
    let _ = SCRIPT;
    panic!("direct TaskLock requires a native Linux AArch64 build host")
}

pub fn configure_if_selected() -> bool {
    println!("cargo::rustc-check-cfg=cfg(worker_task_lock_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    println!("cargo::rerun-if-changed=build_worker_task_lock_aarch64.rs");
    println!("cargo::rerun-if-changed=../../../hia/platform/worker_task_lock_aarch64_v1/owner_sections.ld");
    let Some(profile) = std::env::var_os(PROFILE) else {
        return false;
    };
    if profile != OsStr::new("aarch64-direct") {
        return false;
    }
    assert!(
        std::env::var_os("CARGO_FEATURE_WORKER_TASK_LOCK_CANDIDATE").is_some(),
        "direct TaskLock requires --features worker-task-lock-candidate"
    );
    assert!(
        std::env::var("HOST").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && std::env::var("TARGET").as_deref() == Ok("aarch64-unknown-linux-gnu"),
        "direct TaskLock requires aarch64-unknown-linux-gnu host and target"
    );
    assert_eq!(
        std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_TASK_LOCK_PROFILE").as_deref(),
        Ok("aarch64-direct"),
        "verified AArch64 TaskLock provider metadata is missing"
    );
    let script = std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_TASK_LOCK_LINKER_SCRIPT")
        .expect("verified AArch64 TaskLock linker script metadata is missing");
    assert!(
        Path::new(&script).is_absolute() && !script.contains([',', '\n', '\r', '\0']),
        "invalid staged AArch64 TaskLock linker script path"
    );
    verify_script(Path::new(&script));
    println!("cargo::rerun-if-changed={script}");
    println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-T,{script}");
    println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-z,max-page-size=4096,-z,separate-code,-z,noexecstack,-z,relro,-z,now");
    println!("cargo::rustc-cfg=worker_task_lock_hia");
    true
}
