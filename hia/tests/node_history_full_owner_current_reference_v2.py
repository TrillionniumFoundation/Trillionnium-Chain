"""Whole-tree current Node reference with a complete retained historical view.

The three callers retain their complete original executable method bodies.
ORIGINAL names the admitted current workspace tree after exact_sources().
The historical 738 tree is separately retained as source-only evidence.
"""
from hashlib import sha1, sha256
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile
import tempfile
from time import monotonic

from hia.tests import test_node_history_native_delta_row_current_v3 as row
from hia.tests import node_history_persistent_current_scope_v2 as writer_scope

ROOT = row.ROOT
ORIGINAL = None
HISTORICAL_COMMIT = "4487f7537f8aa0003154b65419d203454f0c8a85"
HISTORICAL_TREE = "738781c06b435f19267409b39bbda6eefcc90ca3"
_admission = None
_proof = None

RUST_EPOCH_PATH = "hia/tests/node_history_full_owner_current_rust_v2.json"
RUST_EPOCH_SHA256 = "18b650560955ba9e1bc24fbd0d1e6dd0a15de893773aa16a08cdd5b6d6c5a345"
_rust_epoch_bytes = (ROOT / RUST_EPOCH_PATH).read_bytes()
if sha256(_rust_epoch_bytes).hexdigest() != RUST_EPOCH_SHA256:
    raise ValueError("Current full Node owner: unreviewed Rust epoch document")
RUST_EPOCH = json.loads(_rust_epoch_bytes)

