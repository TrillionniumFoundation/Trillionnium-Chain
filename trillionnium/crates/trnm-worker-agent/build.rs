#[path = "build_worker_task_directory_aarch64_main.rs"]
mod worker_task_directory_aarch64;

#[path = "build_worker_task_directory_main.rs"]
mod worker_task_directory;

#[path = "build_worker_bounded_read.rs"]
mod worker_bounded_read;

#[path = "build_worker_subreaper.rs"]
mod worker_subreaper;

#[path = "build_worker_proc_children_aarch64_main.rs"]
mod worker_proc_children_aarch64;

#[path = "build_worker_proc_children.rs"]
mod worker_proc_children;

#[path = "build_worker_proc_identity.rs"]
mod worker_proc_identity;

#[cfg(unix)]
#[path = "build_worker_ingress_snapshot_aarch64.rs"]
mod worker_ingress_snapshot_aarch64;

#[cfg(unix)]
#[path = "build_worker_ingress_flush_update_aarch64.rs"]
mod worker_ingress_flush_update_aarch64;

#[path = "build_worker_task_lock_aarch64.rs"]
mod worker_task_lock_aarch64;

#[cfg(unix)]
#[path = "build_worker_log_aarch64.rs"]
mod worker_log_aarch64;

#[cfg(unix)]
#[path = "build_worker_ack_aarch64.rs"]
mod worker_ack_aarch64;

#[cfg(unix)]
#[path = "build_worker_process_aarch64.rs"]
mod worker_process_aarch64;

#[cfg(unix)]
#[path = "build_worker_group_signal.rs"]
mod worker_group_signal;

#[cfg(unix)]
#[path = "build_worker_pidfd.rs"]
mod worker_pidfd;

#[cfg(unix)]
#[path = "build_worker_waitid.rs"]
mod worker_waitid;

#[cfg(unix)]
#[path = "build_worker_pipe.rs"]
mod worker_pipe;

#[cfg(unix)]
#[path = "build_worker_collector.rs"]
mod worker_collector;

fn configure_direct_clock() {
    const PROFILE: &str = "TRNM_WORKER_CLOCK_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_clock_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    let Some(profile) = std::env::var_os(PROFILE) else {
        return;
    };
    assert!(
        std::env::var_os("CARGO_FEATURE_WORKER_CLOCK_CANDIDATE").is_some(),
        "Worker clock profile requires --features worker-clock-candidate"
    );
    assert_eq!(
        profile,
        std::ffi::OsStr::new("aarch64-direct"),
        "unsupported Worker direct clock profile"
    );
    if let Some(decisions) = std::env::var_os("TRNM_WORKER_DECISIONS_PROFILE") {
        assert_eq!(
            decisions,
            std::ffi::OsStr::new("aarch64-direct"),
            "direct clock and the original selfhost decisions owner cannot be mixed"
        );
    }
    assert!(
        std::env::var("HOST").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && std::env::var("TARGET").as_deref() == Ok("aarch64-unknown-linux-gnu"),
        "native direct clock requires aarch64-unknown-linux-gnu host and target"
    );
    assert_eq!(
        std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_CLOCK").as_deref(),
        Ok("aarch64-direct"),
        "verified direct Worker clock metadata is missing"
    );
    println!("cargo::rustc-cfg=worker_clock_hia");
}

fn configure_direct_decisions() -> bool {
    let Some(profile) = std::env::var_os("TRNM_WORKER_DECISIONS_PROFILE") else {
        return false;
    };
    if profile != std::ffi::OsStr::new("aarch64-direct") {
        return false;
    }
    assert!(
        std::env::var_os("CARGO_FEATURE_WORKER_DECISIONS_CANDIDATE").is_some()
            && std::env::var_os("CARGO_FEATURE_WORKER_CLOCK_CANDIDATE").is_some(),
        "direct Worker decisions require both existing decisions and clock features"
    );
    assert!(
        std::env::var("HOST").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && std::env::var("TARGET").as_deref() == Ok("aarch64-unknown-linux-gnu"),
        "direct Worker decisions require a native Linux AArch64 host and target"
    );
    assert_eq!(
        std::env::var_os("TRNM_WORKER_CLOCK_PROFILE").as_deref(),
        Some(std::ffi::OsStr::new("aarch64-direct")),
        "direct Worker decisions require the explicit direct clock owner"
    );
    assert_eq!(
        std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_DECISIONS").as_deref(),
        Ok("aarch64-direct"),
        "verified direct Worker decisions metadata is missing"
    );
    assert_eq!(
        std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_CLOCK").as_deref(),
        Ok("aarch64-direct"),
        "verified direct Worker clock metadata is missing"
    );
    assert_eq!(
        std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_SHELL_LEAF").as_deref(),
        Ok("aarch64-direct"),
        "verified direct Worker shell leaf metadata is missing"
    );
    println!("cargo::rustc-cfg=worker_decisions_hia");
    true
}

