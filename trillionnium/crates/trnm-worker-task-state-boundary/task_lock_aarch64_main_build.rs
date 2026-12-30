//! Main-source AArch64 TaskExecutionLock selection with an exact source roster.
//! Original AArch64 and x86_64 selectors remain separate unchanged modules.

use sha2::{Digest, Sha256};
use std::ffi::OsStr;
use std::fs;
#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
use std::io::Read;
use std::io::Write;
use std::path::{Path, PathBuf};

const PROFILE: &str = "TRNM_WORKER_TASK_LOCK_PROFILE";
const SOURCE_PROFILE: &str = "TRNM_WORKER_TASK_LOCK_SOURCE_PROFILE";

const MAIN_SOURCE_NAMES: &[&str] = &[
    ".github/workflows/hia-worker-proc-children-v1.yml",
    ".github/workflows/hia-worker-proc-identity-v1.yml",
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
    "hia/platform/elf_object_storage.py",
    "hia/platform/executor_profile_arm_source_v1/README.md",
    "hia/platform/executor_profile_arm_source_v1/native_components.py",
    "hia/platform/executor_profile_arm_source_v1/publish.py",
    "hia/platform/executor_profile_native_v1/README.md",
    "hia/platform/executor_profile_native_v1/abi.h",
    "hia/platform/executor_profile_native_v1/bridge.rs",
    "hia/platform/executor_profile_native_v1/build.py",
    "hia/platform/executor_profile_native_v1/c_consumer.c",
    "hia/platform/executor_profile_native_v1/log-compat-origin.json",
    "hia/platform/executor_profile_native_v1/oracle.rs",
    "hia/platform/executor_profile_native_v1/original_oracle.py",
    "hia/platform/executor_profile_native_v1/publish.py",
    "hia/platform/executor_profile_native_v1/qualify.py",
    "hia/platform/executor_profile_native_v1/qualify_ordinary.py",
    "hia/platform/executor_profile_native_v1/rust_consumer.rs",
    "hia/platform/executor_profile_native_v1/upstream-log-MIT.txt",
    "hia/platform/executor_profile_source_v1/README.md",
    "hia/platform/executor_profile_source_v1/__init__.py",
    "hia/platform/executor_profile_source_v1/profile-components-origin.json",
    "hia/platform/executor_profile_source_v1/profile-dispatch-origin.json",
    "hia/platform/executor_profile_source_v1/publish.py",
    "hia/platform/executor_profile_source_v1/source-transition.json",
    "hia/platform/executor_profile_source_v1/source_history.py",
    "hia/platform/executor_schedule_arm_source_v1/publish.py",
    "hia/platform/executor_schedule_native_v1/README.md",
    "hia/platform/executor_schedule_native_v1/abi.h",
    "hia/platform/executor_schedule_native_v1/build.py",
    "hia/platform/executor_schedule_native_v1/c_consumer.c",
    "hia/platform/executor_schedule_native_v1/publish.py",
    "hia/platform/executor_schedule_native_v1/qualify.py",
    "hia/platform/executor_schedule_native_v1/rust_consumer.rs",
    "hia/platform/executor_schedule_source_v1/publish.py",
    "hia/platform/executor_schedule_source_v1/source-transition.json",
    "hia/platform/executor_schedule_source_v1/source_history.py",
    "hia/platform/mempool_durable_batch_v1/build.py",
    "hia/platform/mempool_durable_node_v1/publish.py",
    "hia/platform/mempool_terminal_gc_v1/original_oracle.py",
    "hia/platform/mempool_terminal_gc_v1/static_build.py",
    "hia/platform/model_state_owner/authoring/structured_ssa.py",
    "hia/platform/node_current_snapshot_v1/README.md",
    "hia/platform/node_current_snapshot_v1/qualification_controller.py",
    "hia/platform/node_directory_names_v1/CONTRACT.md",
    "hia/platform/node_directory_names_v1/linux_x64.S",
    "hia/platform/node_directory_names_v1/step.hepta",
    "hia/platform/node_initialization_current_v1/install_publication.py",
    "hia/platform/node_integrated_source_v1/publish.py",
    "hia/platform/node_integrated_source_v2/publish.py",
    "hia/platform/node_integrated_source_v3/publish.py",
    "hia/platform/node_integrated_source_v4/publish.py",
    "hia/platform/node_integrated_source_v5/README.md",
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
    "hia/platform/worker_clock/authoring/generate_emitter.py",
    "hia/platform/worker_clock/build.py",
    "hia/platform/worker_clock/elf_profile.py",
    "hia/platform/worker_clock/preflight.py",
    "hia/platform/worker_clock_aarch64_v1/static_build.py",
    "hia/platform/worker_collector_aarch64_v1/distance.py",
    "hia/platform/worker_collector_aarch64_v1/emit.py",
    "hia/platform/worker_collector_aarch64_v1/matrix.py",
    "hia/platform/worker_collector_aarch64_v1/original.py",
    "hia/platform/worker_collector_aarch64_v1/publish.py",
    "hia/platform/worker_collector_aarch64_v1/semantic.py",
    "hia/platform/worker_collector_aarch64_v1/support.py",
    "hia/platform/worker_collector_aarch64_v1/task.py",
    "hia/platform/worker_collector_aarch64_v1/task_layout.py",
    "hia/platform/worker_collector_source_v1/publish.py",
    "hia/platform/worker_collector_v1/static_build.py",
    "hia/platform/worker_decisions_aarch64_v1/borrowed_extents.py",
    "hia/platform/worker_decisions_aarch64_v2/source_history.py",
    "hia/platform/worker_decisions_aarch64_v2/static_build.py",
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
    "hia/platform/worker_ingress_flush_update/authoring/generate_update.py",
    "hia/platform/worker_ingress_flush_update/contract.py",
    "hia/platform/worker_ingress_flush_update/static_build.py",
    "hia/platform/worker_ingress_flush_update_aarch64_v1/authoring.py",
    "hia/platform/worker_ingress_flush_update_aarch64_v1/build.py",
    "hia/platform/worker_ingress_flush_update_aarch64_v1/cargo.py",
    "hia/platform/worker_ingress_flush_update_aarch64_v1/contract.py",
    "hia/platform/worker_ingress_flush_update_aarch64_v1/elf_binding.py",
    "hia/platform/worker_journal_ack_append/authoring/generate_append_shared.py",
    "hia/platform/worker_journal_ack_append/authoring/generate_emitter.py",
    "hia/platform/worker_journal_ack_append/borrowed_qualify.py",
    "hia/platform/worker_journal_ack_append/build.py",
    "hia/platform/worker_journal_ack_append/contract.py",
    "hia/platform/worker_journal_ack_append/original.py",
    "hia/platform/worker_journal_ack_append/qualify.py",
    "hia/platform/worker_journal_ack_append/static_build.py",
    "hia/platform/worker_journal_ack_append_aarch64_v1/borrowed_extents.py",
    "hia/platform/worker_journal_ack_append_aarch64_v1/programs.py",
    "hia/platform/worker_journal_ack_append_aarch64_v1/qualified_linker_layout.py",
    "hia/platform/worker_journal_ack_append_aarch64_v1/qualified_source_history.py",
    "hia/platform/worker_journal_ack_append_aarch64_v1/static_binding.py",
    "hia/platform/worker_journal_ack_append_aarch64_v1/static_build.py",
    "hia/platform/worker_journal_ack_encode/authoring/generate_encoder.py",
    "hia/platform/worker_journal_ack_encode/build.py",
    "hia/platform/worker_journal_ack_encode/original.py",
    "hia/platform/worker_journal_ack_encode/qualification/cases.py",
    "hia/platform/worker_journal_append/authoring/generate_emitter.py",
    "hia/platform/worker_journal_append/build.py",
    "hia/platform/worker_journal_append/contract.py",
    "hia/platform/worker_journal_append/fixtures.py",
    "hia/platform/worker_journal_append/original.py",
    "hia/platform/worker_journal_file/authoring/generate_emitter.py",
    "hia/platform/worker_journal_file/contract.py",
    "hia/platform/worker_journal_file/original.py",
    "hia/platform/worker_journal_file_aarch64_v1/abi.json",
    "hia/platform/worker_journal_file_aarch64_v1/abi_check.c",
    "hia/platform/worker_journal_file_aarch64_v1/adapter_linux_aarch64.S",
    "hia/platform/worker_journal_file_aarch64_v1/authoring/generate_emitter.py",
    "hia/platform/worker_journal_file_aarch64_v1/contract.py",
    "hia/platform/worker_journal_file_aarch64_v1/emitter.hepta",
    "hia/platform/worker_journal_file_aarch64_v1/observe.py",
    "hia/platform/worker_journal_file_aarch64_v1/verification.py",
    "hia/platform/worker_journal_file_aarch64_v1/worker_journal_file.h",
    "hia/platform/worker_journal_ingress_snapshot_aarch64_cargo_v1/cargo.py",
    "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/build.py",
    "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/elf_binding.py",
    "hia/platform/worker_journal_ingress_snapshot_aarch64_v1/build.py",
    "hia/platform/worker_journal_ingress_snapshot_aarch64_v1/contract.py",
    "hia/platform/worker_journal_ingress_snapshot_aarch64_v1/elf_binding.py",
    "hia/platform/worker_journal_lock/authoring/generate_emitter.py",
    "hia/platform/worker_journal_lock/contract.py",
    "hia/platform/worker_journal_lock_aarch64_v1/abi.json",
    "hia/platform/worker_journal_lock_aarch64_v1/abi_check.c",
    "hia/platform/worker_journal_lock_aarch64_v1/adapter_linux_aarch64.S",
    "hia/platform/worker_journal_lock_aarch64_v1/authoring/generate_emitter.py",
    "hia/platform/worker_journal_lock_aarch64_v1/contract.py",
    "hia/platform/worker_journal_lock_aarch64_v1/emitter.hepta",
    "hia/platform/worker_journal_lock_aarch64_v1/observe.py",
    "hia/platform/worker_journal_lock_aarch64_v1/verification.py",
    "hia/platform/worker_journal_lock_aarch64_v1/worker_journal_lock.h",
    "hia/platform/worker_journal_log_append/authoring/generate_emitter.py",
    "hia/platform/worker_journal_log_append/borrowed_qualify.py",
    "hia/platform/worker_journal_log_append/build.py",
    "hia/platform/worker_journal_log_append/cases.py",
    "hia/platform/worker_journal_log_append/contract.py",
    "hia/platform/worker_journal_log_append/original.py",
    "hia/platform/worker_journal_log_append/qualify.py",
    "hia/platform/worker_journal_log_append/static_build.py",
    "hia/platform/worker_journal_log_append_aarch64_v1/__init__.py",
    "hia/platform/worker_journal_log_append_aarch64_v1/borrowed_extents.py",
    "hia/platform/worker_journal_log_append_aarch64_v1/programs.py",
    "hia/platform/worker_journal_log_append_aarch64_v1/static_binding.py",
    "hia/platform/worker_journal_log_append_aarch64_v1/static_build.py",
    "hia/platform/worker_journal_log_encode/authoring/generate_encoder.py",
    "hia/platform/worker_journal_log_encode/build.py",
    "hia/platform/worker_journal_log_encode/original.py",
    "hia/platform/worker_journal_log_encode/qualification/cases.py",
    "hia/platform/worker_journal_next_task/authoring/generate_state_parser.py",
    "hia/platform/worker_journal_next_task/contract.py",
    "hia/platform/worker_journal_next_task/original.py",
    "hia/platform/worker_journal_next_task/state_parser.py",
    "hia/platform/worker_journal_read/authoring/generate_emitter.py",
    "hia/platform/worker_journal_read/build.py",
    "hia/platform/worker_journal_read/contract.py",
    "hia/platform/worker_journal_read/original.py",
    "hia/platform/worker_journal_read/validator.py",
    "hia/platform/worker_journal_read_aarch64_v1/borrowed_extents.py",
    "hia/platform/worker_journal_read_aarch64_v1/contract.py",
    "hia/platform/worker_journal_read_aarch64_v1/validator.py",
    "hia/platform/worker_journal_read_framing/static_build.py",
    "hia/platform/worker_journal_write/contract.py",
    "hia/platform/worker_pidfd_v1/CONTRACT.md",
    "hia/platform/worker_pidfd_v1/abi_check.c",
    "hia/platform/worker_pidfd_v1/linux_x64.S",
    "hia/platform/worker_pidfd_v1/static_build.py",
    "hia/platform/worker_pidfd_v1/step.hepta",
    "hia/platform/worker_pipe_borrowed_v1/static_build.py",
    "hia/platform/worker_pipe_drain/contract.py",
    "hia/platform/worker_pipe_drain/original.py",
    "hia/platform/worker_proc_arm_source_v1/CONTRACT.md",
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
    "hia/platform/worker_proc_identity_callable_v1/CONTRACT.md",
    "hia/platform/worker_proc_identity_callable_v1/binding.rs",
    "hia/platform/worker_proc_identity_callable_v1/static_build.py",
    "hia/platform/worker_proc_identity_callable_v1/worker_proc_identity.h",
    "hia/platform/worker_proc_identity_consumer_v1/CONTRACT.md",
    "hia/platform/worker_proc_identity_consumer_v1/publish.py",
    "hia/platform/worker_proc_identity_consumer_v1/qualify.py",
    "hia/platform/worker_proc_source_v1/README.md",
    "hia/platform/worker_proc_source_v1/publish.py",
    "hia/platform/worker_proc_source_v1/source-transition.json",
    "hia/platform/worker_proc_source_v1/source_history.py",
    "hia/platform/worker_process_aarch64_v1/elf_binding.py",
    "hia/platform/worker_process_aarch64_v1/static_build.py",
    "hia/platform/worker_profiles_dual_arch_v1/rebind.py",
    "hia/platform/worker_profiles_successor_v5/clock_owner_v2.py",
    "hia/platform/worker_profiles_successor_v5/clock_preflight_v2.py",
    "hia/platform/worker_profiles_successor_v5/journal_ack_owner_v2.py",
    "hia/platform/worker_profiles_successor_v5/journal_append_owner_v2.py",
    "hia/platform/worker_profiles_successor_v5/journal_lock_owner_v2.py",
    "hia/platform/worker_profiles_successor_v5/journal_log_owner_v2.py",
    "hia/platform/worker_profiles_successor_v5/journal_read_owner_v2.py",
    "hia/platform/worker_profiles_successor_v5/task_lock_owner_v2.py",
    "hia/platform/worker_profiles_successor_v6/ack_append.py",
    "hia/platform/worker_profiles_successor_v6/blank_record_producer.py",
    "hia/platform/worker_profiles_successor_v6/build.py",
    "hia/platform/worker_profiles_successor_v6/byte_extent_producer.py",
    "hia/platform/worker_profiles_successor_v6/clock_producer.py",
    "hia/platform/worker_profiles_successor_v6/closure.py",
    "hia/platform/worker_profiles_successor_v6/common.py",
    "hia/platform/worker_profiles_successor_v6/decisions_producer.py",
    "hia/platform/worker_profiles_successor_v6/derive.py",
    "hia/platform/worker_profiles_successor_v6/ingress_flush_update.py",
    "hia/platform/worker_profiles_successor_v6/line_break_producer.py",
    "hia/platform/worker_profiles_successor_v6/log_append.py",
    "hia/platform/worker_profiles_successor_v6/rebind.py",
    "hia/platform/worker_profiles_successor_v6/record_capacity_producer.py",
    "hia/platform/worker_profiles_successor_v6/shell_producer.py",
    "hia/platform/worker_profiles_successor_v6/task_lock.py",
    "hia/platform/worker_shell_leaf_aarch64_v1/elf_binding.py",
    "hia/platform/worker_shell_leaf_aarch64_v1/static_build.py",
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
    "hia/platform/worker_task_lock/authoring/generate_emitter.py",
    "hia/platform/worker_task_lock/authoring/generate_path.py",
    "hia/platform/worker_task_lock/contract.py",
    "hia/platform/worker_task_lock/qualification/reuse_client.c",
    "hia/platform/worker_task_lock/worker_task_lock.h",
    "hia/platform/worker_task_lock_aarch64_v1/abi.json",
    "hia/platform/worker_task_lock_aarch64_v1/abi_check.c",
    "hia/platform/worker_task_lock_aarch64_v1/adapter_linux_aarch64.S",
    "hia/platform/worker_task_lock_aarch64_v1/authoring/generate_emitter.py",
    "hia/platform/worker_task_lock_aarch64_v1/borrowed_extents.py",
    "hia/platform/worker_task_lock_aarch64_v1/contract.py",
    "hia/platform/worker_task_lock_aarch64_v1/elf_binding.py",
    "hia/platform/worker_task_lock_aarch64_v1/emitter.hepta",
    "hia/platform/worker_task_lock_aarch64_v1/observe.py",
    "hia/platform/worker_task_lock_aarch64_v1/owned.map",
    "hia/platform/worker_task_lock_aarch64_v1/owner_sections.ld",
    "hia/platform/worker_task_lock_aarch64_v1/static_binding.py",
    "hia/platform/worker_task_lock_aarch64_v1/static_build.py",
    "hia/platform/worker_task_lock_aarch64_v1/wide_path_binding.py",
    "hia/platform/worker_task_lock_aarch64_v1/worker_task_lock.h",
    "hia/platform/worker_waitid_v1/static_build.py",
    "hia/qualification/compiler-binding.json",
    "hia/src/bench/logarithm.hepta",
    "hia/src/bench/profile.hepta",
    "hia/src/bench/workload.hepta",
    "hia/src/codec/json_primitives.hepta",
    "hia/src/executor/profile.hepta",
    "hia/src/executor/schedule.hepta",
    "hia/src/math/binary64.hepta",
    "hia/src/worker_agent/audit_metadata_normalize.hepta",
    "hia/src/worker_agent/authoring/generate_proc_children.py",
    "hia/src/worker_agent/proc_children.hepta",
    "hia/src/worker_agent/proc_identity.hepta",
    "hia/src/worker_agent/task_lock_path.hepta",
    "hia/tests/__init__.py",
    "hia/tests/c_worker_proc_children_callable.c",
    "hia/tests/c_worker_proc_identity_callable.c",
    "hia/tests/native_support.py",
    "hia/tests/node_directory_names_native.rs",
    "hia/tests/node_directory_names_step.c",
    "hia/tests/node_directory_names_transport.c",
    "hia/tests/node_directory_names_wrapper.rs",
    "hia/tests/node_init_current_test_fixtures.py",
    "hia/tests/oracles/executor_original.rs",
    "hia/tests/oracles/executor_original_sources.json",
    "hia/tests/original_locked_graph.py",
    "hia/tests/rust_worker_proc_children.rs",
    "hia/tests/rust_worker_proc_children_callable.rs",
    "hia/tests/rust_worker_proc_identity.rs",
    "hia/tests/rust_worker_proc_identity_callable.rs",
    "hia/tests/test_bench_emitter_capacity.py",
    "hia/tests/test_executor_profile_arm_source_publication.py",
    "hia/tests/test_executor_profile_native.py",
    "hia/tests/test_executor_profile_native_publication.py",
    "hia/tests/test_executor_profile_source_epoch.py",
    "hia/tests/test_executor_profile_source_publication.py",
    "hia/tests/test_executor_schedule.py",
    "hia/tests/test_executor_schedule_native_publication.py",
    "hia/tests/test_migration_external_worker_children_witness_paths.py",
    "hia/tests/test_migration_external_worker_subreaper_witness_paths.py",
    "hia/tests/test_node_current_snapshot_qualification.py",
    "hia/tests/test_node_init_current_test_fixtures.py",
    "hia/tests/test_node_integrated_publication_v5.py",
    "hia/tests/test_node_merged_rust_binding.py",
    "hia/tests/test_subreaper_merged_rust_binding.py",
    "hia/tests/test_worker_audit_active_scope.py",
    "hia/tests/test_worker_audit_report.py",
    "hia/tests/test_worker_audit_text.py",
    "hia/tests/test_worker_bounded_read_consumer.py",
    "hia/tests/test_worker_bounded_read_exact_source.py",
    "hia/tests/test_worker_children_merged_migration_v1.py",
    "hia/tests/test_worker_children_migration_v1.py",
    "hia/tests/test_worker_clock.py",
    "hia/tests/test_worker_followup_combined_profile_source.py",
    "hia/tests/test_worker_followup_combined_publications.py",
    "hia/tests/test_worker_followup_main_profile_source.py",
    "hia/tests/test_worker_followup_main_publications.py",
    "hia/tests/test_worker_journal_ack_append.py",
    "hia/tests/test_worker_proc_arm_source_publication.py",
    "hia/tests/test_worker_proc_children.py",
    "hia/tests/test_worker_proc_children_aarch64_combined.py",
    "hia/tests/test_worker_proc_children_aarch64_consumer.py",
    "hia/tests/test_worker_proc_children_aarch64_main.py",
    "hia/tests/test_worker_proc_children_callable.py",
    "hia/tests/test_worker_proc_children_coexist.py",
    "hia/tests/test_worker_proc_children_consumer.py",
    "hia/tests/test_worker_proc_children_merged_arm_sources.py",
    "hia/tests/test_worker_proc_children_merged_profile_source.py",
    "hia/tests/test_worker_proc_children_profile_source.py",
    "hia/tests/test_worker_proc_children_source_history.py",
    "hia/tests/test_worker_proc_identity.py",
    "hia/tests/test_worker_proc_identity_callable.py",
    "hia/tests/test_worker_proc_identity_consumer.py",
    "hia/tests/test_worker_proc_source_publication.py",
    "hia/tests/test_worker_subreaper_consumer.py",
    "hia/tests/test_worker_subreaper_merged_migration_v1.py",
    "hia/tests/test_worker_subreaper_merged_profile_source.py",
    "hia/tests/test_worker_task_directory_consumer.py",
    "hia/tests/test_worker_task_directory_main.py",
    "hia/tests/test_worker_task_lock_main_source.py",
    "hia/tests/worker_active_error_truncate_original.py",
    "hia/tests/worker_active_retry_original.py",
    "hia/tests/worker_audit_original.py",
    "hia/tests/worker_audit_shell_projection.py",
    "hia/tests/worker_clock_main_original.py",
    "hia/tests/worker_error_truncate_main_original.py",
    "hia/tests/worker_journal_original_v2.py",
    "hia/tests/worker_journal_original_v3.py",
    "hia/tests/worker_journal_original_v4.py",
    "hia/tests/worker_journal_original_v5.py",
    "hia/tests/worker_journal_original_v6.py",
    "hia/tests/worker_journal_original_v7.py",
    "hia/tests/worker_numeric_config_main_original.py",
    "hia/tests/worker_numeric_config_original.py",
    "hia/tests/worker_original_lock.py",
    "hia/tests/worker_retry_main_original.py",
    "hia/tests/worker_shell_integration_inverse.py",
    "hia/tests/worker_shell_program_integrated_original.py",
    "hia/tests/worker_shell_program_original.py",
    "hia/toolchain-targets.lock.json",
    "hia/toolchain.lock.json",
    "hia/tools/build_direct_target.py",
    "hia/tools/check_migration.py",
    "hia/tools/direct_target.py",
    "hia/tools/generate_worker_automatic_submission_replay.py",
    "hia/tools/generate_worker_clock_millis.py",
    "hia/tools/generate_worker_commitment_hash.py",
    "hia/tools/ml_dsa_original.py",
    "hia/tools/qualify_executor_original.py",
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
    "trillionnium/crates/trnm-bench/Cargo.toml",
    "trillionnium/crates/trnm-bench/src/main.rs",
    "trillionnium/crates/trnm-executor/Cargo.toml",
    "trillionnium/crates/trnm-executor/build.rs",
    "trillionnium/crates/trnm-executor/build_profile_native.rs",
    "trillionnium/crates/trnm-executor/build_schedule_native.rs",
    "trillionnium/crates/trnm-executor/native/executor_profile_selfhost.hex",
    "trillionnium/crates/trnm-executor/native/executor_profile_selfhost.manifest",
    "trillionnium/crates/trnm-executor/native/executor_schedule_selfhost.hex",
    "trillionnium/crates/trnm-executor/native/executor_schedule_selfhost.manifest",
    "trillionnium/crates/trnm-executor/src/lib.rs",
    "trillionnium/crates/trnm-executor/src/profile_native.rs",
    "trillionnium/crates/trnm-executor/src/schedule_native.rs",
    "trillionnium/crates/trnm-executor/src/tests/hot_bucket_tests.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs",
    "trillionnium/crates/trnm-types/Cargo.toml",
    "trillionnium/crates/trnm-types/src/lib.rs",
    "trillionnium/crates/trnm-worker-agent/Cargo.toml",
    "trillionnium/crates/trnm-worker-agent/build.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_bounded_read.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_pidfd.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_combined.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_main.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_proc_identity.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64_main.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_task_directory_main.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_task_lock_aarch64.rs",
    "trillionnium/crates/trnm-worker-agent/native/worker_bounded_read_exact_selfhost.hex",
    "trillionnium/crates/trnm-worker-agent/native/worker_bounded_read_exact_selfhost.manifest",
    "trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_combined_direct.hex",
    "trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_combined_direct.manifest",
    "trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.hex",
    "trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.manifest",
    "trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.hex",
    "trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.manifest",
    "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current.hex",
    "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current.manifest",
    "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current_binding.rs",
    "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_binding.rs",
    "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current.hex",
    "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current.manifest",
    "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current_binding.rs",
    "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_selfhost.hex",
    "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_selfhost.manifest",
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
    "trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml",
    "trillionnium/crates/trnm-worker-task-state-boundary/build.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/task_lock.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/task_lock_aarch64_build.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/task_lock_aarch64_main_build.rs",
];
const MANIFEST: &str = "native/task_lock_aarch64_v1/task_lock_source.json";
const BINDING: &str = "native/task_lock_aarch64_v1/task_lock_binding.rs";
const ARCHIVE: &str = "native/task_lock_aarch64_v1/task_lock_direct.hex";
const SCRIPT: &str = "native/task_lock_aarch64_v1/task_lock_sections.ld";
const DIRECT_ENTRY: &str = "944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8";
const TOOLCHAIN: &str = "62649f3b05e84ef1309837de52958ca6df8fb923";
const TARGET: &str = "aarch64-unknown-linux-gnu";
const MAX_INPUT_BYTES: usize = 64 * 1024 * 1024;

