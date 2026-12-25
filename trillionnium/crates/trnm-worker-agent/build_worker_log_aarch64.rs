//! Select the verified ARM Log boundary with the same shared Ack owner.
use std::{env, ffi::OsStr};

/// Other values reach the original selector.
pub fn configure_if_selected() -> bool {
    const PROFILE: &str = "TRNM_WORKER_LOG_APPEND_PROFILE";
    println!("cargo::rerun-if-env-changed={PROFILE}");
    if env::var_os(PROFILE).as_deref() != Some(OsStr::new("aarch64-direct")) {
        return false;
    }
    assert!(
        env::var_os("CARGO_FEATURE_WORKER_TASK_STATE_CANDIDATE").is_some(),
        "Worker ARM Log requires --features worker-task-state-candidate"
    );
    assert_eq!(
        env::var_os("TRNM_WORKER_ACK_APPEND_PROFILE").as_deref(),
        Some(OsStr::new("aarch64-direct")),
        "Worker ARM Log requires the explicit shared ARM Ack owner"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("CARGO_CFG_TARGET_ENDIAN").as_deref() == Ok("little")
            && env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref() == Ok("64"),
        "Worker ARM Log requires a native little-endian 64-bit Linux AArch64 target"
    );
    for name in [
        "DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_LOG_APPEND",
        "DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_LOG_APPEND_REQUIRES_ACK",
        "DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_ACK_APPEND",
    ] {
        assert_eq!(
            env::var(name).as_deref(),
            Ok("aarch64-direct"),
            "verified ARM Log and shared Ack metadata is missing: {name}"
        );
    }
    // The Ack block owns the only final Reader/cache linker script.
    println!("cargo::rustc-cfg=worker_log_append_hia");
    true
}
