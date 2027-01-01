"""Exact, disjoint inventories for the finite native component suite."""
from __future__ import annotations

import hashlib
import json
import os
import re
import unittest

GROUPS = ("general", "crypto-types", "state-root", "oracle", "ml-dsa", "research")
RESEARCH_MODULE_PREFIX = "hia.tests.test_research_"
ROOT_TEST_MODULE = "hia.tests.test_state_root_adversarial."
ORACLE_MODULES = ("hia.tests.test_oracle.", "hia.tests.test_oracle_preflight.",
                  "hia.tests.test_oracle_current_v2.")
ML_DSA_MODULES = ("hia.tests.test_ml_dsa.", "hia.tests.test_ml_dsa_qualification.",
                  "hia.tests.test_pq_content_checked.",
                  "hia.tests.test_pq_tuf.",
                  "hia.tests.test_pq_tuf_owner.",
                  "hia.tests.test_pq_release_owner.",
                  "hia.tests.test_pq_release_transition.",
                  "hia.tests.test_slh_dsa_sha2_256s.", "hia.tests.test_root_v3_owner.",
                  "hia.tests.test_root_v3_stream_readback.",
                  "hia.tests.test_root_v3_revoke.", "hia.tests.test_root_v3_policy.")
CRYPTO_TYPES_MODULES = tuple("hia.tests." + name + "." for name in (
    "test_crypto", "test_ed25519", "test_ed25519_adversarial",
    "test_sha512", "test_sha512_stream", "test_request_status",
    "test_transfer", "test_transcript", "test_relay_auth_values", "test_relay_auth_preflight",
    "test_relay_auth_history",
    "test_keccak", "test_ml_dsa_poly",
))
SCHEMA = "trnm.hia.component-test-partition.v5"
LEGACY_PLAN = "legacy-six-v1"
SPLIT_PLAN = "split-bench-v1"
GENERAL_PLAN = "split-general-v1"
SETTLEMENT_PLAN = "split-general-settlement-v1"
STATE_IMPORT_PLAN = "split-general-state-import-v1"
DA_PLAN = "split-general-da-v1"
WORKER_PLAN = "split-general-worker-v1"
HEAVY_COMPONENT_PLAN = "split-heavy-components-v1"
TENSOR_READBACK_PLAN = "split-da-tensor-readback-v1"
REPEAT_TIMEOUT_PLAN = "split-repeat-timeout-v1"
RELEASE_SQLITE_PLAN = "split-general-release-sqlite-v1"
MARGIN_PLAN = "split-da-settlement-margin-v1"
LATE_SETTLEMENT_PLAN = "split-late-settlement-margin-v1"
DA_CELL_CONTENT_PLAN = "split-da-cell-content-margin-v1"
SQLITE_HELD_NODE_PLAN = "split-sqlite-held-node-margin-v1"
RUNTIME_MARGIN_PLAN = "split-checkpoint-model-history-margin-v1"
FINALITY_MARGIN_PLAN = "split-release-finality-margin-v1"
SQLITE_COLD_NODE_PLAN = "split-sqlite-node-cold-margin-v1"
PQ_ROOT_PLAN = "split-pq-root-margin-v1"
PQ_ROTATION_PLAN = "split-pq-release-rotation-margin-v1"
SNAPSHOT_PLAN = "split-state-import-snapshot-margin-v1"
PLANS = (LEGACY_PLAN, SPLIT_PLAN, GENERAL_PLAN, SETTLEMENT_PLAN, STATE_IMPORT_PLAN,
         DA_PLAN, WORKER_PLAN, HEAVY_COMPONENT_PLAN, TENSOR_READBACK_PLAN, REPEAT_TIMEOUT_PLAN,
         RELEASE_SQLITE_PLAN, MARGIN_PLAN, LATE_SETTLEMENT_PLAN, DA_CELL_CONTENT_PLAN,
         SQLITE_HELD_NODE_PLAN, RUNTIME_MARGIN_PLAN, FINALITY_MARGIN_PLAN, SQLITE_COLD_NODE_PLAN,
         PQ_ROOT_PLAN, PQ_ROTATION_PLAN, SNAPSHOT_PLAN)