// This table is deterministically generated from the actual native build's
// manifest. Keeping a typed projection avoids changing the retained original
// Cargo dependency graph merely to parse build metadata. Qualification checks
// the complete table against the exact raw JSON whose digest is pinned below.
mod binding {
    include!("native/task_lock_aarch64_v1/task_lock_binding.rs");
}

#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
fn acquire(path: &Path, maximum: usize) -> Vec<u8> {
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};

    let named = fs::symlink_metadata(path).expect("inspect native Worker task-lock build input");
    assert!(named.is_file(), "task-lock input must be a regular file");
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o4000 | 0o100000) // AArch64 O_NONBLOCK | O_NOFOLLOW
        .open(path)
        .expect("open native Worker task-lock build input");
    let opened = file.metadata().expect("inspect held task-lock build input");
    assert!(
        opened.is_file()
            && opened.nlink() == 1
            && opened.dev() == named.dev()
            && opened.ino() == named.ino()
            && opened.len() == named.len()
            && opened.len() <= maximum as u64,
        "task-lock input is aliased, replaced or exceeds its bound"
    );
    let mut raw = Vec::new();
    file.take(maximum as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read held native Worker task-lock input");
    assert_eq!(
        raw.len() as u64,
        opened.len(),
        "task-lock input extent changed"
    );
    raw
}

