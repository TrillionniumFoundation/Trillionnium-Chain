//! Select the verified ARM Flush boundary in the ordinary Worker final link.
use std::{env, ffi::OsStr};

pub fn configure_if_selected() -> bool {
    const PROFILE: &str = "TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE";
    println!("cargo::rerun-if-env-changed={PROFILE}");
    if env::var_os(PROFILE).as_deref() != Some(OsStr::new("aarch64-direct")) {
        return false;
    }
    assert!(
        env::var_os("CARGO_FEATURE_WORKER_TASK_STATE_CANDIDATE").is_some(),
        "Worker ARM Flush requires --features worker-task-state-candidate"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("CARGO_CFG_TARGET_ENDIAN").as_deref() == Ok("little")
            && env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref() == Ok("64"),
        "Worker ARM Flush requires a native little-endian 64-bit Linux AArch64 target"
    );
    assert_eq!(
        env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_INGRESS_FLUSH_UPDATE").as_deref(),
        Ok("aarch64-direct"),
        "verified ARM Flush boundary metadata is missing"
    );
    println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-z,noexecstack,-z,relro,-z,now");
    println!("cargo::rustc-cfg=worker_ingress_flush_update_hia");
    true
}