SPLIT_GROUPS = (*GROUPS, "bench")
SPLIT_SCHEMA = "trnm.hia.component-test-partition.v6"
GENERAL_SHARDS = ("general-a", "general-b", "general-c")
GENERAL_GROUPS = (*GENERAL_SHARDS, *SPLIT_GROUPS[1:])
GENERAL_SCHEMA = "trnm.hia.component-test-partition.v7"
SETTLEMENT_SHARDS = (*GENERAL_SHARDS, "general-settlement")
SETTLEMENT_GROUPS = (*SETTLEMENT_SHARDS, *SPLIT_GROUPS[1:])
SETTLEMENT_SCHEMA = "trnm.hia.component-test-partition.v8"
STATE_IMPORT_SHARDS = (*SETTLEMENT_SHARDS, "general-state-import")
STATE_IMPORT_GROUPS = (*STATE_IMPORT_SHARDS, *SPLIT_GROUPS[1:])
STATE_IMPORT_SCHEMA = "trnm.hia.component-test-partition.v9"
DA_SHARDS = (*STATE_IMPORT_SHARDS, "general-da")
DA_GROUPS = (*DA_SHARDS, *SPLIT_GROUPS[1:])
DA_SCHEMA = "trnm.hia.component-test-partition.v10"
WORKER_SHARDS = (*DA_SHARDS, "general-worker")
WORKER_GROUPS = (*WORKER_SHARDS, *SPLIT_GROUPS[1:])
WORKER_SCHEMA = "trnm.hia.component-test-partition.v11"
HEAVY_COMPONENT_SHARDS = (*WORKER_SHARDS, "general-cell-model", "general-da-cell", "general-da-tensor")
HEAVY_COMPONENT_GROUPS = (*HEAVY_COMPONENT_SHARDS, *SPLIT_GROUPS[1:])
HEAVY_COMPONENT_SCHEMA = "trnm.hia.component-test-partition.v12"
TENSOR_READBACK_SHARD = "general-da-tensor-readback"
TENSOR_READBACK_SHARDS = (*HEAVY_COMPONENT_SHARDS, TENSOR_READBACK_SHARD)
TENSOR_READBACK_GROUPS = (*TENSOR_READBACK_SHARDS, *SPLIT_GROUPS[1:])
TENSOR_READBACK_SCHEMA = "trnm.hia.component-test-partition.v13"
REPEAT_TIMEOUT_MOVES = (
    ("general-checkpoint-activation", "general-a"),
    ("general-node-history", "general-b"),
    ("general-cell-values", "general-cell-model"),
    ("general-da-cell-cache", "general-da-cell"),
)
REPEAT_TIMEOUT_SHARDS = (*TENSOR_READBACK_SHARDS, *(new for new, _ in REPEAT_TIMEOUT_MOVES))
REPEAT_TIMEOUT_GROUPS = (*REPEAT_TIMEOUT_SHARDS, *SPLIT_GROUPS[1:])
REPEAT_TIMEOUT_SCHEMA = "trnm.hia.component-test-partition.v14"
RELEASE_SQLITE_SHARD = "general-release-sqlite"
RELEASE_SQLITE_SHARDS = (*REPEAT_TIMEOUT_SHARDS, RELEASE_SQLITE_SHARD)
RELEASE_SQLITE_GROUPS = (*RELEASE_SQLITE_SHARDS, *SPLIT_GROUPS[1:])
RELEASE_SQLITE_SCHEMA = "trnm.hia.component-test-partition.v15"
DA_BEP52_SHARD = "general-da-bep52"
SETTLEMENT_HELD_SHARD = "general-settlement-held-replay"
MARGIN_SHARDS = (*RELEASE_SQLITE_SHARDS, DA_BEP52_SHARD, SETTLEMENT_HELD_SHARD)
MARGIN_GROUPS = (*MARGIN_SHARDS, *SPLIT_GROUPS[1:])
MARGIN_SCHEMA = "trnm.hia.component-test-partition.v16"
LATE_SETTLEMENT_SCHEMA = "trnm.hia.component-test-partition.v17"
DA_CELL_CONTENT_SCHEMA = "trnm.hia.component-test-partition.v18"
SQLITE_HELD_NODE_SHARD = "general-sqlite-held-node"
SQLITE_HELD_NODE_SHARDS = (*MARGIN_SHARDS, SQLITE_HELD_NODE_SHARD)
SQLITE_HELD_NODE_GROUPS = (*SQLITE_HELD_NODE_SHARDS, *SPLIT_GROUPS[1:])
SQLITE_HELD_NODE_SCHEMA = "trnm.hia.component-test-partition.v19"
SQLITE_HELD_NODE_MODULE = "test_sqlite_node_lock_handoff"
RUNTIME_MARGIN_MOVES = (
    ("general-checkpoint-values", "general-a"),
    ("general-model-node-values", "general-b"),
    ("general-node-history-owner", "general-node-history"),
)
RUNTIME_MARGIN_SHARDS = (*SQLITE_HELD_NODE_SHARDS, *(new for new, _ in RUNTIME_MARGIN_MOVES))
RUNTIME_MARGIN_GROUPS = (*RUNTIME_MARGIN_SHARDS, *SPLIT_GROUPS[1:])
RUNTIME_MARGIN_SCHEMA = "trnm.hia.component-test-partition.v20"
FINALITY_VALUE_SHARD = "general-release-finality-values"
FINALITY_OWNER_SHARD = "general-release-finality-owners"
FINALITY_RAW_SHARD = "general-release-finality-raw"
FINALITY_RECEIVERS = (FINALITY_VALUE_SHARD, FINALITY_OWNER_SHARD, FINALITY_RAW_SHARD)
FINALITY_MARGIN_SHARDS = (*RUNTIME_MARGIN_SHARDS, *FINALITY_RECEIVERS)
FINALITY_MARGIN_GROUPS = (*FINALITY_MARGIN_SHARDS, *SPLIT_GROUPS[1:])
FINALITY_MARGIN_SCHEMA = "trnm.hia.component-test-partition.v21"
SQLITE_COLD_NODE_SHARD = "general-sqlite-cold-node"
SQLITE_COLD_NODE_SHARDS = (*FINALITY_MARGIN_SHARDS, SQLITE_COLD_NODE_SHARD)
SQLITE_COLD_NODE_GROUPS = (*SQLITE_COLD_NODE_SHARDS, *SPLIT_GROUPS[1:])
SQLITE_COLD_NODE_SCHEMA = "trnm.hia.component-test-partition.v22"
# Keep each complete PQ/RootV3 fixture under the original 20-minute job cap.
# Historical ML jobs already used 752/789 seconds before the new owner work;
# the current full receiver jobs still require their own measured qualification.
PQ_ROOT_RECEIVERS = ("pq-tuf", "pq-release", "root-v3")
PQ_ROOT_GROUPS = (*SQLITE_COLD_NODE_GROUPS, *PQ_ROOT_RECEIVERS)
PQ_ROOT_SCHEMA = "trnm.hia.component-test-partition.v23"
PQ_ROOT_MODULES = {
    "pq-tuf": frozenset(("test_pq_content_checked", "test_pq_tuf", "test_pq_tuf_owner")),
    "pq-release": frozenset(("test_pq_release_owner", "test_pq_release_transition")),
    "root-v3": frozenset(("test_root_v3_owner", "test_root_v3_stream_readback",
                           "test_root_v3_revoke", "test_root_v3_policy")),
}
# Full rotation/recovery retains the previous 78 methods and adds its own four.
# Its actual signed-history fixture and independent replay need a separate job.
PQ_ROTATION_SHARD = "pq-release-rotation"
PQ_ROTATION_GROUPS = (*PQ_ROOT_GROUPS, PQ_ROTATION_SHARD)
PQ_ROTATION_RECEIVERS = (*PQ_ROOT_RECEIVERS, PQ_ROTATION_SHARD)
PQ_ROTATION_SCHEMA = "trnm.hia.component-test-partition.v24"
PQ_ROTATION_MODULE = "test_pq_release_rotation"
# Hosted state-import used 1128 of 1200 seconds before snapshot semantics ran.
# Keep complete snapshot and checked-scan dependency regressions together.
# Their real NativeModule builds also bind the current checked entry to the
# shared collector; the snapshot private owner build uses a different recorder.
SNAPSHOT_SHARD = "general-state-import-snapshot"
SNAPSHOT_MODULES = ("test_state_import_snapshot_owner",
                    "test_state_import_sqlite_checked_digest",
                    "test_state_import_sqlite_commit_ack")