#[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("native Worker task-lock requires a Linux AArch64 build host")
}

#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
fn kernel_page_bytes() -> usize {
    unsafe extern "C" {
        fn getpagesize() -> std::ffi::c_int;
    }
    // This libc query has no pointer arguments and does not mutate caller data.
    let page = unsafe { getpagesize() };
    assert!(
        page > 0,
        "cannot determine native TaskLock kernel page size"
    );
    page as usize
}

#[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
fn kernel_page_bytes() -> usize {
    panic!("native TaskLock requires a Linux AArch64 build host")
}

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "invalid native Worker task-lock source path"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect native Worker task-lock source path")
                .file_type()
                .is_symlink(),
            "native Worker task-lock source path is a symlink"
        );
    }
    path
}

fn identity(bytes: usize, sha: &str) {
    assert!(bytes <= MAX_INPUT_BYTES, "task-lock input is too large");
    assert!(
        sha.len() == 64
            && sha
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "invalid task-lock input SHA-256"
    );
}

fn bind(raw: &[u8], bytes: usize, sha: &str) {
    identity(bytes, sha);
    assert_eq!(
        raw.len(),
        bytes,
        "native Worker task-lock byte count differs"
    );
    assert_eq!(
        hex::encode(Sha256::digest(raw)),
        sha,
        "native Worker task-lock source/artifact identity differs"
    );
}