CALLERS = {
    "persistent_full_owner": (
        "0f3dfa44a7c520ca7b4379f99c68e9dd83f3e6d59ea1f56ddc9da7e63209c6ea",
        ((b"from hia.tests import test_node_history_native_delta_row as retained\n",
          b"from hia.tests import node_history_full_owner_current_reference_v2 as retained\n"),
         (b'    "hia/toolchain.lock.json",\n)\n',
          b'    "hia/toolchain.lock.json",\n)\nBUILD_INPUTS = (*BUILD_INPUTS, *retained.CURRENT_BUILD_INPUTS)\n'),
         (b"class NodeHistoryPersistentFullOwner(unittest.TestCase):\n",
          b"class NodeHistoryPersistentFullOwnerCurrentV2(unittest.TestCase):\n"),
         (b"    def test_actual_owner_commit_rollback_and_independent_membership(self):\n",
          b"    def test_current_owner_commit_rollback_and_independent_membership(self):\n"))),
    "reorg_lifecycle_selection": (
        "8da35e69f0687229f1b49bc84eab0596a15e30c119b296f370350f1e3df6f1a5",
        ((b"from hia.tests import test_node_history_persistent_full_owner as owner\n",
          b"from hia.tests import test_node_history_persistent_full_owner_current_v2 as owner\n"),
         (b"class NodeHistoryReorgLifecycleSelection(unittest.TestCase):\n",
          b"class NodeHistoryReorgLifecycleSelectionCurrentV2(unittest.TestCase):\n"),
         (b"    def test_actual_original_reorg_lifecycle_rows(self):\n",
          b"    def test_actual_current_reorg_lifecycle_rows(self):\n"))),
    "reorg_lifecycle_live": (
        "ade907a9457c0601544ce2547b6c59464c52039c2df76e1b5940a6123baa64ef",
        ((b"from hia.tests import test_node_history_reorg_lifecycle_selection as prior\n",
          b"from hia.tests import test_node_history_reorg_lifecycle_selection_current_v2 as prior\n"),
         (b"class NodeHistoryReorgLifecycleLive(unittest.TestCase):\n",
          b"class NodeHistoryReorgLifecycleLiveCurrentV2(unittest.TestCase):\n"),
         (b"    def test_real_same_transaction_commit_and_refusals(self):\n",
          b"    def test_current_same_transaction_commit_and_refusals(self):\n"))),
}
INVENTORY = "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"
INVENTORY_SHA256 = "aefe7ac6b7f3028e94908e9ebf8d1b0797f1e6838c86388e8fb14a2d638e9386"
ORIGINAL_BUILD_INPUTS = (
    "config/pon/ledger-v1.json",
    "config/pon/work-profile-v1.json",
    "config/systemd/trnmponpublic.slice",
    "config/consensus-mainline.json",
    "config/finality-profile-v1.json",
    "config/hia-migration-v1.json",
    "config/pon-nakamoto-v1.json",
    "config/portability-inventory-v1.json",
    "config/release-finality-v2.json",
    "config/repository-policy-v1.json",
    "formal/pon-nakamoto-v1/vectors/consensus-arithmetic-v1.json",
    "formal/pon-nakamoto-v1/vectors/consensus-domain-v2.json",
    "hia/src/crypto/sha256_stream.hepta",
    "hia/src/worker_agent/execute_payload_digest.hepta",
    "hia/src/worker_agent/task_state_advance.hepta",
    "hia/toolchain.lock.json",
)
CURRENT_BUILD_INPUTS = (
    "AGENTS.md",
    "PROJECT_BOUNDARY.json",
    "PROJECT_ID",
    "config/hia-migration-additions-v2.json",
    "hia/components.json",
    "hia/platform/bench/main_build.py",
    "hia/platform/build.py",
    "hia/platform/elf_object_storage.md",
    "hia/platform/elf_object_storage.py",
    "hia/platform/qualification_preflight.py",
    "hia/platform/worker_clock/README.md",
    "hia/platform/worker_clock/adapter_linux_x64.S",
    "hia/platform/worker_clock/authoring/generate_emitter.py",
    "hia/platform/worker_clock/build.py",
    "hia/platform/worker_clock/elf_profile.py",
    "hia/platform/worker_clock/emitter.hepta",
    "hia/platform/worker_clock/owned.map",
    "hia/platform/worker_clock/qualification/caller.c",
    "hia/platform/worker_clock/qualification/clock_fixture.c",
    "hia/platform/worker_clock/qualification/original.rs",
    "hia/platform/worker_clock/worker_clock.h",
    "hia/platform/worker_ingress_flush_update/authoring/generate_update.py",
    "hia/platform/worker_ingress_flush_update/authoring/receipt.json",
    "hia/platform/worker_ingress_flush_update/contract.py",
    "hia/platform/worker_ingress_flush_update/static_build.py",
    "hia/platform/worker_ingress_flush_update/update.hepta",
    "hia/platform/worker_journal_ack_append/README.md",
    "hia/platform/worker_journal_ack_append/adapter_linux_x64.S",
    "hia/platform/worker_journal_ack_append/append_shared_emitter.hepta",
    "hia/platform/worker_journal_ack_append/authoring/generate_append_shared.py",
    "hia/platform/worker_journal_ack_append/authoring/generate_emitter.py",
    "hia/platform/worker_journal_ack_append/borrowed_consumer.c",
    "hia/platform/worker_journal_ack_append/borrowed_qualify.py",
    "hia/platform/worker_journal_ack_append/build.py",
    "hia/platform/worker_journal_ack_append/contract.py",
    "hia/platform/worker_journal_ack_append/emitter.hepta",
    "hia/platform/worker_journal_ack_append/observe.c",
    "hia/platform/worker_journal_ack_append/original.py",
    "hia/platform/worker_journal_ack_append/owned.map",
    "hia/platform/worker_journal_ack_append/qualify.py",
    "hia/platform/worker_journal_ack_append/rust_boundary_requirements.md",
    "hia/platform/worker_journal_ack_append/rust_bridge_tests.rs",
    "hia/platform/worker_journal_ack_append/rust_qualify.py",
    "hia/platform/worker_journal_ack_append/rust_reference.rs",
    "hia/platform/worker_journal_ack_append/static_build.py",
    "hia/platform/worker_journal_ack_append/static_consumer.c",
    "hia/platform/worker_journal_ack_append/worker_journal_ack_append.h",
    "hia/platform/worker_journal_ack_encode/README.md",
    "hia/platform/worker_journal_ack_encode/abi.md",
    "hia/platform/worker_journal_ack_encode/authoring/generate_encoder.py",
    "hia/platform/worker_journal_ack_encode/build.py",
    "hia/platform/worker_journal_ack_encode/original.py",
    "hia/platform/worker_journal_ack_encode/owned.map",
    "hia/platform/worker_journal_ack_encode/qualification/cases.py",
    "hia/platform/worker_journal_ack_encode/qualification/legacy_string.hepta.txt",
    "hia/platform/worker_journal_ack_encode/qualification/observe.py",
    "hia/platform/worker_journal_ack_encode/qualification/oracle.rs",
    "hia/platform/worker_journal_ack_encode/qualify.py",
    "hia/platform/worker_journal_ack_encode/worker_journal_ack_encode.h",
    "hia/platform/worker_journal_append/.gitattributes",
    "hia/platform/worker_journal_append/README.md",
    "hia/platform/worker_journal_append/abi.json",
    "hia/platform/worker_journal_append/adapter_linux_x64.S",
    "hia/platform/worker_journal_append/authoring/generate_emitter.py",
    "hia/platform/worker_journal_append/build.py",
    "hia/platform/worker_journal_append/caller.c",
    "hia/platform/worker_journal_append/contract.py",
    "hia/platform/worker_journal_append/emitter.hepta",
    "hia/platform/worker_journal_append/fixtures.py",
    "hia/platform/worker_journal_append/normal_linux_x64.inc",
    "hia/platform/worker_journal_append/observe.py",
    "hia/platform/worker_journal_append/original.py",
    "hia/platform/worker_journal_append/owned.map",
    "hia/platform/worker_journal_append/owner_sections.ld",
    "hia/platform/worker_journal_append/qualify.py",
    "hia/platform/worker_journal_append/rust_reference.rs",
    "hia/platform/worker_journal_append/verification.py",
    "hia/platform/worker_journal_append/worker_journal_append.h",
    "hia/platform/worker_journal_file/README.md",
    "hia/platform/worker_journal_file/abi.json",
    "hia/platform/worker_journal_file/adapter_linux_x64.S",
    "hia/platform/worker_journal_file/authoring/generate_emitter.py",
    "hia/platform/worker_journal_file/build.py",
    "hia/platform/worker_journal_file/contract.py",
    "hia/platform/worker_journal_file/emitter.hepta",
    "hia/platform/worker_journal_file/observe.py",
    "hia/platform/worker_journal_file/original.py",
    "hia/platform/worker_journal_file/worker_journal_file.h",
    "hia/platform/worker_journal_lock/README.md",
    "hia/platform/worker_journal_lock/abi.json",
    "hia/platform/worker_journal_lock/adapter_linux_x64.S",
    "hia/platform/worker_journal_lock/authoring/generate_emitter.py",
    "hia/platform/worker_journal_lock/authoring/path_parts_source.json",
    "hia/platform/worker_journal_lock/build.py",
    "hia/platform/worker_journal_lock/contract.py",
    "hia/platform/worker_journal_lock/emitter.hepta",
    "hia/platform/worker_journal_lock/observe.py",
    "hia/platform/worker_journal_lock/original.py",
    "hia/platform/worker_journal_lock/rust_reference.rs",
    "hia/platform/worker_journal_lock/worker_journal_lock.h",
    "hia/platform/worker_journal_log_append/README.md",
    "hia/platform/worker_journal_log_append/adapter_linux_x64.S",
    "hia/platform/worker_journal_log_append/authoring/generate_emitter.py",
    "hia/platform/worker_journal_log_append/borrowed_consumer.c",
    "hia/platform/worker_journal_log_append/borrowed_qualify.py",
    "hia/platform/worker_journal_log_append/build.py",
    "hia/platform/worker_journal_log_append/caller.c",
    "hia/platform/worker_journal_log_append/cases.py",
    "hia/platform/worker_journal_log_append/contract.py",
    "hia/platform/worker_journal_log_append/emitter.hepta",
    "hia/platform/worker_journal_log_append/observe.c",
    "hia/platform/worker_journal_log_append/original.py",
    "hia/platform/worker_journal_log_append/owned.map",
    "hia/platform/worker_journal_log_append/qualify.py",
    "hia/platform/worker_journal_log_append/rust_reference.rs",
    "hia/platform/worker_journal_log_append/static_build.py",
    "hia/platform/worker_journal_log_append/static_consumer.c",
    "hia/platform/worker_journal_log_append/worker_journal_log_append.h",
    "hia/platform/worker_journal_log_encode/README.md",
    "hia/platform/worker_journal_log_encode/abi.md",
    "hia/platform/worker_journal_log_encode/authoring/generate_encoder.py",
    "hia/platform/worker_journal_log_encode/build.py",
    "hia/platform/worker_journal_log_encode/original.py",
    "hia/platform/worker_journal_log_encode/owned.map",
    "hia/platform/worker_journal_log_encode/qualification/cases.py",
    "hia/platform/worker_journal_log_encode/qualification/observe.py",
    "hia/platform/worker_journal_log_encode/qualification/oracle.rs",
    "hia/platform/worker_journal_log_encode/qualify.py",
    "hia/platform/worker_journal_log_encode/worker_journal_log_encode.h",
    "hia/platform/worker_journal_next_task/contract.py",
    "hia/platform/worker_journal_next_task/original.py",
    "hia/platform/worker_journal_next_task/state_parser.py",
    "hia/platform/worker_journal_read/README.md",
    "hia/platform/worker_journal_read/abi.json",
    "hia/platform/worker_journal_read/adapter_linux_x64.S",
    "hia/platform/worker_journal_read/authoring/generate_emitter.py",
    "hia/platform/worker_journal_read/build.py",
    "hia/platform/worker_journal_read/contract.py",
    "hia/platform/worker_journal_read/emitter.hepta",
    "hia/platform/worker_journal_read/validator.py",
    "hia/platform/worker_journal_read/worker_journal_read.h",
    "hia/platform/worker_journal_submission_decode/build.py",
    "hia/platform/worker_journal_submission_decode/original.py",
    "hia/platform/worker_journal_submission_decode/qualification/cases.py",
    "hia/platform/worker_journal_write/contract.py",
    "hia/platform/worker_pipe_drain/contract.py",
    "hia/platform/worker_pipe_drain/original.py",
    "hia/platform/worker_private_automatic_continuation_v3/README.md",
    "hia/platform/worker_private_automatic_continuation_v3/abi_client.c",
    "hia/platform/worker_private_automatic_continuation_v3/adapter_linux_x64.S",
    "hia/platform/worker_private_automatic_continuation_v3/build.py",
    "hia/platform/worker_private_automatic_continuation_v3/compose.py",
    "hia/platform/worker_private_automatic_continuation_v3/control_linux_x64.S",
    "hia/platform/worker_private_automatic_continuation_v3/derive.py",
    "hia/platform/worker_private_automatic_continuation_v3/emitter.hepta",
    "hia/platform/worker_private_automatic_continuation_v3/fault_fixture.c",
    "hia/platform/worker_private_automatic_continuation_v3/generate.py",
    "hia/platform/worker_private_automatic_continuation_v3/qualification.rs",
    "hia/platform/worker_private_automatic_continuation_v3/qualify.py",
    "hia/platform/worker_private_automatic_continuation_v3/rust_boundary.rs",
    "hia/platform/worker_private_automatic_continuation_v3/worker_private_automatic_continuation_v3.h",
    "hia/platform/worker_private_automatic_continuation_v5/README.md",
    "hia/platform/worker_private_automatic_continuation_v5/build.py",
    "hia/platform/worker_private_automatic_continuation_v5/compose.py",
    "hia/platform/worker_private_automatic_continuation_v5/derive.py",
    "hia/platform/worker_private_automatic_continuation_v5/poison_observation.rs",
    "hia/platform/worker_private_automatic_continuation_v5/qualification.rs",
    "hia/platform/worker_private_automatic_continuation_v5/qualify.py",
    "hia/platform/worker_private_automatic_continuation_v5/rust_boundary.rs",
    "hia/platform/worker_private_automatic_poison_error_bridge/adapter.rs",
    "hia/platform/worker_private_automatic_submission/README.md",
    "hia/platform/worker_private_automatic_submission/adapter_linux_x64.S",
    "hia/platform/worker_private_automatic_submission/authoring/generate_emitter.py",
    "hia/platform/worker_private_automatic_submission/authoring/generate_policy.py",
    "hia/platform/worker_private_automatic_submission/build.py",
    "hia/platform/worker_private_automatic_submission/cases.py",
    "hia/platform/worker_private_automatic_submission/concurrency.py",
    "hia/platform/worker_private_automatic_submission/contract.py",
    "hia/platform/worker_private_automatic_submission/dependency-pins.json",
    "hia/platform/worker_private_automatic_submission/emitter.hepta",
    "hia/platform/worker_private_automatic_submission/observe.py",
    "hia/platform/worker_private_automatic_submission/original.py",
    "hia/platform/worker_private_automatic_submission/owned.map",
    "hia/platform/worker_private_automatic_submission/policy.hepta",
    "hia/platform/worker_private_automatic_submission/qualification/caller.c",
    "hia/platform/worker_private_automatic_submission/qualification/caller_common.h",
    "hia/platform/worker_private_automatic_submission/qualification/reuse_client.c",
    "hia/platform/worker_private_automatic_submission/qualification/thread_client.c",
    "hia/platform/worker_private_automatic_submission/qualify.py",
    "hia/platform/worker_private_automatic_submission/rust_reference.rs",
    "hia/platform/worker_private_automatic_submission/worker_private_automatic_submission.h",
    "hia/platform/worker_private_automatic_submission_v2/README.md",
    "hia/platform/worker_private_automatic_submission_v2/STATIC_OWNER.md",
    "hia/platform/worker_private_automatic_submission_v2/adapter_linux_x64.S",
    "hia/platform/worker_private_automatic_submission_v2/build_owner.py",
    "hia/platform/worker_private_automatic_submission_v2/build_replay.py",
    "hia/platform/worker_private_automatic_submission_v2/generate_owner.py",
    "hia/platform/worker_private_automatic_submission_v2/generate_replay.py",
    "hia/platform/worker_private_automatic_submission_v2/owner_emitter.hepta",
    "hia/platform/worker_private_automatic_submission_v2/owner_observer.py",
    "hia/platform/worker_private_automatic_submission_v2/ownership_client.c",
    "hia/platform/worker_private_automatic_submission_v2/qualify_owner.py",
    "hia/platform/worker_private_automatic_submission_v2/qualify_replay.py",
    "hia/platform/worker_private_automatic_submission_v2/qualify_static_owner.py",
    "hia/platform/worker_private_automatic_submission_v2/replay-source-pins.json",
    "hia/platform/worker_private_automatic_submission_v2/replay_v2.hepta",
    "hia/platform/worker_private_automatic_submission_v2/serde_error.rs",
    "hia/platform/worker_private_automatic_submission_v2/serde_error_tests.rs",
    "hia/platform/worker_private_automatic_submission_v2/serde_oracle.rs",
    "hia/platform/worker_private_automatic_submission_v2/static_owner.py",
    "hia/platform/worker_private_automatic_submission_v2/static_owner_clients.py",
    "hia/platform/worker_private_automatic_submission_v2/worker_automatic_replay_diagnostic_v2.h",
    "hia/platform/worker_private_automatic_submission_v2/worker_private_automatic_submission_v2.h",
    "hia/platform/worker_private_consumer_v3/README.md",
    "hia/platform/worker_private_consumer_v3/build.rs",
    "hia/platform/worker_private_consumer_v3/consumer_tests.rs",
    "hia/platform/worker_private_consumer_v3/dispatch.rs",
    "hia/platform/worker_private_consumer_v3/transform.py",
    "hia/platform/worker_private_manual_append/INTERNAL_ABI.md",
    "hia/platform/worker_private_manual_append/README.md",
    "hia/platform/worker_private_manual_append/abi.json",
    "hia/platform/worker_private_manual_append/adapter_linux_x64.S",
    "hia/platform/worker_private_manual_append/authoring/generate_emitter.py",
    "hia/platform/worker_private_manual_append/build.py",
    "hia/platform/worker_private_manual_append/cases.py",
    "hia/platform/worker_private_manual_append/concurrency.py",
    "hia/platform/worker_private_manual_append/contract.py",
    "hia/platform/worker_private_manual_append/emitter.hepta",
    "hia/platform/worker_private_manual_append/observe.py",
    "hia/platform/worker_private_manual_append/original.py",
    "hia/platform/worker_private_manual_append/owned.map",
    "hia/platform/worker_private_manual_append/owner_context.S",
    "hia/platform/worker_private_manual_append/owner_sections.ld",
    "hia/platform/worker_private_manual_append/policy.hepta",
    "hia/platform/worker_private_manual_append/qualification/caller.c",
    "hia/platform/worker_private_manual_append/qualification/caller_common.h",
    "hia/platform/worker_private_manual_append/qualification/reuse_client.c",
    "hia/platform/worker_private_manual_append/qualification/thread_client.c",
    "hia/platform/worker_private_manual_append/qualify.py",
    "hia/platform/worker_private_manual_append/rust_reference.rs",
    "hia/platform/worker_private_manual_append/worker_private_manual_append.h",
    "hia/platform/worker_private_manual_continuation_v4/README.md",
    "hia/platform/worker_private_manual_continuation_v4/abi_client.c",
    "hia/platform/worker_private_manual_continuation_v4/adapter_linux_x64.S",
    "hia/platform/worker_private_manual_continuation_v4/build.py",
    "hia/platform/worker_private_manual_continuation_v4/compose.py",
    "hia/platform/worker_private_manual_continuation_v4/control_linux_x64.S",
    "hia/platform/worker_private_manual_continuation_v4/derive.py",
    "hia/platform/worker_private_manual_continuation_v4/emitter.hepta",
    "hia/platform/worker_private_manual_continuation_v4/generate.py",
    "hia/platform/worker_private_manual_continuation_v4/poison_observation.rs",
    "hia/platform/worker_private_manual_continuation_v4/qualification.rs",
    "hia/platform/worker_private_manual_continuation_v4/qualify.py",
    "hia/platform/worker_private_manual_continuation_v4/rust_boundary.rs",
    "hia/platform/worker_private_manual_continuation_v4/worker_private_manual_continuation_v4.h",
    "hia/platform/worker_private_manual_pending_error_bridge/adapter.rs",
    "hia/platform/worker_private_manual_submission/README.md",
    "hia/platform/worker_private_manual_submission/adapter_linux_x64.S",
    "hia/platform/worker_private_manual_submission/authoring/generate_emitter.py",
    "hia/platform/worker_private_manual_submission/authoring/generate_values.py",
    "hia/platform/worker_private_manual_submission/build.py",
    "hia/platform/worker_private_manual_submission/cases.py",
    "hia/platform/worker_private_manual_submission/concurrency.py",
    "hia/platform/worker_private_manual_submission/contract.py",
    "hia/platform/worker_private_manual_submission/emitter.hepta",
    "hia/platform/worker_private_manual_submission/observe.py",
    "hia/platform/worker_private_manual_submission/original.py",
    "hia/platform/worker_private_manual_submission/owned.map",
    "hia/platform/worker_private_manual_submission/prepare.hepta",
    "hia/platform/worker_private_manual_submission/qualification/caller.c",
    "hia/platform/worker_private_manual_submission/qualification/caller_common.h",
    "hia/platform/worker_private_manual_submission/qualification/reuse_client.c",
    "hia/platform/worker_private_manual_submission/qualification/thread_client.c",
    "hia/platform/worker_private_manual_submission/qualify.py",
    "hia/platform/worker_private_manual_submission/record.hepta",
    "hia/platform/worker_private_manual_submission/rust_reference.rs",
    "hia/platform/worker_private_manual_submission/value-helper-pins.json",
    "hia/platform/worker_private_manual_submission/value_qualification.py",
    "hia/platform/worker_private_manual_submission/worker_private_manual_submission.h",
    "hia/platform/worker_private_owner_bridge/README.md",
    "hia/platform/worker_private_owner_bridge/image.py",
    "hia/platform/worker_private_owner_bridge/package.py",
    "hia/platform/worker_private_pending_error_bridge/adapter.rs",
    "hia/platform/worker_private_resource_custody_v3/README.md",
    "hia/platform/worker_private_resource_custody_v3/abi_client.c",
    "hia/platform/worker_private_resource_custody_v3/adapter_linux_x64.S",
    "hia/platform/worker_private_resource_custody_v3/build.py",
    "hia/platform/worker_private_resource_custody_v3/emitter.hepta",
    "hia/platform/worker_private_resource_custody_v3/generate.py",
    "hia/platform/worker_private_resource_custody_v3/qualification.rs",
    "hia/platform/worker_private_resource_custody_v3/qualify.py",
    "hia/platform/worker_private_resource_custody_v3/release_consumption.c",
    "hia/platform/worker_private_resource_custody_v3/rust_boundary.rs",
    "hia/platform/worker_private_resource_custody_v3/worker_private_resource_custody_v3.h",
    "hia/platform/worker_private_submission_facade_v6/README.md",
    "hia/platform/worker_private_submission_facade_v6/build.py",
    "hia/platform/worker_private_submission_facade_v6/compose.py",
    "hia/platform/worker_private_submission_facade_v6/entry.rs",
    "hia/platform/worker_private_submission_facade_v6/poison_observation.rs",
    "hia/platform/worker_private_submission_facade_v6/qualification.rs",
    "hia/platform/worker_private_submission_facade_v6/qualify.py",
    "hia/platform/worker_private_submission_static_v6/README.md",
    "hia/platform/worker_private_submission_static_v6/build.py",
    "hia/platform/worker_private_submission_static_v6/derive.py",
    "hia/platform/worker_private_submission_static_v6/package.py",
    "hia/platform/worker_private_submission_static_v6/qualify.py",
    "hia/platform/worker_proc_identity/authoring/generate_emitter.py",
    "hia/platform/worker_proc_identity/build.py",
    "hia/platform/worker_subreaper_install/original.py",
    "hia/platform/worker_task_lock/README.md",
    "hia/platform/worker_task_lock/abi.json",
    "hia/platform/worker_task_lock/adapter_linux_x64.S",
    "hia/platform/worker_task_lock/authoring/generate_emitter.py",
    "hia/platform/worker_task_lock/authoring/generate_path.py",
    "hia/platform/worker_task_lock/authoring/path_helpers.json",
    "hia/platform/worker_task_lock/build.py",
    "hia/platform/worker_task_lock/cases.py",
    "hia/platform/worker_task_lock/contract.py",
    "hia/platform/worker_task_lock/emitter.hepta",
    "hia/platform/worker_task_lock/observe.py",
    "hia/platform/worker_task_lock/original.py",
    "hia/platform/worker_task_lock/owned.map",
    "hia/platform/worker_task_lock/owner_sections.ld",
    "hia/platform/worker_task_lock/qualification/reuse_client.c",
    "hia/platform/worker_task_lock/qualify.py",
    "hia/platform/worker_task_lock/rust_reference.rs",
    "hia/platform/worker_task_lock/static_build.py",
    "hia/platform/worker_task_lock/value_qualification.py",
    "hia/platform/worker_task_lock/worker_task_lock.h",
    "hia/qualification/compiler-binding.json",
    "hia/src/bench/text.hepta",
    "hia/src/bench/workload.hepta",
    "hia/src/codec/json_number.hepta",
    "hia/src/codec/json_primitives.hepta",
    "hia/src/control_plane/core.hepta",
    "hia/src/math/binary64.hepta",
    "hia/src/oracle/values.hepta",
    "hia/src/types/request_status.hepta",
    "hia/src/worker_agent/automatic_submission_record.hepta",
    "hia/src/worker_agent/automatic_submission_record.md",
    "hia/src/worker_agent/automatic_submission_replay.hepta",
    "hia/src/worker_agent/clock_millis.hepta",
    "hia/src/worker_agent/clock_millis.md",
    "hia/src/worker_agent/commitment_hash.hepta",
    "hia/src/worker_agent/journal_ack_record_decode.hepta",
    "hia/src/worker_agent/journal_ack_record_encode.hepta",
    "hia/src/worker_agent/journal_append_policy.hepta",
    "hia/src/worker_agent/journal_log_record_encode.hepta",
    "hia/src/worker_agent/journal_state_parse.hepta",
    "hia/src/worker_agent/journal_stream_validate.hepta",
    "hia/src/worker_agent/journal_stream_validate.md",
    "hia/src/worker_agent/journal_submission_record_decode.hepta",
    "hia/src/worker_agent/journal_value_validate.hepta",
    "hia/src/worker_agent/journal_value_validate.md",
    "hia/src/worker_agent/task_lock_path.hepta",
    "hia/src/worker_agent/workflow_templates.hepta",
    "hia/tests/check_worker_private_owner_bridge.py",
    "hia/tests/native_support.py",
    "hia/tests/original_locked_graph.py",
    "hia/tests/test_elf_object_storage.py",
    "hia/tests/test_worker_audit_active_scope.py",
    "hia/tests/test_worker_automatic_submission_record.py",
    "hia/tests/test_worker_automatic_submission_replay.py",
    "hia/tests/test_worker_clock.py",
    "hia/tests/test_worker_commitment_hash.py",
    "hia/tests/test_worker_journal_ack_append.py",
    "hia/tests/test_worker_journal_ack_encode.py",
    "hia/tests/test_worker_journal_append.py",
    "hia/tests/test_worker_journal_log_append.py",
    "hia/tests/test_worker_journal_log_encode.py",
    "hia/tests/test_worker_journal_stream_validate.py",
    "hia/tests/test_worker_journal_value_validate.py",
    "hia/tests/test_worker_private_automatic_continuation_v3.py",
    "hia/tests/test_worker_private_automatic_continuation_v5.py",
    "hia/tests/test_worker_private_automatic_diagnostics_v2.py",
    "hia/tests/test_worker_private_automatic_owner_v2.py",
    "hia/tests/test_worker_private_automatic_submission.py",
    "hia/tests/test_worker_private_consumer_v3.py",
    "hia/tests/test_worker_private_manual_append.py",
    "hia/tests/test_worker_private_manual_continuation_v4.py",
    "hia/tests/test_worker_private_manual_submission.py",
    "hia/tests/test_worker_private_owner_bridge.py",
    "hia/tests/test_worker_private_submission_facade_v6.py",
    "hia/tests/test_worker_private_submission_static_v6.py",
    "hia/tests/test_worker_task_lock.py",
    "hia/tests/test_worker_workflow_templates.py",
    "hia/tests/worker_automatic_submission_record_original.py",
    "hia/tests/worker_automatic_submission_replay_original.py",
    "hia/tools/generate_worker_automatic_submission_record.py",
    "hia/tools/generate_worker_automatic_submission_replay.py",
    "hia/tools/generate_worker_clock_millis.py",
    "hia/tools/generate_worker_commitment_hash.py",
    "hia/tools/ml_dsa_original.py",
    "hia/tools/toolchain.py",
    "rust-toolchain.toml",
    "scripts/ci/project_boundary.py",
    "scripts/project-preflight.sh",
)