SNAPSHOT_GROUPS = (*PQ_ROTATION_GROUPS, SNAPSHOT_SHARD)
SNAPSHOT_SCHEMA = "trnm.hia.component-test-partition.v25"
# These independent physical Node proofs both compile a distinct pinned,
# cold test-only overlay. The already dedicated held-lock proof stays put.
SQLITE_COLD_NODE_MODULES = frozenset((
    "test_sqlite_node_lock_acquire", "test_sqlite_node_metadata",
))
FINALITY_MODULE_PREFIX = "test_release_finality_"
# The former B40 producer reached 1200s before completing finality. Keep
# complete modules together and isolate the expensive B60 full raw test
# with its raw family rather than adding it to either legacy finality lane.
FINALITY_OWNER_MODULES = frozenset((
    "availability_order", "files", "linked_shadow", "load_exact", "load_order",
    "load_precedence", "native_orchestration", "node_public", "pair",
    "phase_assemble", "public_result", "semantic_refusal",
))
FINALITY_RAW_MODULES = frozenset((
    "public_raw_order", "raw_capacity", "raw_capsule", "raw_pipeline", "raw_prepare", "raw_shadow",
))
PLAN_TRACKED_PREFIX = "# HIA component coverage plan:"
PLAN_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {SPLIT_PLAN}"
GENERAL_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {GENERAL_PLAN}"
SETTLEMENT_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {SETTLEMENT_PLAN}"
STATE_IMPORT_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {STATE_IMPORT_PLAN}"
DA_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {DA_PLAN}"
WORKER_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {WORKER_PLAN}"
HEAVY_COMPONENT_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {HEAVY_COMPONENT_PLAN}"
TENSOR_READBACK_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {TENSOR_READBACK_PLAN}"
REPEAT_TIMEOUT_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {REPEAT_TIMEOUT_PLAN}"
RELEASE_SQLITE_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {RELEASE_SQLITE_PLAN}"
MARGIN_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {MARGIN_PLAN}"
LATE_SETTLEMENT_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {LATE_SETTLEMENT_PLAN}"
DA_CELL_CONTENT_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {DA_CELL_CONTENT_PLAN}"
SQLITE_HELD_NODE_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {SQLITE_HELD_NODE_PLAN}"
RUNTIME_MARGIN_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {RUNTIME_MARGIN_PLAN}"
FINALITY_MARGIN_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {FINALITY_MARGIN_PLAN}"
SQLITE_COLD_NODE_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {SQLITE_COLD_NODE_PLAN}"
PQ_ROOT_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {PQ_ROOT_PLAN}"
PQ_ROTATION_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {PQ_ROTATION_PLAN}"
SNAPSHOT_TRACKED_LINE = f"{PLAN_TRACKED_PREFIX} {SNAPSHOT_PLAN}"