fn stage(path: &Path, raw: &[u8]) {
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
    {
        Ok(mut file) => {
            file.write_all(raw)
                .expect("stage verified native task-lock input");
            file.sync_all()
                .expect("sync verified native task-lock input");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            assert_eq!(
                acquire(path, raw.len()),
                raw,
                "staged task-lock input differs"
            );
        }
        Err(error) => panic!("cannot stage verified native task-lock input: {error}"),
    }
}

fn main_source_profile_selected(
    source_profile: Option<&OsStr>,
    native_profile: Option<&OsStr>,
) -> bool {
    let Some(source_profile) = source_profile else {
        return false;
    };
    assert_eq!(
        source_profile,
        OsStr::new("main-v1"),
        "unsupported main TaskLock source profile"
    );
    assert_eq!(
        native_profile,
        Some(OsStr::new("aarch64-direct")),
        "main TaskLock source profile requires the paired AArch64 native profile"
    );
    true
}

fn validate_main_source_roster(sources: &[(&str, usize, &str)]) {
    assert!(
        !MAIN_SOURCE_NAMES.is_empty()
            && sources.len() == MAIN_SOURCE_NAMES.len()
            && sources.windows(2).all(|pair| pair[0].0 < pair[1].0)
            && sources
                .iter()
                .zip(MAIN_SOURCE_NAMES)
                .all(|(source, expected)| source.0 == *expected),
        "main TaskLock requires the exact complete ordered source roster"
    );
}