PINNED = {
    INVENTORY: INVENTORY_SHA256,
    RUST_EPOCH_PATH: RUST_EPOCH_SHA256,
    **{record["path"]: record["sha256"] for record in RUST_EPOCH["companion_sources"]},
    "hia/tests/rust_persistent_full_owner_probe.rs": "1dbb283796065eb3fae2e7a8349342b6b56a498ff2aa8e04efe0392e89c0b9f8",
    "hia/tests/rust_reorg_lifecycle_probe.rs": "331c441a47ad2c49a90e3b43bf521d3e3b23d021560a45d27d6c1f4674525f0e",
    "hia/tests/rust_reorg_lifecycle_live.rs": "62d35c498ce5fa3703f7a7710fa72a6a10f5916ee406c2faaf7cff7d37d29123",
    "hia/tests/persistent_full_owner_worker.py": "bbd0cf249bf97b4654bc4e4ef52f0df676769510ee556834281e852cdfe46ea8",
    "hia/tests/reorg_lifecycle_worker.py": "ee0679af2f46dbe79776621ff2784253743dde1554069b840ab5c013611c0e9f",
    "hia/src/node/reorg_lifecycle_selection.hepta": "5bc78410990ab0cb4139c167a585dceed26f648f7a4f663182307de8062edbf2",
    "hia/tests/node_history_binding_current_scope_v3.py": "95e05dcb42259b74fd5e8955f2f5ae68d48280ff815e1aeea72a65bac6306baa",
    "trillionnium/crates/trnm-pon-node/src/store/reorg_cancellation.rs": "e728928074fc586ea32e5b7e8933fa5dd668de3c8031405db2c170ac91917b1b",
    "trillionnium/crates/trnm-pon-node/src/store/reorg_cancellation/tests.rs": "2b914cba0efefed6368a5fc9a659380bfe9b2a4d15379df3cdc9ec72cd5db902",
}