# Keep complete unittest modules together, including their shared fixtures.
GENERAL_A_LAST = "test_control_guard"
GENERAL_B_LAST = "test_release_file_descriptor"
# Relieve the measured expensive early Settlement block without moving the
# tail's SHA-word and Task evidence owners or the rest of the general suite.
SETTLEMENT_PREFIX = "test_settlement_"
SETTLEMENT_LAST = "test_settlement_held_variable_stream_replay"
# The entire actual General C family, not the separate maximal State-root job.
STATE_IMPORT_PREFIX = "test_state_import_"
# Complete original General B DA family; no ownership change for unrelated B modules.
DA_PREFIX = "test_da_"
# Complete late General C Worker audit family; Task/SHA evidence stays on C.
WORKER_PREFIX = "test_worker_"
# Isolate the timed Cell model/release sequence; other A owners keep their
# existing jobs. DA tensor and other Cell data suites retain complete modules.
CELL_MODEL_FIRST = "test_cell_model_"
CELL_PREFIX = "test_cell_"
DA_CELL_PREFIX = "test_da_cell_"
DA_TENSOR_PREFIX = "test_da_cell_tensor_"
# Hosted exact source 70d762fc, run 46607957661: module log intervals 160.7,
# 122.6 and 120.4 seconds. Keep all methods sharing each fixture together.
DA_TENSOR_READBACK_MODULES = frozenset((
    "test_da_cell_tensor_reader_readback_layout",
    "test_da_cell_tensor_reader_readback_four",
    "test_da_cell_tensor_reader_readback_selected",
))
# Exact module groups seen in both hosted cancellations (push 46654165399,
# PR 46654207069). Preserve edition/source-bound fixtures as whole modules.
CELL_VALUE_MODULES = frozenset((
    "test_cell_model_artifact", "test_cell_model_canonical", "test_cell_policy_value",
    "test_cell_source_snippet", "test_cell_state_optimizer", "test_cell_state_value",
))
# Paired exact-source run 46675641504 (push) and 46675690144 (PR):
# 507/352 s across the DA prefix and 476/465 s in the held replay methods.
# Keep complete module fixtures together; do not move new prefix matches.
DA_BEP52_MODULES = frozenset((
    "test_da_availability_certificate_verify",
    "test_da_bep52_bencode_access",
    "test_da_bep52_bencode_prefix",
    "test_da_bep52_binding_value",
    "test_da_bep52_chunk_proof",
    "test_da_bep52_magnet_value",
    "test_da_bep52_metainfo",
    "test_da_bep52_piece_compare",
    "test_da_chunk_bound_inclusion",
    "test_da_chunk_inclusion_path",
))
SETTLEMENT_HELD_MODULES = frozenset((
    "test_settlement_held_first_replay",
    "test_settlement_held_variable_cursor_dispatch",
    "test_settlement_held_variable_first_replay",
    "test_settlement_held_variable_linear_replay",
))
# Paired General C runs on 7f4edeb completed this exact module group in
# roughly 272 s (push job 142821875578) and 219 s (PR job 142822041026).
# Keep these existing suites together with the now smaller Settlement job,
# without moving the independent held-replay, SHA, or Task metadata owners.
LATE_SETTLEMENT_MODULES = frozenset((
    "test_settlement_identity_journal_read",
    "test_settlement_journal_prefix_hashes",
    "test_settlement_journal_read",
    "test_settlement_kernel_state_shape",
    "test_settlement_marker_read",
    "test_settlement_metadata_read",
    "test_settlement_operation_read",
    "test_settlement_read_only_uri",
    "test_settlement_receipt_command_id",
    "test_settlement_rollup_command_id",
    "test_settlement_schema_read",
    "test_settlement_settle_command_id",
    "test_settlement_state_id",
    "test_settlement_state_root_read",
    "test_settlement_store_path_preflight",
    "test_settlement_terminal_join",
    "test_settlement_transition_receipt_decode",
))
# Exact DA Cell job 143036347149 (push #329) timed out; these six
# completed suites took about 244 s there and 256 s in PR job 142944280456.
# Adjacent same-run DA Cell Cache completed in 381 s. Keep the measured
# whole modules together; never assign future modules by prefix.
DA_CELL_CONTENT_MODULES = frozenset((
    "test_da_cell_content_claim_verify",
    "test_da_cell_content_closure_observe",
    "test_da_cell_content_closure_value",
    "test_da_cell_content_manifest_construct",
    "test_da_cell_content_manifest_observe",
    "test_da_cell_content_manifest_value",
))
# Exact 987491fc push jobs 144152579937 / 144152580615 and PR job
# 144165472150 completed their 167 / 327 / 24 methods but exhausted the
# unchanged 20-minute total job budget. Move only these measured whole
# modules (about 550 / 339 / 418 s); preserve future-module ownership.
RUNTIME_MARGIN_MODULES = {
    "general-checkpoint-values": frozenset((
        "test_checkpoint_tile_assemble",
        "test_checkpoint_tile_checkpoint_extract",
        "test_checkpoint_tile_context_binding",
        "test_checkpoint_tile_descriptor_value",
        "test_checkpoint_tile_model_binding",
        "test_checkpoint_tile_model_numeric",
        "test_checkpoint_tile_policy_value",
        "test_checkpoint_tile_quantize",
        "test_checkpoint_tile_tensor_header",
    )),
    "general-model-node-values": frozenset((
        "test_model_source_revision",
        "test_model_source_v6_values",
        "test_model_tasks_root",
        "test_node_admission_readback",
        "test_node_delta_cli",
        "test_node_resource_profile",
        "test_node_resource_request",
        "test_node_resource_snapshot_fold",
        "test_node_resource_vector",
        "test_node_settings",
        "test_node_settings_memory",
    )),
    "general-node-history-owner": frozenset((
        "test_node_history_persistent_full_owner",
        "test_node_history_persistent_state_merge_head",
        "test_node_history_reorg_lifecycle_live",
        "test_node_history_reorg_lifecycle_selection",
    )),
}
# The complete derive owner took about 257 seconds independently. The
# observed checkpoint-values job used 461 seconds; keep the full new module
# there without adding it to the already crowded state-import job.
DERIVE_OWNER_MODULE = "test_state_import_derive_owner"
DERIVE_OWNER_SHARD = "general-checkpoint-values"
# The new complete evidence fixture took 504 seconds in development. Keep
# it with the measured 339-second model/value receiver, preserving every
# existing module and the original 32 groups and 20-minute job budgets.
MODEL_EVIDENCE_ADMISSION_MODULE = "test_model_evidence_admission_owner"
MODEL_EVIDENCE_ADMISSION_SHARD = "general-model-node-values"
# Keep each new complete fixture explicit; whole-job timing is verified separately.
MODEL_CONTRIBUTION_MODULES = frozenset((
    "test_model_contribution_owner", "test_model_contribution_sha",
    "test_model_contribution_values", "test_model_contribution_literals",
))
SHA_WORD_GROUPS = frozenset(("general", "general-c"))


def groups_for(plan):
    need(plan in PLANS, "Unknown component coverage plan")
    return {LEGACY_PLAN: GROUPS, SPLIT_PLAN: SPLIT_GROUPS,
            GENERAL_PLAN: GENERAL_GROUPS, SETTLEMENT_PLAN: SETTLEMENT_GROUPS,
            STATE_IMPORT_PLAN: STATE_IMPORT_GROUPS, DA_PLAN: DA_GROUPS,
            WORKER_PLAN: WORKER_GROUPS, HEAVY_COMPONENT_PLAN: HEAVY_COMPONENT_GROUPS,
            TENSOR_READBACK_PLAN: TENSOR_READBACK_GROUPS,
            REPEAT_TIMEOUT_PLAN: REPEAT_TIMEOUT_GROUPS, RELEASE_SQLITE_PLAN: RELEASE_SQLITE_GROUPS,
            MARGIN_PLAN: MARGIN_GROUPS, LATE_SETTLEMENT_PLAN: MARGIN_GROUPS,
            DA_CELL_CONTENT_PLAN: MARGIN_GROUPS, SQLITE_HELD_NODE_PLAN: SQLITE_HELD_NODE_GROUPS,
            RUNTIME_MARGIN_PLAN: RUNTIME_MARGIN_GROUPS, FINALITY_MARGIN_PLAN: FINALITY_MARGIN_GROUPS,
            SQLITE_COLD_NODE_PLAN: SQLITE_COLD_NODE_GROUPS,
            PQ_ROOT_PLAN: PQ_ROOT_GROUPS, PQ_ROTATION_PLAN: PQ_ROTATION_GROUPS,
            SNAPSHOT_PLAN: SNAPSHOT_GROUPS}[plan]


