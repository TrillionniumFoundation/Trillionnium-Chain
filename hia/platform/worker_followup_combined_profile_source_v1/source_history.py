"""Explicit source composition of the genuine bounded-read, ARM child, D and N branches.

The old D validator runs only in its real historical checkout.  Current files
are admitted by exact branch objects and a finite, reversible composition.
"""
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
PREFIX = "hia/platform/worker_followup_combined_profile_source_v1/"
MODULE = PREFIX + "source_history.py"
CONTRACT = PREFIX + "source-transition.json"
TEST = "hia/tests/test_worker_followup_combined_profile_source.py"
REGISTRATION_HELPER = "hia/tools/worker_followup_combined_migration_v1.py"
CHECKER = "hia/tools/check_migration.py"
REGISTRY = "config/hia-migration-additions-v2.json"
CORPUS = "config/pon/pq-cross-branch-corpus-v1.json"
OLD_HISTORY = "hia/platform/worker_subreaper_merged_profile_source_v1/source_history.py"
OLD_TRANSITION = OLD_HISTORY.replace("source_history.py", "source-transition.json")
OLD_REGISTRATION = "hia/tools/worker_subreaper_merged_migration_v1.py"
OLD_REGISTRATION_SIDECAR = "config/hia-migration-worker-subreaper-merged-v1.json"
OLD_ORDINARY = "hia/platform/worker_subreaper_consumer_v1/source_contract.py"
WORKER = "trillionnium/crates/trnm-worker-agent/"
CALLERS = tuple(WORKER + n for n in ("Cargo.toml", "build.rs", "src/command_runtime_exec.rs"))
OWN = ('hia/platform/worker_followup_combined_profile_source_v1/README.md', 'hia/platform/worker_followup_combined_profile_source_v1/__init__.py', 'hia/platform/worker_followup_combined_profile_source_v1/arm.py', 'hia/platform/worker_followup_combined_profile_source_v1/node.py', 'hia/platform/worker_followup_combined_profile_source_v1/publish.py', 'hia/platform/worker_followup_combined_profile_source_v1/qualify_subreaper.py', 'hia/platform/worker_followup_combined_profile_source_v1/source-transition.json', 'hia/platform/worker_followup_combined_profile_source_v1/source_history.py', 'hia/platform/worker_followup_combined_profile_source_v1/subreaper.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_combined_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/source_roster.py', 'hia/tests/test_worker_followup_combined_profile_source.py', 'hia/tests/test_worker_followup_combined_publications.py', 'hia/tests/test_worker_proc_children_aarch64_combined.py', 'hia/tools/worker_followup_combined_migration_v1.py', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_combined.rs')
SCHEMA = "trnm.worker-followup-combined-source-epoch.v1"
CHECK_SCHEMA = "trnm.worker-followup-combined-source-check.v1"
VIEW_SCHEMA = "trnm.worker-followup-combined-source-view.v1"
CONTRACT_IDENTITY = {'bytes': 377071, 'sha256': 'b3b09d759c355031d68002987119395464dd25d5c39c2018a854ad47a0b65c77'}
ANCHORS = {'D': {'commit': '73dd84052af66917fa35d9e193fc95a748272200', 'tree': '38c23052dad9aa621c67b777946bfa5b6c8c141f'}, 'N': {'commit': '825a83e79108ec509cdd21e20d318c9f91711945', 'tree': 'ee389c1f8c3e0580cb474b3f5a94e75fe34ebf03'}, 'S': {'commit': '346c5b06f8ed9e6ca99beb10f70a17a974268c18', 'tree': 'e8d6626edb10940d4a28f12824003cfbc33da4f8'}, 'T': {'commit': '2f608a091f3bdb7b4354d57871c59dd819b4c89c', 'tree': '4328e20c9108d8fac38ab3d3b4ba92fcd3f745d8'}}
HISTORICAL_ROOTS = {'baseline': {'commit': 'bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48', 'tree': '7dcbaee45bb3e432ceb4c96816874d952a24fba4'}, 'source_parent': {'commit': 'b2db49104fc746e3af1fffae045edd2bee45eb9d', 'tree': '64163625ddc886cb2c3fd95b36838887ec7174d2'}, 'incoming': {'commit': 'ef8b3d4c758e222b0cc156601f94078e5a90ef65', 'tree': 'bf32eda9cc5a185c8bc6ba7a595b228594a102cf'}, 'publication_parent': {'commit': 'c25420bb252970e1b00b7637c73fe3459746e36a', 'tree': '612397b7d267e180d8980b560047fbdf7ee34fe2'}, 'subreaper': {'commit': '44e57314582ce9f48838fcda498a0435b8bb89e2', 'tree': '35055da034968d267bc13e8ae982acd47c8640e5'}}
ROLE_ORDER = ("T", "S", "D", "N")
HISTORICAL_ORDER = ("baseline", "source_parent", "incoming", "publication_parent", "subreaper")
COMMON = {'commit': 'c25420bb252970e1b00b7637c73fe3459746e36a', 'tree': '612397b7d267e180d8980b560047fbdf7ee34fe2'}
SOURCE_NAMES = ('.github/workflows/hia-worker-proc-children-v1.yml', 'AGENTS.md', 'config/hia-migration-additions-v2.json', 'config/hia-migration-worker-children-merged-v1.json', 'config/hia-migration-worker-children-v1.json', 'config/hia-migration-worker-subreaper-merged-v1.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'config/portability-inventory-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/components.json', 'hia/platform/bench/main_build.py', 'hia/platform/build.py', 'hia/platform/executor_profile_arm_source_v1/native_components.py', 'hia/platform/executor_profile_arm_source_v1/publish.py', 'hia/platform/executor_profile_source_v1/profile-components-origin.json', 'hia/platform/executor_profile_source_v1/profile-dispatch-origin.json', 'hia/platform/executor_profile_source_v1/publish.py', 'hia/platform/executor_profile_source_v1/source-transition.json', 'hia/platform/executor_profile_source_v1/source_history.py', 'hia/platform/executor_schedule_arm_source_v1/publish.py', 'hia/platform/executor_schedule_source_v1/publish.py', 'hia/platform/executor_schedule_source_v1/source-transition.json', 'hia/platform/executor_schedule_source_v1/source_history.py', 'hia/platform/mempool_durable_node_v1/publish.py', 'hia/platform/node_current_snapshot_v1/README.md', 'hia/platform/node_current_snapshot_v1/qualification_controller.py', 'hia/platform/node_integrated_source_v1/publish.py', 'hia/platform/node_integrated_source_v2/publish.py', 'hia/platform/node_integrated_source_v3/publish.py', 'hia/platform/node_integrated_source_v4/publish.py', 'hia/platform/node_integrated_source_v5/publish.py', 'hia/platform/worker_bounded_read_consumer_v1/CONTRACT.md', 'hia/platform/worker_bounded_read_consumer_v1/__init__.py', 'hia/platform/worker_bounded_read_consumer_v1/publish.py', 'hia/platform/worker_bounded_read_consumer_v1/qualify.py', 'hia/platform/worker_bounded_read_exact_v1/CONTRACT.md', 'hia/platform/worker_bounded_read_exact_v1/__init__.py', 'hia/platform/worker_bounded_read_exact_v1/adapter.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/Cargo.toml.in', 'hia/platform/worker_bounded_read_exact_v1/fixtures/allocation.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/build.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/observations.c', 'hia/platform/worker_bounded_read_exact_v1/fixtures/original.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/tests.rs', 'hia/platform/worker_bounded_read_exact_v1/linux_x64.S', 'hia/platform/worker_bounded_read_exact_v1/native_build.py', 'hia/platform/worker_bounded_read_exact_v1/qualify.py', 'hia/platform/worker_bounded_read_exact_v1/step.hepta', 'hia/platform/worker_collector_source_v1/publish.py', 'hia/platform/worker_collector_v1/static_build.py', 'hia/platform/worker_group_signal_v1/static_build.py', 'hia/platform/worker_journal_read_framing/static_build.py', 'hia/platform/worker_pidfd_v1/CONTRACT.md', 'hia/platform/worker_pidfd_v1/abi_check.c', 'hia/platform/worker_pidfd_v1/linux_x64.S', 'hia/platform/worker_pidfd_v1/static_build.py', 'hia/platform/worker_pidfd_v1/step.hepta', 'hia/platform/worker_pipe_borrowed_v1/static_build.py', 'hia/platform/worker_pipe_drain/contract.py', 'hia/platform/worker_pipe_drain/original.py', 'hia/platform/worker_proc_arm_source_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S', 'hia/platform/worker_proc_children_aarch64_v1/abi_probe.c', 'hia/platform/worker_proc_children_aarch64_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md', 'hia/platform/worker_proc_children_callable_v1/binding.rs', 'hia/platform/worker_proc_children_callable_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h', 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_consumer_v1/binding.rs', 'hia/platform/worker_proc_children_consumer_v1/coexist.py', 'hia/platform/worker_proc_children_consumer_v1/publish.py', 'hia/platform/worker_proc_children_consumer_v1/qualify.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/README.md', 'hia/platform/worker_proc_children_merged_profile_source_v1/__init__.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/arm.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/node.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/publish.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/source-transition.json', 'hia/platform/worker_proc_children_merged_profile_source_v1/source_history.py', 'hia/platform/worker_proc_children_profile_source_v1/README.md', 'hia/platform/worker_proc_children_profile_source_v1/__init__.py', 'hia/platform/worker_proc_children_profile_source_v1/arm.py', 'hia/platform/worker_proc_children_profile_source_v1/node.py', 'hia/platform/worker_proc_children_profile_source_v1/publish.py', 'hia/platform/worker_proc_children_profile_source_v1/source-transition.json', 'hia/platform/worker_proc_children_profile_source_v1/source_history.py', 'hia/platform/worker_proc_children_source_v1/CONTRACT.md', 'hia/platform/worker_proc_children_source_v1/arm-source-additions.json', 'hia/platform/worker_proc_children_source_v1/source-transition.json', 'hia/platform/worker_proc_children_source_v1/source_history.py', 'hia/platform/worker_proc_identity/abi.json', 'hia/platform/worker_proc_identity/adapter_linux_x64.S', 'hia/platform/worker_proc_identity/authoring/generate_emitter.py', 'hia/platform/worker_proc_identity/build.py', 'hia/platform/worker_proc_identity/emitter.hepta', 'hia/platform/worker_proc_identity_consumer_v1/publish.py', 'hia/platform/worker_proc_source_v1/publish.py', 'hia/platform/worker_proc_source_v1/source-transition.json', 'hia/platform/worker_proc_source_v1/source_history.py', 'hia/platform/worker_process_aarch64_v1/elf_binding.py', 'hia/platform/worker_process_aarch64_v1/static_build.py', 'hia/platform/worker_profiles_dual_arch_v1/rebind.py', 'hia/platform/worker_profiles_successor_v6/rebind.py', 'hia/platform/worker_shell_leaf_v1/static_build.py', 'hia/platform/worker_subreaper_consumer_v1/CONTRACT.md', 'hia/platform/worker_subreaper_consumer_v1/authoring.py', 'hia/platform/worker_subreaper_consumer_v1/binding.rs', 'hia/platform/worker_subreaper_consumer_v1/constructor.py', 'hia/platform/worker_subreaper_consumer_v1/controls.py', 'hia/platform/worker_subreaper_consumer_v1/emitter.hepta', 'hia/platform/worker_subreaper_consumer_v1/libc_profile.py', 'hia/platform/worker_subreaper_consumer_v1/oracle.py', 'hia/platform/worker_subreaper_consumer_v1/pidfd_callback_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/provenance.py', 'hia/platform/worker_subreaper_consumer_v1/publish.py', 'hia/platform/worker_subreaper_consumer_v1/qualify.py', 'hia/platform/worker_subreaper_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_subreaper_consumer_v1/rust_boundary.rs', 'hia/platform/worker_subreaper_consumer_v1/source_contract.py', 'hia/platform/worker_subreaper_consumer_v1/unwind_return_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/verification.py', 'hia/platform/worker_subreaper_install/README.md', 'hia/platform/worker_subreaper_install/abi.json', 'hia/platform/worker_subreaper_install/adapter_linux_x64.S', 'hia/platform/worker_subreaper_install/authoring/generate_emitter.py', 'hia/platform/worker_subreaper_install/build.py', 'hia/platform/worker_subreaper_install/emitter.hepta', 'hia/platform/worker_subreaper_install/libc_profile.py', 'hia/platform/worker_subreaper_install/original.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/README.md', 'hia/platform/worker_subreaper_merged_profile_source_v1/__init__.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/arm.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/coexist.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/node.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/publish.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/qualify_ordinary.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/qualify_subreaper.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/source-transition.json', 'hia/platform/worker_subreaper_merged_profile_source_v1/source_history.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/subreaper.py', 'hia/platform/worker_subreaper_shared/README.md', 'hia/platform/worker_subreaper_shared/adapter_linux_x64.S', 'hia/platform/worker_subreaper_shared/authoring/generate_emitter.py', 'hia/platform/worker_subreaper_shared/build.py', 'hia/platform/worker_subreaper_shared/contract.py', 'hia/platform/worker_subreaper_shared/controls.py', 'hia/platform/worker_subreaper_shared/emitter.hepta', 'hia/platform/worker_subreaper_shared/normal.py', 'hia/platform/worker_subreaper_shared/original.py', 'hia/platform/worker_subreaper_shared/qualify.py', 'hia/platform/worker_subreaper_shared/rust_reference.rs', 'hia/platform/worker_subreaper_shared/verification.py', 'hia/platform/worker_subreaper_shared/worker_subreaper_shared.h', 'hia/platform/worker_waitid_v1/static_build.py', 'hia/qualification/compiler-binding.json', 'hia/src/codec/json_primitives.hepta', 'hia/src/worker_agent/audit_metadata_normalize.hepta', 'hia/src/worker_agent/proc_children.hepta', 'hia/src/worker_agent/proc_identity.hepta', 'hia/tests/__init__.py', 'hia/tests/c_worker_proc_children_callable.c', 'hia/tests/native_support.py', 'hia/tests/node_init_current_test_fixtures.py', 'hia/tests/rust_worker_proc_children.rs', 'hia/tests/rust_worker_proc_children_callable.rs', 'hia/tests/test_bench_emitter_capacity.py', 'hia/tests/test_executor_profile_arm_source_publication.py', 'hia/tests/test_executor_profile_source_epoch.py', 'hia/tests/test_executor_profile_source_publication.py', 'hia/tests/test_migration_external_worker_children_witness_paths.py', 'hia/tests/test_migration_external_worker_subreaper_witness_paths.py', 'hia/tests/test_node_current_snapshot_qualification.py', 'hia/tests/test_node_init_current_test_fixtures.py', 'hia/tests/test_node_integrated_publication_v5.py', 'hia/tests/test_node_merged_rust_binding.py', 'hia/tests/test_subreaper_merged_rust_binding.py', 'hia/tests/test_worker_bounded_read_consumer.py', 'hia/tests/test_worker_bounded_read_exact_source.py', 'hia/tests/test_worker_children_merged_migration_v1.py', 'hia/tests/test_worker_children_migration_v1.py', 'hia/tests/test_worker_proc_children.py', 'hia/tests/test_worker_proc_children_aarch64_consumer.py', 'hia/tests/test_worker_proc_children_callable.py', 'hia/tests/test_worker_proc_children_coexist.py', 'hia/tests/test_worker_proc_children_consumer.py', 'hia/tests/test_worker_proc_children_merged_profile_source.py', 'hia/tests/test_worker_proc_children_profile_source.py', 'hia/tests/test_worker_proc_children_source_history.py', 'hia/tests/test_worker_proc_identity.py', 'hia/tests/test_worker_subreaper_consumer.py', 'hia/tests/test_worker_subreaper_merged_migration_v1.py', 'hia/tests/test_worker_subreaper_merged_profile_source.py', 'hia/toolchain-targets.lock.json', 'hia/toolchain.lock.json', 'hia/tools/check_migration.py', 'hia/tools/direct_target.py', 'hia/tools/ml_dsa_original.py', 'hia/tools/toolchain.py', 'hia/tools/worker_children_merged_migration_v1.py', 'hia/tools/worker_children_migration_v1.py', 'hia/tools/worker_subreaper_merged_migration_v1.py', 'rust-toolchain.toml', 'scripts/project-preflight.sh', 'trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-executor/Cargo.toml', 'trillionnium/crates/trnm-executor/build.rs', 'trillionnium/crates/trnm-executor/build_profile_native.rs', 'trillionnium/crates/trnm-executor/src/lib.rs', 'trillionnium/crates/trnm-executor/src/profile_native.rs', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_bounded_read.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_pidfd.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs')
OUTPUT_NAMES = ('trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_selfhost.manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_bounded_read_exact_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_bounded_read_exact_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_collector_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_collector_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_collector_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_group_signal_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_group_signal_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_group_signal_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_pidfd_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_pidfd_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_pidfd_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_combined_direct.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_combined_direct.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_direct.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_direct.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_subreaper_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_subreaper_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_waitid_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_waitid_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_waitid_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_manifest.json')
DOWNSTREAM_NAMES = ('config/hia/checkout-source-modes-v3.json', 'config/pon/hia-current-cargo-graph-v64.json', 'hia/platform/worker_followup_combined_profile_source_v1/coexist.py', 'hia/platform/worker_followup_combined_profile_source_v1/qualify_ordinary.py', 'hia/qualification/current-cargo-graph-v64/normalized-graphs.json.gz', 'hia/tests/test_worker_followup_combined_ordinary.py', 'scripts/ci/checkout_source_permissions_v3.py', 'scripts/ci/hia_exact_ci_graph_v64.py')
FIXED_EDITS = {'trillionnium/crates/trnm-worker-agent/Cargo.toml': ((158, 158, b'worker-bounded-read-candidate = []\n'), (581, 581, b'worker-subreaper-candidate = []\n')), 'trillionnium/crates/trnm-worker-agent/build.rs': ((0, 0, b'#[path = "build_worker_bounded_read.rs"]\nmod worker_bounded_read;\n\n#[path = "build_worker_subreaper.rs"]\nmod worker_subreaper;\n\n#[path = "build_worker_proc_children_aarch64_combined.rs"]\nmod worker_proc_children_aarch64;\n\n'), (4085, 4124, b'    worker_bounded_read::configure();\n    worker_subreaper::configure();\n    if !worker_proc_children_aarch64::configure_if_selected() {\n        worker_proc_children::configure();\n    }\n')), 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs': ((142, 142, b'\n#[cfg(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia))]\n#[path = "command_runtime_bounded_read_hia.rs"]\nmod native_bounded_read;\n\n#[cfg(all(feature = "worker-subreaper-candidate", worker_subreaper_hia))]\n#[path = "command_runtime_subreaper_hia.rs"]\nmod native_subreaper;\n'), (3695, 3695, b'        #[cfg(not(all(feature = "worker-subreaper-candidate", worker_subreaper_hia)))]\n'), (3726, 3820, b'            child_subreaper, set_child_subreaper, waitid, WaitId, WaitIdOptions,\n'), (3831, 3831, b'        use rustix::process::{getpid, Pid};\n'), (3965, 3965, b'        #[cfg(not(all(feature = "worker-subreaper-candidate", worker_subreaper_hia)))]\n        use std::sync::OnceLock;\n'), (4019, 4084, b'            fs,\n            io::ErrorKind,\n'), (4108, 4136, b''), (4424, 4424, b'        #[cfg(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia))]\n        use super::super::native_bounded_read::read_bounded;\n        #[cfg(not(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia)))]\n        use std::{fs::File, io::Read};\n\n        #[cfg(any(\n            test,\n            not(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia))\n        ))]\n'), (4473, 4473, b'        #[cfg(not(all(feature = "worker-subreaper-candidate", worker_subreaper_hia)))]\n'), (4750, 4750, b'        #[cfg(not(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia)))]\n'), (7867, 7867, b'        #[cfg(all(feature = "worker-subreaper-candidate", worker_subreaper_hia))]\n        pub(super) fn install() -> Result<()> {\n            super::super::native_subreaper::install()\n        }\n\n        #[cfg(not(all(feature = "worker-subreaper-candidate", worker_subreaper_hia)))]\n'), (16425, 16425, b'        }\n\n        #[cfg(test)]\n        mod bounded_read_selection_tests {\n            include!("command_runtime_bounded_read_tests.rs");\n'))}
WHITESPACE_EDITS = {'hia/platform/worker_subreaper_consumer_v1/qualify.py': {'after': {'bytes': 21465, 'git_blob': 'fa8cc2e7cf38e18e3ff8047b945cc8fca1372252', 'sha256': '4ea8e6390e81c0b9705baf4d27dbab50dff40ae57ea80fb8c1128cf749a3509e'}, 'before': {'bytes': 21469, 'git_blob': 'cd9d3f7aaff27906e8468aead84f424a12d68f5d', 'sha256': '9aa6137d5c149dfa0715b13ae478b1878f0aadd7467a180cfa9009a4f96b70a0'}, 'before_hex': '20202020', 'line': 121, 'replacement_hex': '', 'start': 8295, 'stop': 8299}, 'hia/platform/worker_subreaper_consumer_v1/qualify_ordinary.py': {'after': {'bytes': 11542, 'git_blob': 'c5b93b93ac280aa5af4df5c6249a3add28861c56', 'sha256': '8af159eb739e0f08fb2b2910a853056f90f0af292fd5b765c0b4c702275a1f00'}, 'before': {'bytes': 11543, 'git_blob': 'cbb0f96af1e34ed5b1dc2fe071b7fbdb8ffa0286', 'sha256': 'd2cb86462d65bee2707b3c4ae9d7033e0564e0d5daca315de9c0da4fe430a283'}, 'before_hex': '20', 'line': 138, 'replacement_hex': '', 'start': 10465, 'stop': 10466}, 'hia/platform/worker_subreaper_merged_profile_source_v1/qualify_ordinary.py': {'after': {'bytes': 12218, 'git_blob': 'c49e5d50688e410c7146c2d0260a2f338d2e6261', 'sha256': '9d8fd97278566b2f58f6635f49ad4879f8d7bf1f2c3b249c6e75d9ee3a49553c'}, 'before': {'bytes': 12219, 'git_blob': 'ef8d390173b1a99f2b56f010ef857a26f4dfacc4', 'sha256': '1b2d95abaa569920d06662df0e3f6190e379e17817eb8467ecd087d4c769a9e3'}, 'before_hex': '20', 'line': 142, 'replacement_hex': '', 'start': 10796, 'stop': 10797}}
FINAL_ANCHORS_FROZEN = True
BOUNDED_FOUNDATION = json.loads("{\"id\":\"platform/worker-bounded-read-exact-v1\",\"node_integration_complete\":false,\"retirement_accepted\":false,\"scope\":\"Exact HIA bounded-read state transitions and the opt-in ordinary Worker adapter retain the original read limits, IO error and allocation behavior. This additive source registration binds the actual T implementation and its existing source, native and ordinary callers. Current combined native and ordinary execution, other targets, activation and retirement require their own actual qualification; this registration grants none of them.\",\"sources\":[\"hia/platform/worker_bounded_read_exact_v1/step.hepta\"],\"tests\":[\"hia/platform/worker_bounded_read_exact_v1/CONTRACT.md\",\"hia/platform/worker_bounded_read_exact_v1/adapter.rs\",\"hia/platform/worker_bounded_read_exact_v1/native_build.py\",\"hia/platform/worker_bounded_read_exact_v1/qualify.py\",\"hia/platform/worker_bounded_read_consumer_v1/publish.py\",\"hia/platform/worker_bounded_read_consumer_v1/qualify.py\",\"hia/tests/test_worker_bounded_read_exact_source.py\",\"hia/tests/test_worker_bounded_read_consumer.py\"]}")
SCOPE = {
    "exact_full_branch_sources": True,
    "three_caller_composition_is_reversible": True,
    "historical_validators_changed": False,
    "file_projection_performed": False,
    "generated_products_accepted_as_current": False,
    "native_execution_qualified": False,
    "ordinary_worker_execution_qualified": False,
    "whole_chain_native": False,
    "production_activation": False,
}
MAX_BYTES = 32 << 20
STATE_FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid",
                "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns")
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


def validate_structure(value):
    fields = {"schema", "anchors", "historical_roots", "common_ancestor", "source_rules",
              "branch_changed_paths", "own_paths", "generated_paths", "downstream_paths",
              "historical_D_readers", "retained_whitespace_transitions", "final_anchors_frozen", "scope"}
    need(type(value) is dict and set(value) == fields, "complete composition fields required")
    need(value["schema"] == SCHEMA and encoded(value["anchors"]) == encoded(ANCHORS)
         and encoded(value["historical_roots"]) == encoded(HISTORICAL_ROOTS)
         and encoded(value["common_ancestor"]) == encoded(COMMON),
         "literal historical source domains differ")
    need(type(value["final_anchors_frozen"]) is bool
         and value["final_anchors_frozen"] is FINAL_ANCHORS_FROZEN,
         "source-anchor freeze state differs")
    for key, expected in (("own_paths", OWN), ("generated_paths", OUTPUT_NAMES),
                          ("downstream_paths", DOWNSTREAM_NAMES)):
        need(type(value[key]) is list and value[key] == sorted(expected),
             "complete exact " + key + " differs")
    need(not set(SOURCE_NAMES).intersection((*OUTPUT_NAMES, *DOWNSTREAM_NAMES))
         and not set(OWN).intersection((*OUTPUT_NAMES, *DOWNSTREAM_NAMES)),
         "upstream sources consume generated or downstream graph artifacts")
    need(encoded(value["retained_whitespace_transitions"]) == encoded(WHITESPACE_EDITS),
         "exact retained blank-line transitions differ")
    rules = value["source_rules"]
    need(type(rules) is dict and set(rules) == set(SOURCE_NAMES),
         "exact complete combined source denominator differs")
    for name, row in rules.items():
        relative(name)
        need(type(row) is dict and set(row) == {"kind", "changed_roles", "base", "parents", "current"},
             "complete full-file source rule required")
        need(type(row["parents"]) is dict and set(row["parents"]) == set(ANCHORS),
             "all four actual source branches required")
        for pin in (row["base"], *row["parents"].values()):
            if pin is not None:
                pin_shape(pin)
        changed = [role for role in ROLE_ORDER
                   if encoded(row["parents"][role]) != encoded(row["base"])]
        need(type(row["changed_roles"]) is list and row["changed_roles"] == changed,
             "actual competing branch set differs")
        if name == CHECKER:
            need(row["kind"] == "VERSIONED_REGISTRATION_CHECKER" and row["current"] is None,
                 "only the new checked registration loader may derive a current checker")
        else:
            pin_shape(row["current"])
            expected = ("EXACT_BOUNDED_FOUNDATION_APPEND" if name == REGISTRY else
                        "EXACT_REGISTRY_BLOB_PIN" if name == CORPUS else
                        "EXPLICIT_THREE_CALLER_COMPOSITION" if name in CALLERS else
                        "EXACT_RETAINED_PYTHON_BLANK_LINE" if name in WHITESPACE_EDITS else
                        "IDENTICAL_COMPLETE_BRANCH_BODY" if changed else "UNCHANGED_BASE")
            need(row["kind"] == expected, "unknown source merge mechanism: " + name)
            if name in WHITESPACE_EDITS:
                edit = WHITESPACE_EDITS[name]
                prior = row["parents"]["D"]
                need(prior is not None and {key: prior[key] for key in edit["before"]} == edit["before"]
                     and encoded(row["current"]) == encoded({**prior, **edit["after"]}),
                     "retained blank-line source identity or mode differs: " + name)
            elif name not in (*CALLERS, REGISTRY, CORPUS):
                selected = [row["parents"][role] for role in changed] if changed else [row["base"]]
                need(selected and selected[0] is not None
                     and all(encoded(pin) == encoded(selected[0]) for pin in selected)
                     and encoded(row["current"]) == encoded(selected[0]),
                     "unresolved or self-declared competing source body: " + name)
    changes = value["branch_changed_paths"]
    need(type(changes) is dict and set(changes) == set(ANCHORS),
         "complete branch delta rosters required")
    for names in changes.values():
        need(type(names) is list and names == sorted(set(names))
             and set(names) <= set(SOURCE_NAMES) | set(OUTPUT_NAMES) | set(DOWNSTREAM_NAMES),
             "undeclared complete branch source change")
    old = value["historical_D_readers"]
    need(type(old) is dict and set(old) == {OLD_HISTORY, OLD_TRANSITION, OLD_REGISTRATION,
                                          OLD_REGISTRATION_SIDECAR, OLD_ORDINARY},
         "all three unchanged D validator domains required")
    for name, row in old.items():
        pin_shape(row)
        need(encoded(row) == encoded(rules[name]["parents"]["D"]),
             "historical D reader differs from its actual branch source")
    need(encoded(value["scope"]) == encoded(SCOPE), "type-exact source-only scope differs")
    return value


def validate_manifest(raw):
    need(identity(raw) == CONTRACT_IDENTITY, "frozen source composition bytes differ")
    value = exact_json(raw)
    need(encoded(value) == raw, "canonical source composition required")
    return validate_structure(value)


def one(body, old, new=b""):
    need(type(body) is bytes and type(old) is bytes and old
         and body.count(old) == 1, "unique complete source edit preimage differs")
    return body.replace(old, new, 1)


def apply_fixed_edits(body, edits):
    need(type(body) is bytes and type(edits) is tuple, "literal finite edit program required")
    result, end = [], 0
    for start, stop, replacement in edits:
        need(type(start) is int and type(stop) is int and end <= start <= stop <= len(body)
             and type(replacement) is bytes, "ordered nonoverlapping source edit required")
        result.extend((body[end:start], replacement))
        end = stop
    result.append(body[end:])
    return b"".join(result)


def remove_bounded_runtime(body):
    module = b'#[cfg(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia))]\n#[path = "command_runtime_bounded_read_hia.rs"]\nmod native_bounded_read;\n\n'
    body = one(body, module)
    body = one(body, b'''        #[cfg(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia))]
        use super::super::native_bounded_read::read_bounded;
        #[cfg(not(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia)))]
        use std::{fs::File, io::Read};

''')
    body = one(body, b"            fs,\n            io::ErrorKind,",
               b"            fs::{self, File},\n            io::{ErrorKind, Read},")
    body = one(body, b'''        #[cfg(any(
            test,
            not(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia))
        ))]
''')
    body = one(body, b'''        #[cfg(not(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia)))]
        fn read_bounded''', b"        fn read_bounded")
    return one(body, b'''        #[cfg(test)]
        mod bounded_read_selection_tests {
            include!("command_runtime_bounded_read_tests.rs");
        }

''')


def remove_subreaper_runtime(body):
    body = one(body, b'#[cfg(all(feature = "worker-subreaper-candidate", worker_subreaper_hia))]\n#[path = "command_runtime_subreaper_hia.rs"]\nmod native_subreaper;\n\n')
    body = one(body, b'''        #[cfg(not(all(feature = "worker-subreaper-candidate", worker_subreaper_hia)))]
        use rustix::process::{
            child_subreaper, set_child_subreaper, waitid, WaitId, WaitIdOptions,
        };
        use rustix::process::{getpid, Pid};''', b'''        use rustix::process::{
            child_subreaper, getpid, set_child_subreaper, waitid, Pid, WaitId, WaitIdOptions,
        };''')
    body = one(body, b'''        #[cfg(not(all(feature = "worker-subreaper-candidate", worker_subreaper_hia)))]
        use std::sync::OnceLock;
''')
    body = one(body, b"            path::Path,\n            thread,",
               b"            path::Path,\n            sync::OnceLock,\n            thread,")
    body = one(body, b'''        #[cfg(not(all(feature = "worker-subreaper-candidate", worker_subreaper_hia)))]
        static INSTALLED:''', b"        static INSTALLED:")
    return one(body, b'''        #[cfg(all(feature = "worker-subreaper-candidate", worker_subreaper_hia))]
        pub(super) fn install() -> Result<()> {
            super::super::native_subreaper::install()
        }

        #[cfg(not(all(feature = "worker-subreaper-candidate", worker_subreaper_hia)))]
''')


def compose_callers(bodies):
    need(type(bodies) is dict and set(bodies) == {"base", *ANCHORS},
         "all genuine caller branch bodies required")
    for rows in bodies.values():
        need(set(CALLERS) <= set(rows) and all(type(rows[name]) is bytes for name in CALLERS),
             "complete caller source bytes required")
    base, t, s, d, n = (bodies[k] for k in ("base", "T", "S", "D", "N"))
    expected = {name: apply_fixed_edits(base[name], FIXED_EDITS[name]) for name in CALLERS}
    cargo, build, runtime = CALLERS
    tfeature = b"worker-bounded-read-candidate = []\n"
    dfeature = b"worker-subreaper-candidate = []\n"
    need(one(t[cargo], tfeature) == base[cargo]
         and one(d[cargo], dfeature) == base[cargo]
         and one(one(expected[cargo], tfeature), dfeature) == base[cargo]
         and s[cargo] == n[cargo] == base[cargo],
         "only two exact feature lines may extend the complete Cargo source")
    modules = {
        "T": b'#[path = "build_worker_bounded_read.rs"]\nmod worker_bounded_read;\n\n',
        "D": b'#[path = "build_worker_subreaper.rs"]\nmod worker_subreaper;\n\n',
        "S": b'#[path = "build_worker_proc_children_aarch64.rs"]\nmod worker_proc_children_aarch64;\n\n',
    }
    old = b"    worker_proc_children::configure();\n"
    tc = b"    worker_bounded_read::configure();\n"
    dc = b"    worker_subreaper::configure();\n"
    sc = b"    if !worker_proc_children_aarch64::configure_if_selected() {\n        worker_proc_children::configure();\n    }\n"
    need(one(one(t[build], modules["T"]), tc) == base[build]
         and one(one(d[build], modules["D"]), dc) == base[build]
         and one(one(s[build], modules["S"]), sc, old) == base[build]
         and n[build] == base[build], "complete three selector preimages differ")
    original_composition = b"".join(modules.values()) + one(base[build], old, tc + dc + sc)
    successor = one(original_composition,
        b'#[path = "build_worker_proc_children_aarch64.rs"]',
        b'#[path = "build_worker_proc_children_aarch64_combined.rs"]')
    need(expected[build] == successor
         and one(successor, b'#[path = "build_worker_proc_children_aarch64_combined.rs"]',
                 b'#[path = "build_worker_proc_children_aarch64.rs"]') == original_composition,
         "single-dispatch three-selector composition or exact S successor differs")
    need(remove_subreaper_runtime(expected[runtime]) == t[runtime]
         and remove_bounded_runtime(expected[runtime]) == d[runtime]
         and remove_subreaper_runtime(d[runtime]) == base[runtime]
         and remove_bounded_runtime(t[runtime]) == base[runtime]
         and s[runtime] == n[runtime] == base[runtime],
         "full default/runtime inverse proofs differ")
    return expected


def branch_bytes(root, value):
    historical_commit(root, COMMON)
    result = {"base": {}}
    for role, anchor in ANCHORS.items():
        historical_commit(root, anchor)
        git(root, "merge-base", "--is-ancestor", COMMON["commit"], anchor["commit"])
        actual = git(root, "diff", "--name-only", "--no-renames", "-z",
                     COMMON["commit"], anchor["commit"]).decode().split("\0")[:-1]
        need(actual == value["branch_changed_paths"][role],
             "complete actual branch delta differs: " + role)
        result[role] = {}
    for name, row in value["source_rules"].items():
        result["base"][name] = blob(root, COMMON["commit"], name, row["base"])
        for role, anchor in ANCHORS.items():
            result[role][name] = blob(root, anchor["commit"], name, row["parents"][role])
    for name, expected in value["historical_D_readers"].items():
        need(blob(root, ANCHORS["D"]["commit"], name, expected) == result["D"][name],
             "retained D validator identity differs")
    return result


def registry_edit(original):
    value = exact_json(original)
    need(type(value) is dict and type(value["native_foundations"]) is list,
         "complete original D registry required")
    rows = value["native_foundations"]
    need(rows and all(row["id"] != BOUNDED_FOUNDATION["id"] for row in rows)
         and not any(set(row["sources"]) & set(BOUNDED_FOUNDATION["sources"]) for row in rows),
         "bounded foundation is already registered or duplicated")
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
        json.dumps(BOUNDED_FOUNDATION, sort_keys=True, indent=2, allow_nan=False).splitlines())
    return len(text[:last_end].encode("utf-8")), addition.encode("utf-8")


def registry_body(original):
    offset, addition = registry_edit(original)
    changed = original[:offset] + addition + original[offset:]
    value = exact_json(original)
    value["native_foundations"].append(copy.deepcopy(BOUNDED_FOUNDATION))
    need(encoded(exact_json(changed)) == encoded(value)
         and changed[:offset] + changed[offset + len(addition):] == original,
         "full D registry inverse failed")
    return changed


def corpus_body(original, old_registry, new_registry):
    value = exact_json(original)
    prior = object_id("blob", old_registry)
    current = object_id("blob", new_registry)
    need(value["pinned_blobs"][REGISTRY] == prior and original.count(prior.encode()) == 1,
         "unique genuine D registry blob pin required")
    changed = one(original, prior.encode(), current.encode())
    value["pinned_blobs"][REGISTRY] = current
    need(encoded(exact_json(changed)) == encoded(value)
         and one(changed, current.encode(), prior.encode()) == original,
         "corpus change exceeds the one actual registry blob")
    return changed


def retained_whitespace_body(name, original):
    """Apply only one of the three reviewed, full-file-bound blank-line edits."""
    need(type(name) is str and name in WHITESPACE_EDITS and type(original) is bytes,
         "exact declared retained Python source required")
    edit = WHITESPACE_EDITS[name]
    need(type(edit) is dict and set(edit) == {
        "before", "after", "before_hex", "replacement_hex", "line", "start", "stop"},
        "complete finite blank-line edit required")
    actual = {**identity(original), "git_blob": object_id("blob", original)}
    need(encoded(actual) == encoded(edit["before"]),
         "complete genuine D blank-line preimage differs: " + name)
    start, stop = edit["start"], edit["stop"]
    old, replacement = bytes.fromhex(edit["before_hex"]), bytes.fromhex(edit["replacement_hex"])
    need(type(start) is int and type(stop) is int
         and 0 < start < stop < len(original) and stop - start == len(old)
         and old in (b" ", b"    ") and replacement == b""
         and original[start:stop] == old
         and original[start - 1:start] == b"\n" and original[stop:stop + 1] == b"\n"
         and type(edit["line"]) is int and original[:start].count(b"\n") + 1 == edit["line"],
         "exact reviewed blank-line byte position differs: " + name)
    changed = original[:start] + replacement + original[stop:]
    need(encoded({**identity(changed), "git_blob": object_id("blob", changed)}) == encoded(edit["after"])
         and changed[:start] + old + changed[start:] == original
         and ast.dump(ast.parse(changed), include_attributes=False)
             == ast.dump(ast.parse(original), include_attributes=False),
         "complete retained Python inverse or behavior differs: " + name)
    return changed


def selected_bodies(value, bodies):
    composed = compose_callers(bodies)
    result = {}
    for name, row in value["source_rules"].items():
        if name == CHECKER:
            continue
        if name in CALLERS:
            raw = composed[name]
        elif name in WHITESPACE_EDITS:
            raw = retained_whitespace_body(name, bodies["D"][name])
        elif name == REGISTRY:
            raw = registry_body(bodies["D"][REGISTRY])
        elif name == CORPUS:
            raw = corpus_body(bodies["D"][CORPUS], bodies["D"][REGISTRY],
                              registry_body(bodies["D"][REGISTRY]))
        else:
            owner = row["changed_roles"][0] if row["changed_roles"] else "base"
            raw = bodies[owner][name]
        need(type(raw) is bytes and identity(raw) == {
            key: row["current"][key] for key in ("bytes", "sha256")}
            and object_id("blob", raw) == row["current"]["git_blob"],
            "derived complete source differs from frozen result: " + name)
        result[name] = raw
    return result


def registration_helper_source(history_identity):
    return ('"""Checked current registration for the finite four-branch source composition."""\nfrom pathlib import Path\nimport hashlib\nimport os\nimport stat\nimport types\n\nROOT = Path(__file__).resolve().parents[2]\nMODULE = "hia/tools/worker_followup_combined_migration_v1.py"\nHISTORY = "hia/platform/worker_followup_combined_profile_source_v1/source_history.py"\nHISTORY_IDENTITY = __HISTORY_IDENTITY__\nSTATE_FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid",\n                "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns")\nLOADED = Path(__file__).read_bytes()\n\n\ndef _reader(root):\n    root = Path(root)\n    if not root.is_absolute() or root.resolve(strict=True) != root:\n        raise ValueError("combined migration: canonical root required")\n    path = root / HISTORY\n    first = path.lstat()\n    state = lambda value: tuple(getattr(value, field) for field in STATE_FIELDS)\n    if (path.resolve(strict=True) != path or not stat.S_ISREG(first.st_mode)\n            or first.st_nlink != 1 or stat.S_IMODE(first.st_mode) != 0o644\n            or first.st_size != HISTORY_IDENTITY["bytes"]):\n        raise ValueError("combined migration: source-history file shape differs")\n    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)\n    try:\n        if state(os.fstat(fd)) != state(first):\n            raise ValueError("combined migration: history changed before open")\n        raw = b""\n        while len(raw) <= first.st_size:\n            block = os.read(fd, min(1 << 20, first.st_size + 1 - len(raw)))\n            if not block:\n                break\n            raw += block\n        if ({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != HISTORY_IDENTITY\n                or state(os.fstat(fd)) != state(first)\n                or state(path.lstat()) != state(first)):\n            raise ValueError("combined migration: complete history identity differs")\n        module = types.ModuleType("_trnm_verified_worker_followup_history_v1")\n        module.__file__ = str(path)\n        exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)\n        if (module.ROOT != root or module.LOADED != raw\n                or state(os.fstat(fd)) != state(first)\n                or state(path.lstat()) != state(first)):\n            raise ValueError("combined migration: loaded source interval differs")\n        return module, state(first)\n    finally:\n        os.close(fd)\n\n\ndef validate_relation(root=ROOT, extra=None):\n    root = Path(root)\n    module, before = _reader(root)\n    result = module.validate_registration(root, extra)\n    path = root / HISTORY\n    after = tuple(getattr(path.lstat(), field) for field in STATE_FIELDS)\n    if before != after or path.read_bytes() != module.LOADED:\n        raise ValueError("combined migration: full history execution interval changed")\n    return result\n\n\ndef verify_existing(root, head):\n    root = Path(root)\n    module, before = _reader(root)\n    tree = module.commit(root, head, clean=True)\n    result = module.validate_registration(root)\n    with module.Capture(root) as held:\n        for name in result["sources"]:\n            held.take(name)\n        if module.encoded(held.portable()) != module.encoded(result["sources"]):\n            raise ValueError("combined migration: complete current source interval changed")\n        module.committed_files(root, head, held)\n    if module.commit(root, head, clean=True) != tree:\n        raise ValueError("combined migration: current tree changed")\n    after = tuple(getattr((root / HISTORY).lstat(), field) for field in STATE_FIELDS)\n    if before != after or (root / HISTORY).read_bytes() != module.LOADED:\n        raise ValueError("combined migration: full history execution interval changed")\n    return {**result, "head": head, "tree": tree, "committed_source_verified": True}\n').replace("__HISTORY_IDENTITY__", repr(history_identity)).encode()


def registration_checker_source(original, helper_identity):
    old_call = "    _worker_subreaper_relation(root).validate_relation(root, extra)"
    new_call = "    _worker_followup_relation(root).validate_relation(root, extra)"
    text = original.decode()
    need(text.count(old_call) == 1 and "_worker_followup_relation" not in text,
         "original D migration invocation differs")
    loader = (
        "_WORKER_FOLLOWUP_HELPER_ID = " + repr(helper_identity) + "\n\n\n"
        "def _worker_followup_relation(root):\n"
        "    path = Path(root) / '" + REGISTRATION_HELPER + "'\n"
        "    before = path.lstat()\n"
        "    state = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,\n"
        "                           value.st_size, value.st_uid, value.st_gid,\n"
        "                           value.st_mtime_ns, value.st_ctime_ns)\n"
        "    raw = path.read_bytes()\n"
        "    if (path.resolve(strict=True) != path or not path.is_file()\n"
        "            or before.st_nlink != 1 or state(path.lstat()) != state(before)\n"
        "            or {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}\n"
        "            != _WORKER_FOLLOWUP_HELPER_ID):\n"
        "        raise ValueError('Worker combined migration helper identity differs')\n"
        "    module = types.ModuleType('_trnm_worker_followup_combined_migration_v1')\n"
        "    module.__file__ = str(path)\n"
        "    exec(compile(raw, str(path), 'exec', dont_inherit=True), module.__dict__)\n"
        "    return module\n\n\n"
    )
    marker = "def migration_inventory(root=ROOT):"
    need(text.count(marker) == 1, "original migration function preimage differs")
    changed = text.replace(old_call, new_call).replace(marker, loader + marker).encode()
    need(changed.decode().replace(loader, "").replace(new_call, old_call) == text,
         "complete original checker inverse failed")
    return changed


def source_names(root):
    root = canonical(root)
    with Capture(root) as held:
        validate_manifest(held.take(CONTRACT))
    return tuple(sorted(set(SOURCE_NAMES) | set(OWN)))


def require_frozen(value):
    need(FINAL_ANCHORS_FROZEN is True and value["final_anchors_frozen"] is True,
         "UNFROZEN final branch anchors cannot claim current source admission")


def _current_sources(root, value, bodies, held):
    expected = selected_bodies(value, bodies)
    helper = registration_helper_source(identity(LOADED))
    expected[REGISTRATION_HELPER] = helper
    expected[CHECKER] = registration_checker_source(bodies["D"][CHECKER], identity(helper))
    for name in sorted(set(SOURCE_NAMES) | set(OWN)):
        raw = held.take(name)
        if name in expected:
            need(raw == expected[name], "current source differs from exact composition: " + name)
        row = value["source_rules"].get(name)
        mode = row["current"]["mode"] if row and row["current"] is not None else 0o644
        need(held.rows[name][1]["mode"] == mode, "current exact source mode differs: " + name)
    need(held.rows[MODULE][0] == LOADED, "loaded source-history bytes changed")
    return held.portable()


def validate_registration(root=ROOT, extra=None):
    root = canonical(root)
    need(root == ROOT and Path(__file__).resolve() == root / MODULE,
         "combination reader must execute its actual declared path")
    with Capture(root) as held:
        value = validate_manifest(held.take(CONTRACT))
        require_frozen(value)
        bodies = branch_bytes(root, value)
        current = _current_sources(root, value, bodies, held)
        raw = held.take(OLD_REGISTRATION)
        need(raw == bodies["D"][OLD_REGISTRATION], "old D registration code changed")
        old = types.ModuleType("_trnm_actual_unchanged_D_registration_data")
        old.__file__ = str(root / OLD_REGISTRATION)
        exec(compile(raw, old.__file__, "exec", dont_inherit=True), old.__dict__)
        prior = old.validate_manifest(bodies["D"][OLD_REGISTRATION_SIDECAR])
        registries, checkers = old.history(root, prior)
        original_registry = old.registry_union(registries["base"], registries["incoming"],
                                               registries["current_parent"])
        need(original_registry == bodies["D"][REGISTRY]
             and registry_body(original_registry) == held.take(REGISTRY),
             "complete old registry union or exact new foundation differs")
        snapshots = {}
        previous = old.retained_relation(root, prior, snapshots, registries["current_parent"])
        old.verify_snapshot(root, snapshots)
        old_checker = old.checker_bytes(checkers["current_parent"], checkers["incoming"],
                                       identity(raw))
        need(old_checker == bodies["D"][CHECKER],
             "complete original D checker derivation changed")
        if extra is not None:
            need(encoded(extra) == encoded(exact_json(registry_body(original_registry))),
                 "caller supplied a different registry")
        held.check()
        return {"schema": "trnm.worker-followup-combined-registration-check.v1",
                "relation": CONTRACT_IDENTITY, "sources": current,
                "original_D_data_functions_used": ["validate_manifest", "history",
                    "registry_union", "retained_relation", "checker_bytes"],
                "original_D_physical_reader_executed": False,
                "previous_relation": previous, "committed_source_verified": False,
                "scope": copy.deepcopy(SCOPE)}


def historical_D(root, head, baseline, parent, incoming, publication_parent, subreaper):
    program = (
        "import json,pathlib,sys;sys.path.insert(0,sys.argv[1]);"
        "from hia.platform.worker_subreaper_merged_profile_source_v1 import source_history as h;"
        "assert pathlib.Path(h.__file__).resolve()==pathlib.Path(sys.argv[1])/h.MODULE;"
        "v=h.contract(pathlib.Path(sys.argv[1]),sys.argv[2],"
        "*(pathlib.Path(p)for p in sys.argv[3:]));"
        "print(json.dumps(v,sort_keys=True,allow_nan=False))")
    with tempfile.TemporaryDirectory(prefix="trnm-combined-history-pycache-") as pycache:
        cache_path = Path(pycache)
        cache_stat = cache_path.lstat()
        need(cache_path.resolve(strict=True) == cache_path and stat.S_ISDIR(cache_stat.st_mode)
             and stat.S_IMODE(cache_stat.st_mode) == 0o700 and cache_stat.st_uid == os.getuid()
             and not list(cache_path.iterdir()), "fresh owned empty interpreter cache required")
        argv = [sys.executable, "-I", "-B", "-S", "-X", "pycache_prefix=" + pycache,
                "-c", program, str(root), head,
                *(str(p) for p in (baseline, parent, incoming, publication_parent, subreaper))]
        r = subprocess.run(argv, cwd=root, env=environment(), capture_output=True, timeout=600)
        need(not list(Path(pycache).iterdir()), "historical isolated interpreter wrote bytecode")
    need(not os.path.lexists(pycache), "owned transient interpreter cache was not removed")
    need(r.returncode == 0 and not r.stderr and len(r.stdout) <= 16 << 20,
         "genuine unchanged D source contract refused: " + r.stderr.decode(errors="replace")[:2048])
    value = exact_json(r.stdout)
    need(value["root"] == str(root) and value["expected_head"] == head
         and value["source_tree"] == ANCHORS["D"]["tree"]
         and value["committed_source_verified"] is True,
         "historical D returned a different source domain")
    return value, {"argv": argv, "cwd": str(root), "returncode": 0,
                   "stdout": identity(r.stdout), "stderr": identity(r.stderr),
                   "native_execution_repeated": False,
                   "isolated_bytecode_cache": {"created_fresh": True, "empty_before": True,
                       "empty_after": True, "removed_after": True}}


def independent_roots(root, baseline, parent, incoming, publication_parent, subreaper,
                      *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root):
    historical = dict(zip(HISTORICAL_ORDER, (baseline, parent, incoming, publication_parent, subreaper)))
    branches = {"T": bounded_root, "S": arm_child_root, "D": subreaper_parent_root,
                "N": node_parent_root}
    roots = {"current": root, **historical, **branches}
    roots = {name: canonical(path) for name, path in roots.items()}
    paths = list(roots.values())
    need(len(set(paths)) == 10 and all(not a.is_relative_to(b) and not b.is_relative_to(a)
         for i, a in enumerate(paths) for b in paths[i + 1:]),
         "ten independent genuine worktrees required")
    return roots


def committed_files(root, head, held):
    for name, (raw, row) in held.rows.items():
        expected = {**identity(raw), "git_blob": object_id("blob", raw),
                    "git_mode": "100755" if row["mode"] & 0o111 else "100644",
                    "mode": row["mode"]}
        need(blob(root, head, name, expected) == raw, "uncommitted current source: " + name)


def capture_branch(root, role, value, bodies):
    with Capture(root) as held:
        for name, row in value["source_rules"].items():
            expected = row["parents"][role]
            if expected is None:
                need(not os.path.lexists(root / name), "historically absent source exists: " + name)
                continue
            need(held.take(name) == bodies[role][name]
                 and held.rows[name][1]["mode"] == expected["mode"],
                 "complete actual historical source or mode differs: " + role + ":" + name)
        return held.snapshot()


def check_snapshot(root, expected):
    with Capture(root) as held:
        for name in expected:
            held.take(name)
        need(encoded(held.snapshot()) == encoded(expected),
             "complete branch physical interval changed")


def contract(root, head, baseline_root, source_parent_root, incoming_root,
             publication_parent_root, subreaper_root, *, bounded_root, arm_child_root,
             subreaper_parent_root, node_parent_root):
    roots = independent_roots(root, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, bounded_root=bounded_root,
        arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root,
        node_parent_root=node_parent_root)
    root = roots["current"]
    need(root == ROOT and Path(__file__).resolve() == root / MODULE,
         "current reader must execute at the actual current path")
    observed_tree = commit(root, head, clean=True)
    for role, anchor in {**HISTORICAL_ROOTS, **ANCHORS}.items():
        commit(roots[role], anchor["commit"], anchor["tree"], clean=True)
    index_before = git(root, "ls-files", "--stage", "-z")
    flags_before = git(root, "ls-files", "-v", "-z")
    with Capture(root) as held:
        value = validate_manifest(held.take(CONTRACT))
        require_frozen(value)
        bodies = branch_bytes(root, value)
        for anchor in ANCHORS.values():
            git(root, "merge-base", "--is-ancestor", anchor["commit"], head)
        physical = {role: capture_branch(roots[role], role, value, bodies) for role in ANCHORS}
        prior, execution = historical_D(roots["D"], ANCHORS["D"]["commit"],
            *(roots[role] for role in HISTORICAL_ORDER))
        current = _current_sources(root, value, bodies, held)
        registration = validate_registration(root)
        need(encoded(registration["sources"]) == encoded(current),
             "registration/current source denominator differs")
        committed_files(root, head, held)
        for role in ANCHORS:
            check_snapshot(roots[role], physical[role])
        after, after_execution = historical_D(roots["D"], ANCHORS["D"]["commit"],
            *(roots[role] for role in HISTORICAL_ORDER))
        need(encoded(after) == encoded(prior), "complete genuine D historical interval changed")
        held.check()
        for role, anchor in {**HISTORICAL_ROOTS, **ANCHORS}.items():
            commit(roots[role], anchor["commit"], anchor["tree"], clean=True)
        need(commit(root, head, clean=True) == observed_tree
             and git(root, "ls-files", "--stage", "-z") == index_before
             and git(root, "ls-files", "-v", "-z") == flags_before,
             "current Git source interval changed")
        return {"schema": CHECK_SCHEMA, "root": str(root), "expected_head": head,
                "source_tree": observed_tree, "roots": {k: str(v) for k, v in roots.items()},
                "transition": value, "transition_identity": CONTRACT_IDENTITY,
                "current_sources": current, "branch_source_states": physical,
                "genuine_D_source_contract": prior,
                "historical_executions": [execution, after_execution],
                "registration": registration, "committed_source_verified": True,
                "all_four_source_ancestors_verified": True,
                "file_projection_performed": False, "scope": copy.deepcopy(SCOPE)}


def execution_binding(receipt):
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


def contract_binding(value):
    need(type(value) is dict and type(value["historical_executions"]) is list
         and len(value["historical_executions"]) == 2,
         "both genuine historical source executions required")
    result = copy.deepcopy(value)
    result["historical_executions"] = [
        execution_binding(row) for row in value["historical_executions"]]
    return result


def prepare_record(*args, **kwargs):
    """Keep real transient locators as observations, with a stable source view."""
    actual = contract(*args, **kwargs)
    stable = contract_binding(actual)
    view = {"schema": VIEW_SCHEMA, "source_contract": stable,
            "historical_root": actual["roots"]["baseline"], "file_projection_performed": False}
    return {"view": view, "actual_source_contract_observation": actual}


def prepare_view(*args, **kwargs):
    return prepare_record(*args, **kwargs)["view"]



def verify_record(*args, record, **kwargs):
    need(type(record) is dict and set(record) == {"view", "actual_source_contract_observation"},
         "complete actual combined source observation required")
    view = record["view"]
    need(type(view) is dict and set(view) == {
        "schema", "source_contract", "historical_root", "file_projection_performed"},
        "complete observed source view required")
    actual = record["actual_source_contract_observation"]
    need(encoded(contract_binding(actual)) == encoded(view["source_contract"]),
         "actual source observations differ from their typed stable binding")
    fresh = prepare_record(*args, **kwargs)
    need(encoded(fresh["view"]) == encoded(view), "complete typed combined source interval changed")
    return fresh


def verify_view(*args, view, **kwargs):
    need(type(view) is dict and set(view) == {
        "schema", "source_contract", "historical_root", "file_projection_performed"},
        "complete combined source view required")
    fresh = prepare_view(*args, **kwargs)
    need(encoded(fresh) == encoded(view), "complete typed combined view changed")
    return fresh


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--head", required=True)
    for name in ("baseline-root", "source-parent-root", "incoming-root", "publication-parent-root",
                 "subreaper-root", "bounded-root", "arm-child-root",
                 "subreaper-parent-root", "node-parent-root"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    value = contract(args.root, args.head, args.baseline_root, args.source_parent_root,
        args.incoming_root, args.publication_parent_root, args.subreaper_root,
        bounded_root=args.bounded_root, arm_child_root=args.arm_child_root,
        subreaper_parent_root=args.subreaper_parent_root, node_parent_root=args.node_parent_root)
    print(json.dumps(value, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
