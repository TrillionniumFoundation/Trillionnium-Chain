//! Select the verified ARM Snapshot boundary in the ordinary Worker final link.
use std::{env, ffi::OsStr, path::Path};

pub fn configure_if_selected() -> bool {
    const PROFILE: &str = "TRNM_WORKER_INGRESS_SNAPSHOT_PROFILE";
    println!("cargo::rerun-if-env-changed={PROFILE}");
    let Some(profile) = env::var_os(PROFILE) else {
        return false;
    };
    assert_eq!(
        profile,
        OsStr::new("aarch64-direct"),
        "unsupported Worker Snapshot profile"
    );
    assert!(
        env::var_os("CARGO_FEATURE_WORKER_INGRESS_SNAPSHOT_CANDIDATE").is_some(),
        "Worker ARM Snapshot requires --features worker-ingress-snapshot-candidate"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("CARGO_CFG_TARGET_ENDIAN").as_deref() == Ok("little")
            && env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref() == Ok("64"),
        "Worker ARM Snapshot requires a native little-endian 64-bit Linux AArch64 target"
    );
    assert_eq!(
        env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_INGRESS_SNAPSHOT").as_deref(),
        Ok("aarch64-direct"),
        "verified ARM Snapshot boundary metadata is missing"
    );
    let script = env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_INGRESS_SNAPSHOT_LINKER_SCRIPT")
        .expect("verified ARM Snapshot linker script metadata is missing");
    assert!(
        Path::new(&script).is_absolute() && !script.contains([',', '\n', '\r', '\0']),
        "invalid verified ARM Snapshot linker script path"
    );
    println!("cargo::rerun-if-changed={script}");
    println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-T,{script}");
    println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-z,max-page-size=4096,-z,separate-code,-z,noexecstack,-z,relro,-z,now");
    println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,--build-id=none");
    println!("cargo::rustc-cfg=worker_ingress_snapshot_v1_hia");
    true
}
