fn main() {
    const PROFILE: &str = "TRNM_WORKER_TASK_STATE_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_task_state_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    if let Some(profile) = std::env::var_os(PROFILE) {
        assert!(
            std::env::var_os("CARGO_FEATURE_WORKER_TASK_STATE_CANDIDATE").is_some(),
            "Worker task-state build profile requires --features worker-task-state-candidate"
        );
        assert_eq!(
            profile,
            std::ffi::OsStr::new("selfhost"),
            "unsupported Worker task-state build profile"
        );
        println!("cargo::rustc-cfg=worker_task_state_hia");
    }
}