fn main() {
    let task_directory_arm = worker_task_directory_aarch64::configure_if_selected();
    if !task_directory_arm {
        worker_task_directory::configure();
    }
    worker_bounded_read::configure();
    worker_subreaper::configure();
    if !task_directory_arm && !worker_proc_children_aarch64::configure_if_selected() {
        worker_proc_children::configure();
    }
    worker_proc_identity::configure();
    #[cfg(unix)]
    worker_collector::configure();
    #[cfg(not(unix))]
    {
        println!("cargo::rustc-check-cfg=cfg(worker_collector_hia)");
        println!("cargo::rerun-if-env-changed=TRNM_WORKER_COLLECTOR_PROFILE");
        assert!(
            std::env::var_os("TRNM_WORKER_COLLECTOR_PROFILE").is_none(),
            "native Worker collector profile requires Linux x86-64"
        );
    }
    let direct_task_lock = worker_task_lock_aarch64::configure_if_selected();
    println!("cargo::rustc-check-cfg=cfg(worker_ingress_snapshot_v1_hia)");
    #[cfg(unix)]
    let _ = worker_ingress_snapshot_aarch64::configure_if_selected();
    #[cfg(not(unix))]
    assert!(
        std::env::var_os("TRNM_WORKER_INGRESS_SNAPSHOT_PROFILE").is_none(),
        "native Worker Snapshot requires Linux AArch64"
    );
    configure_direct_clock();
    let direct_decisions = configure_direct_decisions();
    #[cfg(unix)]
    let direct_aarch64 = worker_process_aarch64::configure_if_selected();
    #[cfg(not(unix))]
    {
        println!("cargo::rustc-check-cfg=cfg(worker_group_signal_hia)");
        println!("cargo::rerun-if-env-changed=TRNM_WORKER_GROUP_SIGNAL_PROFILE");
        assert!(
            std::env::var_os("TRNM_WORKER_GROUP_SIGNAL_PROFILE").is_none(),
            "native Worker group signal profile requires Linux x86-64"
        );
    }
    #[cfg(unix)]
    if !direct_aarch64 {
        worker_group_signal::configure();
    }
    #[cfg(not(unix))]
    {
        println!("cargo::rustc-check-cfg=cfg(worker_pidfd_hia)");
        println!("cargo::rerun-if-env-changed=TRNM_WORKER_PIDFD_PROFILE");
        assert!(
            std::env::var_os("TRNM_WORKER_PIDFD_PROFILE").is_none(),
            "native Worker pidfd profile requires Linux x86-64"
        );
    }
    #[cfg(unix)]
    if !direct_aarch64 {
        worker_pidfd::configure();
    }
    #[cfg(not(unix))]
    {
        println!("cargo::rustc-check-cfg=cfg(worker_waitid_hia)");
        println!("cargo::rerun-if-env-changed=TRNM_WORKER_WAITID_PROFILE");
        assert!(
            std::env::var_os("TRNM_WORKER_WAITID_PROFILE").is_none(),
            "native Worker waitid profile requires Linux x86-64"
        );
    }
    #[cfg(unix)]
    if !direct_aarch64 {
        worker_waitid::configure();
    }
    #[cfg(not(unix))]
    {
        println!("cargo::rustc-check-cfg=cfg(worker_pipe_drain_hia)");
        println!("cargo::rerun-if-env-changed=TRNM_WORKER_PIPE_DRAIN_PROFILE");
        assert!(
            std::env::var_os("TRNM_WORKER_PIPE_DRAIN_PROFILE").is_none(),
            "native Worker pipe profile requires Linux x86-64"
        );
    }
    #[cfg(unix)]
    if !direct_aarch64 {
        worker_pipe::configure();
    }
    const SHELL_PROFILE: &str = "TRNM_WORKER_SHELL_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_shell_program_hia)");
    println!("cargo::rerun-if-env-changed={SHELL_PROFILE}");
    if let Some(profile) = std::env::var_os(SHELL_PROFILE) {
        assert!(
            std::env::var_os("CARGO_FEATURE_WORKER_SHELL_PROGRAM_CANDIDATE").is_some(),
            "Worker shell profile requires --features worker-shell-program-candidate"
        );
        assert_eq!(
            profile,
            std::ffi::OsStr::new("selfhost"),
            "unsupported Worker shell profile"
        );
        assert!(
            std::env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
                && std::env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
            "native Worker shell requires x86_64-unknown-linux-gnu host and target"
        );
        assert_eq!(
            std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_SHELL_PROGRAM").as_deref(),
            Ok("selfhost"),
            "verified native Worker shell metadata is missing"
        );
        println!("cargo::rustc-cfg=worker_shell_program_hia");
    }
    const JOURNAL_RECORD_CAPACITY_PROFILE: &str = "TRNM_WORKER_JOURNAL_RECORD_CAPACITY_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_journal_record_capacity_hia)");
    println!("cargo::rerun-if-env-changed={JOURNAL_RECORD_CAPACITY_PROFILE}");
    if let Some(profile) = std::env::var_os(JOURNAL_RECORD_CAPACITY_PROFILE) {
        assert!(
            std::env::var_os("CARGO_FEATURE_WORKER_JOURNAL_RECORD_CAPACITY_CANDIDATE").is_some(),
            "Worker journal record-capacity profile requires --features worker-journal-record-capacity-candidate"
        );
        assert_eq!(
            profile,
            std::ffi::OsStr::new("selfhost"),
            "unsupported Worker journal record-capacity profile"
        );
        assert!(
            std::env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
                && std::env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
            "native Worker journal record-capacity requires x86_64-unknown-linux-gnu host and target"
        );
        assert_eq!(
            std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_JOURNAL_RECORD_CAPACITY")
                .as_deref(),
            Ok("selfhost"),
            "verified native Worker journal record-capacity metadata is missing"
        );
        println!("cargo::rustc-cfg=worker_journal_record_capacity_hia");
    }
    const JOURNAL_BYTE_EXTENT_PROFILE: &str = "TRNM_WORKER_JOURNAL_BYTE_EXTENT_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_journal_byte_extent_hia)");
    println!("cargo::rerun-if-env-changed={JOURNAL_BYTE_EXTENT_PROFILE}");
    if let Some(profile) = std::env::var_os(JOURNAL_BYTE_EXTENT_PROFILE) {
        assert!(
            std::env::var_os("CARGO_FEATURE_WORKER_JOURNAL_BYTE_EXTENT_CANDIDATE").is_some(),
            "Worker journal byte-extent profile requires --features worker-journal-byte-extent-candidate"
        );
        assert_eq!(
            profile,
            std::ffi::OsStr::new("selfhost"),
            "unsupported Worker journal byte-extent profile"
        );
        assert!(
            std::env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
                && std::env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
            "native Worker journal byte-extent requires x86_64-unknown-linux-gnu host and target"
        );
        assert_eq!(
            std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_JOURNAL_BYTE_EXTENT")
                .as_deref(),
            Ok("selfhost"),
            "verified native Worker journal byte-extent metadata is missing"
        );
        println!("cargo::rustc-cfg=worker_journal_byte_extent_hia");
    }
    const JOURNAL_APPEND_LINE_BREAK_PROFILE: &str = "TRNM_WORKER_JOURNAL_APPEND_LINE_BREAK_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_journal_append_line_break_hia)");
    println!("cargo::rerun-if-env-changed={JOURNAL_APPEND_LINE_BREAK_PROFILE}");
    if let Some(profile) = std::env::var_os(JOURNAL_APPEND_LINE_BREAK_PROFILE) {
        assert!(
            std::env::var_os("CARGO_FEATURE_WORKER_JOURNAL_APPEND_LINE_BREAK_CANDIDATE").is_some(),
            "Worker journal append-line-break profile requires --features worker-journal-append-line-break-candidate"
        );
        assert_eq!(
            profile,
            std::ffi::OsStr::new("selfhost"),
            "unsupported Worker journal append-line-break profile"
        );
        assert!(
            std::env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
                && std::env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
            "native Worker journal append-line-break requires x86_64-unknown-linux-gnu host and target"
        );
        assert_eq!(
            std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_JOURNAL_APPEND_LINE_BREAK")
                .as_deref(),
            Ok("selfhost"),
            "verified native Worker journal append-line-break metadata is missing"
        );
        println!("cargo::rustc-cfg=worker_journal_append_line_break_hia");
    }
    const JOURNAL_BLANK_RECORD_PROFILE: &str = "TRNM_WORKER_JOURNAL_BLANK_RECORD_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_journal_blank_record_hia)");
    println!("cargo::rerun-if-env-changed={JOURNAL_BLANK_RECORD_PROFILE}");
    if let Some(profile) = std::env::var_os(JOURNAL_BLANK_RECORD_PROFILE) {
        assert!(
            std::env::var_os("CARGO_FEATURE_WORKER_JOURNAL_BLANK_RECORD_CANDIDATE").is_some(),
            "Worker journal blank-record profile requires --features worker-journal-blank-record-candidate"
        );
        assert_eq!(
            profile,
            std::ffi::OsStr::new("selfhost"),
            "unsupported Worker journal blank-record profile"
        );
        assert!(
            std::env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
                && std::env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
            "native Worker journal blank-record requires x86_64-unknown-linux-gnu host and target"
        );
        assert_eq!(
            std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_JOURNAL_BLANK_RECORD")
                .as_deref(),
            Ok("selfhost"),
            "verified native Worker journal blank-record metadata is missing"
        );
        println!("cargo::rustc-cfg=worker_journal_blank_record_hia");
    }
    const JOURNAL_READ_FRAMING_PROFILE: &str = "TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_journal_read_framing_hia)");
    println!("cargo::rerun-if-env-changed={JOURNAL_READ_FRAMING_PROFILE}");
    if let Some(profile) = std::env::var_os(JOURNAL_READ_FRAMING_PROFILE) {
        assert!(
            std::env::var_os("CARGO_FEATURE_WORKER_JOURNAL_READ_FRAMING_CANDIDATE").is_some(),
            "Worker journal read-framing profile requires --features worker-journal-read-framing-candidate"
        );
        assert_eq!(
            profile,
            std::ffi::OsStr::new("selfhost"),
            "unsupported Worker journal read-framing profile"
        );
        assert!(
            std::env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
                && std::env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
            "native Worker journal read-framing requires x86_64-unknown-linux-gnu host and target"
        );
        assert_eq!(
            std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_JOURNAL_READ_FRAMING")
                .as_deref(),
            Ok("selfhost"),
            "verified native Worker journal read-framing metadata is missing"
        );
        println!("cargo::rustc-cfg=worker_journal_read_framing_hia");
    }
    #[cfg(not(unix))]
    {
        println!("cargo::rustc-check-cfg=cfg(worker_pipe_drain_hia)");
        println!("cargo::rerun-if-env-changed=TRNM_WORKER_PIPE_DRAIN_PROFILE");
        assert!(
            std::env::var_os("TRNM_WORKER_PIPE_DRAIN_PROFILE").is_none(),
            "native Worker pipe profile requires Linux x86-64"
        );
    }
    #[cfg(unix)]
    worker_pipe::configure();
    const DECISIONS_PROFILE: &str = "TRNM_WORKER_DECISIONS_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_decisions_hia)");
    println!("cargo::rerun-if-env-changed={DECISIONS_PROFILE}");
    if let Some(profile) = std::env::var_os(DECISIONS_PROFILE).filter(|_| !direct_decisions) {
        assert!(
            std::env::var_os("CARGO_FEATURE_WORKER_DECISIONS_CANDIDATE").is_some(),
            "Worker decisions profile requires --features worker-decisions-candidate"
        );
        assert_eq!(
            profile,
            std::ffi::OsStr::new("selfhost"),
            "unsupported Worker decisions profile"
        );
        assert!(
            std::env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
                && std::env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
            "native Worker decisions require x86_64-unknown-linux-gnu host and target"
        );
        assert_eq!(
            std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_DECISIONS").as_deref(),
            Ok("selfhost"),
            "verified native Worker decisions metadata is missing"
        );
        assert_eq!(
            std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_CLOCK").as_deref(),
            Ok("selfhost"),
            "verified native Worker clock metadata is missing"
        );
        assert_eq!(
            std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_WORKER_SHELL_LEAF").as_deref(),
            Ok("selfhost"),
            "verified native Worker shell leaf metadata is missing"
        );
        println!("cargo::rustc-cfg=worker_decisions_hia");
    }
    const PRIVATE_BRIDGE_PROFILE: &str = "TRNM_WORKER_PRIVATE_OWNER_BRIDGE_PROFILE";
    println!("cargo::rerun-if-env-changed={PRIVATE_BRIDGE_PROFILE}");
    assert!(
        std::env::var_os(PRIVATE_BRIDGE_PROFILE).is_none(),
        "private-owner bridge does not select the ordinary Worker"
    );
    // Only this ordinary Worker build supplies the full flush context used by
    // the paired original/native branch tests. Standalone boundary oracles do
    // not compile that context, even when rustc itself builds a test harness.
    println!("cargo::rustc-check-cfg=cfg(worker_log_consumer_tests)");
    println!("cargo::rustc-cfg=worker_log_consumer_tests");
    const PROFILE: &str = "TRNM_WORKER_TASK_STATE_PROFILE";
    const DIGEST_PROFILE: &str = "TRNM_WORKER_PAYLOAD_DIGEST_PROFILE";
    const TASK_LOCK_PROFILE: &str = "TRNM_WORKER_TASK_LOCK_PROFILE";
    const ACK_APPEND_PROFILE: &str = "TRNM_WORKER_ACK_APPEND_PROFILE";
    const LOG_APPEND_PROFILE: &str = "TRNM_WORKER_LOG_APPEND_PROFILE";
    const INGRESS_PROFILE: &str = "TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_ingress_flush_update_hia)");
    println!("cargo::rerun-if-env-changed={INGRESS_PROFILE}");
    println!("cargo::rustc-check-cfg=cfg(worker_log_append_hia)");
    println!("cargo::rerun-if-env-changed={LOG_APPEND_PROFILE}");
    println!("cargo::rustc-check-cfg=cfg(worker_ack_append_hia)");
    println!("cargo::rerun-if-env-changed={ACK_APPEND_PROFILE}");
    println!("cargo::rustc-check-cfg=cfg(worker_task_lock_hia)");
    println!("cargo::rerun-if-env-changed={TASK_LOCK_PROFILE}");
    println!("cargo::rustc-check-cfg=cfg(worker_payload_digest_hia)");
    println!("cargo::rerun-if-env-changed={DIGEST_PROFILE}");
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
    if let Some(profile) = std::env::var_os(DIGEST_PROFILE) {
        assert!(
            std::env::var_os("CARGO_FEATURE_WORKER_TASK_STATE_CANDIDATE").is_some(),
            "Worker payload digest profile requires --features worker-task-state-candidate"
        );
        assert_eq!(
            profile,
            std::ffi::OsStr::new("selfhost"),
            "unsupported Worker payload digest build profile"
        );
        println!("cargo::rustc-cfg=worker_payload_digest_hia");
    }
    if let Some(profile) = std::env::var_os(TASK_LOCK_PROFILE).filter(|_| !direct_task_lock) {
        assert!(
            std::env::var_os("CARGO_FEATURE_WORKER_TASK_LOCK_CANDIDATE").is_some(),
            "Worker task-lock build profile requires --features worker-task-lock-candidate"
        );
        assert_eq!(
            profile,
            std::ffi::OsStr::new("selfhost"),
            "unsupported Worker task-lock build profile"
        );
        assert!(
            std::env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
                && std::env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
            "native Worker task-lock requires x86_64-unknown-linux-gnu host and target"
        );
        // A dependency's rustc-link-arg does not reach this executable. The
        // boundary has already verified and staged this exact source-owned
        // script; apply its RX/RW/cache layout assertions at the final link,
        // including the normal Worker test binary.
        let script = std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_TASK_LOCK_LINKER_SCRIPT")
            .expect("verified native Worker task-lock linker script metadata is missing");
        assert!(
            std::path::Path::new(&script).is_absolute()
                && !script.contains([',', '\n', '\r', '\0']),
            "invalid verified native Worker task-lock linker script path"
        );
        println!("cargo::rerun-if-changed={script}");
        println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-T,{script}");
        println!("cargo::rustc-cfg=worker_task_lock_hia");
    }
    #[cfg(unix)]
    let direct_ack = worker_ack_aarch64::configure_if_selected();
    #[cfg(not(unix))]
    let direct_ack = false;
    if !direct_ack {
        if let Some(profile) = std::env::var_os(ACK_APPEND_PROFILE) {
            assert!(
                std::env::var_os("CARGO_FEATURE_WORKER_TASK_STATE_CANDIDATE").is_some(),
                "Worker Ack append profile requires --features worker-task-state-candidate"
            );
            assert_eq!(
                profile,
                std::ffi::OsStr::new("selfhost"),
                "unsupported Worker Ack append profile"
            );
            assert!(
                std::env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
                    && std::env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
                "native Worker Ack append requires x86_64-unknown-linux-gnu host and target"
            );
            let script =
                std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_ACK_APPEND_LINKER_SCRIPT")
                    .expect("verified native Worker Ack linker script metadata is missing");
            assert!(
                std::path::Path::new(&script).is_absolute()
                    && !script.contains([',', '\n', '\r', '\0']),
                "invalid verified native Worker Ack linker script path"
            );
            println!("cargo::rerun-if-changed={script}");
            println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-T,{script}");
            println!(
                "cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-z,noexecstack,-z,relro,-z,now"
            );
            println!("cargo::rustc-cfg=worker_ack_append_hia");
        }
    }
    #[cfg(unix)]
    let direct_flush = worker_ingress_flush_update_aarch64::configure_if_selected();
    #[cfg(not(unix))]
    let direct_flush = false;
    if !direct_flush {
        if let Some(profile) = std::env::var_os(INGRESS_PROFILE) {
            assert!(
                std::env::var_os("CARGO_FEATURE_WORKER_TASK_STATE_CANDIDATE").is_some(),
                "Worker ingress update profile requires --features worker-task-state-candidate"
            );
            assert_eq!(
                profile,
                std::ffi::OsStr::new("selfhost"),
                "unsupported Worker ingress update profile"
            );
            assert!(
                std::env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
                    && std::env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
                "native Worker ingress update requires x86_64-unknown-linux-gnu host and target"
            );
            assert_eq!(
                std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_INGRESS_FLUSH_UPDATE")
                    .as_deref(),
                Ok("selfhost"),
                "verified native Worker ingress update metadata is missing"
            );
            println!(
                "cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-z,noexecstack,-z,relro,-z,now"
            );
            println!("cargo::rustc-cfg=worker_ingress_flush_update_hia");
        }
    }
    #[cfg(unix)]
    let direct_log = worker_log_aarch64::configure_if_selected();
    #[cfg(not(unix))]
    let direct_log = false;
    if !direct_log {
        if let Some(profile) = std::env::var_os(LOG_APPEND_PROFILE) {
            assert!(
                std::env::var_os("CARGO_FEATURE_WORKER_TASK_STATE_CANDIDATE").is_some(),
                "Worker Log append profile requires --features worker-task-state-candidate"
            );
            assert_eq!(
                profile,
                std::ffi::OsStr::new("selfhost"),
                "unsupported Worker Log append profile"
            );
            assert_eq!(
                std::env::var_os(ACK_APPEND_PROFILE).as_deref(),
                Some(std::ffi::OsStr::new("selfhost")),
                "native Worker Log append requires the shared Ack selfhost owner"
            );
            assert!(
                std::env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
                    && std::env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
                "native Worker Log append requires x86_64-unknown-linux-gnu host and target"
            );
            assert_eq!(
                std::env::var("DEP_TRNM_WORKER_TASK_STATE_BOUNDARY_LOG_APPEND_REQUIRES_ACK")
                    .as_deref(),
                Ok("selfhost"),
                "verified native Worker Log shared-owner metadata is missing"
            );
            // The Ack block already supplies the only final reader/cache layout.
            // Linking a second script or selecting an independent append owner
            // here would separate state shared by Ack, Event and Progress.
            println!("cargo::rustc-cfg=worker_log_append_hia");
        }
    }
}