def source_plan(root):
    """Select from the tracked source contract, never from downloaded artifacts."""
    path = root / ".github/workflows/hia-native-migration.yml"
    need(path.is_file() and not path.is_symlink(), "Missing exact component workflow")
    lines = [line.strip() for line in path.read_text().splitlines()
             if line.strip().startswith(PLAN_TRACKED_PREFIX)]
    need(lines in ([], [PLAN_TRACKED_LINE], [GENERAL_TRACKED_LINE], [SETTLEMENT_TRACKED_LINE],
                   [STATE_IMPORT_TRACKED_LINE], [DA_TRACKED_LINE], [WORKER_TRACKED_LINE],
                   [HEAVY_COMPONENT_TRACKED_LINE], [TENSOR_READBACK_TRACKED_LINE],
                   [REPEAT_TIMEOUT_TRACKED_LINE], [RELEASE_SQLITE_TRACKED_LINE], [MARGIN_TRACKED_LINE],
                   [LATE_SETTLEMENT_TRACKED_LINE], [DA_CELL_CONTENT_TRACKED_LINE], [SQLITE_HELD_NODE_TRACKED_LINE],
                   [RUNTIME_MARGIN_TRACKED_LINE], [FINALITY_MARGIN_TRACKED_LINE], [SQLITE_COLD_NODE_TRACKED_LINE],
                   [PQ_ROOT_TRACKED_LINE], [PQ_ROTATION_TRACKED_LINE], [SNAPSHOT_TRACKED_LINE]),
         "Invalid component coverage plan in source")
    return {(): LEGACY_PLAN, (PLAN_TRACKED_LINE,): SPLIT_PLAN,
            (GENERAL_TRACKED_LINE,): GENERAL_PLAN,
            (SETTLEMENT_TRACKED_LINE,): SETTLEMENT_PLAN,
            (STATE_IMPORT_TRACKED_LINE,): STATE_IMPORT_PLAN,
            (DA_TRACKED_LINE,): DA_PLAN,
            (WORKER_TRACKED_LINE,): WORKER_PLAN,
            (HEAVY_COMPONENT_TRACKED_LINE,): HEAVY_COMPONENT_PLAN,
            (TENSOR_READBACK_TRACKED_LINE,): TENSOR_READBACK_PLAN,
            (REPEAT_TIMEOUT_TRACKED_LINE,): REPEAT_TIMEOUT_PLAN,
            (RELEASE_SQLITE_TRACKED_LINE,): RELEASE_SQLITE_PLAN,
            (MARGIN_TRACKED_LINE,): MARGIN_PLAN,
            (LATE_SETTLEMENT_TRACKED_LINE,): LATE_SETTLEMENT_PLAN,
            (DA_CELL_CONTENT_TRACKED_LINE,): DA_CELL_CONTENT_PLAN,
            (SQLITE_HELD_NODE_TRACKED_LINE,): SQLITE_HELD_NODE_PLAN,
            (RUNTIME_MARGIN_TRACKED_LINE,): RUNTIME_MARGIN_PLAN,
            (FINALITY_MARGIN_TRACKED_LINE,): FINALITY_MARGIN_PLAN,
            (SQLITE_COLD_NODE_TRACKED_LINE,): SQLITE_COLD_NODE_PLAN,
            (PQ_ROOT_TRACKED_LINE,): PQ_ROOT_PLAN,
            (PQ_ROTATION_TRACKED_LINE,): PQ_ROTATION_PLAN,
            (SNAPSHOT_TRACKED_LINE,): SNAPSHOT_PLAN}[tuple(lines)]


def source_bound_plan(root, requested):
    observed = source_plan(root)
    need(requested is None or requested == observed, "Requested component plan differs from tracked source")
    return observed


