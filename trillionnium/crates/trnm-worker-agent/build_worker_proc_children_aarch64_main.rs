//! Select the explicitly requested, source-bound native AArch64 child parser.
use std::{env, ffi::OsStr};

const PROFILE: &str = "TRNM_WORKER_PROC_CHILDREN_PROFILE";

/// Every other value reaches the retained original selector.
pub fn configure_if_selected() -> bool {
    println!("cargo::rustc-check-cfg=cfg(worker_proc_children_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    if env::var_os(PROFILE).as_deref() != Some(OsStr::new("aarch64-direct")) {
        return false;
    }
    #[cfg(not(feature = "worker-proc-children-candidate"))]
    {
        panic!("Worker ARM children requires worker-proc-children-candidate");
    }
    #[cfg(all(feature = "worker-proc-children-candidate", not(unix)))]
    {
        panic!("Worker ARM children requires native Linux AArch64");
    }
    #[cfg(all(feature = "worker-proc-children-candidate", unix))]
    {
        selected::configure();
        true
    }
}

#[cfg(all(unix, feature = "worker-proc-children-candidate"))]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        io::Read,
        os::unix::fs::MetadataExt,
        path::{Path, PathBuf},
    };

    const MANIFEST: &str = "trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_combined_direct.manifest";
    const ARCHIVE_HEX: &str = "trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_combined_direct.hex";
    const ARCHIVE_BYTES: usize = 65424;
    const ARCHIVE_SHA256: &str = "b9a2f583fb32d8871c8244b2ccd61fda0cd7a4a890f86958058432af76e71720";
    const BACKEND_SHA256: &str = "d21bd17a3d06a4d94c2ef3208afa6227aaae0d56e62f0d7325ca3b333ef3d95c";

    const SOURCES: &[&str] = &[
        ".github/workflows/hia-worker-proc-children-v1.yml",
        "AGENTS.md",
        "config/hia-migration-additions-v2.json",
        "config/hia-migration-worker-children-merged-v1.json",
        "config/hia-migration-worker-children-v1.json",
        "config/hia-migration-worker-subreaper-merged-v1.json",
        "config/pon/pq-cross-branch-corpus-v1.json",
        "config/portability-inventory-v1.json",
        "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
        "hia/components.json",
        "hia/platform/bench/main_build.py",
        "hia/platform/build.py",
        "hia/platform/executor_profile_arm_source_v1/native_components.py",
        "hia/platform/executor_profile_arm_source_v1/publish.py",
        "hia/platform/executor_profile_source_v1/profile-components-origin.json",
        "hia/platform/executor_profile_source_v1/profile-dispatch-origin.json",
        "hia/platform/executor_profile_source_v1/publish.py",
        "hia/platform/executor_profile_source_v1/source-transition.json",
        "hia/platform/executor_profile_source_v1/source_history.py",
        "hia/platform/executor_schedule_arm_source_v1/publish.py",
        "hia/platform/executor_schedule_source_v1/publish.py",
        "hia/platform/executor_schedule_source_v1/source-transition.json",
        "hia/platform/executor_schedule_source_v1/source_history.py",
        "hia/platform/mempool_durable_node_v1/publish.py",
        "hia/platform/node_current_snapshot_v1/README.md",
        "hia/platform/node_current_snapshot_v1/qualification_controller.py",
        "hia/platform/node_directory_names_v1/CONTRACT.md",
        "hia/platform/node_directory_names_v1/linux_x64.S",
        "hia/platform/node_directory_names_v1/step.hepta",
        "hia/platform/node_integrated_source_v1/publish.py",
        "hia/platform/node_integrated_source_v2/publish.py",
        "hia/platform/node_integrated_source_v3/publish.py",
        "hia/platform/node_integrated_source_v4/publish.py",
        "hia/platform/node_integrated_source_v5/publish.py",
        "hia/platform/worker_bounded_read_consumer_v1/CONTRACT.md",
        "hia/platform/worker_bounded_read_consumer_v1/__init__.py",
        "hia/platform/worker_bounded_read_consumer_v1/publish.py",
        "hia/platform/worker_bounded_read_consumer_v1/qualify.py",
        "hia/platform/worker_bounded_read_exact_v1/CONTRACT.md",
        "hia/platform/worker_bounded_read_exact_v1/__init__.py",
        "hia/platform/worker_bounded_read_exact_v1/adapter.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/Cargo.toml.in",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/allocation.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/build.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/observations.c",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/original.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/tests.rs",
        "hia/platform/worker_bounded_read_exact_v1/linux_x64.S",
        "hia/platform/worker_bounded_read_exact_v1/native_build.py",
        "hia/platform/worker_bounded_read_exact_v1/qualify.py",
        "hia/platform/worker_bounded_read_exact_v1/step.hepta",
        "hia/platform/worker_collector_source_v1/publish.py",
        "hia/platform/worker_collector_v1/static_build.py",
        "hia/platform/worker_followup_combined_profile_source_v1/README.md",
        "hia/platform/worker_followup_combined_profile_source_v1/__init__.py",
        "hia/platform/worker_followup_combined_profile_source_v1/arm.py",
        "hia/platform/worker_followup_combined_profile_source_v1/node.py",
        "hia/platform/worker_followup_combined_profile_source_v1/publish.py",
        "hia/platform/worker_followup_combined_profile_source_v1/qualify_subreaper.py",
        "hia/platform/worker_followup_combined_profile_source_v1/source-transition.json",
        "hia/platform/worker_followup_combined_profile_source_v1/source_history.py",
        "hia/platform/worker_followup_combined_profile_source_v1/subreaper.py",
        "hia/platform/worker_followup_main_profile_source_v1/README.md",
        "hia/platform/worker_followup_main_profile_source_v1/__init__.py",
        "hia/platform/worker_followup_main_profile_source_v1/arm.py",
        "hia/platform/worker_followup_main_profile_source_v1/node.py",
        "hia/platform/worker_followup_main_profile_source_v1/publish.py",
        "hia/platform/worker_followup_main_profile_source_v1/qualify_subreaper.py",
        "hia/platform/worker_followup_main_profile_source_v1/source-transition.json",
        "hia/platform/worker_followup_main_profile_source_v1/source_history.py",
        "hia/platform/worker_followup_main_profile_source_v1/subreaper.py",
        "hia/platform/worker_group_signal_v1/static_build.py",
        "hia/platform/worker_journal_read_framing/static_build.py",
        "hia/platform/worker_pidfd_v1/CONTRACT.md",
        "hia/platform/worker_pidfd_v1/abi_check.c",
        "hia/platform/worker_pidfd_v1/linux_x64.S",
        "hia/platform/worker_pidfd_v1/static_build.py",
        "hia/platform/worker_pidfd_v1/step.hepta",
        "hia/platform/worker_pipe_borrowed_v1/static_build.py",
        "hia/platform/worker_pipe_drain/contract.py",
        "hia/platform/worker_pipe_drain/original.py",
        "hia/platform/worker_proc_arm_source_v1/publish.py",
        "hia/platform/worker_proc_children_aarch64_combined_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_aarch64_combined_v1/__init__.py",
        "hia/platform/worker_proc_children_aarch64_combined_v1/publish.py",
        "hia/platform/worker_proc_children_aarch64_combined_v1/qualify.py",
        "hia/platform/worker_proc_children_aarch64_combined_v1/source_roster.py",
        "hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py",
        "hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py",
        "hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py",
        "hia/platform/worker_proc_children_aarch64_main_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_aarch64_main_v1/__init__.py",
        "hia/platform/worker_proc_children_aarch64_main_v1/publish.py",
        "hia/platform/worker_proc_children_aarch64_main_v1/qualify.py",
        "hia/platform/worker_proc_children_aarch64_main_v1/source_roster.py",
        "hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_aarch64_v1/__init__.py",
        "hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S",
        "hia/platform/worker_proc_children_aarch64_v1/abi_probe.c",
        "hia/platform/worker_proc_children_aarch64_v1/qualify.py",
        "hia/platform/worker_proc_children_aarch64_v1/static_build.py",
        "hia/platform/worker_proc_children_callable_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_callable_v1/binding.rs",
        "hia/platform/worker_proc_children_callable_v1/static_build.py",
        "hia/platform/worker_proc_children_callable_v1/worker_proc_children.h",
        "hia/platform/worker_proc_children_consumer_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_consumer_v1/binding.rs",
        "hia/platform/worker_proc_children_consumer_v1/coexist.py",
        "hia/platform/worker_proc_children_consumer_v1/publish.py",
        "hia/platform/worker_proc_children_consumer_v1/qualify.py",
        "hia/platform/worker_proc_children_merged_profile_source_v1/README.md",
        "hia/platform/worker_proc_children_merged_profile_source_v1/__init__.py",
        "hia/platform/worker_proc_children_merged_profile_source_v1/arm.py",
        "hia/platform/worker_proc_children_merged_profile_source_v1/node.py",
        "hia/platform/worker_proc_children_merged_profile_source_v1/publish.py",
        "hia/platform/worker_proc_children_merged_profile_source_v1/source-transition.json",
        "hia/platform/worker_proc_children_merged_profile_source_v1/source_history.py",
        "hia/platform/worker_proc_children_profile_source_v1/README.md",
        "hia/platform/worker_proc_children_profile_source_v1/__init__.py",
        "hia/platform/worker_proc_children_profile_source_v1/arm.py",
        "hia/platform/worker_proc_children_profile_source_v1/node.py",
        "hia/platform/worker_proc_children_profile_source_v1/publish.py",
        "hia/platform/worker_proc_children_profile_source_v1/source-transition.json",
        "hia/platform/worker_proc_children_profile_source_v1/source_history.py",
        "hia/platform/worker_proc_children_source_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_source_v1/arm-source-additions.json",
        "hia/platform/worker_proc_children_source_v1/source-transition.json",
        "hia/platform/worker_proc_children_source_v1/source_history.py",
        "hia/platform/worker_proc_identity/abi.json",
        "hia/platform/worker_proc_identity/adapter_linux_x64.S",
        "hia/platform/worker_proc_identity/authoring/generate_emitter.py",
        "hia/platform/worker_proc_identity/build.py",
        "hia/platform/worker_proc_identity/emitter.hepta",
        "hia/platform/worker_proc_identity_consumer_v1/publish.py",
        "hia/platform/worker_proc_source_v1/publish.py",
        "hia/platform/worker_proc_source_v1/source-transition.json",
        "hia/platform/worker_proc_source_v1/source_history.py",
        "hia/platform/worker_process_aarch64_v1/elf_binding.py",
        "hia/platform/worker_process_aarch64_v1/static_build.py",
        "hia/platform/worker_profiles_dual_arch_v1/rebind.py",
        "hia/platform/worker_profiles_successor_v6/rebind.py",
        "hia/platform/worker_shell_leaf_v1/static_build.py",
        "hia/platform/worker_subreaper_consumer_v1/CONTRACT.md",
        "hia/platform/worker_subreaper_consumer_v1/authoring.py",
        "hia/platform/worker_subreaper_consumer_v1/binding.rs",
        "hia/platform/worker_subreaper_consumer_v1/constructor.py",
        "hia/platform/worker_subreaper_consumer_v1/controls.py",
        "hia/platform/worker_subreaper_consumer_v1/emitter.hepta",
        "hia/platform/worker_subreaper_consumer_v1/libc_profile.py",
        "hia/platform/worker_subreaper_consumer_v1/oracle.py",
        "hia/platform/worker_subreaper_consumer_v1/pidfd_callback_linux_x64.S",
        "hia/platform/worker_subreaper_consumer_v1/provenance.py",
        "hia/platform/worker_subreaper_consumer_v1/publish.py",
        "hia/platform/worker_subreaper_consumer_v1/qualify.py",
        "hia/platform/worker_subreaper_consumer_v1/qualify_ordinary.py",
        "hia/platform/worker_subreaper_consumer_v1/rust_boundary.rs",
        "hia/platform/worker_subreaper_consumer_v1/source_contract.py",
        "hia/platform/worker_subreaper_consumer_v1/unwind_return_linux_x64.S",
        "hia/platform/worker_subreaper_consumer_v1/verification.py",
        "hia/platform/worker_subreaper_install/README.md",
        "hia/platform/worker_subreaper_install/abi.json",
        "hia/platform/worker_subreaper_install/adapter_linux_x64.S",
        "hia/platform/worker_subreaper_install/authoring/generate_emitter.py",
        "hia/platform/worker_subreaper_install/build.py",
        "hia/platform/worker_subreaper_install/emitter.hepta",
        "hia/platform/worker_subreaper_install/libc_profile.py",
        "hia/platform/worker_subreaper_install/original.py",
        "hia/platform/worker_subreaper_merged_profile_source_v1/README.md",
        "hia/platform/worker_subreaper_merged_profile_source_v1/__init__.py",
        "hia/platform/worker_subreaper_merged_profile_source_v1/arm.py",
        "hia/platform/worker_subreaper_merged_profile_source_v1/coexist.py",
        "hia/platform/worker_subreaper_merged_profile_source_v1/node.py",
        "hia/platform/worker_subreaper_merged_profile_source_v1/publish.py",
        "hia/platform/worker_subreaper_merged_profile_source_v1/qualify_ordinary.py",
        "hia/platform/worker_subreaper_merged_profile_source_v1/qualify_subreaper.py",
        "hia/platform/worker_subreaper_merged_profile_source_v1/source-transition.json",
        "hia/platform/worker_subreaper_merged_profile_source_v1/source_history.py",
        "hia/platform/worker_subreaper_merged_profile_source_v1/subreaper.py",
        "hia/platform/worker_subreaper_shared/README.md",
        "hia/platform/worker_subreaper_shared/adapter_linux_x64.S",
        "hia/platform/worker_subreaper_shared/authoring/generate_emitter.py",
        "hia/platform/worker_subreaper_shared/build.py",
        "hia/platform/worker_subreaper_shared/contract.py",
        "hia/platform/worker_subreaper_shared/controls.py",
        "hia/platform/worker_subreaper_shared/emitter.hepta",
        "hia/platform/worker_subreaper_shared/normal.py",
        "hia/platform/worker_subreaper_shared/original.py",
        "hia/platform/worker_subreaper_shared/qualify.py",
        "hia/platform/worker_subreaper_shared/rust_reference.rs",
        "hia/platform/worker_subreaper_shared/verification.py",
        "hia/platform/worker_subreaper_shared/worker_subreaper_shared.h",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/CONTRACT.md",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/__init__.py",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/contract.py",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/ordinary_support.py",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/qualify_ordinary.py",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/source-transition.json",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/test_source.py",
        "hia/platform/worker_task_directory_aarch64_main_v1/README.md",
        "hia/platform/worker_task_directory_aarch64_main_v1/__init__.py",
        "hia/platform/worker_task_directory_aarch64_main_v1/contract.py",
        "hia/platform/worker_task_directory_aarch64_main_v1/publish.py",
        "hia/platform/worker_task_directory_aarch64_main_v1/qualify_ordinary.py",
        "hia/platform/worker_task_directory_aarch64_main_v1/source-transition.json",
        "hia/platform/worker_task_directory_aarch64_main_v1/test_source.py",
        "hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md",
        "hia/platform/worker_task_directory_aarch64_v1/__init__.py",
        "hia/platform/worker_task_directory_aarch64_v1/abi_probe.c",
        "hia/platform/worker_task_directory_aarch64_v1/abi_protocol.c",
        "hia/platform/worker_task_directory_aarch64_v1/compiler_entry.py",
        "hia/platform/worker_task_directory_aarch64_v1/contract.py",
        "hia/platform/worker_task_directory_aarch64_v1/elf_controls.py",
        "hia/platform/worker_task_directory_aarch64_v1/extent_probe.c",
        "hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py",
        "hia/platform/worker_task_directory_aarch64_v1/linux_aarch64.S",
        "hia/platform/worker_task_directory_aarch64_v1/qualify.py",
        "hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta",
        "hia/platform/worker_task_directory_aarch64_v1/source-transition.json",
        "hia/platform/worker_task_directory_aarch64_v1/static_build.py",
        "hia/platform/worker_task_directory_aarch64_v1/step_abi_aarch64.S",
        "hia/platform/worker_task_directory_aarch64_v1/test_source.py",
        "hia/platform/worker_task_directory_consumer_v1/CONTRACT.md",
        "hia/platform/worker_task_directory_consumer_v1/__init__.py",
        "hia/platform/worker_task_directory_consumer_v1/coexist.py",
        "hia/platform/worker_task_directory_consumer_v1/contract.py",
        "hia/platform/worker_task_directory_consumer_v1/directory.rs",
        "hia/platform/worker_task_directory_consumer_v1/fixtures/adapter_native.rs",
        "hia/platform/worker_task_directory_consumer_v1/native_build.py",
        "hia/platform/worker_task_directory_consumer_v1/publish.py",
        "hia/platform/worker_task_directory_consumer_v1/qualify.py",
        "hia/platform/worker_task_directory_consumer_v1/qualify_ordinary.py",
        "hia/platform/worker_task_directory_consumer_v1/source-transition.json",
        "hia/platform/worker_task_directory_main_v1/CONTRACT.md",
        "hia/platform/worker_task_directory_main_v1/__init__.py",
        "hia/platform/worker_task_directory_main_v1/coexist.py",
        "hia/platform/worker_task_directory_main_v1/contract.py",
        "hia/platform/worker_task_directory_main_v1/native_build.py",
        "hia/platform/worker_task_directory_main_v1/publish.py",
        "hia/platform/worker_task_directory_main_v1/qualify.py",
        "hia/platform/worker_task_directory_main_v1/qualify_ordinary.py",
        "hia/platform/worker_task_directory_main_v1/source_roster.py",
        "hia/platform/worker_waitid_v1/static_build.py",
        "hia/qualification/compiler-binding.json",
        "hia/src/codec/json_primitives.hepta",
        "hia/src/worker_agent/audit_metadata_normalize.hepta",
        "hia/src/worker_agent/proc_children.hepta",
        "hia/src/worker_agent/proc_identity.hepta",
        "hia/tests/__init__.py",
        "hia/tests/c_worker_proc_children_callable.c",
        "hia/tests/native_support.py",
        "hia/tests/node_directory_names_native.rs",
        "hia/tests/node_directory_names_step.c",
        "hia/tests/node_directory_names_transport.c",
        "hia/tests/node_directory_names_wrapper.rs",
        "hia/tests/node_init_current_test_fixtures.py",
        "hia/tests/rust_worker_proc_children.rs",
        "hia/tests/rust_worker_proc_children_callable.rs",
        "hia/tests/test_bench_emitter_capacity.py",
        "hia/tests/test_executor_profile_arm_source_publication.py",
        "hia/tests/test_executor_profile_source_epoch.py",
        "hia/tests/test_executor_profile_source_publication.py",
        "hia/tests/test_migration_external_worker_children_witness_paths.py",
        "hia/tests/test_migration_external_worker_subreaper_witness_paths.py",
        "hia/tests/test_node_current_snapshot_qualification.py",
        "hia/tests/test_node_init_current_test_fixtures.py",
        "hia/tests/test_node_integrated_publication_v5.py",
        "hia/tests/test_node_merged_rust_binding.py",
        "hia/tests/test_subreaper_merged_rust_binding.py",
        "hia/tests/test_worker_bounded_read_consumer.py",
        "hia/tests/test_worker_bounded_read_exact_source.py",
        "hia/tests/test_worker_children_merged_migration_v1.py",
        "hia/tests/test_worker_children_migration_v1.py",
        "hia/tests/test_worker_followup_combined_profile_source.py",
        "hia/tests/test_worker_followup_combined_publications.py",
        "hia/tests/test_worker_followup_main_profile_source.py",
        "hia/tests/test_worker_followup_main_publications.py",
        "hia/tests/test_worker_proc_children.py",
        "hia/tests/test_worker_proc_children_aarch64_combined.py",
        "hia/tests/test_worker_proc_children_aarch64_consumer.py",
        "hia/tests/test_worker_proc_children_aarch64_main.py",
        "hia/tests/test_worker_proc_children_callable.py",
        "hia/tests/test_worker_proc_children_coexist.py",
        "hia/tests/test_worker_proc_children_consumer.py",
        "hia/tests/test_worker_proc_children_merged_profile_source.py",
        "hia/tests/test_worker_proc_children_profile_source.py",
        "hia/tests/test_worker_proc_children_source_history.py",
        "hia/tests/test_worker_proc_identity.py",
        "hia/tests/test_worker_subreaper_consumer.py",
        "hia/tests/test_worker_subreaper_merged_migration_v1.py",
        "hia/tests/test_worker_subreaper_merged_profile_source.py",
        "hia/tests/test_worker_task_directory_consumer.py",
        "hia/tests/test_worker_task_directory_main.py",
        "hia/tests/test_worker_task_lock_main_source.py",
        "hia/toolchain-targets.lock.json",
        "hia/toolchain.lock.json",
        "hia/tools/check_migration.py",
        "hia/tools/direct_target.py",
        "hia/tools/ml_dsa_original.py",
        "hia/tools/toolchain.py",
        "hia/tools/worker_children_merged_migration_v1.py",
        "hia/tools/worker_children_migration_v1.py",
        "hia/tools/worker_followup_combined_migration_v1.py",
        "hia/tools/worker_followup_main_migration_v1.py",
        "hia/tools/worker_subreaper_merged_migration_v1.py",
        "rust-toolchain.toml",
        "scripts/project-preflight.sh",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-executor/Cargo.toml",
        "trillionnium/crates/trnm-executor/build.rs",
        "trillionnium/crates/trnm-executor/build_profile_native.rs",
        "trillionnium/crates/trnm-executor/src/lib.rs",
        "trillionnium/crates/trnm-executor/src/profile_native.rs",
        "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_bounded_read.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_pidfd.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_combined.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_main.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64_main.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_task_directory_main.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_aarch64_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/build.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/task_lock_aarch64_main_build.rs",
    ];
    const SOURCE_MODES: &[u32] = &[
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o600, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o600, 0o600, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o755, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
        0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644,
    ];
    const CURRENT_CALLERS: &[(&str, usize, &str)] = &[
        (
            "trillionnium/crates/trnm-worker-agent/Cargo.toml",
            2636,
            "e17a9229562d44d340693f95ec444ba727569e766ad3c2ef8e6915088cd01ee2",
        ),
        (
            "trillionnium/crates/trnm-worker-agent/build.rs",
            27022,
            "c6b0341521d60094bda13d457dd73e503be7310668b0bb0426d55cf21e175080",
        ),
        (
            "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
            39136,
            "71a192787e51786443e028d733899de7873fdd1c5e2bfe4f057a96024a499976",
        ),
    ];
    const SOURCE_EPOCH_PATH: &str =
        "hia/platform/worker_followup_main_profile_source_v1/source-transition.json";
    const SOURCE_EPOCH_BYTES: usize = 618652;
    const SOURCE_EPOCH_SHA256: &str =
        "e1b3d5ec367be2e6456e494229452a7ad5d58071cbcf072af36e286ccba679ff";
    const SOURCE_EPOCH_FROZEN: bool = true;

    fn digest(bytes: &[u8]) -> String {
        format!("{:x}", Sha256::digest(bytes))
    }

    type FileIdentity = (u64, u64, u32, u64, u64, u32, u32, i64, i64, i64, i64);

    fn identity(metadata: &fs::Metadata) -> FileIdentity {
        (
            metadata.dev(),
            metadata.ino(),
            metadata.mode(),
            metadata.nlink(),
            metadata.len(),
            metadata.uid(),
            metadata.gid(),
            metadata.mtime(),
            metadata.mtime_nsec(),
            metadata.ctime(),
            metadata.ctime_nsec(),
        )
    }

    fn read(root: &Path, relative: &str, expected_mode: u32) -> Vec<u8> {
        let path = root.join(relative);
        println!("cargo::rerun-if-changed={}", path.display());
        assert_eq!(
            path.canonicalize().ok().as_deref(),
            Some(path.as_path()),
            "noncanonical Worker proc children source"
        );
        let before = fs::symlink_metadata(&path).expect("Worker proc children source metadata");
        assert!(
            before.is_file() && before.nlink() == 1 && before.len() <= 16 * 1024 * 1024,
            "Worker proc children source is nonregular, multiply linked or oversized"
        );
        assert_eq!(
            before.mode() & 0o7777,
            expected_mode,
            "Worker proc children exact source permission changed: {relative}"
        );
        let mut file = fs::File::open(&path).expect("Worker proc children source open");
        assert_eq!(
            identity(&file.metadata().expect("Worker proc children opened source")),
            identity(&before),
            "Worker proc children source changed before read"
        );
        let mut bytes = Vec::new();
        file.by_ref()
            .take(16 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .expect("Worker proc children source read");
        assert_eq!(
            bytes.len() as u64,
            before.len(),
            "Worker proc children source extent changed"
        );
        assert_eq!(
            identity(
                &file
                    .metadata()
                    .expect("Worker proc children source read metadata")
            ),
            identity(&before),
            "Worker proc children source changed during read"
        );
        assert_eq!(
            identity(
                &fs::symlink_metadata(&path).expect("Worker proc children source path metadata")
            ),
            identity(&before),
            "Worker proc children source path changed during read"
        );
        bytes
    }

    fn native_build_host() -> bool {
        cfg!(all(
            target_os = "linux",
            target_arch = "aarch64",
            target_endian = "little",
            target_pointer_width = "64"
        ))
    }

    fn source_epoch_frozen() -> bool {
        SOURCE_EPOCH_FROZEN
    }

    pub(super) fn configure() {
        assert!(
            source_epoch_frozen(),
            "Worker ARM combined source epoch remains explicitly UNFROZEN"
        );
        assert_eq!(
            SOURCES.len(),
            SOURCE_MODES.len(),
            "complete source permission roster"
        );
        assert!(
            native_build_host(),
            "Worker ARM children requires an actual native Linux AArch64 build script"
        );
        assert_eq!(
            env::var("CARGO_CFG_TARGET_ENDIAN").as_deref(),
            Ok("little"),
            "Worker ARM children endian"
        );
        assert_eq!(
            env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref(),
            Ok("64"),
            "Worker ARM children pointer width"
        );
        assert_eq!(
            env::var("HOST").as_deref(),
            Ok("aarch64-unknown-linux-gnu"),
            "Worker proc children host"
        );
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("aarch64-unknown-linux-gnu"),
            "Worker proc children target"
        );
        let manifest_dir =
            PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Worker manifest dir"));
        let root = manifest_dir
            .ancestors()
            .nth(3)
            .expect("Worker repository root");
        let raw_manifest = read(root, MANIFEST, 0o644);
        let manifest =
            std::str::from_utf8(&raw_manifest).expect("Worker proc children manifest UTF-8");
        assert!(
            manifest.ends_with('\n') && !manifest.contains('\r'),
            "noncanonical Worker proc children manifest line ending"
        );
        let rows: Vec<_> = manifest.split_terminator('\n').collect();
        assert_eq!(
            rows.len(),
            SOURCES.len() + 4,
            "Worker proc children manifest roster differs"
        );
        assert_eq!(
            rows[0], "trnm-worker-proc-children-aarch64-main-direct-v1",
            "Worker proc children manifest header"
        );
        assert_eq!(
            rows[1],
            format!("backend {BACKEND_SHA256}"),
            "Worker proc children direct backend differs"
        );
        assert_eq!(
            rows[2],
            format!("source-epoch {SOURCE_EPOCH_BYTES} {SOURCE_EPOCH_SHA256}"),
            "Worker proc children reviewed combined source epoch changed"
        );
        assert_eq!(
            rows[3],
            format!("archive {ARCHIVE_BYTES} {ARCHIVE_SHA256}"),
            "Worker proc children qualified archive identity changed"
        );
        for (index, (relative, row)) in SOURCES.iter().zip(&rows[4..]).enumerate() {
            let source = read(root, relative, SOURCE_MODES[index]);
            assert_eq!(
                *row,
                format!(
                    "source {} {} {:04o} {relative}",
                    source.len(),
                    digest(&source),
                    SOURCE_MODES[index]
                ),
                "Worker proc children source binding changed: {relative}"
            );
            if *relative == SOURCE_EPOCH_PATH {
                assert_eq!(
                    source.len(),
                    SOURCE_EPOCH_BYTES,
                    "Worker proc children fixed combined source epoch file changed"
                );
                assert_eq!(
                    digest(&source),
                    SOURCE_EPOCH_SHA256,
                    "Worker proc children fixed combined source epoch file changed"
                );
            }
            if let Some((_, bytes, sha256)) =
                CURRENT_CALLERS.iter().find(|(name, _, _)| name == relative)
            {
                assert_eq!(
                    source.len(),
                    *bytes,
                    "Worker proc children finite combined caller changed: {relative}"
                );
                assert_eq!(
                    digest(&source),
                    *sha256,
                    "Worker proc children finite combined caller changed: {relative}"
                );
            }
        }
        let encoded = read(root, ARCHIVE_HEX, 0o644);
        assert_eq!(
            encoded.len(),
            ARCHIVE_BYTES * 2,
            "Worker proc children archive hex geometry"
        );
        let digit = |value| match value {
            b'0'..=b'9' => value - b'0',
            b'a'..=b'f' => value - b'a' + 10,
            _ => panic!("noncanonical Worker proc children archive hex"),
        };
        let bytes: Vec<u8> = encoded
            .chunks_exact(2)
            .map(|pair| digit(pair[0]) * 16 + digit(pair[1]))
            .collect();
        assert_eq!(
            digest(&bytes),
            ARCHIVE_SHA256,
            "Worker proc children qualified archive identity changed"
        );
        assert!(
            bytes.starts_with(b"!<arch>\n"),
            "Worker proc children archive envelope"
        );
        let output = PathBuf::from(env::var_os("OUT_DIR").expect("Worker output directory"));
        let archive = output.join("libtrnm_worker_proc_children_hia.a");
        fs::write(&archive, &bytes).expect("stage Worker proc children archive");
        assert_eq!(
            fs::read(&archive).unwrap(),
            bytes,
            "Worker proc children archive readback"
        );
        println!("cargo::rustc-link-search=native={}", output.display());
        println!("cargo::rustc-link-lib=static=trnm_worker_proc_children_hia");
        println!("cargo::rustc-cfg=worker_proc_children_hia");
    }
}