pub fn configure_if_selected() -> bool {
    println!("cargo::rustc-check-cfg=cfg(worker_task_lock_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    println!("cargo::rerun-if-env-changed={SOURCE_PROFILE}");
    println!("cargo::rerun-if-changed=task_lock_aarch64_main_build.rs");
    for path in [MANIFEST, BINDING, ARCHIVE, SCRIPT] {
        println!("cargo::rerun-if-changed={path}");
    }
    let source_profile = std::env::var_os(SOURCE_PROFILE);
    let profile = std::env::var_os(PROFILE);
    if !main_source_profile_selected(source_profile.as_deref(), profile.as_deref()) {
        return false;
    }
    let profile = profile.expect("paired main TaskLock native profile");
    assert_eq!(
        profile,
        OsStr::new("aarch64-direct"),
        "unsupported Worker task-lock profile"
    );
    assert!(
        std::env::var_os("CARGO_FEATURE_TASK_LOCK_CANDIDATE").is_some(),
        "native Worker task-lock requires the explicit task-lock-candidate feature"
    );
    assert!(
        std::env::var("TARGET").as_deref() == Ok(TARGET)
            && std::env::var("HOST").as_deref() == Ok(TARGET),
        "native Worker task-lock requires aarch64-unknown-linux-gnu host and target"
    );

    let directory =
        PathBuf::from(std::env::var_os("CARGO_MANIFEST_DIR").expect("Cargo manifest directory"))
            .canonicalize()
            .expect("canonical Worker boundary directory");
    let root = directory.ancestors().nth(3).expect("Chain checkout root");
    let manifest_path = closed_path(&directory, MANIFEST);
    let manifest_raw = acquire(&manifest_path, 4 * 1024 * 1024);
    assert_eq!(
        hex::encode(Sha256::digest(&manifest_raw)),
        binding::MANIFEST_SHA256,
        "reviewed native Worker task-lock binding identity differs"
    );
    assert_eq!(
        binding::SCHEMA,
        "trnm.worker-task-lock-aarch64-static-binding.v2"
    );
    assert_eq!(binding::TARGET, TARGET);
    assert_eq!(binding::TOOLCHAIN_REVISION, TOOLCHAIN);
    assert_eq!(binding::DIRECT_ENTRY_SHA256, DIRECT_ENTRY);
    assert_eq!(binding::PROFILE, "aarch64-direct");
    assert_eq!(
        binding::PATH_ENTRY_PROFILE,
        "trnm.worker-task-lock.aarch64-rust-slice-extent.v1"
    );
    const { assert!(!binding::PATH_HAS_FIXED_BUSINESS_CAPACITY) };
    assert_eq!(binding::PATH_LENGTH_REPRESENTATION_MAX, isize::MAX as usize);
    assert_eq!(binding::KERNEL_PAGE_BYTES, 4096);
    assert_eq!(kernel_page_bytes(), binding::KERNEL_PAGE_BYTES);
    assert_eq!(
        binding::EXPORTS,
        &[
            "trnm_worker_task_lock_acquire_v1",
            "trnm_worker_task_lock_release_v1",
            "trnm_worker_task_lock_snapshot_v1"
        ]
    );
    assert!(
        binding::RUNTIME_IMPORTS.is_empty(),
        "unexpected task-lock runtime import"
    );

    let sources = binding::SOURCES;
    validate_main_source_roster(sources);
    for required in [
        "hia/src/worker_agent/task_lock_path.hepta",
        "hia/platform/worker_task_lock_aarch64_v1/adapter_linux_aarch64.S",
        "hia/platform/worker_task_lock_aarch64_v1/emitter.hepta",
        "hia/platform/worker_task_lock_aarch64_v1/owner_sections.ld",
        "hia/platform/worker_task_lock_aarch64_v1/contract.py",
        "hia/platform/worker_task_lock_aarch64_v1/elf_binding.py",
        "hia/platform/worker_task_lock_aarch64_v1/static_binding.py",
        "hia/platform/worker_task_lock_aarch64_v1/static_build.py",
        "hia/platform/worker_task_lock_aarch64_v1/borrowed_extents.py",
        "hia/platform/worker_task_lock_aarch64_v1/wide_path_binding.py",
        "hia/platform/worker_clock_aarch64_v1/static_build.py",
        "hia/tools/direct_target.py",
        "hia/toolchain-targets.lock.json",
        "hia/platform/worker_journal_lock_aarch64_v1/contract.py",
        "hia/platform/worker_journal_file_aarch64_v1/contract.py",
        "hia/toolchain.lock.json",
    ] {
        assert!(
            sources.iter().any(|(name, _, _)| *name == required),
            "task-lock source closure omitted {required}"
        );
    }
    for &(name, bytes, sha) in sources {
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        identity(bytes, sha);
        bind(&acquire(&path, bytes), bytes, sha);
    }

    let encoded = acquire(&closed_path(&directory, ARCHIVE), 4 * 1024 * 1024);
    let encoded =
        std::str::from_utf8(&encoded).expect("native task-lock archive hex must be UTF-8");
    assert!(
        encoded
            .bytes()
            .all(|b| b == b'\n' || b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "native task-lock archive has noncanonical hex text"
    );
    let compact: String = encoded.lines().collect();
    let archive = hex::decode(compact).expect("decode native task-lock static archive");
    bind(&archive, binding::ARCHIVE_BYTES, binding::ARCHIVE_SHA256);
    assert!(
        archive.starts_with(b"!<arch>\n"),
        "native task-lock artifact is not a static archive"
    );

    let script = acquire(&closed_path(&directory, SCRIPT), 16 * 1024);
    assert_eq!(
        binding::SCRIPT_PATH,
        "trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_sections.ld"
    );
    bind(&script, binding::SCRIPT_BYTES, binding::SCRIPT_SHA256);
    let original_script = closed_path(
        root,
        "hia/platform/worker_task_lock_aarch64_v1/owner_sections.ld",
    );
    assert_eq!(
        script,
        acquire(&original_script, 16 * 1024),
        "native task-lock final linker layout changed"
    );

    let output = PathBuf::from(std::env::var_os("OUT_DIR").expect("Cargo output directory"));
    let archive_digest = hex::encode(Sha256::digest(&archive));
    let library = format!("trnm_worker_task_lock_aarch64_{}", &archive_digest[..16]);
    stage(&output.join(format!("lib{library}.a")), &archive);
    let script_digest = hex::encode(Sha256::digest(&script));
    let staged_script = output.join(format!("task_lock_{}.ld", &script_digest[..16]));
    stage(&staged_script, &script);
    assert_eq!(
        acquire(&manifest_path, manifest_raw.len()),
        manifest_raw,
        "task-lock binding changed during staging"
    );
    for &(name, bytes, sha) in sources {
        let path = closed_path(root, name);
        bind(&acquire(&path, bytes), bytes, sha);
    }

    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static={library}");
    println!(
        "cargo::metadata=task_lock_linker_script={}",
        staged_script.display()
    );
    println!("cargo::metadata=task_lock_profile=aarch64-direct");
    println!("cargo::rustc-cfg=worker_task_lock_hia");
    true
}