def caller_paths(name):
    prefix = "hia/tests/test_node_history_" + name
    return prefix + ".py", prefix + "_current_v2.py"


SOURCES = frozenset((*PINNED, *(path for name in CALLERS for path in caller_paths(name))))


def require(condition, message):
    if not condition:
        raise ValueError("Current full Node owner: " + message)


def successor(name, raw):
    require(name in CALLERS and type(raw) is bytes, "unreviewed caller")
    expected, changes = CALLERS[name]
    require(sha256(raw).hexdigest() == expected, "complete historical caller changed")
    for before, after in changes:
        require(raw.count(before) == 1, "caller relation is not unique")
        raw = raw.replace(before, after, 1)
    return raw


def validate_rust_epoch(epoch):
    require(type(epoch) is dict and set(epoch) == {
        "schema", "baseline_parent", "baseline_tree", "current_tree", "changes", "companion_sources"
    }, "Rust epoch schema fields differ")
    require(epoch["schema"] == "trnm.node-full-owner-current-rust-epoch.v2"
            and all(type(epoch[key]) is str and re.fullmatch(r"[0-9a-f]{40}", epoch[key])
                    for key in ("baseline_parent", "baseline_tree", "current_tree")),
            "Rust epoch identities differ")
    require(type(epoch["changes"]) is list and 0 < len(epoch["changes"]) <= 64,
            "finite Rust epoch roster differs")
    names = set()
    for change in epoch["changes"]:
        require(type(change) is dict and set(change) == {"path", "before", "after"},
                "Rust epoch change fields differ")
        name = change["path"]
        require(type(name) is str and name.startswith("crates/")
                and PurePosixPath(name).as_posix() == name and ".." not in PurePosixPath(name).parts
                and not any(c in name for c in "\0\r\n\\") and name not in names,
                "noncanonical or duplicate Rust epoch path")
        names.add(name)
        for value, fields in ((change["before"], {"mode", "git_blob"}),
                              (change["after"], {"mode", "git_blob", "bytes", "sha256"})):
            if value is None:
                require(fields == {"mode", "git_blob"}, "Rust epoch cannot remove a source")
                continue
            require(type(value) is dict and set(value) == fields
                    and type(value["mode"]) is int and value["mode"] in (0o644, 0o755)
                    and type(value["git_blob"]) is str and re.fullmatch(r"[0-9a-f]{40}", value["git_blob"]),
                    "Rust epoch file identity differs")
            if "bytes" in fields:
                require(type(value["bytes"]) is int and 0 <= value["bytes"] <= 128 * 1024 * 1024
                        and type(value["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
                        "Rust epoch complete byte identity differs")
    require(type(epoch["companion_sources"]) is list, "Rust epoch companion roster differs")
    companions = set()
    for value in epoch["companion_sources"]:
        require(type(value) is dict and set(value) == {"path", "mode", "git_blob", "bytes", "sha256"},
                "Rust epoch companion fields differ")
        name = value["path"]
        require(type(name) is str and name.startswith("hia/")
                and PurePosixPath(name).as_posix() == name and ".." not in PurePosixPath(name).parts
                and not any(c in name for c in "\0\r\n\\") and name not in companions,
                "noncanonical Rust epoch companion")
        companions.add(name)
        require(type(value["mode"]) is int and value["mode"] in (0o644, 0o755)
                and type(value["bytes"]) is int and 0 <= value["bytes"] <= 128 * 1024 * 1024
                and type(value["git_blob"]) is str and re.fullmatch(r"[0-9a-f]{40}", value["git_blob"])
                and type(value["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
                "Rust epoch companion identity differs")
    return epoch


def materialize_rust_tree(root, base_tree, changes):
    entries = {}
    for item in git(root, "ls-tree", "-z", base_tree).split(b"\0"):
        if item:
            metadata, name = item.split(b"\t", 1)
            entries[name.decode()] = metadata.decode().split()
    groups = {}
    for name, after in changes.items():
        first, separator, rest = name.partition("/")
        if separator:
            groups.setdefault(first, {})[rest] = after
        else:
            entries[first] = [format(0o100000 | after["mode"], "06o"), "blob", after["git_blob"]]
    for name, nested in groups.items():
        if name in entries:
            require(entries[name][1] == "tree", "Rust epoch directory collides with a source")
            previous = entries[name][2]
        else:
            previous = execute(["git", "-C", root, "mktree", "-z"], input=b"", timeout=120).stdout.decode().strip()
        entries[name] = ["040000", "tree", materialize_rust_tree(root, previous, nested)]
    raw = b"".join((" ".join(value) + "\t" + name + "\0").encode()
                   for name, value in entries.items())
    return execute(["git", "-C", root, "mktree", "-z"], input=raw, timeout=120).stdout.decode().strip()



def declared_build_inputs(raw):
    require(type(raw) is bytes and sha256(raw).hexdigest() == INVENTORY_SHA256,
            "complete current distributed inventory differs")
    header = (b"// Embedded exact bytes. Regenerate inventory when adding native source files.\n"
              b"pub const FILES: &[(&str, &[u8])] = &[\n")
    footer = b"];\n"
    require(raw.startswith(header) and raw.endswith(footer), "inventory declaration shape differs")
    body = raw[len(header):-len(footer)]
    pattern = re.compile(
        rb'    \(\n        "([^"\n]+)",\n        include_bytes!\(concat!\(\n'
        rb'            env!\("CARGO_MANIFEST_DIR"\),\n'
        rb'            "/\.\./\.\./\.\./([^"\n]+)"\n        \)\),\n    \),\n')
    entries = list(pattern.finditer(body))
    require(b"".join(entry[0] for entry in entries) == body and len(entries) == 2220,
            "complete inventory entry roster differs")
    names = []
    for entry in entries:
        name, literal = (value.decode("ascii") for value in entry.groups())
        path = PurePosixPath(name)
        require(name == literal and not path.is_absolute() and path.as_posix() == name
                and ".." not in path.parts and name not in ("", ".")
                and not any(character in name for character in "\0\r\n\\"),
                "noncanonical declared source input")
        names.append(name)
    require(len(set(names)) == len(names), "duplicate declared source input")
    return tuple(sorted(name for name in names if not name.startswith(("trillionnium/", "config/pon/"))
                        and name not in ORIGINAL_BUILD_INPUTS))


def validate_documents(documents):
    require(type(documents) is dict and set(documents) == SOURCES, "complete caller/input roster differs")
    require(all(type(raw) is bytes for raw in documents.values()), "complete input bytes required")
    for name in CALLERS:
        old, current = caller_paths(name)
        require(documents[current] == successor(name, documents[old]), "current caller exceeds reviewed relation")
    for name, expected in PINNED.items():
        require(sha256(documents[name]).hexdigest() == expected, "unchanged full owner input differs: " + name)
    require(json.loads(documents[RUST_EPOCH_PATH]) == RUST_EPOCH, "runtime Rust epoch differs")
    validate_rust_epoch(RUST_EPOCH)
    require(declared_build_inputs(documents[INVENTORY]) == CURRENT_BUILD_INPUTS,
            "complete current auxiliary input roster differs")
    return {name: {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
            for name, raw in sorted(documents.items())}


def git_environment():
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    if "GIT_SSL_CAINFO" in os.environ:
        env["GIT_SSL_CAINFO"] = os.environ["GIT_SSL_CAINFO"]
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    return env


def execute(arguments, **kwargs):
    policy = (len(arguments) == 7
              and [str(value) for value in arguments[:5]]
              == ["git", "-C", str(ROOT), "archive", "--format=tar"]
              and str(arguments[6]) == "config/pon")
    deadline = None
    if policy:
        require(_admission is not None, "policy archive precedes complete source admission")
        parent = _admission["current"]["parent"]
        require(str(arguments[5]) in ("HEAD", parent), "policy archive selects a different parent")
        require(type(kwargs.get("timeout")) in (int, float) and kwargs["timeout"] > 0,
                "policy archive requires its original finite deadline")
        deadline = monotonic() + kwargs["timeout"]
        # Git's index attribute preload in partial clones requests unrelated
        # blobs. Keep the original archive and exact policy directory, then
        # verify every extracted byte, mode and member against the admitted HEAD.
        arguments = [*arguments[:4], "--worktree-attributes", *arguments[4:]]
    if str(arguments[0]) == "git":
        require("env" not in kwargs, "unreviewed Git environment override")
        kwargs["env"] = git_environment()
        arguments = ["git", "--no-optional-locks", "--no-replace-objects", *arguments[1:]]
    result = row.execute(arguments, **kwargs)
    if policy:
        verified = verify_policy_archive(ROOT, parent, result.stdout, deadline=deadline)
        expected = {name: record for name, record in _admission["auxiliary"]["files"].items()
                    if name.startswith("config/pon/")}
        require(verified == expected, "executed policy archive differs from complete admission")
    return result


def git(root, *arguments, timeout=120):
    return execute(["git", "-C", root, *arguments], timeout=timeout).stdout


def regular(path):
    path = Path(path)
    require(path.is_absolute() and not any(p.is_symlink() for p in (path, *path.parents)), "aliased input")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "nonregular or linked input")
    require(before.st_size <= 128 * 1024 * 1024, "single source file exceeds declared bound")

    def physical(value):
        return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink, value.st_uid,
                value.st_gid, value.st_size, value.st_mtime_ns, value.st_ctime_ns)

    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        require(physical(os.fstat(descriptor)) == physical(before), "input changed before reading")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(before.st_size + 1)
        require(physical(os.fstat(descriptor)) == physical(before)
                and physical(path.lstat()) == physical(before) and len(raw) == before.st_size,
                "input changed during read")
    finally:
        os.close(descriptor)
    return raw, physical(before)


def tree_roster(root, tree, paths=(), timeout=120):
    require(re.fullmatch(r"[0-9a-f]{40}", tree) is not None, "noncanonical complete workspace tree")
    roster = {}
    arguments = ["ls-tree", "-r", "-z", tree]
    if paths:
        arguments.extend(["--", *paths])
    for item in git(root, *arguments, timeout=timeout).split(b"\0"):
        if not item:
            continue
        head, raw_name = item.split(b"\t", 1)
        mode, kind, oid = head.decode().split()
        name = raw_name.decode()
        path = PurePosixPath(name)
        require(kind == "blob" and mode in ("100644", "100755")
                and re.fullmatch(r"[0-9a-f]{40}", oid) is not None, "nonregular complete-tree entry")
        require(not path.is_absolute() and path.as_posix() == name and ".." not in path.parts
                and name not in ("", ".") and not any(c in name for c in "\0\r\n\\")
                and name not in roster, "noncanonical complete-tree path")
        roster[name] = {"mode": int(mode, 8) & 0o777, "git_blob": oid}
    require(bool(roster), "empty complete workspace tree")
    return roster


def verify_policy_archive(root, parent, raw, deadline=None):
    require(type(raw) is bytes and len(raw) <= 1024 * 1024 * 1024,
            "policy archive exceeds declared byte bound")
    deadline = monotonic() + 30 if deadline is None else deadline

    def remaining():
        value = deadline - monotonic()
        require(value > 0, "policy archive exceeded its original deadline")
        return value

    expected = tree_roster(root, parent, ("config/pon",), timeout=remaining())
    require(all(name.startswith("config/pon/") for name in expected), "foreign policy source")
    directories = {str(directory) for name in expected for directory in PurePosixPath(name).parents
                   if str(directory) != "."}
    found, found_directories = {}, set()
    with tarfile.open(fileobj=BytesIO(raw), mode="r:") as archive:
        for member in archive.getmembers():
            remaining()
            name = member.name.rstrip("/")
            path = PurePosixPath(name)
            require(path.as_posix() == name and not path.is_absolute() and ".." not in path.parts,
                    "noncanonical policy archive member")
            if member.isdir():
                require(name in directories and name not in found_directories,
                        "policy archive directory roster differs")
                found_directories.add(name)
                continue
            require(member.isfile() and name in expected and name not in found,
                    "policy archive file roster differs")
            require(member.size <= 128 * 1024 * 1024, "policy archive member exceeds declared bound")
            data = archive.extractfile(member).read()
            original = git(root, "cat-file", "blob", expected[name]["git_blob"], timeout=remaining())
            mode = tarfile.data_filter(member, "/trnm-node-policy-validation").mode
            require(data == original and mode == expected[name]["mode"],
                    "policy file bytes or mode differs from complete HEAD")
            found[name] = {**expected[name], "bytes": len(data), "sha256": sha256(data).hexdigest()}
    require(set(found) == set(expected) and found_directories == directories,
            "complete policy archive roster differs")
    remaining()
    return found


def capture_tree(directory, roster):
    directory = Path(directory)
    require(directory.is_absolute() and not any(p.is_symlink() for p in (directory, *directory.parents)),
            "aliased complete-tree directory")
    directory = directory.resolve(strict=True)
    paths = set()
    for path in directory.rglob("*"):
        require(not path.is_symlink(), "linked complete-tree member")
        if path.is_file():
            paths.add(path.relative_to(directory).as_posix())
        else:
            require(path.is_dir(), "special complete-tree member")
    require(paths == set(roster), "complete workspace roster differs")
    records, total = {}, 0
    for name, expected in sorted(roster.items()):
        raw, physical = regular(directory / name)
        total += len(raw)
        require(total <= 1024 * 1024 * 1024, "complete workspace exceeds declared bound")
        oid = sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(oid == expected["git_blob"] and stat.S_IMODE(physical[2]) == expected["mode"],
                "whole original file bytes or mode differs: " + name)
        records[name] = {**expected, "bytes": len(raw), "sha256": sha256(raw).hexdigest(),
                         "physical": physical}
    return records


def current_snapshot(root, epoch=None):
    root = Path(root).resolve(strict=True)
    parent = git(root, "rev-parse", "HEAD").decode().strip()
    head_tree = git(root, "rev-parse", "HEAD:trillionnium").decode().strip()
    require(re.fullmatch(r"[0-9a-f]{40}", parent) is not None, "invalid actual parent")
    if epoch is None:
        git(root, "diff", "--quiet", "HEAD", "--", "trillionnium")
        git(root, "diff", "--quiet", "--cached", "HEAD", "--", "trillionnium")
        tree = head_tree
        records = capture_tree(root / "trillionnium", tree_roster(root, tree))
        result = {"parent": parent, "workspace_tree": tree, "files": records}
    else:
        validate_rust_epoch(epoch)
        base, tree = epoch["baseline_tree"], epoch["current_tree"]
        require(git(root, "rev-parse", epoch["baseline_parent"] + ":trillionnium").decode().strip() == base,
                "published Rust epoch baseline differs")
        require(head_tree in (base, tree), "actual Rust tree is outside the finite epoch")
        roster = tree_roster(root, base)
        for change in epoch["changes"]:
            name, after = change["path"], change["after"]
            require(roster.get(name) == change["before"], "Rust epoch baseline entry differs")
            raw, physical = regular(root / "trillionnium" / name)
            oid = sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(len(raw) == after["bytes"] and sha256(raw).hexdigest() == after["sha256"]
                    and stat.S_IMODE(physical[2]) == after["mode"] and oid == after["git_blob"],
                    "Rust epoch complete current source differs: " + name)
            written = execute(["git", "-C", root, "hash-object", "-w", "--stdin"],
                              input=raw, timeout=120).stdout.decode().strip()
            require(written == oid, "Rust epoch source object differs")
            roster[name] = {"mode": after["mode"], "git_blob": oid}
        prospective = materialize_rust_tree(root, base, {
            change["path"]: change["after"] for change in epoch["changes"]
        })
        require(prospective == tree and tree_roster(root, tree) == roster,
                "complete finite Rust tree differs")
        records = capture_tree(root / "trillionnium", roster)
        staged = git(root, "diff", "--cached", "--name-only", "HEAD", "--", "trillionnium").decode().splitlines()
        allowed = {"trillionnium/" + change["path"] for change in epoch["changes"]}
        require(set(staged) <= allowed, "unreviewed staged Rust source")
        if head_tree == tree:
            git(root, "diff", "--quiet", "HEAD", "--", "trillionnium")
            git(root, "diff", "--quiet", "--cached", "HEAD", "--", "trillionnium")
        for companion in epoch["companion_sources"]:
            raw, physical = regular(root / companion["path"])
            require(len(raw) == companion["bytes"] and sha256(raw).hexdigest() == companion["sha256"]
                    and stat.S_IMODE(physical[2]) == companion["mode"]
                    and sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == companion["git_blob"],
                    "current Rust epoch companion differs")
        result = {"parent": parent, "head_workspace_tree": head_tree, "workspace_tree": tree,
                  "baseline_workspace_tree": base,
                  "source_state": "committed" if head_tree == tree else "candidate",
                  "canonical_epoch_sha256": sha256(encoded(epoch)).hexdigest(), "files": records}
    require(git(root, "rev-parse", "HEAD").decode().strip() == parent
            and git(root, "rev-parse", "HEAD:trillionnium").decode().strip() == head_tree,
            "actual parent changed during complete source capture")
    return result


def auxiliary_snapshot(root, parent):
    requested = (*ORIGINAL_BUILD_INPUTS, *CURRENT_BUILD_INPUTS)
    require(len(set(requested)) == len(requested), "duplicate auxiliary source")
    roster = tree_roster(root, parent, (*requested, "config/pon"))
    require(set(requested) <= set(roster)
            and all(name in requested or name.startswith("config/pon/") for name in roster),
            "complete original and current auxiliary source roster differs")
    records, total = {}, 0
    for name, expected in sorted(roster.items()):
        raw = git(root, "cat-file", "blob", expected["git_blob"])
        total += len(raw)
        require(len(raw) <= 128 * 1024 * 1024 and total <= 1024 * 1024 * 1024,
                "complete auxiliary source exceeds declared bound")
        oid = sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(oid == expected["git_blob"], "complete auxiliary source object differs")
        records[name] = {**expected, "bytes": len(raw), "sha256": sha256(raw).hexdigest()}
    return {"parent": parent, "files": records}


def retain_historical(root):
    require(git(root, "rev-parse", HISTORICAL_COMMIT + ":trillionnium").decode().strip() == HISTORICAL_TREE,
            "published historical workspace tree differs")
    roster = tree_roster(root, HISTORICAL_TREE)
    raw = git(root, "archive", "--format=tar", HISTORICAL_TREE)
    directory = Path(tempfile.mkdtemp(prefix="trnm-full-owner-historical-"))
    view = directory / "historical-source"
    view.mkdir()
    with tarfile.open(fileobj=BytesIO(raw), mode="r:") as archive:
        require(all(member.isdir() or member.isfile() for member in archive.getmembers()),
                "nonregular historical archive entry")
        archive.extractall(view, filter="data")
    records = capture_tree(view, roster)
    require(not (view / ".git").exists(), "historical source view fabricated a repository")
    return {"historical_commit": HISTORICAL_COMMIT, "historical_tree": HISTORICAL_TREE,
            "view": str(view), "files": records, "source_only": True,
            "current_product_execution": False}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def exact_sources():
    global ORIGINAL, _admission, _proof
    source_files = {name: regular(ROOT / name) for name in SOURCES}
    documents = {name: value[0] for name, value in source_files.items()}
    callers = validate_documents(documents)
    source_files["hia/tests/node_history_full_owner_current_reference_v2.py"] = regular(Path(__file__))
    source_interval = {name: {"bytes": len(raw), "sha256": sha256(raw).hexdigest(), "physical": physical}
                       for name, (raw, physical) in sorted(source_files.items())}
    writer_scope.admit(ROOT)
    current = current_snapshot(ROOT, epoch=RUST_EPOCH)
    auxiliary = auxiliary_snapshot(ROOT, current["parent"])
    require(git(ROOT, "rev-parse", "HEAD").decode().strip() == current["parent"],
            "actual parent changed during auxiliary source capture")
    if _admission is None:
        historical = retain_historical(ROOT)
        _admission = {"schema": "trnm.node-full-owner-current-source.v2",
                      "status": "SOURCE_ADMITTED_NOT_QUALIFIED", "current": current,
                      "historical": historical, "callers": callers, "source_interval": source_interval,
                      "auxiliary": auxiliary}
        _proof = Path(historical["view"]).parent / "source-admission.json"
        raw = encoded(_admission)
        _proof.write_bytes(raw)
        print(json.dumps({"schema": _admission["schema"], "status": _admission["status"],
                          "parent": current["parent"], "current_workspace_tree": current["workspace_tree"],
                          "historical_workspace_tree": HISTORICAL_TREE,
                          "current_files": len(current["files"]), "historical_files": len(historical["files"]),
                          "current_source_state": current["source_state"],
                          "rust_epoch_file_sha256": RUST_EPOCH_SHA256,
                          "head_workspace_tree": current["head_workspace_tree"],
                          "auxiliary_files": len(auxiliary["files"]),
                          "complete_source_proof": str(_proof),
                          "complete_source_proof_sha256": sha256(raw).hexdigest()}), flush=True)
    else:
        require(current == _admission["current"] and callers == _admission["callers"]
                and source_interval == _admission["source_interval"]
                and auxiliary == _admission["auxiliary"],
                "complete current owner source interval changed")
        historical = _admission["historical"]
        require(capture_tree(historical["view"], tree_roster(ROOT, HISTORICAL_TREE)) == historical["files"],
                "complete retained historical source changed")
        require(regular(_proof)[0] == encoded(_admission), "complete source proof changed")
    ORIGINAL = current["workspace_tree"]
    return row.exact_sources()
