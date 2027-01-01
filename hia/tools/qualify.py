#!/usr/bin/env python3
"""Run finite native migration qualification and retain exact source bindings."""
from __future__ import annotations

import argparse
from collections import Counter
from contextvars import ContextVar
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
from types import SimpleNamespace
import unittest
from weakref import WeakKeyDictionary

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from hia.tools.component_partition import (
    PQ_ROTATION_RECEIVERS, SQLITE_COLD_NODE_SHARDS, SNAPSHOT_SHARD, PLANS, SPLIT_GROUPS,
    ObservedResult, lineage, record_completion, select_suite, source_bound_plan,
)
RUST_ORACLES = ("TRNM_HIA_RUST_REFERENCE", "TRNM_HIA_RUST_PROTOCOL_REFERENCE",
                "TRNM_HIA_RUST_CHECKPOINT_REFERENCE", "TRNM_HIA_RUST_CRYPTO_REFERENCE",
                "TRNM_HIA_RUST_STATE_REFERENCE")
ML_DSA_ORACLE = "TRNM_HIA_RUST_ML_DSA_REFERENCE"


def rust_oracle_names(group):
    if group not in (*SPLIT_GROUPS, *SQLITE_COLD_NODE_SHARDS, *PQ_ROTATION_RECEIVERS, SNAPSHOT_SHARD, "all"):
        raise ValueError("Unknown component shard")
    return (*RUST_ORACLES, ML_DSA_ORACLE) if group in ("ml-dsa", "all") else RUST_ORACLES


ORACLE_FENCE_SCHEMA = "trnm.hia.native-qualification.v2"


def oracle_snapshot(group, environ=None):
    """Bind the executable bytes and local file identity before and after a shard."""
    from hia.tests.native_support import unlinked_path

    env = os.environ if environ is None else environ
    result = {}
    def fingerprint(info):
        return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
                info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    for key in rust_oracle_names(group):
        if not env.get(key):
            continue
        path = unlinked_path(env[key])
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or not info.st_mode & 0o111
                    or info.st_nlink != 1 or info.st_size <= 0):
                raise ValueError("Original Rust oracle must be a nonempty unlinked executable: " + key)
            identity = fingerprint(info)
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            if identity != fingerprint(os.fstat(stream.fileno())) or identity != fingerprint(path.lstat()):
                raise ValueError("Original Rust oracle changed during measurement: " + key)
        result[key] = (str(path), identity, checksum)
    return result


def oracle_records(snapshot):
    return {key: {"executable_sha256": value[2]} for key, value in snapshot.items()}