def need(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def object_hash(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def same(left, right):
    return canonical(left) == canonical(right)


def group_for(identifier, plan=LEGACY_PLAN):
    groups_for(plan)
    need(type(identifier) is str and identifier.startswith("hia.tests.")
         and all(part.isidentifier() for part in identifier.split(".")),
         "Noncanonical component test identity")
    from hia.tools.mempool_typed_phases_current_route_v3 import historical_partition_identity as m05_v3_identity
    prior = m05_v3_identity(identifier)
    if prior is not None:
        return group_for(prior, plan)
    from hia.tools.worker_node_public577_source_route_v1 import historical_partition_identity as worker_node_identity
    prior = worker_node_identity(identifier)
    if prior is not None:
        return group_for(prior, plan)
    from hia.tools.node_history_binding_current_route_v2 import historical_partition_identity
    prior=historical_partition_identity(identifier)
    if prior is not None:
        return group_for(prior,plan)
    from hia.tools.node_history_persistent_current_route_v2 import historical_partition_identity as persistent_identity
    prior = persistent_identity(identifier)
    if prior is not None:
        return group_for(prior, plan)
    from hia.tools.node_history_binding_current_route_v3 import historical_partition_identity as reader_identity
    prior = reader_identity(identifier)
    if prior is not None:
        return group_for(prior, plan)
    from hia.tools.node_history_legacy_kv_current_route_v2 import historical_partition_identity as legacy_kv_identity
    prior = legacy_kv_identity(identifier)
    if prior is not None:
        return group_for(prior, plan)
    from hia.tools.node_history_full_owner_current_route_v2 import historical_partition_identity as full_owner_identity
    prior = full_owner_identity(identifier)
    if prior is not None:
        return group_for(prior, plan)
    if identifier.startswith("hia.tests.m05_local_pool_policy_current_v2."):
        # Keep the exact successor in the old M05 policy's partition only.
        # The discovered/executed test identity itself remains current.
        return group_for(identifier.replace("hia.tests.m05_local_pool_policy_current_v2.",
                                            "hia.tests.test_m05_local_pool_policy.",1),plan)
    if identifier.startswith(("hia.tests.node_resource_snapshot_fold_historical_current_v2.",
                              "hia.tests.test_node_resource_snapshot_fold_live_pair_current_v2.",
                              "hia.tests.test_node_resource_snapshot_historical_source_v2.")):
        # Preserve the existing historical projection's partition assignment,
        # without relabeling any actual current or historical test identity.
        return group_for("hia.tests.test_node_resource_snapshot_fold.NodeResourceSnapshotFold."
                         "test_actual_original_projection_and_atomic_borrowed_buffers",plan)
    if plan == SNAPSHOT_PLAN:
        if identifier.split(".")[2] in SNAPSHOT_MODULES:
            return SNAPSHOT_SHARD
        return group_for(identifier, PQ_ROTATION_PLAN)
    if plan == PQ_ROTATION_PLAN:
        if identifier.split(".")[2] == PQ_ROTATION_MODULE:
            return PQ_ROTATION_SHARD
        return group_for(identifier, PQ_ROOT_PLAN)
    if plan == PQ_ROOT_PLAN:
        module = identifier.split(".")[2]
        for receiver, modules in PQ_ROOT_MODULES.items():
            if module in modules:
                return receiver
        return group_for(identifier, SQLITE_COLD_NODE_PLAN)
    if identifier.startswith(ROOT_TEST_MODULE):
        return "state-root"
    if identifier.startswith(CRYPTO_TYPES_MODULES):
        return "crypto-types"
    if identifier.startswith(ORACLE_MODULES):
        return "oracle"
    if identifier.startswith(ML_DSA_MODULES):
        return "ml-dsa"
    # Own the complete test_research_* family, including new command/owner
    # modules. Discovery and actual start/finish records remain mandatory.
    if identifier.startswith(RESEARCH_MODULE_PREFIX):
        return "research"
    module = identifier.split(".")[2]
    if plan == SQLITE_COLD_NODE_PLAN:
        if module == MODEL_EVIDENCE_ADMISSION_MODULE or module in MODEL_CONTRIBUTION_MODULES:
            return MODEL_EVIDENCE_ADMISSION_SHARD
        previous = group_for(identifier, FINALITY_MARGIN_PLAN)
        if previous == RELEASE_SQLITE_SHARD and module in SQLITE_COLD_NODE_MODULES:
            return SQLITE_COLD_NODE_SHARD
        return previous
    if plan == FINALITY_MARGIN_PLAN:
        previous = group_for(identifier, RUNTIME_MARGIN_PLAN)
        if previous != RELEASE_SQLITE_SHARD or not module.startswith(FINALITY_MODULE_PREFIX):
            return previous
        family = module.removeprefix(FINALITY_MODULE_PREFIX)
        if family in FINALITY_RAW_MODULES:
            return FINALITY_RAW_SHARD
        if family in FINALITY_OWNER_MODULES:
            return FINALITY_OWNER_SHARD
        return FINALITY_VALUE_SHARD
    if plan == RUNTIME_MARGIN_PLAN:
        previous = group_for(identifier, SQLITE_HELD_NODE_PLAN)
        if previous == "general-state-import" and module == DERIVE_OWNER_MODULE:
            return DERIVE_OWNER_SHARD
        # Keep the new complete RootState fixture out of General C, whose
        # exact f6 hosted job already used 1102 of the original 1200 seconds.
        if previous == "general-c" and module == "test_root_state_codec":
            return RELEASE_SQLITE_SHARD
        # Keep this complete new value fixture with the shared locked Service oracle.
        if previous == "general-c" and module == "test_task_operation_binding_v2":
            return "general-settlement"
        for receiver, donor in RUNTIME_MARGIN_MOVES:
            if previous == donor and module in RUNTIME_MARGIN_MODULES[receiver]:
                return receiver
        return previous
    if plan == SQLITE_HELD_NODE_PLAN:
        previous = group_for(identifier, DA_CELL_CONTENT_PLAN)
        if previous == RELEASE_SQLITE_SHARD and module == SQLITE_HELD_NODE_MODULE:
            return SQLITE_HELD_NODE_SHARD
        return previous
    if plan == DA_CELL_CONTENT_PLAN:
        previous = group_for(identifier, LATE_SETTLEMENT_PLAN)
        if previous == "general-da-cell" and module in DA_CELL_CONTENT_MODULES:
            return "general-da-cell-cache"
        return previous
    if plan == LATE_SETTLEMENT_PLAN:
        previous = group_for(identifier, MARGIN_PLAN)
        if previous == "general-c" and module in LATE_SETTLEMENT_MODULES:
            return "general-settlement"
        return previous
    if plan == MARGIN_PLAN:
        previous = group_for(identifier, RELEASE_SQLITE_PLAN)
        if previous == "general-da" and module in DA_BEP52_MODULES:
            return DA_BEP52_SHARD
        if previous == "general-settlement" and module in SETTLEMENT_HELD_MODULES:
            return SETTLEMENT_HELD_SHARD
        return previous
    if plan == RELEASE_SQLITE_PLAN:
        # Paired exact-source hosted runs 46675641504 and 46675690144 put
        # ~372–405 s in these General C families. Keep all module fixtures
        # together and keep the Task Archive and SHA evidence owners on C.
        previous = group_for(identifier, REPEAT_TIMEOUT_PLAN)
        if previous == "general-c" and module.startswith(("test_release_", "test_sqlite_")):
            return RELEASE_SQLITE_SHARD
        return previous
    if plan == REPEAT_TIMEOUT_PLAN:
        previous = group_for(identifier, TENSOR_READBACK_PLAN)
        if previous == "general-a" and module.startswith("test_checkpoint_tile_activation_"):
            return "general-checkpoint-activation"
        if previous == "general-b" and module.startswith("test_node_history_"):
            return "general-node-history"
        if previous == "general-cell-model" and module in CELL_VALUE_MODULES:
            return "general-cell-values"
        if previous == "general-da-cell" and (
                module.startswith("test_da_cell_cache_payload_")
                or module == "test_da_cell_complete_version_content"):
            return "general-da-cell-cache"
        return previous
    if plan != LEGACY_PLAN and module.startswith("test_bench_"):
        return "bench"
    if plan == TENSOR_READBACK_PLAN and module in DA_TENSOR_READBACK_MODULES:
        return TENSOR_READBACK_SHARD
    if plan in (HEAVY_COMPONENT_PLAN, TENSOR_READBACK_PLAN):
        if module.startswith(DA_TENSOR_PREFIX):
            return "general-da-tensor"
        if module.startswith(DA_CELL_PREFIX):
            return "general-da-cell"
        if module.startswith(CELL_PREFIX) and module >= CELL_MODEL_FIRST:
            return "general-cell-model"
    if plan in (GENERAL_PLAN, SETTLEMENT_PLAN, STATE_IMPORT_PLAN, DA_PLAN, WORKER_PLAN, HEAVY_COMPONENT_PLAN, TENSOR_READBACK_PLAN):
        if plan in (DA_PLAN, WORKER_PLAN, HEAVY_COMPONENT_PLAN, TENSOR_READBACK_PLAN) and module.startswith(DA_PREFIX):
            return "general-da"
        if module <= GENERAL_A_LAST:
            return "general-a"
        if module <= GENERAL_B_LAST:
            return "general-b"
        if (plan in (SETTLEMENT_PLAN, STATE_IMPORT_PLAN, DA_PLAN, WORKER_PLAN, HEAVY_COMPONENT_PLAN, TENSOR_READBACK_PLAN)
                and module.startswith(SETTLEMENT_PREFIX) and module <= SETTLEMENT_LAST):
            return "general-settlement"
        if (plan in (STATE_IMPORT_PLAN, DA_PLAN, WORKER_PLAN, HEAVY_COMPONENT_PLAN, TENSOR_READBACK_PLAN)
                and module.startswith(STATE_IMPORT_PREFIX)):
            return "general-state-import"
        if plan in (WORKER_PLAN, HEAVY_COMPONENT_PLAN, TENSOR_READBACK_PLAN) and module.startswith(WORKER_PREFIX):
            return "general-worker"
        return "general-c"
    return "general"


def descriptor(identifiers, group, plan=LEGACY_PLAN):
    groups = groups_for(plan)
    need(group in (*groups, "all"), "Unknown component shard")
    need(type(identifiers) is list and identifiers, "Empty component discovery")
    for identifier in identifiers:
        group_for(identifier, plan)
    need(len(identifiers) == len(set(identifiers)), "Duplicate discovered component test")
    ordered = sorted(identifiers)
    need({group_for(identifier, plan) for identifier in ordered} == set(groups),
         "All complete component partitions are required")
    selected = [identifier for identifier in ordered
                if group == "all" or group_for(identifier, plan) == group]
    return {"schema": {LEGACY_PLAN: SCHEMA, SPLIT_PLAN: SPLIT_SCHEMA,
                       GENERAL_PLAN: GENERAL_SCHEMA, SETTLEMENT_PLAN: SETTLEMENT_SCHEMA,
                       STATE_IMPORT_PLAN: STATE_IMPORT_SCHEMA, DA_PLAN: DA_SCHEMA,
                       WORKER_PLAN: WORKER_SCHEMA, HEAVY_COMPONENT_PLAN: HEAVY_COMPONENT_SCHEMA,
                       TENSOR_READBACK_PLAN: TENSOR_READBACK_SCHEMA,
                       REPEAT_TIMEOUT_PLAN: REPEAT_TIMEOUT_SCHEMA,
                       RELEASE_SQLITE_PLAN: RELEASE_SQLITE_SCHEMA,
                       MARGIN_PLAN: MARGIN_SCHEMA,
                       LATE_SETTLEMENT_PLAN: LATE_SETTLEMENT_SCHEMA,
                       DA_CELL_CONTENT_PLAN: DA_CELL_CONTENT_SCHEMA,
                       SQLITE_HELD_NODE_PLAN: SQLITE_HELD_NODE_SCHEMA,
                       RUNTIME_MARGIN_PLAN: RUNTIME_MARGIN_SCHEMA,
                       FINALITY_MARGIN_PLAN: FINALITY_MARGIN_SCHEMA,
                       SQLITE_COLD_NODE_PLAN: SQLITE_COLD_NODE_SCHEMA,
                       PQ_ROOT_PLAN: PQ_ROOT_SCHEMA, PQ_ROTATION_PLAN: PQ_ROTATION_SCHEMA,
                       SNAPSHOT_PLAN: SNAPSHOT_SCHEMA}[plan],
            "group": group, "groups": list(groups),
            "discovered_tests": ordered, "discovered_sha256": object_hash(ordered),
            "selected_tests": selected, "selected_sha256": object_hash(selected)}


def flatten(suite):
    cases = []
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            cases.extend(flatten(item))
        else:
            need(isinstance(item, unittest.TestCase), "Unexpected discovered test object")
            need(type(item).__module__ != "unittest.loader",
                 "Failed test import cannot be removed by partitioning")
            cases.append(item)
    need(suite.countTestCases() == len(cases),
         "Discovered suite hides tests from iteration")
    yield from cases


def select_cases(suite, identifiers):
    """Keep custom run/cleanup boundaries when selecting exact collected cases."""
    cases = list(flatten(suite))
    known = [case.id() for case in cases]
    need(len(known) == len(set(known)), "Duplicate discovered component test")
    need(type(identifiers) is list and all(type(name) is str for name in identifiers)
         and len(identifiers) == len(set(identifiers))
         and set(identifiers) <= set(known), "Selected component roster differs")
    positions = {name: index for index, name in enumerate(identifiers)}

    def units(node):
        if not isinstance(node, unittest.TestSuite):
            return [node] if node.id() in positions else []
        names = [case.id() for case in flatten(node)]
        picked = [name for name in names if name in positions]
        if not picked:
            return []
        if type(node).run is not unittest.TestSuite.run:
            need(len(picked) == len(names)
                 and sorted(picked, key=positions.get) == names,
                 "Cannot split or reorder a guarded component suite")
            return [node]
        return [unit for item in node for unit in units(item)]

    chosen = units(suite)
    chosen.sort(key=lambda unit: min(positions[case.id()] for case in flatten(unit))
                if isinstance(unit, unittest.TestSuite) else positions[unit.id()])
    selected = unittest.TestSuite(chosen)
    need([case.id() for case in flatten(selected)] == identifiers,
         "Selected component order would detach a suite lifecycle")
    return selected


def replace_cases(suite, replacements):
    """Replace exact ordinary cases while retaining every guarded run boundary."""
    cases = list(flatten(suite))
    known = [case.id() for case in cases]
    need(len(known) == len(set(known)), "Duplicate discovered component test")
    need(type(replacements) is dict
         and all(type(name) is str for name in replacements)
         and set(replacements) <= set(known)
         and all(isinstance(case, unittest.TestCase) for case in replacements.values()),
         "Replacement component roster differs")
    replacement_cases = list(flatten(unittest.TestSuite(replacements.values())))
    need(len(replacement_cases) == len(replacements),
         "Replacement component cases differ")
    expected = [replacements.get(case.id(), case) for case in cases]
    identifiers = [case.id() for case in expected]
    need(len(identifiers) == len(set(identifiers)),
         "Duplicate replacement component test")
    if not replacements:
        return suite

    def visit(node):
        if not isinstance(node, unittest.TestSuite):
            return replacements.get(node.id(), node)
        if type(node).run is not unittest.TestSuite.run:
            names = {case.id() for case in flatten(node)}
            need(not names.intersection(replacements),
                 "Cannot replace tests inside a guarded component suite")
            return node
        return unittest.TestSuite(visit(item) for item in node)

    selected = visit(suite)
    need(list(flatten(selected)) == expected,
         "Replacement component order would detach a suite lifecycle")
    return selected


def select_suite(suite, group="all", plan=LEGACY_PLAN):
    cases = list(flatten(suite))
    partition = descriptor([case.id() for case in cases], group, plan)
    selected = set(partition["selected_tests"])
    ordered = [case.id() for case in cases if case.id() in selected]
    return select_cases(suite, ordered), partition


class ObservedResult(unittest.TextTestResult):
    """Record actual execution and flush failure details before a job can time out."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started_tests = []
        self.finished_tests = []

    def startTest(self, test):
        self.started_tests.append(test.id())
        super().startTest(test)

    def stopTest(self, test):
        self.finished_tests.append(test.id())
        super().stopTest(test)

    def _emit_diagnostic(self, kind, entry):
        test, traceback = entry
        self.stream.writeln(f"Immediate component {kind}: {test.id()}")
        self.stream.write(traceback)
        if not traceback.endswith("\n"):
            self.stream.writeln()
        self.stream.flush()

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._emit_diagnostic("failure", self.failures[-1])

    def addError(self, test, err):
        super().addError(test, err)
        self._emit_diagnostic("error", self.errors[-1])

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            failure = issubclass(err[0], test.failureException)
            self._emit_diagnostic("failure" if failure else "error",
                                  (self.failures if failure else self.errors)[-1])


def record_completion(partition, result):
    selected = partition["selected_tests"]
    started = list(result.started_tests)
    finished = list(result.finished_tests)
    complete = (type(result.testsRun) is int and result.testsRun == len(selected)
                and len(started) == len(finished) == len(selected)
                and sorted(started) == sorted(finished) == selected)
    return {**partition, "started_tests": started, "finished_tests": finished,
            "all_selected_completed": complete}


def validate_completion(value, identifiers, group, tests_run, plan=LEGACY_PLAN):
    need(type(value) is dict, "Missing actual component partition")
    expected = descriptor(identifiers, group, plan)
    need(set(value) == set(expected) | {
        "started_tests", "finished_tests", "all_selected_completed"},
        "Unexpected component partition fields")
    need(same({key: value[key] for key in expected}, expected),
         "Discovered or selected component roster differs")
    selected = expected["selected_tests"]
    for key in ("started_tests", "finished_tests"):
        observed = value[key]
        need(type(observed) is list and all(type(item) is str for item in observed)
             and len(observed) == len(selected) and sorted(observed) == selected,
             "Missing, repeated or unassigned actual component execution")
    need(value["all_selected_completed"] is True and type(tests_run) is int
         and tests_run == len(selected), "Incomplete actual component execution")
    return selected


def validate_lineage(value):
    need(type(value) is dict and set(value) == {"git_head", "run_id", "attempt"},
         "Incomplete component CI lineage")
    need(type(value["git_head"]) is str
         and re.fullmatch(r"[0-9a-f]{40}", value["git_head"]) is not None,
         "Invalid component commit")
    need(type(value["run_id"]) is str
         and re.fullmatch(r"[1-9][0-9]*", value["run_id"]) is not None,
         "Invalid component run")
    need(type(value["attempt"]) is int and value["attempt"] > 0,
         "Invalid component run attempt")
    return value


def lineage(environ=None, *, required=False):
    env = os.environ if environ is None else environ
    keys = ("TRNM_EXPECTED_SOURCE_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")
    if not any(env.get(key) for key in keys) and not required:
        return None
    need(all(type(env.get(key)) is str and env[key] for key in keys),
         "Partial component CI lineage")
    need(re.fullmatch(r"[1-9][0-9]*", env[keys[2]]) is not None,
         "Invalid actual component attempt")
    return validate_lineage({"git_head": env[keys[0]], "run_id": env[keys[1]],
                             "attempt": int(env[keys[2]])})
