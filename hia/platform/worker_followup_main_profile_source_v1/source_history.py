"""Exact main evidence successor with an unchanged genuine predecessor reader."""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import types

ROOT = Path(__file__).resolve().parents[3]
PREFIX = 'hia/platform/worker_followup_main_profile_source_v1/'
MODULE = 'hia/platform/worker_followup_main_profile_source_v1/source_history.py'
CONTRACT = 'hia/platform/worker_followup_main_profile_source_v1/source-transition.json'
TEST = 'hia/tests/test_worker_followup_main_profile_source.py'
REGISTRATION_HELPER = 'hia/tools/worker_followup_main_migration_v1.py'
CHECKER = 'hia/tools/check_migration.py'
REGISTRY = 'config/hia-migration-additions-v2.json'
CORPUS = 'config/pon/pq-cross-branch-corpus-v1.json'
BUILD = 'trillionnium/crates/trnm-worker-agent/build.rs'
OLD_HISTORY = 'hia/platform/worker_followup_combined_profile_source_v1/source_history.py'
OLD_TRANSITION = 'hia/platform/worker_followup_combined_profile_source_v1/source-transition.json'
OLD_SELECTOR = b'build_worker_proc_children_aarch64_combined.rs'
NEW_SELECTOR = b'build_worker_proc_children_aarch64_main.rs'
OWN = ('hia/platform/worker_followup_main_profile_source_v1/README.md', 'hia/platform/worker_followup_main_profile_source_v1/__init__.py', 'hia/platform/worker_followup_main_profile_source_v1/arm.py', 'hia/platform/worker_followup_main_profile_source_v1/node.py', 'hia/platform/worker_followup_main_profile_source_v1/publish.py', 'hia/platform/worker_followup_main_profile_source_v1/qualify_subreaper.py', 'hia/platform/worker_followup_main_profile_source_v1/source-transition.json', 'hia/platform/worker_followup_main_profile_source_v1/source_history.py', 'hia/platform/worker_followup_main_profile_source_v1/subreaper.py', 'hia/platform/worker_proc_children_aarch64_main_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_main_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_main_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_main_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_main_v1/source_roster.py', 'hia/platform/worker_task_directory_aarch64_main_v1/README.md', 'hia/platform/worker_task_directory_aarch64_main_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_main_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_main_v1/publish.py', 'hia/platform/worker_task_directory_aarch64_main_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_aarch64_main_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_main_v1/test_source.py', 'hia/platform/worker_task_directory_main_v1/CONTRACT.md', 'hia/platform/worker_task_directory_main_v1/__init__.py', 'hia/platform/worker_task_directory_main_v1/coexist.py', 'hia/platform/worker_task_directory_main_v1/contract.py', 'hia/platform/worker_task_directory_main_v1/native_build.py', 'hia/platform/worker_task_directory_main_v1/publish.py', 'hia/platform/worker_task_directory_main_v1/qualify.py', 'hia/platform/worker_task_directory_main_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_main_v1/source_roster.py', 'hia/tests/test_worker_followup_main_profile_source.py', 'hia/tests/test_worker_followup_main_publications.py', 'hia/tests/test_worker_proc_children_aarch64_main.py', 'hia/tests/test_worker_task_directory_main.py', 'hia/tests/test_worker_task_lock_main_source.py', 'hia/tools/worker_followup_main_migration_v1.py', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_main.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64_main.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_main.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/task_lock_aarch64_main_build.rs')
SCHEMA = 'trnm.worker-followup-main-source-epoch.v1'
CHECK_SCHEMA = 'trnm.worker-followup-main-source-check.v1'
VIEW_SCHEMA = 'trnm.worker-followup-main-source-view.v1'
CONTRACT_IDENTITY = {'bytes': 618652, 'sha256': 'e1b3d5ec367be2e6456e494229452a7ad5d58071cbcf072af36e286ccba679ff'}
ANCHORS = {'D': {'commit': '73dd84052af66917fa35d9e193fc95a748272200', 'tree': '38c23052dad9aa621c67b777946bfa5b6c8c141f'}, 'N': {'commit': '825a83e79108ec509cdd21e20d318c9f91711945', 'tree': 'ee389c1f8c3e0580cb474b3f5a94e75fe34ebf03'}, 'S': {'commit': '346c5b06f8ed9e6ca99beb10f70a17a974268c18', 'tree': 'e8d6626edb10940d4a28f12824003cfbc33da4f8'}, 'T': {'commit': '2f608a091f3bdb7b4354d57871c59dd819b4c89c', 'tree': '4328e20c9108d8fac38ab3d3b4ba92fcd3f745d8'}}
HISTORICAL_ROOTS = {'baseline': {'commit': 'bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48', 'tree': '7dcbaee45bb3e432ceb4c96816874d952a24fba4'}, 'source_parent': {'commit': 'b2db49104fc746e3af1fffae045edd2bee45eb9d', 'tree': '64163625ddc886cb2c3fd95b36838887ec7174d2'}, 'incoming': {'commit': 'ef8b3d4c758e222b0cc156601f94078e5a90ef65', 'tree': 'bf32eda9cc5a185c8bc6ba7a595b228594a102cf'}, 'publication_parent': {'commit': 'c25420bb252970e1b00b7637c73fe3459746e36a', 'tree': '612397b7d267e180d8980b560047fbdf7ee34fe2'}, 'subreaper': {'commit': '44e57314582ce9f48838fcda498a0435b8bb89e2', 'tree': '35055da034968d267bc13e8ae982acd47c8640e5'}}
ROLE_ORDER = ('T', 'S', 'D', 'N', 'predecessor')
ORIGINAL_ROLE_ORDER = ('T', 'S', 'D', 'N')
HISTORICAL_ORDER = ('baseline', 'source_parent', 'incoming', 'publication_parent', 'subreaper')
SOURCE_NAMES = ('.github/workflows/hia-worker-proc-children-v1.yml', 'AGENTS.md', 'config/hia-migration-additions-v2.json', 'config/hia-migration-worker-children-merged-v1.json', 'config/hia-migration-worker-children-v1.json', 'config/hia-migration-worker-subreaper-merged-v1.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'config/portability-inventory-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/components.json', 'hia/platform/bench/main_build.py', 'hia/platform/build.py', 'hia/platform/executor_profile_arm_source_v1/native_components.py', 'hia/platform/executor_profile_arm_source_v1/publish.py', 'hia/platform/executor_profile_source_v1/profile-components-origin.json', 'hia/platform/executor_profile_source_v1/profile-dispatch-origin.json', 'hia/platform/executor_profile_source_v1/publish.py', 'hia/platform/executor_profile_source_v1/source-transition.json', 'hia/platform/executor_profile_source_v1/source_history.py', 'hia/platform/executor_schedule_arm_source_v1/publish.py', 'hia/platform/executor_schedule_source_v1/publish.py', 'hia/platform/executor_schedule_source_v1/source-transition.json', 'hia/platform/executor_schedule_source_v1/source_history.py', 'hia/platform/mempool_durable_node_v1/publish.py', 'hia/platform/node_current_snapshot_v1/README.md', 'hia/platform/node_current_snapshot_v1/qualification_controller.py', 'hia/platform/node_integrated_source_v1/publish.py', 'hia/platform/node_integrated_source_v2/publish.py', 'hia/platform/node_integrated_source_v3/publish.py', 'hia/platform/node_integrated_source_v4/publish.py', 'hia/platform/node_integrated_source_v5/publish.py', 'hia/platform/worker_bounded_read_consumer_v1/CONTRACT.md', 'hia/platform/worker_bounded_read_consumer_v1/__init__.py', 'hia/platform/worker_bounded_read_consumer_v1/publish.py', 'hia/platform/worker_bounded_read_consumer_v1/qualify.py', 'hia/platform/worker_bounded_read_exact_v1/CONTRACT.md', 'hia/platform/worker_bounded_read_exact_v1/__init__.py', 'hia/platform/worker_bounded_read_exact_v1/adapter.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/Cargo.toml.in', 'hia/platform/worker_bounded_read_exact_v1/fixtures/allocation.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/build.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/observations.c', 'hia/platform/worker_bounded_read_exact_v1/fixtures/original.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/tests.rs', 'hia/platform/worker_bounded_read_exact_v1/linux_x64.S', 'hia/platform/worker_bounded_read_exact_v1/native_build.py', 'hia/platform/worker_bounded_read_exact_v1/qualify.py', 'hia/platform/worker_bounded_read_exact_v1/step.hepta', 'hia/platform/worker_collector_source_v1/publish.py', 'hia/platform/worker_collector_v1/static_build.py', 'hia/platform/worker_followup_combined_profile_source_v1/README.md', 'hia/platform/worker_followup_combined_profile_source_v1/__init__.py', 'hia/platform/worker_followup_combined_profile_source_v1/arm.py', 'hia/platform/worker_followup_combined_profile_source_v1/node.py', 'hia/platform/worker_followup_combined_profile_source_v1/publish.py', 'hia/platform/worker_followup_combined_profile_source_v1/qualify_subreaper.py', 'hia/platform/worker_followup_combined_profile_source_v1/source-transition.json', 'hia/platform/worker_followup_combined_profile_source_v1/source_history.py', 'hia/platform/worker_followup_combined_profile_source_v1/subreaper.py', 'hia/platform/worker_group_signal_v1/static_build.py', 'hia/platform/worker_journal_read_framing/static_build.py', 'hia/platform/worker_pidfd_v1/CONTRACT.md', 'hia/platform/worker_pidfd_v1/abi_check.c', 'hia/platform/worker_pidfd_v1/linux_x64.S', 'hia/platform/worker_pidfd_v1/static_build.py', 'hia/platform/worker_pidfd_v1/step.hepta', 'hia/platform/worker_pipe_borrowed_v1/static_build.py', 'hia/platform/worker_pipe_drain/contract.py', 'hia/platform/worker_pipe_drain/original.py', 'hia/platform/worker_proc_arm_source_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_combined_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/source_roster.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S', 'hia/platform/worker_proc_children_aarch64_v1/abi_probe.c', 'hia/platform/worker_proc_children_aarch64_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md', 'hia/platform/worker_proc_children_callable_v1/binding.rs', 'hia/platform/worker_proc_children_callable_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h', 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_consumer_v1/binding.rs', 'hia/platform/worker_proc_children_consumer_v1/coexist.py', 'hia/platform/worker_proc_children_consumer_v1/publish.py', 'hia/platform/worker_proc_children_consumer_v1/qualify.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/README.md', 'hia/platform/worker_proc_children_merged_profile_source_v1/__init__.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/arm.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/node.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/publish.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/source-transition.json', 'hia/platform/worker_proc_children_merged_profile_source_v1/source_history.py', 'hia/platform/worker_proc_children_profile_source_v1/README.md', 'hia/platform/worker_proc_children_profile_source_v1/__init__.py', 'hia/platform/worker_proc_children_profile_source_v1/arm.py', 'hia/platform/worker_proc_children_profile_source_v1/node.py', 'hia/platform/worker_proc_children_profile_source_v1/publish.py', 'hia/platform/worker_proc_children_profile_source_v1/source-transition.json', 'hia/platform/worker_proc_children_profile_source_v1/source_history.py', 'hia/platform/worker_proc_children_source_v1/CONTRACT.md', 'hia/platform/worker_proc_children_source_v1/arm-source-additions.json', 'hia/platform/worker_proc_children_source_v1/source-transition.json', 'hia/platform/worker_proc_children_source_v1/source_history.py', 'hia/platform/worker_proc_identity/abi.json', 'hia/platform/worker_proc_identity/adapter_linux_x64.S', 'hia/platform/worker_proc_identity/authoring/generate_emitter.py', 'hia/platform/worker_proc_identity/build.py', 'hia/platform/worker_proc_identity/emitter.hepta', 'hia/platform/worker_proc_identity_consumer_v1/publish.py', 'hia/platform/worker_proc_source_v1/publish.py', 'hia/platform/worker_proc_source_v1/source-transition.json', 'hia/platform/worker_proc_source_v1/source_history.py', 'hia/platform/worker_process_aarch64_v1/elf_binding.py', 'hia/platform/worker_process_aarch64_v1/static_build.py', 'hia/platform/worker_profiles_dual_arch_v1/rebind.py', 'hia/platform/worker_profiles_successor_v6/rebind.py', 'hia/platform/worker_shell_leaf_v1/static_build.py', 'hia/platform/worker_subreaper_consumer_v1/CONTRACT.md', 'hia/platform/worker_subreaper_consumer_v1/authoring.py', 'hia/platform/worker_subreaper_consumer_v1/binding.rs', 'hia/platform/worker_subreaper_consumer_v1/constructor.py', 'hia/platform/worker_subreaper_consumer_v1/controls.py', 'hia/platform/worker_subreaper_consumer_v1/emitter.hepta', 'hia/platform/worker_subreaper_consumer_v1/libc_profile.py', 'hia/platform/worker_subreaper_consumer_v1/oracle.py', 'hia/platform/worker_subreaper_consumer_v1/pidfd_callback_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/provenance.py', 'hia/platform/worker_subreaper_consumer_v1/publish.py', 'hia/platform/worker_subreaper_consumer_v1/qualify.py', 'hia/platform/worker_subreaper_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_subreaper_consumer_v1/rust_boundary.rs', 'hia/platform/worker_subreaper_consumer_v1/source_contract.py', 'hia/platform/worker_subreaper_consumer_v1/unwind_return_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/verification.py', 'hia/platform/worker_subreaper_install/README.md', 'hia/platform/worker_subreaper_install/abi.json', 'hia/platform/worker_subreaper_install/adapter_linux_x64.S', 'hia/platform/worker_subreaper_install/authoring/generate_emitter.py', 'hia/platform/worker_subreaper_install/build.py', 'hia/platform/worker_subreaper_install/emitter.hepta', 'hia/platform/worker_subreaper_install/libc_profile.py', 'hia/platform/worker_subreaper_install/original.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/README.md', 'hia/platform/worker_subreaper_merged_profile_source_v1/__init__.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/arm.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/coexist.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/node.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/publish.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/qualify_ordinary.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/qualify_subreaper.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/source-transition.json', 'hia/platform/worker_subreaper_merged_profile_source_v1/source_history.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/subreaper.py', 'hia/platform/worker_subreaper_shared/README.md', 'hia/platform/worker_subreaper_shared/adapter_linux_x64.S', 'hia/platform/worker_subreaper_shared/authoring/generate_emitter.py', 'hia/platform/worker_subreaper_shared/build.py', 'hia/platform/worker_subreaper_shared/contract.py', 'hia/platform/worker_subreaper_shared/controls.py', 'hia/platform/worker_subreaper_shared/emitter.hepta', 'hia/platform/worker_subreaper_shared/normal.py', 'hia/platform/worker_subreaper_shared/original.py', 'hia/platform/worker_subreaper_shared/qualify.py', 'hia/platform/worker_subreaper_shared/rust_reference.rs', 'hia/platform/worker_subreaper_shared/verification.py', 'hia/platform/worker_subreaper_shared/worker_subreaper_shared.h', 'hia/platform/worker_waitid_v1/static_build.py', 'hia/qualification/compiler-binding.json', 'hia/src/codec/json_primitives.hepta', 'hia/src/worker_agent/audit_metadata_normalize.hepta', 'hia/src/worker_agent/proc_children.hepta', 'hia/src/worker_agent/proc_identity.hepta', 'hia/tests/__init__.py', 'hia/tests/c_worker_proc_children_callable.c', 'hia/tests/native_support.py', 'hia/tests/node_init_current_test_fixtures.py', 'hia/tests/rust_worker_proc_children.rs', 'hia/tests/rust_worker_proc_children_callable.rs', 'hia/tests/test_bench_emitter_capacity.py', 'hia/tests/test_executor_profile_arm_source_publication.py', 'hia/tests/test_executor_profile_source_epoch.py', 'hia/tests/test_executor_profile_source_publication.py', 'hia/tests/test_migration_external_worker_children_witness_paths.py', 'hia/tests/test_migration_external_worker_subreaper_witness_paths.py', 'hia/tests/test_node_current_snapshot_qualification.py', 'hia/tests/test_node_init_current_test_fixtures.py', 'hia/tests/test_node_integrated_publication_v5.py', 'hia/tests/test_node_merged_rust_binding.py', 'hia/tests/test_subreaper_merged_rust_binding.py', 'hia/tests/test_worker_bounded_read_consumer.py', 'hia/tests/test_worker_bounded_read_exact_source.py', 'hia/tests/test_worker_children_merged_migration_v1.py', 'hia/tests/test_worker_children_migration_v1.py', 'hia/tests/test_worker_followup_combined_profile_source.py', 'hia/tests/test_worker_followup_combined_publications.py', 'hia/tests/test_worker_proc_children.py', 'hia/tests/test_worker_proc_children_aarch64_combined.py', 'hia/tests/test_worker_proc_children_aarch64_consumer.py', 'hia/tests/test_worker_proc_children_callable.py', 'hia/tests/test_worker_proc_children_coexist.py', 'hia/tests/test_worker_proc_children_consumer.py', 'hia/tests/test_worker_proc_children_merged_profile_source.py', 'hia/tests/test_worker_proc_children_profile_source.py', 'hia/tests/test_worker_proc_children_source_history.py', 'hia/tests/test_worker_proc_identity.py', 'hia/tests/test_worker_subreaper_consumer.py', 'hia/tests/test_worker_subreaper_merged_migration_v1.py', 'hia/tests/test_worker_subreaper_merged_profile_source.py', 'hia/toolchain-targets.lock.json', 'hia/toolchain.lock.json', 'hia/tools/check_migration.py', 'hia/tools/direct_target.py', 'hia/tools/ml_dsa_original.py', 'hia/tools/toolchain.py', 'hia/tools/worker_children_merged_migration_v1.py', 'hia/tools/worker_children_migration_v1.py', 'hia/tools/worker_followup_combined_migration_v1.py', 'hia/tools/worker_subreaper_merged_migration_v1.py', 'rust-toolchain.toml', 'scripts/project-preflight.sh', 'trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-executor/Cargo.toml', 'trillionnium/crates/trnm-executor/build.rs', 'trillionnium/crates/trnm-executor/build_profile_native.rs', 'trillionnium/crates/trnm-executor/src/lib.rs', 'trillionnium/crates/trnm-executor/src/profile_native.rs', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_bounded_read.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_pidfd.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_combined.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs')
OUTPUT_NAMES = ('trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_selfhost.manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_bounded_read_exact_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_bounded_read_exact_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_collector_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_collector_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_collector_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_group_signal_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_group_signal_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_group_signal_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_pidfd_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_pidfd_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_pidfd_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_combined_direct.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_combined_direct.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_direct.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_direct.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_subreaper_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_subreaper_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_waitid_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_waitid_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_waitid_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_manifest.json')
DOWNSTREAM_NAMES = ('config/hia/checkout-source-modes-v3.json', 'config/pon/hia-current-cargo-graph-v64.json', 'hia/platform/worker_followup_combined_profile_source_v1/coexist.py', 'hia/platform/worker_followup_combined_profile_source_v1/qualify_ordinary.py', 'hia/platform/worker_followup_main_profile_source_v1/coexist.py', 'hia/platform/worker_followup_main_profile_source_v1/qualify_ordinary.py', 'hia/qualification/current-cargo-graph-v64/normalized-graphs.json.gz', 'hia/tests/test_worker_followup_combined_ordinary.py', 'hia/tests/test_worker_followup_main_ordinary.py', 'scripts/ci/checkout_source_permissions_v3.py', 'scripts/ci/hia_exact_ci_graph_v64.py')
SCOPE = {'actual_main_evidence_pin_relation': True, 'epoch_consumer_fields_are_reversible': True, 'exact_full_branch_sources': True, 'exact_genuine_predecessor': True, 'file_projection_performed': False, 'generated_products_accepted_as_current': False, 'historical_validators_changed': False, 'native_execution_qualified': False, 'ordinary_worker_execution_qualified': False, 'original_255_source_rules_retained': True, 'production_activation': False, 'three_caller_composition_is_reversible': True, 'whole_chain_native': False, 'genuine_K_source_ancestor_required': True, 'exact_task_directory_registration': True, 'exact_additional_registry_blob_pin': True, 'task_directory_execution_requires_genuine_J': True}
PREDECESSOR = {'commit': '059d803645cc4d5c5c185d654ce031dcdb662e48', 'tree': '487a13061c8cecfd96cdad5b86c4937c5debf906'}
MAIN = {'commit': '660e56ddb933c9a30740599d86ea932d07dc6f5e', 'tree': '2cf04cbc100c84c59eb8c834532816dcbf116673'}
MERGE_ANCHOR = {'commit': 'd0b69512db07f36d9c8b1d91f52ac9fff5ddd94d', 'tree': '5abaf576dd4251f561c05f242cd4320f226bda7e'}
LEGACY_HISTORY = {'path': 'hia/platform/worker_followup_combined_profile_source_v1/source_history.py', 'identity': {'bytes': 84567, 'sha256': '315f9fda21d9ab2355654298b947fcd35d71c9e1f79dbbc0ee98cc80629fe5c5'}, 'git_blob': 'd231bd0e01d1c2127d01924dbe7368bb98da92e8'}
LEGACY_TRANSITION = {'path': 'hia/platform/worker_followup_combined_profile_source_v1/source-transition.json', 'identity': {'bytes': 377071, 'sha256': 'b3b09d759c355031d68002987119395464dd25d5c39c2018a854ad47a0b65c77'}, 'git_blob': 'd9463ce4cf192e3ac7e006fe919d325e80b9a1a1'}
LEGACY_VIEW_SCHEMA = 'trnm.worker-followup-combined-source-view.v1'
LEGACY_CHECK_SCHEMA = 'trnm.worker-followup-combined-source-check.v1'
CORPUS_BEFORE = {'bytes': 984354, 'sha256': 'd91b2fb2a196d8b09f4a1121e21770eefceb3e4fd2d6bf7ec780e0aadebd17be'}
CORPUS_AFTER = {'bytes': 984354, 'sha256': 'd7ed767838459212581f07292c2c9ab81fb05d390754ebec16745ce0725f89fd'}
CORPUS_AFTER_BLOB = '548e2c980ba415b17239fed0ed6e64c4d8005fb1'
MAX_BYTES = 33554432
STATE_FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_uid', 'st_gid', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
FINAL_ANCHORS_FROZEN = True
EPOCH_CONSUMER_PREIMAGES = {'hia/platform/worker_proc_children_aarch64_main_v1/source_roster.py': {'kind': 'EXACT_PYTHON_EPOCH_FIELDS', 'identity': {'bytes': 44592, 'sha256': '659f9a36a5ebd522b659d50ad60fae5e6d15e8d2985ce9b1a14e1300eb5c899a'}, 'git_blob': 'f4b043ebb4905dc3081d89a2ce58218c1378548f'}, 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_main.rs': {'kind': 'EXACT_RUST_EPOCH_FIELDS', 'identity': {'bytes': 37420, 'sha256': '99ec3b41bd01e01fb3b4a3ea3be35b6f14091d174c0209303d203dfac86b129a'}, 'git_blob': '51bca8c5e27112875eb6d90ab5074ef827fb9ba1'}, 'hia/platform/worker_task_directory_main_v1/source_roster.py': {'kind': 'EXACT_PYTHON_EPOCH_FIELDS', 'identity': {'bytes': 45663, 'sha256': '86798df66a4294b4520da11ac084030197934c2fd56ed9444f40d390587c8ea6'}, 'git_blob': '24c0814d0931774bd2977e01f6d0e33d49ceb4f8'}, 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_main.rs': {'kind': 'EXACT_RUST_EPOCH_FIELDS', 'identity': {'bytes': 41019, 'sha256': '4ad55b60a5cf14031d57398a6c3220ca1c0576a92d4a70f91c83bdd063fa6656'}, 'git_blob': '138849c6b210c31be5530628867e4b9f7f058d8e'}, 'hia/platform/worker_task_directory_aarch64_main_v1/source-transition.json': {'kind': 'EXACT_JSON_MAIN_EPOCH_FIELD', 'identity': {'bytes': 47466, 'sha256': 'cdc16a3315bf4764e421b9a7a33eee01ca1bca9c67bbd5e6804a3046f904e680'}, 'git_blob': '87a2b54dc7b3415fd57339253b49f02d5a19554a'}, 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64_main.rs': {'kind': 'EXACT_RUST_MAIN_EPOCH_FIELDS', 'identity': {'bytes': 66982, 'sha256': '71ac8577115c66a7f5b4c4249ed863a63033afcee69e7c767ab0fef56255503b'}, 'git_blob': '9bbf28b8751ec65631c256f6d0fb010d314cf05b'}}
PREDECESSOR_PROGRAM = 'from pathlib import Path\nimport importlib,sys\nroot=Path(sys.argv[1])\nsys.path.insert(0,str(root))\nm=importlib.import_module("hia.platform.worker_followup_combined_profile_source_v1.source_history")\nassert Path(m.__file__).resolve()==root/m.MODULE and m.ROOT==root\nr=m.prepare_record(root,sys.argv[2],*(Path(x) for x in sys.argv[3:8]),bounded_root=Path(sys.argv[8]),arm_child_root=Path(sys.argv[9]),subreaper_parent_root=Path(sys.argv[10]),node_parent_root=Path(sys.argv[11]))\nsys.stdout.buffer.write(m.encoded(r))\n'
CALLERS = ('trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs')
OWN_SOURCE_COUNT = 40
CURRENT_SOURCE_COUNT = 346
TASK_DIRECTORY = {'anchor': {'commit': '1dfbde1923455acae678eeb78d97bd7a7ae28efd', 'tree': '437597d88cb168d8dab4c6130f3fc8c48742dedd'}, 'merge_base': {'commit': 'b54245c5628b9dca54714c88c8e605d94c494ccc', 'tree': '095a71d8d93805b295d34ac286361ba8468be724'}, 'execution_parent': {'commit': '196c6d24f0e1ff1520eb36b8b65d4f0fb9a37e6a', 'tree': '33a22a002571b5fe72554c18e383d6ae03aabcf0'}, 'integration_merge': {'commit': '8162ed8fe77dff6c33cda9239c6fc47db18f7e16', 'tree': '4e1745e816f1d1ad4d00dae06aaee3e505117895'}, 'changed_sources': ['hia/platform/worker_task_directory_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs', 'hia/platform/worker_task_directory_aarch64_consumer_v1/ordinary_support.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_consumer_v1/test_source.py', 'hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_v1/abi_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/abi_protocol.c', 'hia/platform/worker_task_directory_aarch64_v1/compiler_entry.py', 'hia/platform/worker_task_directory_aarch64_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_v1/elf_controls.py', 'hia/platform/worker_task_directory_aarch64_v1/extent_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py', 'hia/platform/worker_task_directory_aarch64_v1/linux_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/qualify.py', 'hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta', 'hia/platform/worker_task_directory_aarch64_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_v1/static_build.py', 'hia/platform/worker_task_directory_aarch64_v1/step_abi_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/test_source.py', 'hia/platform/worker_task_directory_consumer_v1/CONTRACT.md', 'hia/platform/worker_task_directory_consumer_v1/__init__.py', 'hia/platform/worker_task_directory_consumer_v1/coexist.py', 'hia/platform/worker_task_directory_consumer_v1/contract.py', 'hia/platform/worker_task_directory_consumer_v1/directory.rs', 'hia/platform/worker_task_directory_consumer_v1/fixtures/adapter_native.rs', 'hia/platform/worker_task_directory_consumer_v1/native_build.py', 'hia/platform/worker_task_directory_consumer_v1/publish.py', 'hia/platform/worker_task_directory_consumer_v1/qualify.py', 'hia/platform/worker_task_directory_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_consumer_v1/source-transition.json', 'hia/tests/test_worker_task_directory_consumer.py', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_aarch64_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_tests.rs'], 'generated_paths': ['trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_selfhost.manifest'], 'sources': {'.github/workflows/hia-worker-proc-children-v1.yml': {'bytes': 3896, 'sha256': '319af7e7b74459c07f4a6f19364529f4cb63e496becef13060936d8ce006a826', 'git_blob': 'b87c7303eb0f6f8b9e442a6c62ca9a7ee850d1c4', 'git_mode': '100644', 'mode': 420}, 'AGENTS.md': {'bytes': 1416, 'sha256': '082d3f5d3d134efe1273f3bd1cc28a9d41db41be6f8996de8cc9545386094631', 'git_blob': 'daadb4de994624fd8ee740547a81c07034698955', 'git_mode': '100644', 'mode': 420}, 'config/portability-inventory-v1.json': {'bytes': 32224, 'sha256': 'c26906589c569bcacb0c1a64c94d2a42bb069e2fc65296bf69c0dcacaf1238bb', 'git_blob': '740d793cefa5e4fcf6cbe67bf88123864a67a412', 'git_mode': '100644', 'mode': 420}, 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': {'bytes': 2017038, 'sha256': '760de951dcac9bd6dc12a7aee8edfbf9ed08d3d3b005ac206be11b0d68133819', 'git_blob': '28b317c98bf354c30e15a93d52a4d2bbeaf5a13c', 'git_mode': '100644', 'mode': 420}, 'hia/components.json': {'bytes': 1101952, 'sha256': '65c47ce849d9fada10aee343630ea9155b3e7dbc3cc8dda8071ec0fcb6236ab8', 'git_blob': 'e895ac6b9ec3223aef81ec4b39c895e57a181ecd', 'git_mode': '100644', 'mode': 420}, 'hia/platform/node_directory_names_v1/CONTRACT.md': {'bytes': 1739, 'sha256': '604776f13df788bf4bbf79c2719731b5923b1e3e512eb3c1c0ebc110070d4e5b', 'git_blob': 'ec3ff87de7d9ac807f944a34753a58e71728a7c9', 'git_mode': '100644', 'mode': 420}, 'hia/platform/node_directory_names_v1/linux_x64.S': {'bytes': 10341, 'sha256': 'a3bdea7b0dbfdcfc367952f1b41de19d4846b637d786fa9a33c5ad54fa246d62', 'git_blob': '75e0465687ea920b8e4f91fcdbacdc1255665015', 'git_mode': '100644', 'mode': 420}, 'hia/platform/node_directory_names_v1/step.hepta': {'bytes': 47478, 'sha256': '3018cf12a716702f43ae4188c26f77666af1d4bd8e33c2274700b77ea924f67a', 'git_blob': '7701d08261e145279a9f49627297ae4a81446681', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md': {'bytes': 4641, 'sha256': '53c1f8cd1a58c695631e8f735eac3af85c23c243cb7d6d4bbb049ecba867ae58', 'git_blob': '0ac2862684d06f5195cc68c10ba563de4f8e641d', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py': {'bytes': 73, 'sha256': '30ea83ac7c0f79c9eee06b0d2a9adc9ee415e6940c0fb3add009aac0aa1053b1', 'git_blob': '2384b2bcb0e95ec919a30120be761e935236b771', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py': {'bytes': 21440, 'sha256': '3fd4db4eba9e90c7c41c07a274c829b0cf656111a814e7273e3c09db13c56e27', 'git_blob': 'c5f370edbaaa5f67b2da235f63a4a776a4ce0b30', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py': {'bytes': 37356, 'sha256': '2297fe312ad20cf9aea0377c1f0efae0f1818a174ce9f2e648e5f73fa7b13e1d', 'git_blob': '11fba2e2b03b9484e9babb0da7c4497cf85db6b5', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md': {'bytes': 2960, 'sha256': '3d43775f6dc81b9683e5c7057d181a94055ef343ed5cf761031920f69bc90b97', 'git_blob': '9198dc806e103c630aa00106f48bf1d78dc0dd66', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_aarch64_v1/__init__.py': {'bytes': 61, 'sha256': '9b0e9d1ec2a68916fc3e71525d929ab128dcca0d631c583ff3a60c1fb08db3be', 'git_blob': 'a8f4f472e84ecc6be33b897f2b287aa2e67ba8af', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S': {'bytes': 998, 'sha256': '014b807490b34bf080dd1cda8b1d6aa63f2a5491c9b0f644a7287cd817fb26b2', 'git_blob': 'f67741393ed77dfe27292b27844b3cb39da4d119', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_aarch64_v1/abi_probe.c': {'bytes': 1883, 'sha256': 'e7157780ad67747d637b0afd2d3fd6540d8791a587c9f1837c9176c38b2e684c', 'git_blob': '280b666dbd565340b6cb60463389057e8be16047', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_aarch64_v1/qualify.py': {'bytes': 25472, 'sha256': 'f176dc85de8b6247188359cf7fdfe503ee9e44f595bced57748318a457f82d52', 'git_blob': '6ce460adb97f071a831de176d280bc0e8e287426', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_aarch64_v1/static_build.py': {'bytes': 18520, 'sha256': '69c9ba3ff8a4de92c3683b73a11cba6c561c2a655f45252917bb565fdc6fec38', 'git_blob': 'b39fcb24a766306d9758fa0b6495cee691e7d94b', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md': {'bytes': 5594, 'sha256': '5825a48e7001c5f7350dca9ae80d8de0cc5e9ed134b00bd9d0edd3f98a8ed4bb', 'git_blob': 'ec31c8032130aaffdf20240cede2b497a12e8792', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_callable_v1/binding.rs': {'bytes': 3671, 'sha256': '131d3784ce78cfe8e15f3413ff1b87f2cecbcf53133667fc93d6d080338f351d', 'git_blob': '4c90eb1a6da43abbb48a2e8f640573e17e7be6a5', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_callable_v1/static_build.py': {'bytes': 15368, 'sha256': 'c2ab6fd4b3ac0bc3854edc86de3f29efe3d79e084b72fe4652d64c38307d3d8c', 'git_blob': '3730ca40fa74972fd9c04bfdbc8361956a21b176', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h': {'bytes': 649, 'sha256': '4efdaf88ced0db14c1e152cff32cef6f07dd83efff86dd4de4091d64709d29d0', 'git_blob': 'afbacd446b22604634bd0701e2643f3d3db531d1', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md': {'bytes': 7851, 'sha256': 'd42990918ada238a4dcbcc49951abbf179eb7f20f5fe7144f5ef09cbadf09d4e', 'git_blob': '72e827bf3dde91e0467fc490ae00f80507f7e125', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_consumer_v1/binding.rs': {'bytes': 3671, 'sha256': '131d3784ce78cfe8e15f3413ff1b87f2cecbcf53133667fc93d6d080338f351d', 'git_blob': '4c90eb1a6da43abbb48a2e8f640573e17e7be6a5', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_consumer_v1/coexist.py': {'bytes': 23175, 'sha256': 'a5c31f36e2ecd07c15d550e321e8431d23384cec57bfc84a6a586a9b51317c96', 'git_blob': '0c4a8d5eff88eeb08d5a72c965c559f5574b1ddb', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_consumer_v1/publish.py': {'bytes': 19165, 'sha256': '5c4e63fd2aa062723eb2686af4d4eb297798874b3ed7c999fa10ab93698c56bb', 'git_blob': 'd566cb4b1d3cba5f58c850a7b9876ae96cd993c6', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_proc_children_consumer_v1/qualify.py': {'bytes': 36146, 'sha256': '1f00ddcb91b3d27cd66660348c67018bb5d374d47ad50cecb2194eebbce0261e', 'git_blob': 'bdb3629dbb83553530b2a9fe5215a5183a89a60f', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_process_aarch64_v1/elf_binding.py': {'bytes': 14254, 'sha256': '9e7dc4e1150a50a722823d4ce2dee4bf0f4cb47e1a24a1eb1da9e7f3e0ad552e', 'git_blob': 'e02bf8ee0a2ffad38722aa072e3fccb948e4136d', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_process_aarch64_v1/static_build.py': {'bytes': 18071, 'sha256': '2b6fefaffeee00125bc9a3101341624805ee56b4b8bea2bbb80593db2f5f31ba', 'git_blob': 'bdd50ea372a55ea2ac5e626243ee8ef262921cc8', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_consumer_v1/CONTRACT.md': {'bytes': 6482, 'sha256': 'c0dd1611af80b8f49f777a1930d34cf7d72c5c28f71255e2dce35b36f860d211', 'git_blob': '009df6a5a16a9e5b541691d79e835e41508c297c', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_consumer_v1/__init__.py': {'bytes': 63, 'sha256': 'dcc5b359db1acbd928004badcea159baaa6b4dd982609a82985fd8affe3bbeb6', 'git_blob': 'f4cc14c4a2f3db436c4b38dea311ce773d6a86b3', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_consumer_v1/contract.py': {'bytes': 29081, 'sha256': 'c5c72ece8bb49f7202bbeec8809406fd1b85679230349aa7efd2c9f0168d93dd', 'git_blob': 'c3a38ff791085a58ce57e76c19690abe4aa61cee', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs': {'bytes': 9886, 'sha256': '59a5a5880962789b5eff55485b3353ad848bc21ac9d8ec2a0fc0967a1ee81383', 'git_blob': 'b6ea1be6717cfa606c4e1bb921ba86f8b9da0b64', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_consumer_v1/ordinary_support.py': {'bytes': 16898, 'sha256': '42e0767f5bd565b04c9ed2e8ebb25be6a4b6d666841da62abdc8fe63fdec5358', 'git_blob': 'de174290c3bc44d12ca81f501086fb4af4ae1907', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py': {'bytes': 11241, 'sha256': 'c1d59381d18374ffefb364c3ec28d2025862f1e0bb36e5a03d827e7a386e83ea', 'git_blob': '0655447fbbadc9e45a0544816d7aef7c9862c81b', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_consumer_v1/qualify_ordinary.py': {'bytes': 18027, 'sha256': '7fd998c0bdb14bc3e2d9d62c24aecaea456ae0013a371bba599d222bc789827a', 'git_blob': '3e4228440261eed5a1172887273107bd1f7a033a', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_consumer_v1/source-transition.json': {'bytes': 44138, 'sha256': '3b7b652c50fd9145194b1ed57bd7a83d698edfcddb616b2ff949be51da8cced2', 'git_blob': 'f688f7434945176708661f8ceb1da74157f8cf5c', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_consumer_v1/test_source.py': {'bytes': 11372, 'sha256': '5da3f381959fe19fa0d0681be3be74b3361f41acc7eef8d464c2a225e3145a31', 'git_blob': 'aaea35fda4924233d8b4efc83b9762ce18c28bf3', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md': {'bytes': 6960, 'sha256': '5e1486a869f855695154e73c8b8b72d2029d8d34d135e45e68ffd02c8c2a4ba2', 'git_blob': '4b661311ea0f4cbc9a5560f823b4694094648d47', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/__init__.py': {'bytes': 61, 'sha256': '2cdf2ab88e3f8b1e7079e2989998b8f936461de8d12526c0f1420100180dbb6c', 'git_blob': 'eafcbdb560f918e12b26feee9ecd39cc35a7e44d', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/abi_probe.c': {'bytes': 1152, 'sha256': '1ab7821dd381fc6e560ac9f07a0c1c927e399d52bd20f3da4b33748156684fea', 'git_blob': '79252cbaac944815f857e81e7286104c0a97c74e', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/abi_protocol.c': {'bytes': 4218, 'sha256': '9ef7d11285c7bdd3b8e525a5b778c1cb8739e2eda7f27e98db4637450197b9f5', 'git_blob': '115d03158324a2f6c2caac2d328b9757426a2e89', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/compiler_entry.py': {'bytes': 5415, 'sha256': '0dde0d0979e631e8a9058b962c37dcf87be368c4dd2c7a2e1313aa8bd3b7b733', 'git_blob': '700d09fd350996246d20416a28e52e921937740b', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/contract.py': {'bytes': 17216, 'sha256': 'd275f95037ae0e7b20104e9953c06f1448f1bcca6b241330b09469db3c91546f', 'git_blob': '4f49f7c8a55d3116cf10982ce947274f763ca4bd', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/elf_controls.py': {'bytes': 4578, 'sha256': '4dca24f39ebc20e03905b6c6785e3978557ec204213de6f15b254183c5446204', 'git_blob': '095350114de443bf45a377071ea8d4d6567cf7fa', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/extent_probe.c': {'bytes': 6975, 'sha256': 'a7a14e52d324d50de7f78d2cc51f50c10fe351ef28d72bd4b9fcb69f53a05afc', 'git_blob': 'e134ff6f938cc864f60dacb8f102bd652efee195', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py': {'bytes': 15891, 'sha256': '73acd16d7e3d2ba2d233050a098372b2cd800578115c42f200ee1acb047e4ef9', 'git_blob': 'd47f1640fbde97139cadefaafcb6e96d281ecc45', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/linux_aarch64.S': {'bytes': 10469, 'sha256': '9a36d5c2566b7922acb89cb52877e819e2766ab84eee03c591b64208d7fb324b', 'git_blob': '333a6ec1a7794fd885070d5a510832bd2f4d6178', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/qualify.py': {'bytes': 15454, 'sha256': '822b78695861275b37d3ac5003ae97090cb6091e6fb250d2414224344c279eb1', 'git_blob': '6d4a3788a94e3bbc96d53563c2138ac4f4508f15', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta': {'bytes': 67184, 'sha256': '66548dc0ad558d352098248b0f6a6c1d90504703469ae8c0fa0ad82ca1094c56', 'git_blob': '9fd3fc49276de06721fc60d2bbdfc516b9d4f48d', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/source-transition.json': {'bytes': 46523, 'sha256': 'b3207ff54184ecb15cde61db6f6d5f5d5d4bf45412ff8cc7150ee1b2ceaf1b5b', 'git_blob': '9d0288405ab21fb1442537a082013187e50fa0cb', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/static_build.py': {'bytes': 7863, 'sha256': 'a66f15b65e5687152e22e5a50a836c11221652fcff6a8d7c8faaffa87508e577', 'git_blob': '4e399692b478eed1ac93e284136de36f9867e945', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/step_abi_aarch64.S': {'bytes': 5170, 'sha256': 'fa02ef3674ab2bee1c234e6d1c88ddbe7e547bc9eff16cf4971888bf53ee9d3b', 'git_blob': '71f9760d55bf89ea0bcfb7b64755268178a39060', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_aarch64_v1/test_source.py': {'bytes': 7878, 'sha256': '1bdd896f2beb7627482bc92571f226ec5bab389890f2b1aee3a7462f36d7ca4b', 'git_blob': 'df65c07d23ffb00565c570527007d7c697425853', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_consumer_v1/CONTRACT.md': {'bytes': 5274, 'sha256': 'e80e7201441e3f4b57bce1bc8f896418f4c7a9ae2daaf5495546a0acc3f4a898', 'git_blob': 'a53057151b2f1d49587bb664726cf9c00fbbbc8f', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_consumer_v1/__init__.py': {'bytes': 79, 'sha256': 'b6240e7151a5b0fdce6cdcefc86be5d6359e0664973a9a8ee6d9fcee373618d8', 'git_blob': '5ecea7032998062199e3a4f880330c58a45000a4', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_consumer_v1/coexist.py': {'bytes': 6073, 'sha256': 'b9e588d5c3cec1226996b466325e6ff949198ac4c13353994301fc04c7dc0489', 'git_blob': '5f05e3babbdacb07a15077e2208a8a975b6153de', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_consumer_v1/contract.py': {'bytes': 14834, 'sha256': '711b07d4ea938558e00d71bebe14c9983845bd1c976608095c9298510dfb7c52', 'git_blob': '77a78d0ff9eae2461f31fb40c9684ca86972058f', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_consumer_v1/directory.rs': {'bytes': 9829, 'sha256': 'aa9fa86cbf9f1fe8b5fc6e4cae9f146e04ca53200a1fe0e33176eb9c9f4dac1b', 'git_blob': 'ef610954a75a843e38c3f45a43b4a7afda7a7e50', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_consumer_v1/fixtures/adapter_native.rs': {'bytes': 5132, 'sha256': '02b1931882fbc8d2006d584e65b3dad1ea2be23ac716c8bfa12e259f04e317b9', 'git_blob': 'a104e84e30f852f9fde8462b797fc1cbd89f0b53', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_consumer_v1/native_build.py': {'bytes': 7043, 'sha256': 'a82f23f1c902e81ef4015d096e332bdf7192b36f6c456173409e06929b25e2ad', 'git_blob': 'f4dba16e806555cc15213984d045102bdfcd7bac', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_consumer_v1/publish.py': {'bytes': 4545, 'sha256': '9e4e57ab4280e36dea756e80be436d15aa61304bc5da19a277142945ad55c67e', 'git_blob': '6e960c9f2f605c99f1d1a66582f777051758b4cd', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_consumer_v1/qualify.py': {'bytes': 6378, 'sha256': '0ce4bc7b406d52f2337e7974b741a8d8a90ba8108d7534e4ef889aa50dbc5b17', 'git_blob': 'e1b05d1644e39408c547e79db7de90f19ca6399e', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_consumer_v1/qualify_ordinary.py': {'bytes': 15046, 'sha256': '5ed9b2476bb00fed09dbc0ee9af9be653a19c48fbf7376d801ab2f0cc3f9a212', 'git_blob': '34611c979dde6180ac5f83b7800c114a82ac7208', 'git_mode': '100644', 'mode': 420}, 'hia/platform/worker_task_directory_consumer_v1/source-transition.json': {'bytes': 16795, 'sha256': 'a2820ce6b7d558b93ab106d36db58eeba7c2b75578a71d631691606679749b3a', 'git_blob': 'f1f99d1d127710177f4d9565cbabe8d6c3fe45ee', 'git_mode': '100644', 'mode': 420}, 'hia/src/codec/json_primitives.hepta': {'bytes': 8258, 'sha256': '63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f', 'git_blob': '659234f8508a42d9bbdcad7653b3f44cc66c8ce4', 'git_mode': '100644', 'mode': 420}, 'hia/src/worker_agent/audit_metadata_normalize.hepta': {'bytes': 10356, 'sha256': '9d8068628c27a6f4f1a57558b78d2b396ad50a175f226332ac937a5986b234c9', 'git_blob': '1c14155522d2b5a928b3e001546503a9866c60bf', 'git_mode': '100644', 'mode': 420}, 'hia/src/worker_agent/proc_children.hepta': {'bytes': 25811, 'sha256': '012f78d32ffb208fde406f470386164661a1b12682a304185dc24148c35424e3', 'git_blob': '229170815d195778cf85c097fe45e4bb049b2b0e', 'git_mode': '100644', 'mode': 420}, 'hia/src/worker_agent/proc_identity.hepta': {'bytes': 9430, 'sha256': '557c603923fb97a31816a800d08c4bf001e4f7f6000ea4e62f63ed1ddccbfd37', 'git_blob': 'abcce4481f30a1df2338621513383e4d15ab70b3', 'git_mode': '100644', 'mode': 420}, 'hia/tests/__init__.py': {'bytes': 67, 'sha256': 'ee993341b42b684a9bdfb9df86302b0c52c39b7350aed8d10270c9106a804c30', 'git_blob': '5ff2967951ec0bcf585a6cdbb8b4051f3106ec8c', 'git_mode': '100644', 'mode': 420}, 'hia/tests/c_worker_proc_children_callable.c': {'bytes': 7318, 'sha256': '7d7b666c4ca90329393e496abbb575032340567b33b9f6d4e29dbb5127dbe7e9', 'git_blob': '611ec775619e57763a6d12bf0da4d11238782cc6', 'git_mode': '100644', 'mode': 420}, 'hia/tests/native_support.py': {'bytes': 11826, 'sha256': 'dd811b4b314d5e7420fba1e1e33a789345c4de92e28ba3c38f8e92418be3345b', 'git_blob': 'bcb626e1705c99db0ce98c0f19d1cb9fb0b158e0', 'git_mode': '100644', 'mode': 420}, 'hia/tests/node_directory_names_native.rs': {'bytes': 9402, 'sha256': '64704df2a4cf6f6dee8f5e4c4e06f8016866fcb03582314721e362d5771849a4', 'git_blob': '883af5161b4d87d7df9edfe299595d96685e91d6', 'git_mode': '100644', 'mode': 420}, 'hia/tests/node_directory_names_step.c': {'bytes': 9859, 'sha256': '681aa630c356259385cfe60b1c8240b4542c594c24e1dc56266902bd1a0c35e8', 'git_blob': 'c6d45350ec6f114e000733dbaca201d609441985', 'git_mode': '100644', 'mode': 420}, 'hia/tests/node_directory_names_transport.c': {'bytes': 4293, 'sha256': 'abad5598bda7d333c33b1db5b7304a57bf54ca440e515a88c9f9007cad58a02d', 'git_blob': 'c2aad647ec5d624600a21bbb134b1a4ad31fe745', 'git_mode': '100644', 'mode': 420}, 'hia/tests/node_directory_names_wrapper.rs': {'bytes': 4878, 'sha256': '8a2ed6e3cdced0534dc53a08dc8107d79e8964b9dfd67b1a9b1696598d93e32a', 'git_blob': 'e7318d304e9138941c435d22f9b8e74cb6e0c72e', 'git_mode': '100644', 'mode': 420}, 'hia/tests/rust_worker_proc_children.rs': {'bytes': 1813, 'sha256': '233d4677ff09278dbba3045b5f765a94d2a67ea9261bd2c9d4c85000078a8b39', 'git_blob': 'a5f54a3662db1c4fd714440ddb99a459eaeebbb8', 'git_mode': '100644', 'mode': 420}, 'hia/tests/rust_worker_proc_children_callable.rs': {'bytes': 3208, 'sha256': '4f9089f8c6bcb56e4a778580f2253354fc2bcf45ee5f08c1c7a59e0a49641c35', 'git_blob': 'a336f81c645423bed348e39171b74298545872cf', 'git_mode': '100644', 'mode': 420}, 'hia/tests/test_worker_proc_children.py': {'bytes': 19442, 'sha256': '7d4b98d8330848f49b5c8d4164266fcaaf838c28a140bca458e61dcef9698401', 'git_blob': '6166be4bc395ae810fd8962e6ef626bf9fc68fd4', 'git_mode': '100644', 'mode': 420}, 'hia/tests/test_worker_proc_children_aarch64_consumer.py': {'bytes': 17073, 'sha256': '691a18921ec7cb3ebaecaf6878da99e0400c9b40565c4306a5083b6a553c5884', 'git_blob': '74ef58dd4b08cbaa4f087796e2c4328dd4cfe082', 'git_mode': '100644', 'mode': 420}, 'hia/tests/test_worker_proc_children_callable.py': {'bytes': 14977, 'sha256': '15f149806336158e5d36ee19da962100ecf87fc97a26327e07b3ebd764974ed3', 'git_blob': '577c31ca0f71f0b779faa89aebe9e67ce200a2d7', 'git_mode': '100644', 'mode': 420}, 'hia/tests/test_worker_proc_children_coexist.py': {'bytes': 18978, 'sha256': '697cf41e4d932009839abd154b42799014003cbe1e92d147f456f03d21eb8514', 'git_blob': '4c1aedec81ce05367e2b3ef1236e4e75f10ff8d8', 'git_mode': '100644', 'mode': 420}, 'hia/tests/test_worker_proc_children_consumer.py': {'bytes': 21431, 'sha256': 'f50d1912524c930b01678035c75062c1424c7c9850dda16d873f53542a174282', 'git_blob': '1ba9cf07ee64108ed3e0f9e7e0421666d5eb93d6', 'git_mode': '100644', 'mode': 420}, 'hia/tests/test_worker_proc_identity.py': {'bytes': 12015, 'sha256': '5456f24e78e10c5ad2cb7de2d7ea5073fd0ac77bff52d70c165cb71683c1a9a0', 'git_blob': 'cff6f744cf8676a96ad385dd91550dba6759b19f', 'git_mode': '100644', 'mode': 420}, 'hia/tests/test_worker_task_directory_consumer.py': {'bytes': 13033, 'sha256': 'fad0e6a874569d17fbbfb59db9c7cf8c376606985112f3121d9a94c35e0d6102', 'git_blob': '45301abab26b8f00a177f840f4da92436ef1f3e0', 'git_mode': '100644', 'mode': 420}, 'hia/toolchain-targets.lock.json': {'bytes': 734, 'sha256': '91b00bb6616220fcdc8697f3e46a937c678d7d22f4122e627645fa3a34e12951', 'git_blob': 'c24e7d9815dfdc0293f36d3cc392ed2fc126192b', 'git_mode': '100644', 'mode': 420}, 'hia/toolchain.lock.json': {'bytes': 221, 'sha256': '8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71', 'git_blob': '72455394a26b79b134218b1f3a6d010ac9f7c0f6', 'git_mode': '100644', 'mode': 420}, 'hia/tools/direct_target.py': {'bytes': 12500, 'sha256': '944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8', 'git_blob': '85f17f845a110c7e0214025b470e1ce181e4fb86', 'git_mode': '100644', 'mode': 420}, 'hia/tools/toolchain.py': {'bytes': 14370, 'sha256': 'c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63', 'git_blob': 'fcb35ce207397b5b0bf78dec5ba8b2a38a3424e8', 'git_mode': '100644', 'mode': 420}, 'rust-toolchain.toml': {'bytes': 86, 'sha256': '24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a', 'git_blob': '8770b1d875864c5356dc4abad904b69ec484817f', 'git_mode': '100644', 'mode': 420}, 'scripts/project-preflight.sh': {'bytes': 242, 'sha256': '08645a9c6c8ab5cd9a92aa24e1c19fb71e7330d28e379b805d8e3f81ce8ede1f', 'git_blob': 'cfd4f58405ca7620ad267f6aa42b240be038797c', 'git_mode': '100755', 'mode': 493}, 'trillionnium/Cargo.lock': {'bytes': 42774, 'sha256': '7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae', 'git_blob': '6427d6a15c34747ca49768ef271b6fd102e67e4f', 'git_mode': '100644', 'mode': 420}, 'trillionnium/Cargo.toml': {'bytes': 2366, 'sha256': '8a28574f2a6050e1286fe455fc7795d9edb699adb3f1cc7fa370db7bb88aab7d', 'git_blob': '97489b8835be600182af1323349bf7778c5e2b03', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs': {'bytes': 9821, 'sha256': '06708a4110be096add18f5f190d8de44427e861c88e532f26123c750c6987714', 'git_blob': 'deff9cb7079ea7afa38428f2db107526191c30bb', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/Cargo.toml': {'bytes': 2636, 'sha256': 'e17a9229562d44d340693f95ec444ba727569e766ad3c2ef8e6915088cd01ee2', 'git_blob': '34e9e7625c3fcf48e9cfdceb87014f8339a351d6', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/build.rs': {'bytes': 27016, 'sha256': 'ada9936b0fb660df18226c4d54c58a73b4e7264a8e50471e56f5c8409d1299a1', 'git_blob': '9b1970043350b6b205fd17d5862e5ee23371966c', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs': {'bytes': 9695, 'sha256': '626bca500dea48e32960045cb72191b5a17b3a614208f4dabffadda923eb9fc5', 'git_blob': 'ea5fa1f7587e5d5fcd66a42a7266e7947da9a771', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs': {'bytes': 11561, 'sha256': '1095df0dd63a36a0b7e8051f45311e9d0c93cd747ac07767450ec9ee7aed54e5', 'git_blob': 'd62a71f583c7dab53f4b5f3a82699a5c7184dac5', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs': {'bytes': 16084, 'sha256': '6b7e23d018095cb5ff66e4b9b481f051f8ffbe73836f48a5231a33758336a3cc', 'git_blob': '4db60321bb9ca4d57cd9027a526789c2fd27a12a', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs': {'bytes': 23168, 'sha256': '11d0b5908eb90fff8303c64eb2e24e317e19d319717316b29d73dbbdf1c15b1c', 'git_blob': '1b3eeb534314d50e2619eb450faf5554ad087f6a', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs': {'bytes': 39136, 'sha256': '71a192787e51786443e028d733899de7873fdd1c5e2bfe4f057a96024a499976', 'git_blob': 'c0569503fe8ff10ba056ddd48d43a8e8c1eb40dc', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs': {'bytes': 4173, 'sha256': '0a037ad2a4e08235547c177e44a133318efa3c8dc16947a2974c503b63e4ad80', 'git_blob': '05ac50c001680ea08acb03d896af3c956d8f7ee1', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs': {'bytes': 18999, 'sha256': 'add985c8d8f886706e02550123c2cd327cda881b152b260da87fb4da84ae7045', 'git_blob': 'b9001de65c4aba5928a7c8a21c4ee282285cbda5', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs': {'bytes': 3154, 'sha256': '150b7d6f85acf72eb75529e9494c02abd168cd17e665257dbfab205fc8694d26', 'git_blob': '6ee3713dc0752dcff6957802208736cc387cf7f9', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs': {'bytes': 10979, 'sha256': '0316f8920ac510bc16db3ec312f26eaae2b09750edd27485b237e9a6ddc19023', 'git_blob': '94014dd031d7237c3e6e15019ec8c4c8fac0a5fd', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_aarch64_hia.rs': {'bytes': 1916, 'sha256': '529f6713eef42b9c526842d435ab42bd54fcc758737765e8b12b3fff4d01bc27', 'git_blob': 'ecd4900fca7ecbda6b6cd35aee05fc92d1a8acd4', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs': {'bytes': 1908, 'sha256': 'a699187f5dd0fbffbef92bb9db5b231e7bb1ab5b57a8f03d638af84b39a8b33e', 'git_blob': '262185050a54c71a3689a5a2a3c879e8182d10f5', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_tests.rs': {'bytes': 1331, 'sha256': '90497acdc3f67956082129103666274759b697a5db1d954d55fb5ee2a1fe4472', 'git_blob': 'a1c355a57fd7151234f07fc1a8d702680a87b5a5', 'git_mode': '100644', 'mode': 420}, 'trillionnium/crates/trnm-worker-agent/src/main.rs': {'bytes': 80037, 'sha256': '1b0a416638d9858a7f2f92bee67fbd595c68bcfa0a495b1af838c9db9c14e18d', 'git_blob': 'dda481aef9584dbb6ccab4eac55857eb7b31192f', 'git_mode': '100644', 'mode': 420}}, 'retained_support': ['hia/platform/node_directory_names_v1/CONTRACT.md', 'hia/platform/node_directory_names_v1/linux_x64.S', 'hia/platform/node_directory_names_v1/step.hepta', 'hia/tests/node_directory_names_native.rs', 'hia/tests/node_directory_names_step.c', 'hia/tests/node_directory_names_transport.c', 'hia/tests/node_directory_names_wrapper.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs'], 'foundation': {'id': 'platform/worker-task-directory-segmented-aarch64-v1', 'node_integration_complete': False, 'retirement_accepted': False, 'scope': 'Segmented AArch64 task-directory source and its existing native, ABI, filesystem and explicit current consumer qualification callers. This additive source registration preserves the original J and K qualification domains. It does not establish current native or ordinary qualification, production activation, whole-chain integration or retirement.', 'sources': ['hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta'], 'tests': ['hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py', 'hia/platform/worker_task_directory_aarch64_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_v1/static_build.py', 'hia/platform/worker_task_directory_aarch64_v1/qualify.py', 'hia/platform/worker_task_directory_aarch64_v1/test_source.py', 'hia/platform/worker_task_directory_aarch64_main_v1/publish.py', 'hia/platform/worker_task_directory_aarch64_main_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_aarch64_main_v1/test_source.py']}}
TASK_DIRECTORY_SOURCE_NAMES = ('.github/workflows/hia-worker-proc-children-v1.yml', 'AGENTS.md', 'config/portability-inventory-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/components.json', 'hia/platform/node_directory_names_v1/CONTRACT.md', 'hia/platform/node_directory_names_v1/linux_x64.S', 'hia/platform/node_directory_names_v1/step.hepta', 'hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S', 'hia/platform/worker_proc_children_aarch64_v1/abi_probe.c', 'hia/platform/worker_proc_children_aarch64_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md', 'hia/platform/worker_proc_children_callable_v1/binding.rs', 'hia/platform/worker_proc_children_callable_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h', 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_consumer_v1/binding.rs', 'hia/platform/worker_proc_children_consumer_v1/coexist.py', 'hia/platform/worker_proc_children_consumer_v1/publish.py', 'hia/platform/worker_proc_children_consumer_v1/qualify.py', 'hia/platform/worker_process_aarch64_v1/elf_binding.py', 'hia/platform/worker_process_aarch64_v1/static_build.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs', 'hia/platform/worker_task_directory_aarch64_consumer_v1/ordinary_support.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_consumer_v1/test_source.py', 'hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_v1/abi_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/abi_protocol.c', 'hia/platform/worker_task_directory_aarch64_v1/compiler_entry.py', 'hia/platform/worker_task_directory_aarch64_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_v1/elf_controls.py', 'hia/platform/worker_task_directory_aarch64_v1/extent_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py', 'hia/platform/worker_task_directory_aarch64_v1/linux_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/qualify.py', 'hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta', 'hia/platform/worker_task_directory_aarch64_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_v1/static_build.py', 'hia/platform/worker_task_directory_aarch64_v1/step_abi_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/test_source.py', 'hia/platform/worker_task_directory_consumer_v1/CONTRACT.md', 'hia/platform/worker_task_directory_consumer_v1/__init__.py', 'hia/platform/worker_task_directory_consumer_v1/coexist.py', 'hia/platform/worker_task_directory_consumer_v1/contract.py', 'hia/platform/worker_task_directory_consumer_v1/directory.rs', 'hia/platform/worker_task_directory_consumer_v1/fixtures/adapter_native.rs', 'hia/platform/worker_task_directory_consumer_v1/native_build.py', 'hia/platform/worker_task_directory_consumer_v1/publish.py', 'hia/platform/worker_task_directory_consumer_v1/qualify.py', 'hia/platform/worker_task_directory_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_consumer_v1/source-transition.json', 'hia/src/codec/json_primitives.hepta', 'hia/src/worker_agent/audit_metadata_normalize.hepta', 'hia/src/worker_agent/proc_children.hepta', 'hia/src/worker_agent/proc_identity.hepta', 'hia/tests/__init__.py', 'hia/tests/c_worker_proc_children_callable.c', 'hia/tests/native_support.py', 'hia/tests/node_directory_names_native.rs', 'hia/tests/node_directory_names_step.c', 'hia/tests/node_directory_names_transport.c', 'hia/tests/node_directory_names_wrapper.rs', 'hia/tests/rust_worker_proc_children.rs', 'hia/tests/rust_worker_proc_children_callable.rs', 'hia/tests/test_worker_proc_children.py', 'hia/tests/test_worker_proc_children_aarch64_consumer.py', 'hia/tests/test_worker_proc_children_callable.py', 'hia/tests/test_worker_proc_children_coexist.py', 'hia/tests/test_worker_proc_children_consumer.py', 'hia/tests/test_worker_proc_identity.py', 'hia/tests/test_worker_task_directory_consumer.py', 'hia/toolchain-targets.lock.json', 'hia/toolchain.lock.json', 'hia/tools/direct_target.py', 'hia/tools/toolchain.py', 'rust-toolchain.toml', 'scripts/project-preflight.sh', 'trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_aarch64_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs')
TASK_LOCK = {'anchor': {'commit': '8162ed8fe77dff6c33cda9239c6fc47db18f7e16', 'tree': '4e1745e816f1d1ad4d00dae06aaee3e505117895'}, 'current': {'bytes': 11298, 'git_blob': '3842ee80593467b7da8eb7ab9042d4addea0e7cf', 'git_mode': '100644', 'mode': 420, 'sha256': '9845d1dff6dd9ab2d91ab3e53bbaeaccbc10660597d84cf3e292ef3c0e3e4254'}, 'edits': [{'after': 'mod task_lock_aarch64_build;\nmod task_lock_aarch64_main_build;\n', 'before': 'mod task_lock_aarch64_build;\n'}, {'after': '    if !task_lock_aarch64_main_build::configure_if_selected()\n        && !task_lock_aarch64_build::configure_if_selected()\n    {\n        task_lock_build::configure();\n    }', 'before': '    if !task_lock_aarch64_build::configure_if_selected() {\n        task_lock_build::configure();\n    }'}], 'new_own': ['hia/tests/test_worker_task_lock_main_source.py', 'trillionnium/crates/trnm-worker-task-state-boundary/task_lock_aarch64_main_build.rs'], 'owner': 'trillionnium/crates/trnm-worker-task-state-boundary/build.rs', 'predecessor': {'bytes': 11194, 'git_blob': '3935eda8016f2b42634ffabeff101562abf39b5f', 'git_mode': '100644', 'mode': 420, 'sha256': 'afdc16632a18700abc8db693fe1c4bf0c00079d7f0deaac736ff7684adc9ecf2'}}
ADDITIONAL_SOURCE_NAMES = ('trillionnium/crates/trnm-worker-task-state-boundary/build.rs',)
TASK_DIRECTORY_FOUNDATION = {'id': 'platform/worker-task-directory-segmented-aarch64-v1', 'node_integration_complete': False, 'retirement_accepted': False, 'scope': 'Segmented AArch64 task-directory source and its existing native, ABI, filesystem and explicit current consumer qualification callers. This additive source registration preserves the original J and K qualification domains. It does not establish current native or ordinary qualification, production activation, whole-chain integration or retirement.', 'sources': ['hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta'], 'tests': ['hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py', 'hia/platform/worker_task_directory_aarch64_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_v1/static_build.py', 'hia/platform/worker_task_directory_aarch64_v1/qualify.py', 'hia/platform/worker_task_directory_aarch64_v1/test_source.py', 'hia/platform/worker_task_directory_aarch64_main_v1/publish.py', 'hia/platform/worker_task_directory_aarch64_main_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_aarch64_main_v1/test_source.py']}
ADDITIONAL_SELECTOR_EDITS = ((b'build_worker_task_directory_aarch64.rs', b'build_worker_task_directory_aarch64_main.rs'), (b'build_worker_task_directory.rs', b'build_worker_task_directory_main.rs'))
REGISTRY_BEFORE = {'bytes': 407557, 'sha256': '7d292655e05cb6047c393aab3cc72ae8c15d4d268bf8da5f2204721e0dd2138a'}
REGISTRY_AFTER = {'bytes': 408872, 'sha256': '2b75b79451a1a23c6bd41a53fbcaeee5f80b8e2b5bdbdb506ab8f8a2d531e291'}
CORPUS_CURRENT = {'bytes': 984354, 'sha256': 'a63a8629d85d63faddcfa503cf78641b0e94f8bb08563f022d2da513209fafd2'}
CORPUS_CURRENT_BLOB = '7c58b17671d9f58b286575d583e6c17526676ec1'
MAIN_CORPUS_PIN = {'bytes': 984354, 'git_blob': '548e2c980ba415b17239fed0ed6e64c4d8005fb1', 'git_mode': '100644', 'mode': 420, 'sha256': 'd7ed767838459212581f07292c2c9ab81fb05d390754ebec16745ce0725f89fd'}
TASK_DIRECTORY_HOST_SUCCESSOR = {'schema': 'trnm.worker-task-directory-host-predicate-successor.v1', 'source_anchor': {'commit': '9a6b6b2cd2525c99b25f5790d045c342e989b948', 'tree': '1aa33831888021f613f8946bcce2d5b24e682388'}, 'source_parent': '613a1c7a636a9de612f134c648f5ff03aa6d9e54', 'integration_anchor': {'commit': '86a2c2aa53c8b1f9da3992307947f56a2bea57a0', 'tree': '9e7594017ed877d5498885a7ea8dfe295b4ceb10'}, 'preceding_integration': {'commit': 'ddf8bc04433504e52334b3ea43e5ffadf7be7a9b', 'tree': '331c70cdc0d63f993757e57f8f2456a3adf421ef'}, 'source_name': 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs', 'changes': {'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs': {'before': {'bytes': 23168, 'sha256': '11d0b5908eb90fff8303c64eb2e24e317e19d319717316b29d73dbbdf1c15b1c', 'git_blob': '1b3eeb534314d50e2619eb450faf5554ad087f6a', 'git_mode': '100644', 'mode': 420}, 'after': {'bytes': 23220, 'sha256': '2f8d2a0ec47f161b94069f062b845dc4bedf590d48fac18e53c0901bb438eda7', 'git_blob': '7a736eb99abbf58622d11c06056ade51d592224f', 'git_mode': '100644', 'mode': 420}}, 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current.manifest': {'before': {'bytes': 14716, 'sha256': '9f06182ad7ade411fbd615babd12bfc1aac6f7addb761e46f73ffa7cc4d6304d', 'git_blob': 'c027de32cce7554aea44c69bbb27a839df438d43', 'git_mode': '100644', 'mode': 420}, 'after': {'bytes': 14716, 'sha256': '7c80c69282293e3184a5af4879c524694d841c864d4e36f729884b16f1f831ce', 'git_blob': '185af93bbd8bcd9241abb7d5c22f162b4859f999', 'git_mode': '100644', 'mode': 420}}, 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current_binding.rs': {'before': {'bytes': 391, 'sha256': '2bc97b035ad5812f2ecf64398e95f6127977d1b02663dab5c36526345c76b4f9', 'git_blob': '832ac483766d31b61c5a0aaf582cb338f4c96fb0', 'git_mode': '100644', 'mode': 420}, 'after': {'bytes': 391, 'sha256': 'ea9ed65fed7732bbd7ed5f1b66f907f7b4e9f862e38a2d2dca8a44bea8273c56', 'git_blob': '4654ce18156a7ac2a374e19ee51d9c52a573c611', 'git_mode': '100644', 'mode': 420}}, 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current.manifest': {'before': {'bytes': 14712, 'sha256': 'd0098f7d2ea1e561f7515fe755182b9ed2f68974acebe80c2599b4e156aea775', 'git_blob': 'd661349d48254779a7311606b0109f9e7459270a', 'git_mode': '100644', 'mode': 420}, 'after': {'bytes': 14712, 'sha256': '74284bf353bb5a2615ff4709804504b00ff2cfe91bcb26b3c878bc632868d218', 'git_blob': '099acc928c3efed001dd561b739d20a223331ea4', 'git_mode': '100644', 'mode': 420}}, 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current_binding.rs': {'before': {'bytes': 391, 'sha256': 'e4fbb0694b9a7543e7f1daff53f934d6ee8fdf098270d7e8ed37ead209963769', 'git_blob': 'c0dab3a16ddcca4660594de1cd64b3bc8b33f71d', 'git_mode': '100644', 'mode': 420}, 'after': {'bytes': 391, 'sha256': '2e39fa88a1ee75e30ff4fc4ca65db050349518d7eb035c4f6dc1ffa389e110de', 'git_blob': '5024a9fc936ae159aa1fdcd6c96853aacdcdf412', 'git_mode': '100644', 'mode': 420}}}, 'edit': {'after': '    fn native_build_host() -> bool {\n        cfg!(all(\n            target_os = "linux",\n            target_arch = "aarch64",\n            target_endian = "little",\n            target_pointer_width = "64"\n        ))\n    }\n\n    pub(super) fn configure(with_child: bool) {\n        assert!(\n            native_build_host(),\n            "Worker task directory requires an actual native Linux AArch64 build script"\n        );', 'before': '    pub(super) fn configure(with_child: bool) {\n        assert!(\n            cfg!(all(\n                target_os = "linux",\n                target_arch = "aarch64",\n                target_endian = "little",\n                target_pointer_width = "64"\n            )),\n            "Worker task directory requires an actual native Linux AArch64 build script"\n        );'}}
LOADED = Path(__file__).read_bytes()

def need(condition, message):
    if not condition:
        raise ValueError("combined Worker source: " + message)


def identity(raw):
    need(type(raw) is bytes, "literal source bytes required")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def object_id(kind, raw):
    return hashlib.sha1(kind.encode() + b" " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def exact_json(raw):
    def pairs(values):
        result = dict(values)
        need(len(result) == len(values), "duplicate JSON field")
        return result

    def constant(_):
        raise ValueError("combined Worker source: nonfinite JSON value")

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def relative(name):
    need(type(name) is str and re.fullmatch(r"[A-Za-z0-9_./-]+", name),
         "literal relative path required")
    path = PurePosixPath(name)
    need(path.parts and not path.is_absolute() and ".." not in path.parts
         and path.as_posix() == name and path.parts[0] != ".git",
         "escaping or noncanonical source path")
    return name


def canonical(root):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root and root.is_dir(),
         "actual canonical source root required")
    return root


def state(value):
    return tuple(getattr(value, field) for field in STATE_FIELDS)


def environment():
    result = {key: value for key, value in os.environ.items()
              if not key.startswith(("GIT_", "PYTHON"))}
    result.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
                  GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0",
                  PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")
    return result


def git(root, *args, data=None):
    result = subprocess.run(["git", "--no-replace-objects", "--no-lazy-fetch", *args],
                            cwd=canonical(root), env=environment(), input=data,
                            capture_output=True, timeout=120)
    need(result.returncode == 0 and len(result.stdout) <= MAX_BYTES,
         "genuine bounded Git query failed: " + repr(args) + ": "
         + result.stderr.decode(errors="replace")[:2048])
    return result.stdout


def commit(root, head, tree=None, *, clean=False):
    root = canonical(root)
    need(type(head) is str and re.fullmatch(r"[0-9a-f]{40}", head),
         "literal actual commit required")
    need(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
         and git(root, "rev-parse", "HEAD").decode().strip() == head,
         "actual root or HEAD differs")
    raw = git(root, "cat-file", "commit", head)
    first = raw.split(b"\n", 1)[0]
    need(object_id("commit", raw) == head and re.fullmatch(rb"tree [0-9a-f]{40}", first),
         "genuine commit body differs")
    actual = first[5:].decode()
    need(tree is None or actual == tree, "genuine tree differs")
    if clean:
        need(not git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
             "source checkout is not completely clean")
    return actual


def historical_commit(root, anchor):
    need(type(anchor) is dict and set(anchor) == {"commit", "tree"},
         "literal complete historical anchor required")
    for value in anchor.values():
        need(type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value),
             "literal historical object identity required")
    raw = git(root, "cat-file", "commit", anchor["commit"])
    need(object_id("commit", raw) == anchor["commit"]
         and raw.split(b"\n", 1)[0] == ("tree " + anchor["tree"]).encode(),
         "historical commit body or tree differs")


def pin_shape(row):
    need(type(row) is dict and set(row) == {"bytes", "sha256", "git_blob", "git_mode", "mode"},
         "complete source pin required")
    need(type(row["bytes"]) is int and 0 <= row["bytes"] <= MAX_BYTES
         and type(row["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
         and type(row["git_blob"]) is str and re.fullmatch(r"[0-9a-f]{40}", row["git_blob"])
         and type(row["git_mode"]) is str and row["git_mode"] in ("100644", "100755")
         and type(row["mode"]) is int and row["mode"] in (0o600, 0o644, 0o755)
         and bool(row["mode"] & 0o111) == (row["git_mode"] == "100755"),
         "type-exact source bytes, mode or executable class differs")


def blob(root, head, name, expected):
    relative(name)
    entry = git(root, "ls-tree", "-z", head, "--", name)
    if expected is None:
        need(entry == b"", "historical source should be absent: " + name)
        return None
    pin_shape(expected)
    wanted = (expected["git_mode"] + " blob " + expected["git_blob"]
              + "\t" + name).encode() + b"\0"
    need(entry == wanted, "exact historical tree entry differs: " + name)
    raw = git(root, "cat-file", "blob", expected["git_blob"])
    need(object_id("blob", raw) == expected["git_blob"]
         and identity(raw) == {key: expected[key] for key in ("bytes", "sha256")},
         "complete historical source bytes differ: " + name)
    return raw


class Capture:
    """Hold current source descriptors; compare full physical state and bytes."""

    def __init__(self, root):
        self.root = canonical(root)
        self.rows = {}
        self.fds = {}

    def __enter__(self):
        return self

    def __exit__(self, kind, value, trace):
        try:
            if kind is None:
                self.check()
        finally:
            for fd in self.fds.values():
                os.close(fd)
            self.fds.clear()

    def take(self, name):
        relative(name)
        if name in self.rows:
            return self.rows[name][0]
        path = self.root / name
        need(path.resolve(strict=True) == path, "aliased source path: " + name)
        cursor = self.root
        for part in PurePosixPath(name).parts[:-1]:
            cursor = cursor / part
            need(stat.S_ISDIR(cursor.lstat().st_mode)
                 and cursor.resolve(strict=True) == cursor,
                 "aliased source parent: " + name)
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= MAX_BYTES, "source shape or extent: " + name)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            need(state(os.fstat(fd)) == state(before), "source changed before open")
            raw = self._bytes(fd, before.st_size)
            need(state(os.fstat(fd)) == state(before) == state(path.lstat()),
                 "source changed during read")
            self.fds[name] = fd
            self.rows[name] = (raw, {"identity": identity(raw),
                                    "mode": stat.S_IMODE(before.st_mode),
                                    "physical": list(state(before))})
            return raw
        except BaseException:
            os.close(fd)
            raise

    @staticmethod
    def _bytes(fd, size):
        parts, offset = [], 0
        while offset < size:
            block = os.pread(fd, min(1 << 20, size - offset), offset)
            need(block, "short source read")
            parts.append(block)
            offset += len(block)
        need(not os.pread(fd, 1, size), "source extent grew")
        return b"".join(parts)

    def check(self):
        for name, (raw, row) in self.rows.items():
            path, fd = self.root / name, self.fds[name]
            need(path.resolve(strict=True) == path
                 and list(state(path.lstat())) == row["physical"]
                 and list(state(os.fstat(fd))) == row["physical"]
                 and self._bytes(fd, len(raw)) == raw
                 and list(state(os.fstat(fd))) == row["physical"],
                 "complete source interval changed: " + name)

    def portable(self):
        return {name: {**row["identity"], "mode": row["mode"]}
                for name, (_, row) in sorted(self.rows.items())}

    def snapshot(self):
        return {name: copy.deepcopy(row) for name, (_, row) in self.rows.items()}


def committed_files(root, head, held):
    for name, (raw, row) in held.rows.items():
        expected = {**identity(raw), "git_blob": object_id("blob", raw),
                    "git_mode": "100755" if row["mode"] & 0o111 else "100644",
                    "mode": row["mode"]}
        need(blob(root, head, name, expected) == raw, "uncommitted current source: " + name)


def check_snapshot(root, expected):
    with Capture(root) as held:
        for name in expected:
            held.take(name)
        need(encoded(held.snapshot()) == encoded(expected),
             "complete branch physical interval changed")


def legacy_execution_binding(receipt):
    """Normalize only the verified ephemeral bytecode-cache argument."""
    fields = {"argv", "cwd", "returncode", "stdout", "stderr",
              "native_execution_repeated", "isolated_bytecode_cache"}
    need(type(receipt) is dict and set(receipt) == fields,
         "complete historical execution receipt required")
    cache = receipt["isolated_bytecode_cache"]
    need(type(cache) is dict and set(cache) == {
        "created_fresh", "empty_before", "empty_after", "removed_after"}
        and all(v is True for v in cache.values()),
        "actual fresh empty removed cache evidence required")
    argv = receipt["argv"]
    need(type(argv) is list and len(argv) == 15
         and all(type(v) is str for v in argv)
         and argv[1:5] == ["-I", "-B", "-S", "-X"]
         and argv[6] == "-c" and argv[5].startswith("pycache_prefix="),
         "exact historical interpreter argument structure required")
    path = Path(argv[5][len("pycache_prefix="):])
    need(path.is_absolute()
         and re.fullmatch(r"trnm-combined-history-pycache-[a-z0-9_]{8}", path.name),
         "single owned cache locator required")
    need(type(receipt["returncode"]) is int and receipt["returncode"] == 0
         and receipt["native_execution_repeated"] is False
         and type(receipt["cwd"]) is str and Path(receipt["cwd"]).is_absolute(),
         "exact historical command status required")
    for label in ("stdout", "stderr"):
        row = receipt[label]
        need(type(row) is dict and set(row) == {"bytes", "sha256"}
             and type(row["bytes"]) is int and row["bytes"] >= 0
             and type(row["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
             "exact complete historical stream identity required")
    result = copy.deepcopy(receipt)
    result["argv"][5] = "pycache_prefix=<fresh-owned-empty-cache>"
    return result


def legacy_contract_binding(value):
    need(type(value) is dict and type(value["historical_executions"]) is list
         and len(value["historical_executions"]) == 2,
         "both genuine historical source executions required")
    result = copy.deepcopy(value)
    result["historical_executions"] = [
        legacy_execution_binding(row) for row in value["historical_executions"]]
    return result


def registration_helper_source(history_identity):
    return ('"""Checked current registration for the finite main source successor."""\nfrom pathlib import Path\nimport hashlib\nimport os\nimport stat\nimport types\n\nROOT = Path(__file__).resolve().parents[2]\nMODULE = "hia/tools/worker_followup_main_migration_v1.py"\nHISTORY = "hia/platform/worker_followup_main_profile_source_v1/source_history.py"\nHISTORY_IDENTITY = __HISTORY_IDENTITY__\nSTATE_FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid",\n                "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns")\nLOADED = Path(__file__).read_bytes()\n\n\ndef _reader(root):\n    root = Path(root)\n    if not root.is_absolute() or root.resolve(strict=True) != root:\n        raise ValueError("combined migration: canonical root required")\n    path = root / HISTORY\n    first = path.lstat()\n    state = lambda value: tuple(getattr(value, field) for field in STATE_FIELDS)\n    if (path.resolve(strict=True) != path or not stat.S_ISREG(first.st_mode)\n            or first.st_nlink != 1 or stat.S_IMODE(first.st_mode) != 0o644\n            or first.st_size != HISTORY_IDENTITY["bytes"]):\n        raise ValueError("combined migration: source-history file shape differs")\n    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)\n    try:\n        if state(os.fstat(fd)) != state(first):\n            raise ValueError("combined migration: history changed before open")\n        raw = b""\n        while len(raw) <= first.st_size:\n            block = os.read(fd, min(1 << 20, first.st_size + 1 - len(raw)))\n            if not block:\n                break\n            raw += block\n        if ({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != HISTORY_IDENTITY\n                or state(os.fstat(fd)) != state(first)\n                or state(path.lstat()) != state(first)):\n            raise ValueError("combined migration: complete history identity differs")\n        module = types.ModuleType("_trnm_verified_worker_followup_history_v1")\n        module.__file__ = str(path)\n        exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)\n        if (module.ROOT != root or module.LOADED != raw\n                or state(os.fstat(fd)) != state(first)\n                or state(path.lstat()) != state(first)):\n            raise ValueError("combined migration: loaded source interval differs")\n        return module, state(first)\n    finally:\n        os.close(fd)\n\n\ndef validate_relation(root=ROOT, extra=None):\n    root = Path(root)\n    module, before = _reader(root)\n    result = module.validate_registration(root, extra)\n    path = root / HISTORY\n    after = tuple(getattr(path.lstat(), field) for field in STATE_FIELDS)\n    if before != after or path.read_bytes() != module.LOADED:\n        raise ValueError("combined migration: full history execution interval changed")\n    return result\n\n\ndef verify_existing(root, head):\n    root = Path(root)\n    module, before = _reader(root)\n    tree = module.commit(root, head, clean=True)\n    result = module.validate_registration(root)\n    with module.Capture(root) as held:\n        for name in result["sources"]:\n            held.take(name)\n        if module.encoded(held.portable()) != module.encoded(result["sources"]):\n            raise ValueError("combined migration: complete current source interval changed")\n        module.committed_files(root, head, held)\n    if module.commit(root, head, clean=True) != tree:\n        raise ValueError("combined migration: current tree changed")\n    after = tuple(getattr((root / HISTORY).lstat(), field) for field in STATE_FIELDS)\n    if before != after or (root / HISTORY).read_bytes() != module.LOADED:\n        raise ValueError("combined migration: full history execution interval changed")\n    return {**result, "head": head, "tree": tree, "committed_source_verified": True}\n').replace("__HISTORY_IDENTITY__", repr(history_identity)).encode()

def require_frozen(value):
    need(FINAL_ANCHORS_FROZEN is True and value["final_anchors_frozen"] is True,
         "UNFROZEN main successor cannot claim current source admission")


def independent_roots(root, baseline, parent, incoming, publication_parent, subreaper,
                      *, bounded_root, arm_child_root, subreaper_parent_root,
                      node_parent_root, predecessor_root):
    roots = {"current": root, **dict(zip(HISTORICAL_ORDER,
        (baseline, parent, incoming, publication_parent, subreaper))),
        "T": bounded_root, "S": arm_child_root, "D": subreaper_parent_root,
        "N": node_parent_root, "predecessor": predecessor_root}
    roots = {name: canonical(path) for name, path in roots.items()}
    paths = list(roots.values())
    need(len(paths) == len(set(paths)) == 11
         and all(not a.is_relative_to(b) and not b.is_relative_to(a)
                 for i, a in enumerate(paths) for b in paths[i + 1:]),
         "eleven genuine independent canonical roots required")
    return roots


def build_body(original):
    need(type(original) is bytes and original.count(OLD_SELECTOR) == 1
         and NEW_SELECTOR not in original, "one unchanged predecessor ARM selector required")
    changed = original.replace(OLD_SELECTOR, NEW_SELECTOR, 1)
    need(changed.count(NEW_SELECTOR) == 1
         and changed.replace(NEW_SELECTOR, OLD_SELECTOR, 1) == original,
         "complete predecessor build selector inverse failed")
    return changed


def corpus_body(original, changes):
    need(type(original) is bytes and identity(original) == CORPUS_BEFORE,
         "complete genuine predecessor corpus required")
    value = exact_json(original)
    need(type(value) is dict and type(value.get("pinned_blobs")) is dict
         and len(value["pinned_blobs"]) == 3878
         and type(changes) is dict and len(changes) == 208,
         "complete fixed predecessor pins and exact evidence delta required")
    result = original
    expected = copy.deepcopy(value)
    pairs = []
    for name, row in sorted(changes.items()):
        relative(name)
        need(type(row) is dict and set(row) == {
            "before", "after", "predecessor_entry", "main_entry"},
            "complete exact evidence relationship required")
        before, after = row["before"], row["after"]
        need(type(before) is str and re.fullmatch(r"[0-9a-f]{40}", before)
             and type(after) is str and re.fullmatch(r"[0-9a-f]{40}", after)
             and before != after and value["pinned_blobs"].get(name) == before,
             "evidence pin does not bind the genuine predecessor")
        for label, wanted in (("predecessor_entry", before), ("main_entry", after)):
            entry = row[label]
            need(type(entry) is dict and set(entry) == {"git_mode", "git_blob"}
                 and entry["git_mode"] in ("100644", "100755")
                 and entry["git_blob"] == wanted,
                 "exact evidence tree entry required")
        prefix = (json.dumps(name) + ": ").encode()
        old = prefix + json.dumps(before).encode()
        new = prefix + json.dumps(after).encode()
        need(result.count(old) == 1 and new not in result,
             "unique path-qualified evidence pin required")
        result = result.replace(old, new, 1)
        expected["pinned_blobs"][name] = after
        pairs.append((old, new))
    need(encoded(exact_json(result)) == encoded(expected)
         and identity(result) == CORPUS_AFTER
         and object_id("blob", result) == CORPUS_AFTER_BLOB,
         "corpus changes exceed the exact reviewed main evidence pins")
    inverse = result
    for old, new in reversed(pairs):
        need(inverse.count(new) == 1, "ambiguous evidence inverse")
        inverse = inverse.replace(new, old, 1)
    need(inverse == original, "complete predecessor corpus inverse failed")
    return result


def registration_checker_source(original, helper_identity):
    old_call = "    _worker_followup_relation(root).validate_relation(root, extra)"
    new_call = "    _worker_followup_main_relation(root).validate_relation(root, extra)"
    text = original.decode()
    need(text.count(old_call) == 1 and "_worker_followup_main_relation" not in text,
         "one genuine predecessor checker invocation required")
    loader = (
        "_WORKER_FOLLOWUP_MAIN_HELPER_ID = " + repr(helper_identity) + "\n\n\n"
        "def _worker_followup_main_relation(root):\n"
        "    path = Path(root) / '" + REGISTRATION_HELPER + "'\n"
        "    before = path.lstat()\n"
        "    state = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,\n"
        "                           value.st_size, value.st_uid, value.st_gid,\n"
        "                           value.st_mtime_ns, value.st_ctime_ns)\n"
        "    raw = path.read_bytes()\n"
        "    if (path.resolve(strict=True) != path or not path.is_file()\n"
        "            or before.st_nlink != 1 or state(path.lstat()) != state(before)\n"
        "            or {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}\n"
        "            != _WORKER_FOLLOWUP_MAIN_HELPER_ID):\n"
        "        raise ValueError('Worker main successor migration helper identity differs')\n"
        "    module = types.ModuleType('_trnm_worker_followup_main_migration_v1')\n"
        "    module.__file__ = str(path)\n"
        "    exec(compile(raw, str(path), 'exec', dont_inherit=True), module.__dict__)\n"
        "    return module\n\n\n"
    )
    marker = "def migration_inventory(root=ROOT):"
    need(text.count(marker) == 1, "genuine predecessor migration entry differs")
    changed = text.replace(old_call, new_call).replace(marker, loader + marker).encode()
    need(changed.decode().replace(loader, "").replace(new_call, old_call) == text,
         "complete unchanged predecessor checker inverse failed")
    return changed



def epoch_consumer_body(name, row):
    """Derive only fixed epoch fields from the reviewed complete source preimage."""
    need(name in EPOCH_CONSUMER_PREIMAGES and type(row) is dict
         and set(row) == {"kind", "preimage_utf8", "preimage_identity", "preimage_git_blob"},
         "complete reviewed epoch-consumer transition required")
    expected = EPOCH_CONSUMER_PREIMAGES[name]
    need(type(row["preimage_utf8"]) is str and row["kind"] == expected["kind"],
         "reviewed epoch consumer kind differs")
    original = row["preimage_utf8"].encode("utf-8")
    need(identity(original) == expected["identity"] == row["preimage_identity"]
         and object_id("blob", original) == expected["git_blob"] == row["preimage_git_blob"],
         "complete reviewed epoch-consumer preimage differs")
    need(type(CONTRACT_IDENTITY) is dict and set(CONTRACT_IDENTITY) == {"bytes", "sha256"}
         and type(CONTRACT_IDENTITY["bytes"]) is int and CONTRACT_IDENTITY["bytes"] > 0
         and type(CONTRACT_IDENTITY["sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", CONTRACT_IDENTITY["sha256"])
         and CONTRACT_IDENTITY["sha256"] != "0" * 64 and FINAL_ANCHORS_FROZEN is True,
         "UNFROZEN epoch fields cannot admit current consumer sources")
    if row["kind"] == "EXACT_PYTHON_EPOCH_FIELDS":
        pairs = [
            (b"FROZEN = False\n", b"FROZEN = True\n"),
            (("SOURCE_EPOCH = " + repr({"bytes": 0, "sha256": "0" * 64}) + "\n").encode(),
             ("SOURCE_EPOCH = " + repr(CONTRACT_IDENTITY) + "\n").encode()),
        ]
    elif row["kind"] == "EXACT_RUST_EPOCH_FIELDS":
        pairs = [
            (b"    const SOURCE_EPOCH_BYTES: usize = 0;\n",
             ("    const SOURCE_EPOCH_BYTES: usize = " + str(CONTRACT_IDENTITY["bytes"]) + ";\n").encode()),
            (('    const SOURCE_EPOCH_SHA256: &str =\n        "' + "0" * 64 + '";\n').encode(),
             ('    const SOURCE_EPOCH_SHA256: &str =\n        "' + CONTRACT_IDENTITY["sha256"] + '";\n').encode()),
            (b"    const SOURCE_EPOCH_FROZEN: bool = false;\n",
             b"    const SOURCE_EPOCH_FROZEN: bool = true;\n"),
        ]
    elif row["kind"] == "EXACT_JSON_MAIN_EPOCH_FIELD":
        before = exact_json(original)
        need(type(before) is dict and encoded(before.get("main_epoch")) == encoded({"bytes": 0, "sha256": "UNFROZEN"}),
             "fixed complete K main epoch preimage required")
        after = copy.deepcopy(before)
        after["main_epoch"] = dict(CONTRACT_IDENTITY)
        result = encoded(after)
        inverse = exact_json(result)
        inverse["main_epoch"] = before["main_epoch"]
        need(encoded(inverse) == original, "complete K JSON epoch inverse differs")
        return result
    elif row["kind"] == "EXACT_RUST_MAIN_EPOCH_FIELDS":
        pairs = [
            (b"    const MAIN_EPOCH_BYTES: usize = 0;\n",
             ("    const MAIN_EPOCH_BYTES: usize = " + str(CONTRACT_IDENTITY["bytes"]) + ";\n").encode()),
            (b'    const MAIN_EPOCH_SHA256: &str = "UNFROZEN";\n',
             ('    const MAIN_EPOCH_SHA256: &str =\n        "' + CONTRACT_IDENTITY["sha256"] + '";\n').encode()),
        ]
    else:
        need(False, "unknown epoch-consumer language")
    result = original
    for before, after in pairs:
        need(result.count(before) == 1 and after not in result,
             "exactly one reviewed epoch field must change")
        result = result.replace(before, after, 1)
    inverse = result
    for before, after in reversed(pairs):
        need(inverse.count(after) == 1, "epoch field inverse is ambiguous")
        inverse = inverse.replace(after, before, 1)
    need(inverse == original, "complete epoch-consumer preimage inverse failed")
    return result


def validate_structure(value):
    fields = {"schema", "predecessor", "main", "source_merge", "historical_roots", "branch_anchors",
              "legacy_history", "legacy_transition", "source_rules", "evidence_pin_changes",
              "own_paths", "generated_paths", "downstream_paths", "final_anchors_frozen",
              "scope", "epoch_consumer_transitions", "task_directory", "task_lock", "task_directory_host_successor"}
    need(type(value) is dict and set(value) == fields,
         "complete finite main successor contract required")
    need(value["schema"] == SCHEMA
         and encoded(value["predecessor"]) == encoded(PREDECESSOR)
         and encoded(value["main"]) == encoded(MAIN)
         and encoded(value["source_merge"]) == encoded(MERGE_ANCHOR)
         and encoded(value["historical_roots"]) == encoded(HISTORICAL_ROOTS)
         and encoded(value["branch_anchors"]) == encoded(ANCHORS)
         and encoded(value["legacy_history"]) == encoded(LEGACY_HISTORY)
         and encoded(value["legacy_transition"]) == encoded(LEGACY_TRANSITION),
         "literal actual historical source domains differ")
    task_directory_body(value["task_directory"])
    task_directory_host_successor(value["task_directory_host_successor"])
    need(encoded(value["task_lock"]) == encoded(TASK_LOCK), "fixed TaskLock relationship differs")
    need(type(value["final_anchors_frozen"]) is bool
         and value["final_anchors_frozen"] is FINAL_ANCHORS_FROZEN
         and encoded(value["scope"]) == encoded(SCOPE),
         "main successor freeze state or qualified scope differs")
    for label, wanted in (("own_paths", OWN), ("generated_paths", OUTPUT_NAMES),
                          ("downstream_paths", DOWNSTREAM_NAMES)):
        need(type(value[label]) is list and value[label] == sorted(wanted),
             "complete exact " + label + " differs")
    need(not set(SOURCE_NAMES).intersection(OWN)
         and not set((*SOURCE_NAMES, *OWN)).intersection((*OUTPUT_NAMES, *DOWNSTREAM_NAMES))
         and len(set(SOURCE_NAMES)) == 255 and len(set(OWN)) == OWN_SOURCE_COUNT
         and len(set(SOURCE_NAMES) | set(TASK_DIRECTORY_SOURCE_NAMES) | set(OWN) | set(ADDITIONAL_SOURCE_NAMES)) == CURRENT_SOURCE_COUNT
         and not set(TASK_DIRECTORY_SOURCE_NAMES).intersection((*OUTPUT_NAMES, *DOWNSTREAM_NAMES)),
         "complete original255/K109/currentOWN source denominator or acyclic boundary differs")
    rules = value["source_rules"]
    need(type(rules) is dict and set(rules) == set(SOURCE_NAMES),
         "all genuine predecessor source rules required")
    for name, row in rules.items():
        relative(name)
        need(type(row) is dict and set(row) == {"kind", "predecessor", "current"},
             "complete finite source rule required")
        pin_shape(row["predecessor"])
        kind = ("EXACT_MAIN_EVIDENCE_AND_TASK_DIRECTORY_REGISTRY_PIN" if name == CORPUS else
                "EXACT_TASK_DIRECTORY_FOUNDATION_APPEND" if name == REGISTRY else
                "EXACT_TASK_DIRECTORY_AND_ARM_MAIN_LOADER_SELECTION" if name == BUILD else
                "EXACT_TASK_DIRECTORY_COMMITTED_OWNER" if name in CALLERS else
                "VERSIONED_MAIN_REGISTRATION_CHECKER" if name == CHECKER else
                "UNCHANGED_GENUINE_PREDECESSOR")
        need(row["kind"] == kind, "unknown successor source transition: " + name)
        if name == CHECKER:
            need(row["current"] is None, "checker identity must be derived without a source cycle")
        else:
            pin_shape(row["current"])
            need(row["current"]["mode"] == row["predecessor"]["mode"]
                 and row["current"]["git_mode"] == row["predecessor"]["git_mode"],
                 "inherited source mode cannot change")
            if kind == "UNCHANGED_GENUINE_PREDECESSOR":
                need(encoded(row["current"]) == encoded(row["predecessor"]),
                     "unreviewed predecessor source change: " + name)
    for field, wanted in (("predecessor", CORPUS_BEFORE), ("current", CORPUS_CURRENT)):
        need({k: rules[CORPUS][field][k] for k in ("bytes", "sha256")} == wanted,
             "fixed complete corpus identity differs")
    need(rules[CORPUS]["current"]["git_blob"] == CORPUS_CURRENT_BLOB,
         "actual successor corpus blob differs")
    changes = value["evidence_pin_changes"]
    need(type(changes) is dict and len(changes) == 208
         and not set(changes).intersection((*SOURCE_NAMES, *TASK_DIRECTORY_SOURCE_NAMES, *OWN, *ADDITIONAL_SOURCE_NAMES, *OUTPUT_NAMES)),
         "exact Git evidence relationship must remain outside native source/output bodies")
    for name, row in changes.items():
        relative(name)
        need(type(row) is dict and set(row) == {
            "before", "after", "predecessor_entry", "main_entry"},
            "complete evidence row required")
        for key in ("before", "after"):
            need(type(row[key]) is str and re.fullmatch(r"[0-9a-f]{40}", row[key]),
                 "literal evidence Git identity required")
        need(row["before"] != row["after"], "unchanged evidence is not a transition")
        for label, key in (("predecessor_entry", "before"), ("main_entry", "after")):
            entry = row[label]
            need(type(entry) is dict and set(entry) == {"git_mode", "git_blob"}
                 and entry["git_mode"] in ("100644", "100755")
                 and entry["git_blob"] == row[key], "complete evidence Git entry differs")
    transitions = value["epoch_consumer_transitions"]
    need(type(transitions) is dict and set(transitions) == set(EPOCH_CONSUMER_PREIMAGES)
         and set(transitions).issubset(OWN),
         "complete reviewed epoch-consumer transitions required")
    for name, row in transitions.items():
        epoch_consumer_body(name, row)
    return value


def validate_manifest(raw):
    need(identity(raw) == CONTRACT_IDENTITY, "frozen main successor source bytes differ")
    value = exact_json(raw)
    need(encoded(value) == raw, "canonical finite main successor contract required")
    return validate_structure(value)


def exact_tree_entries(root, head, names):
    rows = {}
    raw = git(root, "ls-tree", "-r", "-z", head, "--", *sorted(names))
    for item in raw.split(b"\0"):
        if not item:
            continue
        front, name = item.split(b"\t", 1)
        mode, kind, oid = front.decode().split()
        name = name.decode()
        relative(name)
        need(name in names and name not in rows and kind == "blob"
             and mode in ("100644", "100755")
             and re.fullmatch(r"[0-9a-f]{40}", oid), "exact genuine tree entry required")
        rows[name] = {"git_mode": mode, "git_blob": oid}
    need(set(rows) == set(names), "complete finite genuine Git evidence roster required")
    return rows


def predecessor_bodies(root, value):
    historical_commit(root, PREDECESSOR)
    historical_commit(root, MAIN)
    historical_commit(root, MERGE_ANCHOR)
    merge_raw = git(root, "cat-file", "commit", MERGE_ANCHOR["commit"])
    parents = [line[7:].decode() for line in merge_raw.split(b"\n\n", 1)[0].splitlines()
               if line.startswith(b"parent ")]
    need(parents == [PREDECESSOR["commit"], MAIN["commit"]],
         "actual ordinary source-only merge parents differ")
    result = {name: blob(root, PREDECESSOR["commit"], name, row["predecessor"])
              for name, row in value["source_rules"].items()}
    need(identity(result[OLD_HISTORY]) == LEGACY_HISTORY["identity"]
         and identity(result[OLD_TRANSITION]) == LEGACY_TRANSITION["identity"],
         "original combined history or transition changed")
    legacy = exact_json(result[OLD_TRANSITION])
    need(encoded(legacy) == result[OLD_TRANSITION]
         and legacy["source_rules"][CORPUS]["kind"] == "EXACT_REGISTRY_BLOB_PIN"
         and legacy["final_anchors_frozen"] is True,
         "the exact original source rule must remain unchanged")
    for name, row in value["source_rules"].items():
        expected = MAIN_CORPUS_PIN if name == CORPUS else row["predecessor"]
        need(blob(root, MERGE_ANCHOR["commit"], name, expected) is not None,
             "genuine source-only merge changed another frozen source: " + name)
    changes = value["evidence_pin_changes"]
    for anchor, field in ((PREDECESSOR, "predecessor_entry"), (MAIN, "main_entry")):
        actual = exact_tree_entries(root, anchor["commit"], set(changes))
        need(encoded(actual) == encoded({n: r[field] for n, r in changes.items()}),
             "evidence pins differ from the genuine historical tree")
    return result


def selected_bodies(value, bodies, task_directory, task_lock_original):
    relationship = task_directory_body(value["task_directory"])
    need(type(task_directory) is dict and set(task_directory) == set(TASK_DIRECTORY_SOURCE_NAMES),
         "complete actual K109 body map required")
    for name, raw in task_directory.items():
        row = relationship["sources"][name]
        need(type(raw) is bytes and identity(raw) == {k: row[k] for k in ("bytes", "sha256")}
             and object_id("blob", raw) == row["git_blob"],
             "actual K source body differs from immutable ancestor: " + name)
    expected = dict(bodies)
    expected.update(task_directory)
    expected[TASK_DIRECTORY_HOST_SUCCESSOR["source_name"]] = task_directory_host_body(
        task_directory[TASK_DIRECTORY_HOST_SUCCESSOR["source_name"]], value["task_directory_host_successor"])
    expected[TASK_LOCK["owner"]] = task_lock_body(task_lock_original, value["task_lock"])
    expected[REGISTRY] = registry_body(bodies[REGISTRY])
    main_corpus = corpus_body(bodies[CORPUS], value["evidence_pin_changes"])
    expected[CORPUS] = registered_corpus_body(main_corpus, bodies[REGISTRY], expected[REGISTRY])
    expected[BUILD] = additional_selector_body(build_body(task_directory[BUILD]))
    helper = registration_helper_source(identity(LOADED))
    expected[REGISTRATION_HELPER] = helper
    expected[CHECKER] = registration_checker_source(bodies[CHECKER], identity(helper))
    expected.update({name: epoch_consumer_body(name, row)
                     for name, row in value["epoch_consumer_transitions"].items()})
    for name, row in value["source_rules"].items():
        raw = expected[name]
        if row["current"] is not None:
            need(identity(raw) == {k: row["current"][k] for k in ("bytes", "sha256")}
                 and object_id("blob", raw) == row["current"]["git_blob"],
                 "complete derived successor source differs: " + name)
    return expected


def current_sources(root, value, bodies, held):
    k_sources = task_directory_bodies(root, value)
    task_directory_host_objects(root, value, k_sources)
    expected = selected_bodies(value, bodies, k_sources, task_lock_source(root, value))
    names = sorted(set(SOURCE_NAMES) | set(TASK_DIRECTORY_SOURCE_NAMES) | set(OWN) | set(ADDITIONAL_SOURCE_NAMES))
    need(len(names) == CURRENT_SOURCE_COUNT, "full fixed current source denominator differs")
    for name in names:
        raw = held.take(name)
        if name in expected:
            need(raw == expected[name], "current bytes exceed the finite successor relation: " + name)
        rule = value["source_rules"].get(name)
        wanted = (rule["predecessor"]["mode"] if rule else
                  TASK_DIRECTORY["sources"][name]["mode"] if name in TASK_DIRECTORY["sources"]
                  else TASK_LOCK["predecessor"]["mode"] if name == TASK_LOCK["owner"] else 0o644)
        need(held.rows[name][1]["mode"] == wanted,
             "complete exact successor source mode differs: " + name)
    need(held.rows[MODULE][0] == LOADED, "actual loaded main source reader changed")
    return held.portable()


def validate_registration(root=ROOT, extra=None):
    root = canonical(root)
    need(root == ROOT and Path(__file__).resolve() == root / MODULE,
         "registration source reader must execute at its actual path")
    with Capture(root) as held:
        value = validate_manifest(held.take(CONTRACT))
        require_frozen(value)
        bodies = predecessor_bodies(root, value)
        current = current_sources(root, value, bodies, held)
        expected_registry = registry_body(bodies[REGISTRY])
        need(held.take(REGISTRY) == expected_registry,
             "the exact new task-directory registration differs")
        if extra is not None:
            need(encoded(extra) == encoded(exact_json(expected_registry)),
                 "caller supplied a different HIA registry")
        held.check()
        return {"schema": "trnm.worker-followup-main-registration-check.v1",
                "relation": CONTRACT_IDENTITY, "sources": current,
                "registry_identity": identity(expected_registry),
                "predecessor": PREDECESSOR, "main": MAIN,
                "task_directory_source_anchor": TASK_DIRECTORY_HOST_SUCCESSOR["source_anchor"],
                "task_directory_integration_source_anchor": TASK_DIRECTORY["anchor"],
                "original_255_rules_unchanged": True,
                "exact_main_evidence_pin_count": 208,
                "exact_new_native_foundation_count": 1,
                "exact_additional_registry_blob_pin_count": 1,
                "genuine_predecessor_reader_executed": False,
                "committed_source_verified": False,
                "file_projection_performed": False,
                "scope": copy.deepcopy(SCOPE)}


def legacy_record_binding(record, root, expected_sources):
    need(type(record) is dict and set(record) == {"view", "actual_source_contract_observation"},
         "complete genuine predecessor source record required")
    view, actual = record["view"], record["actual_source_contract_observation"]
    need(type(view) is dict and set(view) == {
        "schema", "source_contract", "historical_root", "file_projection_performed"}
         and view["schema"] == LEGACY_VIEW_SCHEMA and view["file_projection_performed"] is False
         and type(actual) is dict and actual["schema"] == LEGACY_CHECK_SCHEMA
         and actual["root"] == str(root) and actual["expected_head"] == PREDECESSOR["commit"]
         and actual["source_tree"] == PREDECESSOR["tree"]
         and actual["committed_source_verified"] is True
         and actual["all_four_source_ancestors_verified"] is True
         and actual["file_projection_performed"] is False
         and encoded(actual["transition_identity"]) == encoded(LEGACY_TRANSITION["identity"])
         and identity(encoded(actual["transition"])) == LEGACY_TRANSITION["identity"]
         and encoded(actual["current_sources"]) == encoded(expected_sources),
         "the original reader returned a different genuine predecessor domain")
    stable = legacy_contract_binding(actual)
    need(encoded(stable) == encoded(view["source_contract"]),
         "original full observation differs from its original stable source binding")
    result = copy.deepcopy(record)
    result["actual_source_contract_observation"] = stable
    return result


def historical_predecessor(roots, expected_sources):
    root = roots["predecessor"]
    with tempfile.TemporaryDirectory(prefix="trnm-main-predecessor-pycache-") as pycache:
        cache = Path(pycache)
        observed = cache.lstat()
        need(cache.resolve(strict=True) == cache and stat.S_ISDIR(observed.st_mode)
             and stat.S_IMODE(observed.st_mode) == 0o700 and observed.st_uid == os.getuid()
             and not list(cache.iterdir()), "fresh owned predecessor interpreter cache required")
        argv = [sys.executable, "-I", "-B", "-S", "-X", "pycache_prefix=" + pycache,
                "-c", PREDECESSOR_PROGRAM, str(root), PREDECESSOR["commit"],
                *(str(roots[k]) for k in HISTORICAL_ORDER),
                *(str(roots[k]) for k in ORIGINAL_ROLE_ORDER)]
        result = subprocess.run(argv, cwd=root, env=environment(), capture_output=True, timeout=600)
        need(not list(cache.iterdir()), "historical predecessor wrote Python bytecode")
    need(not os.path.lexists(pycache), "predecessor interpreter cache was not removed")
    need(result.returncode == 0 and not result.stderr and len(result.stdout) <= MAX_BYTES,
         "actual original predecessor source reader refused: "
         + result.stderr.decode(errors="replace")[:4096])
    record = exact_json(result.stdout)
    need(encoded(record) == result.stdout, "canonical complete original observation required")
    legacy_record_binding(record, root, expected_sources)
    receipt = {"argv": argv, "cwd": str(root), "returncode": 0,
               "stdout": identity(result.stdout), "stderr": identity(result.stderr),
               "native_execution_repeated": False,
               "isolated_bytecode_cache": {"created_fresh": True, "empty_before": True,
                   "empty_after": True, "removed_after": True}}
    return record, receipt


def predecessor_execution_binding(receipt, record, root, expected_sources):
    fields = {"argv", "cwd", "returncode", "stdout", "stderr",
              "native_execution_repeated", "isolated_bytecode_cache"}
    need(type(receipt) is dict and set(receipt) == fields
         and type(receipt["returncode"]) is int and receipt["returncode"] == 0
         and receipt["cwd"] == str(root) and receipt["native_execution_repeated"] is False,
         "complete actual predecessor execution receipt required")
    cache = receipt["isolated_bytecode_cache"]
    need(type(cache) is dict and set(cache) == {
        "created_fresh", "empty_before", "empty_after", "removed_after"}
         and all(v is True for v in cache.values()), "actual owned cache lifecycle required")
    argv = receipt["argv"]
    need(type(argv) is list and len(argv) == 19 and all(type(v) is str for v in argv)
         and argv[1:5] == ["-I", "-B", "-S", "-X"] and argv[6] == "-c"
         and argv[7] == PREDECESSOR_PROGRAM and argv[8] == str(root)
         and argv[9] == PREDECESSOR["commit"]
         and argv[5].startswith("pycache_prefix="),
         "exact original predecessor process and arguments required")
    path = Path(argv[5][len("pycache_prefix="):])
    need(path.is_absolute() and re.fullmatch(
        r"trnm-main-predecessor-pycache-[a-z0-9_]{8}", path.name),
         "single owned predecessor cache locator required")
    need(encoded(receipt["stdout"]) == encoded(identity(encoded(record)))
         and encoded(receipt["stderr"]) == encoded(identity(b"")),
         "complete actual stream identities differ from the retained observation")
    stable = legacy_record_binding(record, root, expected_sources)
    result = copy.deepcopy(receipt)
    result["argv"][5] = "pycache_prefix=<fresh-owned-empty-cache>"
    # The only stream transformation is the exact canonical re-encoding of the
    # already validated record after its two original cache arguments normalize.
    result["stdout"] = identity(encoded(stable))
    return result


class IndexCapture:
    """Hold the actual named Git index, including its full physical identity."""

    @staticmethod
    def named_path(root):
        # --path-format=absolute resolves an index symlink before we can reject it.
        raw = git(root, "rev-parse", "--git-path", "index")
        path = Path(raw.decode().strip())
        if not path.is_absolute():
            path = root / path
        need(path.is_absolute() and path.resolve(strict=True) == path,
             "actual canonical named Git index required")
        return path

    def __init__(self, root):
        self.root = canonical(root)
        self.path = self.named_path(self.root)
        before = self.path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= MAX_BYTES, "complete ordinary Git index required")
        self.fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            need(state(os.fstat(self.fd)) == state(before), "Git index changed before open")
            self.raw = Capture._bytes(self.fd, before.st_size)
            self.observed = list(state(before))
            self.stage = git(root, "ls-files", "--stage", "-z")
            self.flags = git(root, "ls-files", "-v", "-z")
            self.check()
        except BaseException:
            os.close(self.fd)
            raise

    def __enter__(self):
        return self

    def __exit__(self, kind, value, trace):
        try:
            if kind is None:
                self.check()
        finally:
            os.close(self.fd)

    def check(self):
        need(self.named_path(self.root) == self.path
             and self.path.resolve(strict=True) == self.path
             and list(state(self.path.lstat())) == self.observed
             and list(state(os.fstat(self.fd))) == self.observed
             and Capture._bytes(self.fd, len(self.raw)) == self.raw
             and git(self.root, "ls-files", "--stage", "-z") == self.stage
             and git(self.root, "ls-files", "-v", "-z") == self.flags,
             "complete named Git index, logical stages or flags changed")

    def snapshot(self):
        return {"path": str(self.path), "identity": identity(self.raw),
                "physical": self.observed, "stage": identity(self.stage),
                "flags": identity(self.flags)}


def contract(root, head, baseline_root, source_parent_root, incoming_root,
             publication_parent_root, subreaper_root, *, bounded_root, arm_child_root,
             subreaper_parent_root, node_parent_root, predecessor_root):
    roots = independent_roots(root, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, bounded_root=bounded_root,
        arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root,
        node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    root = roots["current"]
    need(root == ROOT and Path(__file__).resolve() == root / MODULE,
         "current main successor reader must execute at its actual current path")
    observed_tree = commit(root, head, clean=True)
    for role, anchor in {**HISTORICAL_ROOTS, **ANCHORS, "predecessor": PREDECESSOR}.items():
        commit(roots[role], anchor["commit"], anchor["tree"], clean=True)
    with Capture(root) as held, Capture(roots["predecessor"]) as predecessor_held, \
            IndexCapture(root) as current_index, IndexCapture(roots["predecessor"]) as predecessor_index:
        value = validate_manifest(held.take(CONTRACT))
        require_frozen(value)
        bodies = predecessor_bodies(root, value)
        for anchor in (*ANCHORS.values(), PREDECESSOR, MAIN, MERGE_ANCHOR,
                       TASK_DIRECTORY["anchor"], TASK_DIRECTORY["integration_merge"],
                       TASK_DIRECTORY_HOST_SUCCESSOR["source_anchor"], TASK_DIRECTORY_HOST_SUCCESSOR["integration_anchor"]):
            git(root, "merge-base", "--is-ancestor", anchor["commit"], head)
        for name, row in value["source_rules"].items():
            need(predecessor_held.take(name) == bodies[name]
                 and predecessor_held.rows[name][1]["mode"] == row["predecessor"]["mode"],
                 "complete genuine predecessor physical source differs: " + name)
        committed_files(roots["predecessor"], PREDECESSOR["commit"], predecessor_held)
        expected_sources = predecessor_held.portable()
        prior, execution = historical_predecessor(roots, expected_sources)
        stable_prior = legacy_record_binding(prior, roots["predecessor"], expected_sources)
        current = current_sources(root, value, bodies, held)
        registration = validate_registration(root)
        need(encoded(registration["sources"]) == encoded(current),
             "registration/current complete source roster differs")
        committed_files(root, head, held)
        actual_evidence = exact_tree_entries(root, head, set(value["evidence_pin_changes"]))
        need(encoded(actual_evidence) == encoded({n: r["main_entry"]
                for n, r in value["evidence_pin_changes"].items()}),
             "current evidence is not the exact actual main evidence cohort")
        after, after_execution = historical_predecessor(roots, expected_sources)
        need(encoded(legacy_record_binding(after, roots["predecessor"], expected_sources))
             == encoded(stable_prior), "complete original predecessor source interval changed")
        held.check()
        predecessor_held.check()
        for role, anchor in {**HISTORICAL_ROOTS, **ANCHORS, "predecessor": PREDECESSOR}.items():
            commit(roots[role], anchor["commit"], anchor["tree"], clean=True)
        need(commit(root, head, clean=True) == observed_tree,
             "current genuine main successor HEAD or clean state changed")
        current_index.check()
        predecessor_index.check()
        legacy = stable_prior["view"]["source_contract"]
        return {"schema": CHECK_SCHEMA, "root": str(root), "expected_head": head,
                "source_tree": observed_tree, "roots": {k: str(v) for k, v in roots.items()},
                "transition": value, "transition_identity": CONTRACT_IDENTITY,
                "current_sources": current, "current_source_states": held.snapshot(),
                "predecessor_sources": expected_sources,
                "predecessor_source_states": predecessor_held.snapshot(),
                "predecessor_git_index": predecessor_index.snapshot(),
                "genuine_predecessor_source_contract": legacy,
                "genuine_predecessor_observations": [prior, after],
                "genuine_D_source_contract": copy.deepcopy(legacy["genuine_D_source_contract"]),
                "branch_source_states": copy.deepcopy(legacy["branch_source_states"]),
                "historical_executions": [execution, after_execution],
                "registration": registration, "committed_source_verified": True,
                "all_four_source_ancestors_verified": True,
                "genuine_predecessor_verified": True, "actual_main_ancestor_verified": True,
                "genuine_task_directory_ancestor_verified": True,
                "task_directory_source_anchor": TASK_DIRECTORY_HOST_SUCCESSOR["source_anchor"],
                "task_directory_integration_source_anchor": TASK_DIRECTORY["anchor"],
                "exact_main_evidence_pin_count": 208,
                "file_projection_performed": False, "scope": copy.deepcopy(SCOPE)}


def contract_binding(value):
    need(type(value) is dict and type(value.get("genuine_predecessor_observations")) is list
         and type(value.get("historical_executions")) is list
         and len(value["genuine_predecessor_observations"]) == len(value["historical_executions"]) == 2,
         "both complete genuine predecessor records and process receipts required")
    result = copy.deepcopy(value)
    root = Path(value["roots"]["predecessor"])
    expected = value["predecessor_sources"]
    bindings = []
    for i, (record, receipt) in enumerate(zip(value["genuine_predecessor_observations"],
                                              value["historical_executions"])):
        bindings.append(legacy_record_binding(record, root, expected))
        result["historical_executions"][i] = predecessor_execution_binding(
            receipt, record, root, expected)
    need(encoded(bindings[0]) == encoded(bindings[1])
         and encoded(bindings[0]["view"]["source_contract"])
         == encoded(value["genuine_predecessor_source_contract"]),
         "full predecessor stable source interval or retained binding differs")
    result["genuine_predecessor_observations"] = bindings
    return result


def prepare_record(*args, **kwargs):
    actual = contract(*args, **kwargs)
    view = {"schema": VIEW_SCHEMA, "source_contract": contract_binding(actual),
            "historical_root": actual["roots"]["baseline"], "file_projection_performed": False}
    return {"view": view, "actual_source_contract_observation": actual}


def prepare_view(*args, **kwargs):
    return prepare_record(*args, **kwargs)["view"]


def verify_record(*args, record, **kwargs):
    need(type(record) is dict and set(record) == {"view", "actual_source_contract_observation"},
         "complete actual main successor observation required")
    view = record["view"]
    need(type(view) is dict and set(view) == {
        "schema", "source_contract", "historical_root", "file_projection_performed"}
         and view["schema"] == VIEW_SCHEMA and view["file_projection_performed"] is False,
         "complete original main successor source view required")
    need(encoded(contract_binding(record["actual_source_contract_observation"]))
         == encoded(view["source_contract"]), "full actual observation/stable binding differs")
    fresh = prepare_record(*args, **kwargs)
    need(encoded(fresh["view"]) == encoded(view), "complete main successor source interval changed")
    return fresh


def verify_view(*args, view, **kwargs):
    fresh = prepare_view(*args, **kwargs)
    need(encoded(fresh) == encoded(view), "complete typed main successor source view changed")
    return fresh


def source_names(root):
    root = canonical(root)
    with Capture(root) as held:
        validate_manifest(held.take(CONTRACT))
    return tuple(sorted(set(SOURCE_NAMES) | set(TASK_DIRECTORY_SOURCE_NAMES) | set(OWN) | set(ADDITIONAL_SOURCE_NAMES)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--head", required=True)
    for name in ("baseline-root", "source-parent-root", "incoming-root", "publication-parent-root",
                 "subreaper-root", "bounded-root", "arm-child-root", "subreaper-parent-root",
                 "node-parent-root", "predecessor-root"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    value = contract(a.root, a.head, a.baseline_root, a.source_parent_root, a.incoming_root,
                     a.publication_parent_root, a.subreaper_root, bounded_root=a.bounded_root,
                     arm_child_root=a.arm_child_root, subreaper_parent_root=a.subreaper_parent_root,
                     node_parent_root=a.node_parent_root, predecessor_root=a.predecessor_root)
    sys.stdout.buffer.write(encoded(value))


def task_directory_body(value):
    need(type(value) is dict and encoded(value) == encoded(TASK_DIRECTORY),
         "literal genuine K source/ancestor relationship differs")
    for label in ("anchor", "merge_base", "execution_parent", "integration_merge"):
        anchor = value[label]
        need(type(anchor) is dict and set(anchor) == {"commit", "tree"}
             and all(type(v) is str and re.fullmatch(r"[0-9a-f]{40}", v)
                     for v in anchor.values()), "complete true K anchor required")
    need(type(value["sources"]) is dict
         and tuple(sorted(value["sources"])) == TASK_DIRECTORY_SOURCE_NAMES
         and len(value["sources"]) == 109, "complete original K109 source domain required")
    for name, row in value["sources"].items():
        relative(name)
        pin_shape(row)
    need(type(value["changed_sources"]) is list
         and len(value["changed_sources"]) == len(set(value["changed_sources"])) == 45
         and type(value["retained_support"]) is list
         and len(value["retained_support"]) == len(set(value["retained_support"])) == 8
         and type(value["generated_paths"]) is list
         and len(value["generated_paths"]) == len(set(value["generated_paths"])) == 10,
         "complete finite K source/output and retained-support domain required")
    return value

def task_directory_bodies(root, value):
    """Read genuine K objects without executing its whole-tree reader in current."""
    relationship = task_directory_body(value["task_directory"])
    for label in ("anchor", "merge_base", "execution_parent", "integration_merge"):
        historical_commit(root, relationship[label])
    k = relationship["anchor"]["commit"]
    base = relationship["merge_base"]["commit"]
    integration = relationship["integration_merge"]["commit"]
    need(git(root, "merge-base", PREDECESSOR["commit"], k).decode().strip() == base,
         "genuine K and predecessor merge-base differs")
    raw = git(root, "cat-file", "commit", integration)
    parents = [line[7:].decode() for line in raw.split(b"\n\n", 1)[0].splitlines()
               if line.startswith(b"parent ")]
    need(parents == [MERGE_ANCHOR["commit"], k],
         "actual ordinary main/K source-only parents differ")
    git(root, "merge-base", "--is-ancestor", relationship["execution_parent"]["commit"], k)
    names = git(root, "diff", "--name-only", "--no-renames", "-z", base, k)
    changed = names.decode().rstrip("\0").split("\0")
    need(len(changed) == len(set(changed)) == 55
         and set(changed) == set(relationship["changed_sources"]) | set(relationship["generated_paths"]),
         "complete actual K45 source/K10 historical publication delta differs")
    result = {name: blob(root, k, name, row)
              for name, row in relationship["sources"].items()}
    for name, source in result.items():
        row = relationship["sources"][name]
        need(blob(root, integration, name, row) == source,
             "source-only K integration changed a genuine complete source: " + name)
        if name in CALLERS:
            prior = value["source_rules"][name]["predecessor"]
            need(blob(root, base, name, prior) == blob(root, PREDECESSOR["commit"], name, prior),
                 "K owner base is not the exact genuine predecessor owner")
        elif name in value["source_rules"]:
            prior = value["source_rules"][name]["predecessor"]
            need(encoded(row) == encoded(prior)
                 and blob(root, PREDECESSOR["commit"], name, prior) == source,
                 "shared K/predecessor source differs outside the three owners: " + name)
        elif name in relationship["retained_support"]:
            need(blob(root, PREDECESSOR["commit"], name, row) == source,
                 "existing K support source differs from genuine predecessor")
        else:
            need(name in relationship["changed_sources"]
                 and not git(root, "ls-tree", "-z", PREDECESSOR["commit"], "--", name),
                 "K-added source was already present in genuine predecessor")
    return result

def additional_selector_body(original):
    """Apply only the reviewed current K and x64 loader selector replacements."""
    need(type(original) is bytes, "complete actual build source required")
    changed = original
    for before, after in ADDITIONAL_SELECTOR_EDITS:
        need(changed.count(before) == 1 and after not in changed,
             "one complete reviewed loader selector preimage required")
        changed = changed.replace(before, after, 1)
    inverse = changed
    for before, after in reversed(ADDITIONAL_SELECTOR_EDITS):
        need(inverse.count(after) == 1, "loader selector inverse is ambiguous")
        inverse = inverse.replace(after, before, 1)
    need(inverse == original, "complete additional loader selector inverse failed")
    return changed

def registered_corpus_body(main_corpus, original_registry, current_registry):
    need(identity(main_corpus) == CORPUS_AFTER
         and object_id("blob", main_corpus) == CORPUS_AFTER_BLOB
         and identity(original_registry) == REGISTRY_BEFORE
         and identity(current_registry) == REGISTRY_AFTER,
         "complete true main corpus and finite registry bodies required")
    value = exact_json(main_corpus)
    prior, current = object_id("blob", original_registry), object_id("blob", current_registry)
    need(type(value) is dict and type(value.get("pinned_blobs")) is dict
         and len(value["pinned_blobs"]) == 3878
         and value["pinned_blobs"].get(REGISTRY) == prior,
         "actual main registry pin or complete corpus scope differs")
    prefix = (json.dumps(REGISTRY) + ": ").encode()
    before, after = prefix + json.dumps(prior).encode(), prefix + json.dumps(current).encode()
    need(main_corpus.count(before) == 1 and after not in main_corpus,
         "unique path-qualified registry pin required")
    changed = main_corpus.replace(before, after, 1)
    expected = copy.deepcopy(value)
    expected["pinned_blobs"][REGISTRY] = current
    need(encoded(exact_json(changed)) == encoded(expected)
         and identity(changed) == CORPUS_CURRENT
         and object_id("blob", changed) == CORPUS_CURRENT_BLOB
         and changed.count(after) == 1
         and changed.replace(after, before, 1) == main_corpus,
         "complete corpus single registry-pin inverse differs")
    return changed

def registry_edit(original):
    need(type(original) is bytes and identity(original) == REGISTRY_BEFORE,
         "complete fixed genuine predecessor registry bytes required")
    value = exact_json(original)
    need(type(value) is dict and type(value["native_foundations"]) is list,
         "complete original predecessor registry required")
    rows = value["native_foundations"]
    need(rows and all(row["id"] != TASK_DIRECTORY_FOUNDATION["id"] for row in rows)
         and not any(set(row["sources"]) & set(TASK_DIRECTORY_FOUNDATION["sources"]) for row in rows),
         "task-directory foundation is already registered or duplicated")
    text = original.decode("utf-8")
    decoder = json.JSONDecoder()
    def ws(i):
        while i < len(text) and text[i] in " \r\n\t":
            i += 1
        return i
    i = ws(0)
    need(text[i] == "{", "registry object required")
    i += 1
    array_start = None
    while True:
        i = ws(i)
        if text[i] == "}":
            break
        key, i = decoder.raw_decode(text, i)
        i = ws(i); need(text[i] == ":", "registry key delimiter")
        start = ws(i + 1)
        _, end = decoder.raw_decode(text, start)
        if key == "native_foundations":
            array_start = start
        i = ws(end)
        if text[i] == ",":
            i += 1
            continue
        need(text[i] == "}", "registry field delimiter")
    need(array_start is not None and text[array_start] == "[",
         "actual native foundation array required")
    i = ws(array_start + 1)
    last_end = None
    while text[i] != "]":
        _, last_end = decoder.raw_decode(text, i)
        i = ws(last_end)
        if text[i] == ",":
            i = ws(i + 1)
        else:
            need(text[i] == "]", "registry row delimiter")
    need(last_end is not None, "original foundation records required")
    addition = ",\n" + "\n".join("    " + line for line in
        json.dumps(TASK_DIRECTORY_FOUNDATION, sort_keys=True, indent=2, allow_nan=False).splitlines())
    return len(text[:last_end].encode("utf-8")), addition.encode("utf-8")

def registry_body(original):
    offset, addition = registry_edit(original)
    changed = original[:offset] + addition + original[offset:]
    value = exact_json(original)
    value["native_foundations"].append(copy.deepcopy(TASK_DIRECTORY_FOUNDATION))
    need(encoded(exact_json(changed)) == encoded(value)
         and changed[:offset] + changed[offset + len(addition):] == original,
         "full predecessor registry inverse failed")
    return changed

def task_lock_body(original, relationship):
    need(type(relationship) is dict and encoded(relationship) == encoded(TASK_LOCK),
         "complete literal TaskLock owner relationship required")
    before, after = relationship["predecessor"], relationship["current"]
    need(type(original) is bytes
         and identity(original) == {k: before[k] for k in ("bytes", "sha256")}
         and object_id("blob", original) == before["git_blob"],
         "complete genuine TaskLock owner preimage required")
    changed = original
    for edit in relationship["edits"]:
        need(type(edit) is dict and set(edit) == {"before", "after"}
             and all(type(v) is str and v for v in edit.values()),
             "one exact TaskLock owner edit required")
        old, new = edit["before"].encode(), edit["after"].encode()
        need(changed.count(old) == 1 and new not in changed,
             "TaskLock owner edit is absent or ambiguous")
        changed = changed.replace(old, new, 1)
    inverse = changed
    for edit in reversed(relationship["edits"]):
        old, new = edit["before"].encode(), edit["after"].encode()
        need(inverse.count(new) == 1, "TaskLock owner inverse is ambiguous")
        inverse = inverse.replace(new, old, 1)
    need(inverse == original and identity(changed) == {k: after[k] for k in ("bytes", "sha256")}
         and object_id("blob", changed) == after["git_blob"],
         "complete exact TaskLock owner postimage/inverse differs")
    return changed

def task_lock_source(root, value):
    relationship = value["task_lock"]
    need(encoded(relationship) == encoded(TASK_LOCK), "fixed TaskLock relationship required")
    historical_commit(root, relationship["anchor"])
    original = blob(root, relationship["anchor"]["commit"], relationship["owner"],
                    relationship["predecessor"])
    need(original == blob(root, PREDECESSOR["commit"], relationship["owner"],
                          relationship["predecessor"]),
         "TaskLock current selector must derive from the unchanged genuine predecessor")
    task_lock_body(original, relationship)
    return original

def task_directory_host_successor(value):
    need(type(value) is dict and encoded(value) == encoded(TASK_DIRECTORY_HOST_SUCCESSOR),
         "fixed genuine K host-predicate successor relation differs")
    need(type(value["changes"]) is dict and len(value["changes"]) == 5
         and set(value["changes"]) & set(TASK_DIRECTORY_SOURCE_NAMES) == {value["source_name"]},
         "exact one-source/four-historical-metadata K successor required")
    for name, row in value["changes"].items():
        relative(name)
        need(type(row) is dict and set(row) == {"before", "after"}, "complete K successor source row")
        pin_shape(row["before"]); pin_shape(row["after"])
        need(row["before"]["mode"] == row["after"]["mode"]
             and row["before"]["git_mode"] == row["after"]["git_mode"],
             "K host successor does not change any source or output mode")
    need(type(value["edit"]) is dict and set(value["edit"]) == {"before", "after"}
         and all(type(v) is str and v for v in value["edit"].values()),
         "one complete reviewed K host predicate span required")
    return value


def task_directory_host_body(original, value):
    value = task_directory_host_successor(value)
    row = value["changes"][value["source_name"]]
    need(type(original) is bytes and identity(original) == {k: row["before"][k] for k in ("bytes", "sha256")}
         and object_id("blob", original) == row["before"]["git_blob"],
         "complete genuine original K loader body required")
    before, after = (value["edit"][k].encode("utf-8") for k in ("before", "after"))
    need(original.count(before) == 1 and after not in original,
         "K host-predicate span is missing, duplicated, or already changed")
    current = original.replace(before, after, 1)
    need(identity(current) == {k: row["after"][k] for k in ("bytes", "sha256")}
         and object_id("blob", current) == row["after"]["git_blob"]
         and current.count(after) == 1 and current.replace(after, before, 1) == original,
         "complete K host-predicate forward/inverse bytes differ")
    return current


def task_directory_host_objects(root, value, original):
    relation = task_directory_host_successor(value["task_directory_host_successor"])
    for label in ("source_anchor", "integration_anchor", "preceding_integration"):
        historical_commit(root, relation[label])
    old = TASK_DIRECTORY["anchor"]["commit"]
    new = relation["source_anchor"]["commit"]
    integrated = relation["integration_anchor"]["commit"]
    git(root, "merge-base", "--is-ancestor", old, new)
    def parents(oid):
        raw = git(root, "cat-file", "commit", oid)
        return [line[7:].decode() for line in raw.split(b"\n\n", 1)[0].splitlines()
                if line.startswith(b"parent ")]
    need(parents(new) == [relation["source_parent"]],
         "actual K host-predicate normal source parent differs")
    need(parents(integrated) == [relation["preceding_integration"]["commit"], new]
         and parents(relation["preceding_integration"]["commit"]) == [TASK_DIRECTORY["integration_merge"]["commit"]],
         "actual current source integration parents differ")
    names = git(root, "diff", "--name-only", "--no-renames", "-z", old, new).decode().rstrip("\0").split("\0")
    need(len(names) == len(set(names)) == 5 and set(names) == set(relation["changes"]),
         "complete actual K successor delta is not the exact five paths")
    for name, row in relation["changes"].items():
        prior = blob(root, old, name, row["before"])
        current = blob(root, new, name, row["after"])
        if name == relation["source_name"]:
            need(task_directory_host_body(prior, relation) == current,
                 "actual K successor loader differs from the reviewed inverse")
    need(type(original) is dict and set(original) == set(TASK_DIRECTORY_SOURCE_NAMES),
         "complete original K source map required for its successor")
    for name, raw in original.items():
        expected = task_directory_host_body(raw, relation) if name == relation["source_name"] else raw
        row = relation["changes"][name]["after"] if name == relation["source_name"] else TASK_DIRECTORY["sources"][name]
        need(blob(root, new, name, row) == expected
             and blob(root, integrated, name, row) == expected,
             "genuine K successor/current integration source differs: " + name)
    return relation

if __name__ == "__main__":
    main()