def pinned_rust_oracles(group, environ=None):
    """ML-DSA uses its actual freshly qualified private adapter and explicit pin."""
    env = os.environ if environ is None else environ
    if ML_DSA_ORACLE not in rust_oracle_names(group):
        return {}
    expected = env.get(ML_DSA_ORACLE + "_SHA256")
    path = env.get(ML_DSA_ORACLE)
    if (type(expected) is not str or re.fullmatch(r"[0-9a-f]{64}", expected) is None
            or type(path) is not str or not path):
        raise ValueError("ML-DSA requires its actual original adapter and explicit SHA256")
    from hia.tests.native_support import unlinked_path
    actual = digest(unlinked_path(path).read_bytes())
    if actual != expected:
        raise ValueError("ML-DSA actual original adapter differs from the explicit SHA256")
    return {ML_DSA_ORACLE: expected}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sources():
    paths = sorted((ROOT / "hia").rglob("*.hepta"))
    paths += sorted((ROOT / "hia/tools").glob("*.py"))
    for pattern in ("*.py", "*.rs", "*.json", "*.c"):
        paths += sorted((ROOT / "hia/tests").rglob(pattern))
    for name in ("platform", "storage"):
        directory = ROOT / "hia" / name
        # Source-bound qualification includes public interfaces, linker scripts,
        # export maps, build profiles and retained semantic case rosters.
        for pattern in ("*.py", "*.rs", "*.c", "*.h", "*.map", "*.ld",
                        "*.inc", "*.json", "*.S", "README.md"):
            paths += sorted(directory.rglob(pattern))
    paths += [ROOT / "config/hia-migration-v1.json", ROOT / "rust-toolchain.toml",
              ROOT / "hia/components.json", ROOT / "hia/toolchain.lock.json",
              ROOT / "hia/state-value-abi.json", ROOT / "hia/STATE_VALUE.md"]
    paths += [ROOT / "hia/src/verification/INTEGER_LINEAR_VERIFY.md",
              ROOT / "hia/src/state/INTEGER_EVOLUTION_DERIVE.md",
              ROOT / "hia/src/types/RELAY_AUTH_VALUES.md",
              ROOT / "hia/src/state/INTEGER_EVOLUTION_BINDING.md",
              ROOT / "hia/src/types/RELAY_AUTH_PREFLIGHT.md",
              ROOT / "hia/src/state/INTEGER_FACTOR_BINDING.md",
              ROOT / "hia/src/types/RELAY_AUTH_HISTORY.md"]
    paths += [ROOT / "hia/tools/WORKER_SUITE_PROCESSES.md"]
    paths += [ROOT / "hia/tests/fixtures/sqlite_owner_stat_original.tar.xz",
              ROOT / "hia/tests/fixtures/node_resource_snapshot_fold_v2_historical_public_sources.tar.xz",
              ROOT / "hia/tests/fixtures/node_resource_snapshot_fold_v1.Cargo.lock",
              ROOT / "tests/fixtures/w1-lifetime-current-v4-lock-d0d9/Cargo.lock",
              ROOT / "tests/fuzz/Cargo.lock",
              ROOT / "hia/tests/fixtures/ORIGINAL_REFERENCE_REPAIR.md"]
    paths += [ROOT / "hia/src/worker_agent/workflow_templates.md",
              ROOT / "hia/src/worker_agent/commitment_hash.md",
              ROOT / "hia/src/worker_agent/automatic_submission_replay.md",
              ROOT / "hia/src/worker_agent/automatic_submission_record.md",
              ROOT / "hia/src/worker_agent/clock_millis.md",
              ROOT / "hia/platform/worker_private_manual_append/INTERNAL_ABI.md"]
    paths += [
        ROOT / "hia/platform/worker_journal_ack_encode/abi.md",
        ROOT / "hia/platform/worker_journal_ack_encode/qualification/legacy_string.hepta.txt",
        ROOT / "hia/platform/worker_journal_next_task/qualification/legacy_string.hepta.txt",
        ROOT / "hia/platform/worker_journal_next_task/qualification/legacy_utf8.hepta.txt",
        ROOT / "hia/platform/worker_journal_next_task/qualification/string_runs.md",
        ROOT / "hia/platform/worker_journal_next_task/qualification/utf8_runs.md",
        ROOT / "hia/platform/worker_journal_log_encode/abi.md",
        ROOT / "hia/platform/worker_journal_submission_decode/abi.md",
        ROOT / "hia/src/worker_agent/journal_ingress_pack.md",
        ROOT / "hia/src/worker_agent/journal_ack_set.md",
    ]
    paths += [ROOT / "hia/src/worker_agent/ADAPTER_ERROR_TRUNCATE.md"]
    paths += [ROOT / "hia/src/worker_agent/PIPE_DRAIN_QUANTUM.md"]
    paths += [ROOT / "hia/src/worker_agent/PIPE_COLLECTION_ROUND.md"]
    paths += [ROOT / "hia/src/worker_agent/journal_stream_validate.md"]
    paths += [ROOT / "hia/src/worker_agent/journal_value_validate.md"]
    paths += [ROOT / "hia/src/worker_agent/journal_ingress_encode.md",
              ROOT / "hia/src/worker_agent/journal_snapshot_digest.md",
              ROOT / "hia/src/worker_agent/journal_lines_plan.md"]
    paths += [ROOT / "hia/src/worker_agent/PROC_IDENTITY.md"]
    paths += [ROOT / "hia/src/worker_agent/PROC_CHILDREN.md",
              ROOT / "hia/src/worker_agent/authoring/proc_children.py",
              ROOT / "hia/src/worker_agent/authoring/generate_proc_children.py"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_LOAD_EXACT.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_LOAD_ORDER.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_VALUE_EXACT.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_COMMITTEE_HEADER_ORDER.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_COMMITTEE_ROSTER_ORDER.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_CONTEXT_ORDER.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_STATEMENT_ORDER.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_AVAILABILITY_HEADER_ORDER.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_AVAILABILITY_FIRST_VOTE.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_AVAILABILITY_VOTES_ORDER.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_PUBLIC_RAW_ORDER.md"]
    paths += [ROOT / "hia/src/transport/PQ_TPQ1_HEADER.md"]
    paths += [ROOT / "hia/src/bench/main_diagnostics.json"]
    paths += [ROOT / "scripts/llm_runtime_kernel_spawn.c"]
    paths += [ROOT / "hia/src/verification/Q24_RIDGE_RESIDUAL.md",
              ROOT / "hia/qualification/q24_residual_48de/RUST_ORACLE_SOURCE.json",
              ROOT / "hia/qualification/q24_residual_48de/compiler_sources.json"]
    paths += [ROOT / "hia/qualification/compiler-binding.json"]
    paths += [ROOT / "hia/platform/elf_object_storage.md",
              ROOT / "hia/platform/worker_task_state_static/native/selfhost.hex"]
    paths += [ROOT / "hia/src/crypto/ML_DSA.md",
              ROOT / "hia/tests/vectors/ml_dsa_acvp_975de31.json.xz"]
    # Bind the mandatory CI reader, its retained real bytes and negative controls.
    paths += [ROOT / "scripts/ci/fetch_original_rust_component_inputs.sh",
              ROOT / "scripts/ci/test_hia_workflow_bootstrap.py",
              ROOT / "scripts/ci/test_node_authenticated_ingress_ci.py",
              ROOT / "scripts/ci/test_node_authenticated_ingress_ready_ci.py",
              ROOT / "scripts/ci/native_all_features_profiles.sh",
              ROOT / "scripts/ci/prepare_node_authenticated_ingress.sh",
              ROOT / "scripts/ci/prepare_pq_provider.sh",
              ROOT / "hia/platform/node_authenticated_ingress/INTEGRATION.md",
              ROOT / "scripts/ci/test_release_pq_hosted_evidence.py",
              ROOT / "scripts/ci/fixtures/release-held-owner-readback-v1.json.xz"]
    # The real detached-checkout control executes the original boundary script.
    # Bind every manifest and policy file that its read-only preflight reads.
    from hia.tools.ml_dsa_original import boundary_inputs
    paths += [ROOT / "scripts/project-preflight.sh"]
    paths += [ROOT / name for name in boundary_inputs(ROOT)]
    paths += [ROOT / ".github/workflows/hia-native-migration.yml",
              ROOT / "scripts/ci/bootstrap_native_hia_pool_compiler.sh",
              ROOT / "scripts/ci/install_original_linux_rust_1_95.sh",
              ROOT / "scripts/ci/prepare_worker_subreaper_runtime.sh",
              ROOT / "scripts/ci/bind_native_component_source.sh",
              ROOT / "scripts/ci/current_rust_policy_dependency_v2.py",
              ROOT / "scripts/ci/build_original_rust_component_policies.sh",
              ROOT / "scripts/ci/build_original_rust_core_policies.sh",
              ROOT / "scripts/ci/build_original_rust_state_policies.sh",
              ROOT / "scripts/ci/prepare_original_m06_m09_components.sh",
              ROOT / "scripts/ci/bind_typed_store_lineage.sh",
              ROOT / "scripts/ci/archive_typed_store_observations.sh",
              ROOT / "trillionnium/Cargo.toml", ROOT / "trillionnium/Cargo.lock"]
    for name in ("trnm-protocol", "trnm-checkpoint-types", "trnm-checkpoint-store",
                 "trnm-crypto-primitives", "trnm-verification-profiles",
                 "trnm-mvcc-fee", "trnm-executor", "trnm-types", "trnm-data-availability",
                 "trnm-worker-agent", "trnm-control-plane", "trnm-escrow-vault",
                 "trnm-governance-guard",
                 "trnm-peer-lease", "trnm-oracle", "trnm-research-protocol", "trnm-bench",
                 "trnm-service-settlement", "trnm-task-kernel", "trnm-sqlite-io-boundary"):
        crate = ROOT / "trillionnium/crates" / name
        paths += sorted((crate / "src").rglob("*.rs"))
        paths += sorted((crate / "tests").rglob("*.rs"))
        paths += sorted((crate / "examples").rglob("*.rs"))
        paths.append(crate / "Cargo.toml")
    paths += sorted((ROOT / "config/pon").rglob("*.json"))
    paths += [ROOT / name for name in (
        "hia/platform/task_kernel/provider_abi.json",
        "hia/src/sqlite_io_boundary/README.md",
        "hia/platform/sqlite_node_lock_acquire/fixture_linux_x64.S",
        "hia/platform/sqlite_node_lock_handoff/fixture_linux_x64.S",
        "hia/platform/sqlite_node_init_marker/fixture_linux_x64.S",
        "hia/platform/sqlite_node_init_marker_write/fixture_linux_x64.S",
        "hia/platform/sqlite_node_init_dir_sync/fixture_linux_x64.S",
        "trillionnium/crates/trnm-sqlite-io-boundary/unix_layout_witness.c",
        "trillionnium/crates/trnm-state-import/Cargo.toml",
        "trillionnium/crates/trnm-state-import/src/lib.rs",
        "hia/src/state_import/README.md",
        "hia/src/state_import/CUTOVER_AGREEMENT_DIGEST.md",
        "hia/src/state_import/CUTOVER_SIGNER_FOLD.md",
        "trillionnium/crates/trnm-transport/src/lib.rs",
        "trillionnium/crates/trnm-transport/src/proof_admission.rs",
        "trillionnium/crates/trnm-verification-profiles/src/closed_round.rs",
        "trillionnium/crates/trnm-protocol/src/pon_wire.rs",
        "trillionnium/crates/trnm-protocol/src/integer_factor_v2.rs",
        "trillionnium/crates/trnm-protocol/src/integer_evolution_v3.rs",
        "trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs",
        "formal/pon-nakamoto-v1/contract_wire.py",
        "formal/pon-nakamoto-v1/evaluation.py",
        "hia/src/model/PAIRED_EVALUATION_SCORE.md",
        "hia/src/model/HELD_PREDICTION_SCORE_FRAME.md",
        "hia/src/model/CCT_ORDINARY_INPUT_READER.md",
        "hia/src/model/HELD_FIXED_DATASET_VALUE.md",
        "hia/src/model/HELD_UPGRADE_NET_PREREQUISITE.md",
        "hia/src/model/HELD_UPGRADE_EVALUE_PREREQUISITE.md",
        "formal/pon-nakamoto-v1/upgrade_policy.py",
        "formal/pon-nakamoto-v1/strict_signature.py",
        "formal/pon-nakamoto-v1/work_oracle.py",
        "formal/pon-nakamoto-v1/bounded_process.py",
        "formal/pon-nakamoto-v1/work_backend.py",
        "formal/pon-nakamoto-v1/ledger.py",
        "formal/pon-nakamoto-v1/model_contract.py",
        "formal/pon-nakamoto-v1/evaluation_bundle.py",
        "trillionnium/crates/trnm-crypto-primitives/src/pon_routed_int257_grouped.rs",
        "hia/src/model/HELD_CALIBRATION_SELECT.md",
        "hia/src/model/CALIBRATED_PAIRED_EVALUATION.md",
        "hia/src/state/CELL_SCALAR_PRODUCTS.md",
        "formal/pon-nakamoto-v1/vectors/header.bin",
        "formal/pon-nakamoto-v1/vectors/header-short.bin",
        "formal/pon-nakamoto-v1/vectors/header-version.bin",
        "formal/pon-nakamoto-v1/vectors/header-trailing.bin",
        "formal/pon-nakamoto-v1/vectors/model-evolution-v5.json")]
    # M05: bind the exact original implementation files compiled by the
    # independent quota/fairness source adapter, not only its wrapper.
    paths += [ROOT / "trillionnium/crates/trnm-mempool/src/lane_quota.rs",
              ROOT / "trillionnium/crates/trnm-mempool/src/lane_fairness.rs",
              ROOT / "trillionnium/crates/trnm-mempool/src/lib.rs",
              ROOT / "trillionnium/crates/trnm-mempool/src/typed_admission.rs",
              ROOT / "trillionnium/crates/trnm-mempool/Cargo.toml",
              ROOT / "hia/src/mempool/OWNER.md"]
    # Bind the original Release Finality source and the new private ABIs.
    paths += [ROOT / "trillionnium/crates/trnm-pon-node/src/release_finality.rs",
              ROOT / "hia/src/consensus/RELEASE_FINALITY_QUORUM.md",
              ROOT / "hia/src/service_settlement/GENERATION_RECOVERY_CHECKPOINT_V3.md",
              ROOT / "hia/src/state_import/INCREMENTAL_DELTA_DERIVE_SELECTORS.md"]
    # Bind the retained checkpoint decoder and these private HIA ABIs.
    paths += [ROOT / "trillionnium/crates/trnm-checkpoint-store/src/journal_checkpoint_v1.rs",
              ROOT / "trillionnium/crates/trnm-checkpoint-store/Cargo.toml",
              ROOT / "hia/src/checkpoint_store/EXTERNAL_JOURNAL_CHECKPOINT_V1.md",
              ROOT / "hia/src/service_settlement/GENERATION_RECOVERY_CONTEXT_V3.md",
              ROOT / "hia/src/transport/PROOF_INGRESS_DECISION.md"]
    # Bind the untouched release signature fixture and the private continuation ABIs.
    paths += [ROOT / "trillionnium/crates/trnm-pon-node/tests/fixtures/release-finality-v2/bundle.json",
              ROOT / "hia/src/consensus/RELEASE_FINALITY_VOTE_TRANSCRIPT.md",
              ROOT / "hia/src/service_settlement/GENERATION_EVENT_ROOT_V2.md",
              ROOT / "hia/src/service_settlement/GENERATION_RECOVERY_MATCH_V3.md"]
    # Complete native committee admission and derived identity.
    paths += [ROOT / "hia/platform/generation_sqlite_owner_v2/carrier.c",
              ROOT / "hia/platform/generation_sqlite_owner_v2/observer.c",
              ROOT / "hia/platform/generation_sqlite_owner_v2/bindings.json",
              ROOT / "hia/platform/generation_sqlite_owner_v2/exports.map"]
    paths += [ROOT / "hia/src/service_settlement/GENERATION_REPLAY_DISPATCH_V2.md"]
    paths += [ROOT / "hia/platform/generation_sqlite_owner_v4/binding.json",
              ROOT / "hia/platform/generation_sqlite_owner_v4/carrier.c",
              ROOT / "hia/platform/generation_sqlite_owner_v4/exports.map"]
    paths += [ROOT / "hia/platform/generation_sqlite_pair_owner_v2/exports.map"]
    paths += [ROOT / "hia/platform/generation_sqlite_custody_v2/RESTART_EPOCH_BOUNDARY.md"]
    paths += [ROOT / "hia/platform/generation_sqlite_owner_v3/carrier.c",
              ROOT / "hia/platform/generation_sqlite_owner_v3/observer.c",
              ROOT / "hia/platform/generation_sqlite_owner_v3/exports.map"]
    paths += [ROOT / "hia/platform/generation_sqlite_held_snapshot_v3/binding.json",
              ROOT / "hia/platform/generation_sqlite_held_snapshot_v3/component-fragment.json"]
    paths += [ROOT / "hia/platform/release_finality_files/carrier.c",
              ROOT / "hia/platform/release_finality_files/cli.c",
              ROOT / "hia/platform/release_finality_files/observer.c",
              ROOT / "hia/platform/release_finality_files/exports.map"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_BUNDLE_WIRE.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_BUNDLE.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_COMMITTEE_WIRE.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_COMMITTEE.md"]
    # M08 vote verification and M12 Borsh/reducer share the exact original inputs.
    paths += [ROOT / "trillionnium/crates/trnm-pon-node/tests/fixtures/release-finality-v2/committee.json",
              ROOT / "hia/src/consensus/RELEASE_FINALITY_VOTE_VERIFY.md",
              ROOT / "hia/src/service_settlement/GENERATION_EVENT_CODEC_V2.md",
              ROOT / "hia/src/service_settlement/GENERATION_REPLAY_LOCAL_V2.md"]
    # Bind the single-phase certificate and anchored journal transition ABIs.
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_CERTIFICATE.md",
              ROOT / "hia/src/service_settlement/GENERATION_REPLAY_INTENT_V2.md",
              ROOT / "hia/src/service_settlement/GENERATION_REPLAY_PREPARE_V2.md"]
    paths += [ROOT / "hia/src/service_settlement/GENERATION_REPLAY_VERIFIED_V2.md",
              ROOT / "hia/src/service_settlement/GENERATION_REPLAY_PAYMENT_V2.md"]
    paths += [ROOT / "trillionnium/crates/trnm-pon-node/tests/fixtures/release-finality-v2/context.json",
              ROOT / "hia/src/consensus/RELEASE_FINALITY_BINDINGS.md",
              ROOT / "hia/src/service_settlement/GENERATION_REPLAY_SETTLEMENT_V2.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_COMMITTEE_IDENTITY.md",
              ROOT / "hia/src/service_settlement/GENERATION_JOURNAL_BOUNDARY_V2.md",
              ROOT / "hia/src/service_settlement/GENERATION_JOURNAL_ROW_V2.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_COMMITTEE_KEYS.md",
              ROOT / "hia/src/service_settlement/GENERATION_JOURNAL_APPEND_V2.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_COMMITTEE_JSON.md",
              ROOT / "hia/src/consensus/RELEASE_FINALITY_SUBJECT_JSON.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_CERTIFICATE_JSON.md",
              ROOT / "hia/src/consensus/RELEASE_FINALITY_BUNDLE_SPANS.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_COMMITTEE_OWNER.md",
              ROOT / "hia/src/consensus/RELEASE_FINALITY_PHASE_ASSEMBLE.md",
              ROOT / "hia/src/service_settlement/GENERATION_NATIVE_PREFIX_V2.md",
              ROOT / "hia/src/service_settlement/GENERATION_REPLAY_IDENTITY_INDEX_V2.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_PAIR.md",
              ROOT / "hia/src/consensus/RELEASE_FINALITY_RAW_PREPARE.md",
              ROOT / "hia/src/service_settlement/GENERATION_NATIVE_SUFFIX_V2.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_NODE_PUBLIC_DIFFERENTIAL.md",
              ROOT / "hia/src/service_settlement/GENERATION_NATIVE_LIFECYCLE_V2.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_PUBLIC_RESULT.md",
              ROOT / "hia/src/service_settlement/GENERATION_TWO_RECORD_ROUTE_V2.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_RAW_CAPSULE.md"]
    paths += [ROOT / "hia/src/service_settlement/GENERATION_TWO_RECORD_PREFIX_V2.md",
              ROOT / "hia/platform/release_finality_shadow/README.md",
              ROOT / "hia/platform/release_finality_shadow/bridge.c",
              ROOT / "hia/platform/release_finality_shadow/build.py",
              ROOT / "hia/platform/release_finality_shadow/exports.map"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_RAW_CAPACITY.md",
              ROOT / "hia/platform/generation_sqlite_two_record_prefix_v2/README.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_LOAD_PRECEDENCE.md",
              ROOT / "hia/src/service_settlement/GENERATION_TWO_RECORD_VERIFIED_SETTLEMENT_V2.md"]
    paths += [ROOT / "hia/src/service_settlement/GENERATION_TWO_RECORD_PAYMENT_V2.md",
              ROOT / "hia/platform/generation_sqlite_batch_append_v2/README.md"]
    paths += [ROOT / "hia/src/consensus/RELEASE_FINALITY_SEMANTIC_REFUSAL.md"]
    paths += [ROOT / "hia/platform/generation_sqlite_batch_reopen_v2/README.md",
              ROOT / "hia/platform/release_finality_availability_shadow/README.md",
              ROOT / "hia/platform/release_finality_availability_shadow/bridge.c",
              ROOT / "hia/platform/release_finality_availability_shadow/build.py",
              ROOT / "hia/platform/release_finality_availability_shadow/exports.map"]
    paths += [ROOT / "hia/src/node/REORG_PUBLICATION_EVENTS.md"]
    paths += [ROOT / "hia/src/node/REORG_PUBLICATION_FENCE.md"]
    paths += [ROOT / "hia/platform/state_import_sqlite/CHECKED_WRITE.md"]
    paths += [ROOT / "hia/tests/REORG_PUBLICATION_EVENTS_LIVE.md"]
    # Work profile docs are tied to the immutable original schedule and PoN hash inputs below.
    # The complete original M02 module is actually compiled by the independent
    # reference; bind its bytes and both pre-existing integer vector corpora.
    paths += [ROOT / "trillionnium/crates/trnm-pon-node/src/consensus.rs",
              ROOT / "formal/pon-nakamoto-v1/vectors/consensus-arithmetic-v1.json",
              ROOT / "formal/pon-nakamoto-v1/vectors/consensus-domain-v2.json",
              ROOT / "trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs",
              ROOT / "trillionnium/crates/trnm-pon-node/Cargo.toml",
              ROOT / "formal/pon-nakamoto-v1/vectors/quantum-daa-asert-bchn-v1.json",
              ROOT / "hia/src/consensus/ASERT_TARGET.md",
              ROOT / "hia/src/consensus/WORK_SCHEDULE_PROFILE.md",
              ROOT / "hia/src/consensus/README.md"]
    # Bind the original Cell model owner and its three implementation modules
    # in each component report and in the same-run independent readback.
    cell_owner = ROOT / "trillionnium/crates/trnm-pon-node/src"
    paths += [cell_owner / name for name in (
        "cell_native_v1.rs", "cell_native_v1/execution.rs",
        "cell_native_v1/source.rs", "cell_native_v1/work.rs")]
    # Bind the exact full private inline history-row method and its Record.
    paths += [cell_owner / "store/history_page.rs", cell_owner / "store.rs"]
    # The retained delta fixture substitutes only the exact relational predicate
    # inside this complete original read loop and binds its SQL and error order.
    paths += [cell_owner / "store/native_authenticated.rs",
              ROOT / "hia/src/node/NATIVE_DELTA_ROW.md"]
    # Bind the exact original stored-delta writer's ordered merge.
    paths += [cell_owner / "store/state_merge.rs",
              ROOT / "hia/src/node/PERSISTENT_STATE_MERGE_HEAD.md",
              ROOT / "config/systemd/trnmponpublic.slice",
              *(ROOT / f"config/{name}" for name in (
                  "consensus-mainline.json", "finality-profile-v1.json",
                  "pon-nakamoto-v1.json", "release-finality-v2.json",
                  "repository-policy-v1.json"))]
    paths.append(ROOT / "hia/src/node/LEGACY_KV_DELTA_PROJECTION.md")
    # Bind the exact original continuous receiver gate and its private ABI contract.
    paths += [cell_owner / "store/operator_continuous_owner.rs",
              ROOT / "hia/src/node/HISTORY_RECEIVER_PAIR.md"]
    # store.rs/lib.rs above and below also bind the admission readback oracle.
    paths += [ROOT / "hia/src/node/ADMISSION_READBACK.md"]
    # Local resource metadata oracle compiles the exact original public methods.
    paths += [ROOT / "trillionnium/crates/trnm-pon-node/src/resource_owner_v1.rs",
              ROOT / "hia/src/node/RESOURCE_PROFILE.md"]
    # Exact original data/owner bodies and their complete native contracts.
    paths += [ROOT / name for name in (
        "trillionnium/crates/trnm-audit-events/src/lib.rs",
        "trillionnium/crates/trnm-audit-events/Cargo.toml",
        "trillionnium/crates/trnm-pon-node/src/store/mempool.rs",
        "trillionnium/crates/trnm-pon-node/src/lib.rs",
        "hia/src/audit/README.md", "hia/src/mempool/RAW_BINDINGS.md",
        "hia/src/mempool/LOCAL_POOL_POLICY.md", "hia/src/mempool/local_pool_policy_abi.json",
        "hia/src/data_availability/CELL_PERIODIC_SNAPSHOT_POLICY.md",
        "hia/src/data_availability/CELL_CHUNK_DELTA_VALUE.md",
        "hia/src/data_availability/CELL_CLOSURE_DECLARED_CONTEXT_RELATION.md",
        "hia/src/data_availability/CELL_SEALED_MEMBER_CURSOR.md",
        "hia/src/data_availability/CELL_VERSION_DECLARED_CONTEXT_RELATION.md",
        "hia/src/data_availability/CELL_VERSION_RETENTION_CANONICAL.md",
        "hia/src/data_availability/CELL_RELEASE_RETENTION_CANONICAL.md",
        "hia/src/data_availability/RS46_SHARD_VALUE.md",
        "hia/src/data_availability/RS46_CODEWORD_VALUE.md",
        "hia/src/data_availability/RS46_COMMITTED_SLOT.md",
        "hia/src/data_availability/BEP52_BINDING_VALUE.md",
        "hia/src/data_availability/BEP52_CHUNK_PROOF_VALUE.md",
        "hia/src/data_availability/BEP52_PIECE_COMPARE.md",
        "hia/src/data_availability/BEP52_METAINFO_VALUE.md",
        "hia/src/data_availability/BEP52_MAGNET_VALUE.md",
        "hia/src/data_availability/BEP52_BENCODE_PREFIX.md",
        "hia/src/data_availability/BEP52_BENCODE_ACCESS.md",
        "hia/src/data_availability/CELL_CONTENT_CLOSURE_VALUE.md",
        "hia/src/data_availability/CELL_CONTENT_CLOSURE_OBSERVE.md",
        "hia/src/data_availability/CELL_CONTENT_MANIFEST_OBSERVE.md",
        "hia/src/data_availability/CELL_CONTENT_MANIFEST_CONSTRUCT.md",
        "hia/src/data_availability/CELL_CONTENT_CLAIM_VERIFY.md",
        "hia/src/data_availability/CELL_VERSION_RETENTION_OBJECT_RELATION.md",
        "hia/src/data_availability/CELL_VERSION_RETENTION_OUTER_TERMS.md",
        "hia/src/data_availability/CELL_VERSION_LOADER_PIN_VALUE.md",
        "hia/src/data_availability/CELL_VERSION_CATALOG_ANCHOR_VALUE.md",
        "hia/src/data_availability/CELL_DECLARED_RECOVERY_PLACEMENT.md",
        "hia/src/data_availability/CELL_RECOVERY_PLACEMENT_POLICY_VALUE.md",
        "hia/src/data_availability/CELL_RETENTION_CONTRACT_VALUE.md",
        "hia/src/data_availability/README.md", "hia/src/control_plane/README.md",
        "hia/src/escrow/README.md", "hia/src/governance/README.md", "hia/src/bench/README.md",
        "hia/src/bench/ENVIRONMENT.md", "hia/src/bench/FORMATTING.md",
        "hia/src/bench/LOGARITHM.md", "hia/src/bench/PROFILE.md",
        "hia/src/bench/TEXT.md", "hia/src/bench/REPORT.md",
        "hia/src/research_protocol/README.md", "hia/src/research_protocol/AUTHORITY.md",
        "hia/src/research_protocol/STATE_VALUES.md", "hia/src/research_protocol/STATE_GRAPH.md",
        "hia/src/research_protocol/STATE_TRANSITION.md", "hia/src/research_protocol/STATE_QUERY.md",
        "hia/src/control_plane/LOCAL_GUARD.md", "hia/src/peer_lease/README.md",
        "hia/src/oracle/README.md", "hia/src/types/request_status.md",
        "hia/src/types/transfer.md", "hia/src/types/transcript.md",
        "hia/src/crypto/SHA512_STREAM.md", "hia/src/crypto/KECCAK.md",
        "hia/src/crypto/ML_DSA_POLY.md",
        "scripts/ci/ci_job.sh", "scripts/ci/fetch_original_rust_component_inputs.sh")]
    # ReleaseBundle finite tests compile these original Rust method bodies
    # and their release-size policy; bind them independently of the adapters.
    paths += [ROOT / name for name in (
        "trillionnium/crates/trnm-release-bundle/src/lib.rs",
        "trillionnium/crates/trnm-release-bundle/src/content_v1.rs",
        "trillionnium/crates/trnm-release-bundle/src/pq_release.rs",
        "hia/src/release_bundle/PQ_CURRENT_RELEASE.md",
        "trillionnium/crates/trnm-pon-node/src/release_owner/trust_client.rs",
        "trillionnium/crates/trnm-pon-node/src/release_owner/trust_wire.rs",
        "trillionnium/crates/trnm-crypto-primitives/tests/fixtures/pq/tuf_tap21_mldsa65_v1.json",
        "trillionnium/crates/trnm-pon-node/src/release_owner/frontier.rs",
        "trillionnium/crates/trnm-pon-node/src/release_owner/clock_contract.rs",
        "hia/src/release_bundle/M15_PROTECTED_OWNER_BINDING.md",
        "hia/src/release_bundle/M15_CHECKED_REPLY.md",
        "hia/src/release_bundle/ARTIFACT_HEADER.md",
        "hia/src/release_bundle/CONTENT_CLAIM_FRAME.md",
        "hia/src/release_bundle/RAW_ARTIFACT_SHA256.md",
        "hia/src/release_bundle/SHA512_TRANSCRIPT_BOOTSTRAP.md")]
    paths += [ROOT / "hia/src/transport/PQ_OUTER_ENVELOPE.md",
              ROOT / "hia/src/transport/PQ_OUTER_PREFLIGHT.md",
              ROOT / "hia/src/transport/PQ_OUTER_OWNED.md",
              ROOT / "trillionnium/crates/trnm-crypto-primitives/Cargo.toml",
              ROOT / "trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs",
              ROOT / "trillionnium/crates/trnm-protocol/Cargo.toml",
              ROOT / "trillionnium/crates/trnm-protocol/src/lib.rs",
              ROOT / "trillionnium/crates/trnm-pon-node/src/ingress/pq_network.rs",
              ROOT / "trillionnium/crates/trnm-pon-node/src/ingress/pq_network/tls_profile.rs",
              ROOT / "trillionnium/crates/trnm-pon-node/src/ingress/pq_network/tls_endpoint.rs",
              ROOT / "trillionnium/crates/trnm-protocol/src/pq_frame.rs",
              ROOT / "trillionnium/crates/trnm-protocol/src/pq_legacy_profile.rs"]
    # The genuine original M12 Store uses frozen trust bytes from this corpus.
    # Its owning Rust crates are bound above and the adapter under hia/tests.
    paths.append(ROOT / "hia/platform/service_settlement/qualification/fixtures.json.xz")
    # Bind the complete retained original Host implementation and typed errors.
    paths += [ROOT / "trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs",
              ROOT / "trillionnium/crates/trnm-pon-node/src/host_kernel_parent_relative_tests.rs",
              ROOT / "trillionnium/crates/trnm-pon-node/src/error.rs"]
    return {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in sorted(paths)}


def _relative_path(name):
    if (type(name) is not str or not name or "\\" in name or "\0" in name
            or Path(name).is_absolute() or ".." in Path(name).parts
            or Path(name).as_posix() != name or name == "."):
        raise ValueError("Noncanonical native provenance path")
    return name


def _native_input(name, *, entry=False):
    _relative_path(name)
    if (not entry and name == "components.json") or (
            name.startswith(("src/", "platform/", "storage/")) and name.endswith(".hepta")):
        return name
    raise ValueError("Native build input is outside the canonical HIA source roots")


def _sha256(value):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("Invalid native source SHA256")
    return value


def _migration_inputs(build):
    migration = build.get("chain_migration") if type(build) is dict else None
    if type(migration) is not dict:
        raise ValueError("Missing actual native build receipt")
    rows = migration.get("inputs")
    if type(rows) is not list or len(rows) < 2:
        raise ValueError("Missing actual native source inputs")
    seen = set()
    for index, row in enumerate(rows):
        if type(row) is not dict or set(row) != {"path", "sha256"}:
            raise ValueError("Malformed actual native source identity")
        name = _native_input(row["path"], entry=index == 0)
        _sha256(row["sha256"])
        if name in seen:
            raise ValueError("Duplicate actual native source input")
        seen.add(name)
    if (rows[1]["path"] != "components.json"
            or _sha256(migration.get("source_sha256")) != rows[0]["sha256"]):
        raise ValueError("Native source identities differ from the actual build receipt")
    return rows


def validate_generated_fixture(build, source_inputs):
    """Read retained fixture bytes as a fixture, with every dependency bound."""
    actual = _migration_inputs(build)
    if "source" not in build or build["source"] is not None:
        raise ValueError("Generated fixture cannot identify a production entry")
    value = build.get("generated_fixture")
    if type(value) is not dict or set(value) != {"owner", "owner_sha256", "entry", "inputs"}:
        raise ValueError("Missing generated fixture provenance")
    owner = _relative_path(value["owner"])
    if (not owner.startswith("hia/tests/") or not owner.endswith(".py")
            or source_inputs.get(owner) != _sha256(value["owner_sha256"])):
        raise ValueError("Generated fixture owner is not a bound test source")
    entry = _native_input(value["entry"], entry=True)
    if "hia/" + entry in source_inputs:
        raise ValueError("Generated fixture entry shadows a production source")
    rows = value["inputs"]
    if type(rows) is not list or not rows:
        raise ValueError("Generated fixture has no actual input bytes")
    identities, seen = [], set()
    for row in rows:
        if type(row) is not dict or set(row) != {"path", "sha256", "utf8"}:
            raise ValueError("Malformed generated fixture input")
        name = _native_input(row["path"])
        if name in seen:
            raise ValueError("Duplicate generated fixture input")
        seen.add(name)
        if type(row["utf8"]) is not str or digest(row["utf8"].encode("utf-8")) != _sha256(row["sha256"]):
            raise ValueError("Generated fixture bytes differ from their identity")
        if name not in (entry, "components.json") and source_inputs.get("hia/" + name) != row["sha256"]:
            raise ValueError("Generated fixture changed a production dependency")
        identities.append({"path": name, "sha256": row["sha256"]})
    if identities != actual or entry != actual[0]["path"]:
        raise ValueError("Generated fixture differs from the actual build receipt")


def validate_build_provenance(build, source_inputs):
    """Bind both product builds and generated fixtures to their actual inputs."""
    actual = _migration_inputs(build)
    if "source" not in build:
        raise ValueError("Missing native build source kind")
    if build["source"] is None:
        validate_generated_fixture(build, source_inputs)
        return
    source = _relative_path(build["source"])
    if "generated_fixture" in build or source != "hia/" + actual[0]["path"]:
        raise ValueError("Native build source differs from its actual entry")
    for row in actual:
        if source_inputs.get("hia/" + row["path"]) != row["sha256"]:
            raise ValueError("Native build input differs from the qualification source map")


def _read_bound(path, expected):
    from hia.tests.native_support import unlinked_path
    path = unlinked_path(path)
    before = path.stat()
    raw = path.read_bytes()
    after = unlinked_path(path).stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(getattr(before, key) != getattr(after, key) for key in fields) or digest(raw) != _sha256(expected):
        raise ValueError("Native source changed after its actual build")
    return raw


def build_provenance(module, source_inputs):
    """Capture actual fixture bytes while the generated source tree still exists."""
    from hia.tests.native_support import unlinked_path
    source = unlinked_path(module.source)
    source_root = unlinked_path(module.source_root, directory=True)
    root = unlinked_path(ROOT, directory=True)
    actual = _migration_inputs(module.receipt)
    try:
        entry = source.relative_to(source_root).as_posix()
    except ValueError:
        raise ValueError("Native entry is outside its actual source root") from None
    if entry != actual[0]["path"]:
        raise ValueError("Native entry differs from its actual build receipt")
    if source.is_relative_to(root):
        if source_root != root / "hia" or module.fixture_owner is not None:
            raise ValueError("Canonical native entry has ambiguous fixture provenance")
        value = {"source": source.relative_to(root).as_posix()}
        validate_build_provenance({**value, "chain_migration": module.receipt["chain_migration"]}, source_inputs)
        for row in actual:
            _read_bound(source_root / row["path"], row["sha256"])
        return value
    if module.fixture_owner is None:
        raise ValueError("External native fixtures require a bound test owner")
    owner_path = unlinked_path(module.fixture_owner)
    try:
        owner = owner_path.relative_to(root).as_posix()
    except ValueError:
        raise ValueError("Generated fixture owner is outside the qualification source root") from None
    owner_sha256 = source_inputs.get(owner)
    _read_bound(owner_path, owner_sha256)
    inputs = []
    for row in actual:
        raw = _read_bound(source_root / row["path"], row["sha256"])
        if row["path"] not in (entry, "components.json"):
            _read_bound(root / "hia" / row["path"], row["sha256"])
        inputs.append({**row, "utf8": raw.decode("utf-8")})
    value = {"source": None, "generated_fixture": {
        "owner": owner, "owner_sha256": owner_sha256, "entry": entry, "inputs": inputs}}
    validate_generated_fixture({**value, "chain_migration": module.receipt["chain_migration"]}, source_inputs)
    return value


def native_build_record(module, source_inputs):
    """The same capture path is used by qualification and bounded regressions."""
    receipt = module.receipt
    return {**build_provenance(module, source_inputs),
            "artifact_sha256": module.artifact_sha256,
            "object_sha256": receipt.get("object_sha256"),
            "compiler_sha256": receipt.get("compiler_sha256"),
            "exports": sorted(module.exports), "claims": receipt.get("claims"),
            "chain_migration": receipt["chain_migration"]}


def direct_native_build_record(source, source_root, output, receipt, source_inputs):
    """Capture an actual canonical build made outside the shared call runner."""
    if receipt.get("ok") is not True:
        raise ValueError("Unsuccessful direct build receipt")
    artifact = _read_bound(output, receipt.get("artifact_sha256"))
    if type(receipt.get("artifact_bytes")) is not int or receipt["artifact_bytes"] != len(artifact):
        raise ValueError("Direct native artifact extent differs from its actual receipt")
    module = SimpleNamespace(source=source, source_root=source_root, fixture_owner=None,
                             receipt=receipt, artifact_sha256=digest(artifact),
                             exports=receipt["exports"])
    value = native_build_record(module, source_inputs)
    if value["source"] is None:
        raise ValueError("Direct native build requires canonical source provenance")
    return value


# Schema, entry path and exact role roster are fixed independently of the build
# receipt. In the file owner only "step" follows the selected backend; the raw
# verifier is always the frozen Selfhost leaf.
LINKED_PROFILES = {
    "trnm.hia.release-finality-files-link.v1": (
        "release_finality_files", "trnm_release_finality_files_v1", {
            "step": "platform/release_finality_files/owner.hepta",
            "raw": "src/consensus/release_finality_bundle_wire.hepta",
        }),
    "trnm.hia.release-finality-shadow-linked.v1": (
        "release_finality_shadow", "trnm_release_finality_shadow_v1", {
            "prepare": "src/consensus/release_finality_raw_capsule.hepta",
            "result": "src/consensus/release_finality_public_result.hepta",
        }),
    "trnm.hia.release-finality-availability-linked.v1": (
        "release_finality_availability_shadow", "trnm_availability_shadow_v1", {
            "trnm_availability_" + role: "src/consensus/release_finality_" + stem + ".hepta"
            for role, stem in (("load", "load_precedence"), ("prepare", "availability_prepare"),
                               ("refuse", "availability_refusal"))
        }),
    "trnm.hia.release-shadow-linked.v1": (
        "release_pq_shadow", "trnm_release_shadow_v1", {
            role: "src/release_bundle/" + stem + ".hepta" for role, stem in (
                ("unsigned", "unsigned_candidate"), ("identity", "pq_role_identity"),
                ("locator", "pq_signature_set"), ("message", "pq_signing_message"),
                ("quorum", "pq_bundle_callback_quorum"), ("state", "pq_bundle_checkpoint"))
        }),
}
FILE_LINK = "trnm.hia.release-finality-files-link.v1"
EMITTERS = ("direct", "selfhost")


def _linked_profile(schema):
    if type(schema) is not str or schema not in LINKED_PROFILES:
        raise ValueError("Unknown linked native build receipt")
    platform, export, roles = LINKED_PROFILES[schema]
    return "hia/platform/" + platform + "/", export, roles


def _linked_sources(schema, directory, observed):
    if schema == FILE_LINK:
        return {directory + name for name in ("build.py", "carrier.c", "cli.c", "exports.map",
                "link_readback.py")} | {"hia/platform/task_kernel/readback_provider.py"} | (
                {directory + "observer.c"} if observed else set())
    return {directory + name for name in ("build.py", "bridge.c", "exports.map")}


def validate_linked_build(build, source_inputs):
    """Validate a linked artifact, not a synthetic single-source native build.

    Returns the emitter classification and actual Selfhost object compiler pins.
    The classification describes only HIA roles, never the C/ELF bridge.
    """
    if type(build) is not dict or set(build) != {
        "schema", "scope", "artifact_sha256", "exports", "owner_backend",
        "backend", "observed_io", "link_sources", "units",
    } or build["scope"] != "qualification-only":
        raise ValueError("Malformed linked artifact provenance")
    schema = build["schema"]
    directory, export, roles = _linked_profile(schema)
    _sha256(build["artifact_sha256"])
    observed, owner = build["observed_io"], build["owner_backend"]
    if (build["exports"] != [export] or owner not in EMITTERS or type(observed) is not bool
            or (observed and schema != FILE_LINK)):
        raise ValueError("Linked native owner or export differs")
    inputs = build["link_sources"]
    if type(inputs) is not dict or set(inputs) != _linked_sources(schema, directory, observed):
        raise ValueError("Linked native source roster differs")
    for source, pin in inputs.items():
        if source_inputs.get(source) != _sha256(pin):
            raise ValueError("Linked native source differs from the qualification source map")
    units = build["units"]
    if type(units) is not dict or set(units) != set(roles):
        raise ValueError("Linked native phase roster differs")
    emitters, compilers = set(), set()
    for role, source in roles.items():
        unit = units[role]
        if type(unit) is not dict or set(unit) != {
            "source", "object_sha256", "compiler_sha256", "chain_migration",
        } or unit["source"] != "hia/" + source:
            raise ValueError("Linked native phase entry differs")
        validate_build_provenance(unit, source_inputs)
        _sha256(unit["object_sha256"])
        expected = "selfhost" if schema == FILE_LINK and role == "raw" else owner
        if unit["chain_migration"]["backend"] != expected:
            raise ValueError("Linked native phase emitter differs")
        emitters.add(expected)
        if expected == "selfhost":
            compilers.add(_sha256(unit["compiler_sha256"]))
        elif unit["compiler_sha256"] is not None:
            raise ValueError("Direct linked phase unexpectedly names a Selfhost compiler")
    backend = owner if len(emitters) == 1 else "mixed"
    if build["backend"] != backend:
        raise ValueError("Linked native emitter classification differs")
    return backend, compilers


def linked_build_record(module, source_inputs):
    """Capture genuine receipts for each private object and the invoked ELF."""
    receipt = module.receipt
    schema = receipt.get("schema")
    directory, _, roles = _linked_profile(schema)
    platform = directory.split("/")[-2]
    class_name = {
        "release_finality_files": "LinkedFiles",
        "release_finality_shadow": "LinkedShadow",
        "release_finality_availability_shadow": "LinkedAvailability",
        "release_pq_shadow": "LinkedShadow",
    }[platform]
    if (type(module).__module__, type(module).__name__) != (
            "hia.platform." + platform + ".build", class_name):
        raise ValueError("Linked receipt does not belong to a registered artifact builder")
    if schema == FILE_LINK:
        owner, observed = receipt.get("owner_backend"), receipt.get("observed")
        if receipt.get("result") != "PASS" or receipt.get("raw_backend") != "selfhost":
            raise ValueError("Unsuccessful or malformed file owner receipt")
        source_pins = receipt.get("sources", {})
    else:
        owner, observed = receipt.get("backend"), False
        if receipt.get("scope") != "qualification-only":
            raise ValueError("Unbounded linked native receipt")
        source_pins = {directory + k: v for k, v in receipt["bridge_inputs"].items()}
        source_pins[directory + "build.py"] = source_inputs.get(directory + "build.py")
    link_sources = {path: source_pins.get(path) for path in _linked_sources(schema, directory, observed)}
    for path, pin in link_sources.items():
        _read_bound(ROOT / path, pin)
    _read_bound(module.library, receipt.get("artifact_sha256"))
    if module.artifact_sha256 != receipt["artifact_sha256"]:
        raise ValueError("Linked native library differs from the builder receipt")

    units = receipt.get("units")
    if type(units) is not dict or set(units) != set(roles):
        raise ValueError("Linked native build has incomplete phase receipts")
    actual_receipts = ({role: phase["receipt"] for role, phase in units.items()}
                       if schema == FILE_LINK else receipt.get("unit_build_receipts"))
    if type(actual_receipts) is not dict or set(actual_receipts) != set(roles):
        raise ValueError("Linked native build omitted actual phase build identities")
    role_records = {}
    for role, source in roles.items():
        phase = units[role]
        original = actual_receipts[role]
        expected = "selfhost" if schema == FILE_LINK and role == "raw" else owner
        if (original.get("ok") is not True or original.get("kind") != "object"
                or original.get("claims", {}).get("fallback_used") is not False
                or "f0" not in original.get("exports", ())
                or original.get("artifact_sha256") != original.get("object_sha256")):
            raise ValueError("Linked phase did not emit the claimed native object")
        if schema == FILE_LINK:
            if phase["backend"] != expected:
                raise ValueError("Linked file object role differs")
            artifact_pin = original["artifact_sha256"]
        else:
            artifact_pin = phase["sha256" if "sha256" in phase else "raw_sha256"]
        object_path = Path(original["output"])
        if (object_path.parent != module.library.parent or object_path == module.library
                or artifact_pin != original["artifact_sha256"]):
            raise ValueError("Linked phase object identity differs")
        _read_bound(object_path, artifact_pin)
        for row in _migration_inputs(original):
            _read_bound(ROOT / "hia" / row["path"], row["sha256"])
        role_records[role] = {"source": "hia/" + source, "object_sha256": artifact_pin,
                              "compiler_sha256": original.get("compiler_sha256"),
                              "chain_migration": original["chain_migration"]}
    value = {"schema": schema, "scope": "qualification-only",
             "artifact_sha256": module.artifact_sha256, "exports": sorted(module.exports),
             "owner_backend": owner, "observed_io": observed,
             "backend": "mixed" if schema == FILE_LINK and owner == "direct" else owner,
             "link_sources": link_sources, "units": role_records}
    validate_linked_build(value, source_inputs)
    return value


def observe_suite(before, action):
    """Observe actual builds and calls, including test-import work."""
    from hia.tests.native_support import NativeModule
    from hia.tools import toolchain
    builds, calls = [], Counter()
    linked_builds, linked_modules = {}, WeakKeyDictionary()
    original_init, original_many = NativeModule.__init__, NativeModule.call_many
    original_build = toolchain.build_native
    module_build = ContextVar("hia_component_native_module_build", default=False)
    regular_modules = WeakKeyDictionary()

    def record_init(self, *values, **options):
        token = module_build.set(True)
        try:
            original_init(self, *values, **options)
        finally:
            module_build.reset(token)
        try:
            recorded = native_build_record(self, before)
            builds.append(recorded)
            regular_modules[self] = (recorded["artifact_sha256"], recorded["chain_migration"]["backend"])
        except BaseException:
            self.close()
            raise

    def record_build(source, output, **options):
        receipt, document = original_build(source, output, **options)
        if not module_build.get():
            builds.append(direct_native_build_record(source, toolchain.HIA_ROOT, output,
                                                     receipt, before))
        return receipt, document

    def record_many(self, cases, **options):
        migration = self.receipt.get("chain_migration")
        if type(migration) is dict and migration.get("backend") in EMITTERS and self in regular_modules:
            backend = migration["backend"]
            if regular_modules[self] != (self.artifact_sha256, backend):
                raise ValueError("Native runner identity changed after its recorded build")
        else:
            if self not in linked_modules:
                linked = linked_build_record(self, before)
                identity = digest(json.dumps(linked, sort_keys=True, separators=(",", ":")).encode())
                linked_builds[identity] = linked
                linked_modules[self] = linked
            linked = linked_modules[self]
            if self.artifact_sha256 != linked["artifact_sha256"]:
                raise ValueError("Linked runner identity changed after its recorded build")
            backend = linked["backend"]
        results = original_many(self, cases, **options)
        for result in results:
            calls[(backend, result.status)] += 1
        return results

    NativeModule.__init__, NativeModule.call_many = record_init, record_many
    toolchain.build_native = record_build
    try:
        toolchain.pinned_toolchain()
        result = action()
    finally:
        NativeModule.__init__, NativeModule.call_many = original_init, original_many
        toolchain.build_native = original_build
    return result, builds, calls, linked_builds


def route_current_suite(suite, ROOT):
    """Apply one complete source-epoch route before execution or collection."""
    from hia.tools.oracle_current_scope_v2 import route as route_oracle
    suite = route_oracle(suite, ROOT)
    from hia.tools.node_history_persistent_current_route_v2 import route as route_persistent_writer
    suite = route_persistent_writer(suite, ROOT)
    from hia.tools.node_history_binding_current_route_v3 import route as route_current_reader
    suite = route_current_reader(suite, ROOT)
    from hia.tools.node_history_legacy_kv_current_route_v2 import route as route_legacy_kv
    suite = route_legacy_kv(suite, ROOT)
    from hia.tools.node_history_full_owner_current_route_v2 import route as route_full_owner
    suite = route_full_owner(suite, ROOT)
    from hia.tools.worker_subreaper_current_route_v3 import route as route_subreaper
    suite = route_subreaper(suite, ROOT)
    from hia.tools.mempool_typed_phases_current_route_v3 import route as route_typed_mempool
    suite = route_typed_mempool(suite, ROOT)
    from hia.tools.worker_node_public577_source_route_v1 import route as route_worker_node_public577
    suite = route_worker_node_public577(suite, ROOT)
    return suite


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--require-rust-oracle", action="store_true")
    parser.add_argument("--shard", choices=(*SPLIT_GROUPS, *SQLITE_COLD_NODE_SHARDS,
                                          *PQ_ROTATION_RECEIVERS, SNAPSHOT_SHARD, "all"), default="all")
    parser.add_argument("--partition-plan", choices=PLANS)
    args = parser.parse_args()
    if sys.flags.optimize or os.environ.get("PYTHONOPTIMIZE") not in (None, "", "0"):
        parser.error("Native component qualification refuses optimized Python")
    if args.output.exists() or args.output.is_symlink():
        parser.error("Observation output must be a new file")
    oracle_names = rust_oracle_names(args.shard)
    missing = [key for key in oracle_names if not os.environ.get(key)]
    if args.require_rust_oracle and missing:
        parser.error("The independent Rust oracles are required: " + ", ".join(missing))
    pinned_oracles = pinned_rust_oracles(args.shard)
    oracles_before = oracle_snapshot(args.shard)
    oracle_before_records = oracle_records(oracles_before)
    if args.require_rust_oracle and set(oracles_before) != set(oracle_names):
        parser.error("Original Rust oracle roster changed before execution")
    actual_lineage = lineage()
    head_before = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if actual_lineage is not None and actual_lineage["git_head"] != head_before:
        parser.error("Actual component checkout differs from CI lineage")
    plan = source_bound_plan(ROOT, args.partition_plan)
    before = sources()
    started = time.monotonic()

    def execute():
        suite = unittest.defaultTestLoader.discover(str(ROOT / "hia/tests"),
                                                   pattern="test_*.py", top_level_dir=str(ROOT))
        suite = route_current_suite(suite, ROOT)
        suite, selected_partition = select_suite(suite, args.shard, plan)
        if args.shard == "general-worker":
            from hia.tools.worker_suite import run_parallel_suite
            child_observation = run_parallel_suite(suite, before, head_before,
                args.output.parent / (args.output.stem + "-worker-processes"))
            return child_observation[0], selected_partition, child_observation
        observed = unittest.TextTestRunner(stream=sys.stderr, verbosity=2,
                                           resultclass=ObservedResult).run(suite)
        return observed, selected_partition, None

    observed, builds, calls, linked_builds = observe_suite(before, execute)
    result, partition, children = observed
    process_observation = None
    if children is not None:
        _, child_builds, child_calls, child_linked, process_observation = children
        builds.extend(child_builds)
        calls.update(child_calls)
        linked_builds.update(child_linked)
    after = sources()
    head_after = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    stable = before == after and head_before == head_after
    partition = record_completion(partition, result)
    accepted = (result.wasSuccessful() and stable and partition["all_selected_completed"]
                and (not args.require_rust_oracle or not result.skipped))
    binding_path = ROOT / "hia/qualification/compiler-binding.json"
    compiler_binding = json.loads(binding_path.read_text())
    compiler_matches = all(b["compiler_sha256"] == compiler_binding["compiler_sha256"]
        for b in builds if b["chain_migration"]["backend"] == "selfhost")
    compiler_matches = compiler_matches and all(
        pins <= {compiler_binding["compiler_sha256"]}
        for _, pins in (validate_linked_build(record, before) for record in linked_builds.values()))
    oracle_failure = None
    try:
        oracles_after = oracle_snapshot(args.shard)
    except (OSError, ValueError) as exc:
        oracles_after = {}
        oracle_failure = str(exc)
    oracle_after_records = oracle_records(oracles_after)
    oracles_unchanged = oracle_failure is None and oracles_before == oracles_after
    pins_unchanged = all(oracle_before_records.get(key) == oracle_after_records.get(key)
                         == {"executable_sha256": wanted} for key, wanted in pinned_oracles.items())
    accepted = accepted and compiler_matches and pins_unchanged and oracles_unchanged
    reference = oracle_after_records.get("TRNM_HIA_RUST_REFERENCE")
    report = {"schema": ORACLE_FENCE_SCHEMA,
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if accepted and not result.skipped else "PASS_WITH_SKIPS" if accepted else "FAIL",
        "source_commit_observed": head_before,
        "lineage": actual_lineage,
        "test_partition": partition,
        "worker_processes": process_observation,
        "independent_rust_oracles_required": args.require_rust_oracle,
        "working_tree_dirty": bool(subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True)),
        "source_inputs": before, "source_set_sha256": digest(json.dumps(before, sort_keys=True, separators=(",", ":")).encode()),
        "source_unchanged_during_tests": stable,
        "tests": {"run": result.testsRun, "failures": [(str(test), error) for test, error in result.failures],
            "errors": [(str(test), error) for test, error in result.errors],
            "skipped": [(str(test), why) for test, why in result.skipped]},
        "native_calls_through_shared_runner": [{"backend": b, "outcome": s, "count": count}
                                               for (b, s), count in sorted(calls.items())],
        "additional_raw_abi_probes": "The crypto, closed-round, state-root and executor suites also execute explicit native pointer/capacity probes outside the shared-runner counts. M05 lane-owner tests retain actual private contexts across raw native calls, compare complete public-operation histories with the original Rust crate and exercise a real allocator refusal. State-root executes the original 65536-row limit in a separately bounded native child; executor executes an 8192-transaction arena with real misalignment. RS46 executes the original 4 MiB chunk and 6292022-byte six-shard input through its separately bounded native runner; these byte calls are outside the shared-runner counts. Escrow and governance execute complete private mutable sessions through bounded native runners, including real allocation failures; their calls and complete original comparisons remain in dedicated raw artifacts outside shared-runner counts. Peer-lease values use another bounded native runner and retain both the complete actual original crate baseline and all private value comparisons in their own artifact. Oracle values and serde_json use separate sealed native children; their calls, four complete original crate configurations, checked-overflow traps and raw comparisons remain in a dedicated artifact outside shared-runner counts. Control-plane value, private-registry and local signature-guard suites retain their actual original Rust and native observations in separate artifacts; the new local Ed25519 provider profile does not establish production identity. Reactor synthetic API contracts are separate native ELF calls, not real OS fault injection. Complete OS reactor, persistence, executor-original, transport-original and RS46-original controls run in their own mandatory workflow steps. Work's deterministic hardware-scheduled handshake regression and complete native runtime regression have dedicated actual process and raw evidence.",
        "builds": builds, "linked_builds": list(linked_builds.values()),
        "wall_seconds": time.monotonic() - started,
        "rust_reference": None if reference is None else {
            "executable_sha256": reference["executable_sha256"],
            "compiler": subprocess.check_output(["rustc", "-Vv"], text=True)},
        "rust_oracles": oracle_after_records, "rust_oracles_before": oracle_before_records,
        "rust_oracles_unchanged": oracles_unchanged, "rust_oracle_measurement_failure": oracle_failure,
        "pinned_rust_oracles": pinned_oracles,
        "pinned_rust_oracles_unchanged": pins_unchanged,
        "rust_libraries": {key: {"rlib_sha256": digest(Path(os.environ[key]).read_bytes())}
                           for key in ("TRNM_HIA_RUST_TYPES_RLIB",) if os.environ.get(key)},
        "upstream_cold_gate_executed_in_this_run": False,
        "retained_compiler_binding_sha256": digest(binding_path.read_bytes()),
        "selfhost_compiler_matches_cold_qualified_image": compiler_matches,
        "whole_chain_native": False,
        "old_stack_can_be_removed": False, "production_activation": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"status": report["status"], "tests": result.testsRun, "shard": args.shard,
                      "skipped": len(result.skipped), "source_set_sha256": report["source_set_sha256"],
                      "shared_runner_calls": sum(calls.values()), "wall_seconds": report["wall_seconds"]}))
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
