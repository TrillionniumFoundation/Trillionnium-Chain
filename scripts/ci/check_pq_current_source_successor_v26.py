#!/usr/bin/env python3
"""Exact V26 ordinary-source continuation from the published V25 metadata child.

The fixed V19 document bridge remains historical; it cannot replace the V25
parent of the new source checkpoint. This finite contract binds source identity
and review only. All existing qualification and activation refusals remain.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import check_pq_current_source_successor_v25 as v25

v2 = v25.v2
original = v25.original
require, canonical, sha = v25.require, v25.canonical, v25.sha
strict_json, exact_fields, digest = v25.strict_json, v25.exact_fields, v25.digest
SuccessorError = v25.SuccessorError
HEX40, HEX64 = v25.HEX40, v25.HEX64
REVIEWED_PREDECESSOR_BLOB = v25.REVIEWED_PREDECESSOR_BLOB
PROVIDER_PROFILE = v25.PROVIDER_PROFILE
INVENTORY_PATH = v25.INVENTORY_PATH
path_blob_roster = v25.path_blob_roster
verify_inventory_roster = v25.verify_inventory_roster

SCHEMA = "trnm-pq-current-source-successor-v26"
REVIEW_SCHEMA = "trnm-pq-current-source-successor-review-v26"
MANIFEST = "config/pon/pq-current-source-successor-v26.json"
REVIEW_LEDGER = "docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V26.json"
PREVIOUS_V25 = {'commit': 'b2c9d0204d3f5cfd1f2a9e9d5d4f27adaba01180',
 'current_delta_sha256': 'b0f0ffb0eb74560c57d1366cb678b200ad626b66405e9e50333e024c409241fe',
 'exact_entry_count': 785,
 'manifest_blob': '4cc9a376c4d2d2e3e6b684373403d53f4a909a3e',
 'manifest_sha256': 'd0c5ed1a9df6779d26a18411e273660cff56791f9ed4835f5fc1914ad0acdf8a',
 'review_blob': '07dc31557a055960c09f2ba0dc5dfc06e8cd72f0',
 'review_sha256': '10eab8d86865c8a053cc29a3f01973adffc829ff3d6c5202ac04b69795acebd2',
 'tree': '028cdae91576bf278c256e179d5ca6968e1dc5d7'}
SOURCE_BASE_BRIDGE = v25.SOURCE_BASE_BRIDGE
HISTORICAL_BRIDGE_PREVIOUS = v25.HISTORICAL_BRIDGE_PREVIOUS
PRIOR_VERSIONS = v25.PRIOR_VERSIONS + ((PREVIOUS_V25, v25),)
CURRENT_DELTA_PATHS = frozenset(['docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
 'docs/development/specs/pon/PFT_NATIVE_METADATA_NAMESPACE_READER_V1.md',
 'docs/development/specs/pon/PFT_NATIVE_TASK_DELEGATE_V1.md',
 'scripts/ci/check_pq_current_source_successor_v26.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v26.py',
 'scripts/ci/test_project_boundary.py',
 'scripts/hcsn_conservative_round2_v1/EVALUATION_BINDING.json',
 'scripts/hcsn_conservative_round2_v1/HOLDOUT_ROSTER_ROUND2.json',
 'scripts/hcsn_conservative_round2_v1/LICENSE.upstream.txt',
 'scripts/hcsn_conservative_round2_v1/MATHEMATICAL_SCOPE_ROUND2.md',
 'scripts/hcsn_conservative_round2_v1/PACKAGE_SOURCE_MANIFEST_FINAL.json',
 'scripts/hcsn_conservative_round2_v1/PROTOCOL_ROUND2.md',
 'scripts/hcsn_conservative_round2_v1/README.md',
 'scripts/hcsn_conservative_round2_v1/UPSTREAM_PROVENANCE.json',
 'scripts/hcsn_conservative_round2_v1/acquire_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/calibrate_output_v2.py',
 'scripts/hcsn_conservative_round2_v1/correction_diagnostics_v2.py',
 'scripts/hcsn_conservative_round2_v1/decode_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/evaluate_round2.py',
 'scripts/hcsn_conservative_round2_v1/evaluation_aggregates_v2.py',
 'scripts/hcsn_conservative_round2_v1/evaluation_inputs_v2.py',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_EVALUATION_SOURCE_V1.py',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_SELECTION_SOURCE_V1.py',
 'scripts/hcsn_conservative_round2_v1/input_io.py',
 'scripts/hcsn_conservative_round2_v1/make_private_manifest_round2.py',
 'scripts/hcsn_conservative_round2_v1/patch_models.py',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/config.py',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/model.py',
 'scripts/hcsn_conservative_round2_v1/plan_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/run_round2.py',
 'scripts/hcsn_conservative_round2_v1/video_metrics.py',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs',
 'trillionnium/crates/trnm-pon-node/src/lib.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1/tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata/tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history/versioned_v2.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/task_delivery/intents.rs'])
# First successor-review coverage, including existing original-pinned Git files.
ADDED_SOURCE_PATHS = frozenset(['docs/development/specs/pon/PFT_NATIVE_METADATA_NAMESPACE_READER_V1.md',
 'docs/development/specs/pon/PFT_NATIVE_TASK_DELEGATE_V1.md',
 'scripts/ci/check_pq_current_source_successor_v26.py',
 'scripts/ci/test_pq_current_source_successor_v26.py',
 'scripts/hcsn_conservative_round2_v1/EVALUATION_BINDING.json',
 'scripts/hcsn_conservative_round2_v1/HOLDOUT_ROSTER_ROUND2.json',
 'scripts/hcsn_conservative_round2_v1/LICENSE.upstream.txt',
 'scripts/hcsn_conservative_round2_v1/MATHEMATICAL_SCOPE_ROUND2.md',
 'scripts/hcsn_conservative_round2_v1/PACKAGE_SOURCE_MANIFEST_FINAL.json',
 'scripts/hcsn_conservative_round2_v1/PROTOCOL_ROUND2.md',
 'scripts/hcsn_conservative_round2_v1/README.md',
 'scripts/hcsn_conservative_round2_v1/UPSTREAM_PROVENANCE.json',
 'scripts/hcsn_conservative_round2_v1/acquire_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/calibrate_output_v2.py',
 'scripts/hcsn_conservative_round2_v1/correction_diagnostics_v2.py',
 'scripts/hcsn_conservative_round2_v1/decode_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/evaluate_round2.py',
 'scripts/hcsn_conservative_round2_v1/evaluation_aggregates_v2.py',
 'scripts/hcsn_conservative_round2_v1/evaluation_inputs_v2.py',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_EVALUATION_SOURCE_V1.py',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_SELECTION_SOURCE_V1.py',
 'scripts/hcsn_conservative_round2_v1/input_io.py',
 'scripts/hcsn_conservative_round2_v1/make_private_manifest_round2.py',
 'scripts/hcsn_conservative_round2_v1/patch_models.py',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/config.py',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/model.py',
 'scripts/hcsn_conservative_round2_v1/plan_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/run_round2.py',
 'scripts/hcsn_conservative_round2_v1/video_metrics.py',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1/tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata/tests.rs'])
CYCLIC_SOURCE_PATHS = frozenset(['scripts/ci/check_pq_current_source_successor_v26.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v26.py',
 'scripts/ci/test_project_boundary.py'])
EXACT_DONOR_CURRENT_BLOBS = {'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': '8387dab4e0189e79cf20e98021061f475a66911a',
 'docs/development/specs/pon/PFT_NATIVE_METADATA_NAMESPACE_READER_V1.md': '277bcb0035a29d86bcbf51409319944751795a71',
 'docs/development/specs/pon/PFT_NATIVE_TASK_DELEGATE_V1.md': '69beecd91932e24170fcb379692d1c9f0ad8a97f',
 'scripts/hcsn_conservative_round2_v1/EVALUATION_BINDING.json': '53561d8195869e9be342ddcdd7efb9e4297afaf3',
 'scripts/hcsn_conservative_round2_v1/HOLDOUT_ROSTER_ROUND2.json': '1b4525f6cc2f447a8a9f0c1a45842ff6f73fc5f9',
 'scripts/hcsn_conservative_round2_v1/LICENSE.upstream.txt': '4606e72e042564097e8780d66c1d4dcb611869bd',
 'scripts/hcsn_conservative_round2_v1/MATHEMATICAL_SCOPE_ROUND2.md': 'edff41ceea1f7bc4ac6050ae4a8e208a72034d2f',
 'scripts/hcsn_conservative_round2_v1/PACKAGE_SOURCE_MANIFEST_FINAL.json': 'b65f73737069fd7e87ec612bf2c2e88e9e0cef01',
 'scripts/hcsn_conservative_round2_v1/PROTOCOL_ROUND2.md': 'd4fdffb29005576d0d31eb79e2365b0da593e21d',
 'scripts/hcsn_conservative_round2_v1/README.md': 'e7f2b4de4fe1654a40a7500e05cf3580915e0508',
 'scripts/hcsn_conservative_round2_v1/UPSTREAM_PROVENANCE.json': '054cbe89450f2bae65b6e41c2d26dcbd07757df7',
 'scripts/hcsn_conservative_round2_v1/acquire_kth_round2.py': '0e1cfefdefb3e8934d87d9e7e25c44e6cc06c498',
 'scripts/hcsn_conservative_round2_v1/calibrate_output_v2.py': '55ef29b8c91768e83b3e34c5802893d4fb7dd5aa',
 'scripts/hcsn_conservative_round2_v1/correction_diagnostics_v2.py': 'b38d8df9d05ac50c4e93b4038412c8a26adff5a3',
 'scripts/hcsn_conservative_round2_v1/decode_kth_round2.py': '9673825e23667b30c1cab20871cf1e1dc2421652',
 'scripts/hcsn_conservative_round2_v1/evaluate_round2.py': 'd5427baa5fa5f01c69717dc36b502377fee3f903',
 'scripts/hcsn_conservative_round2_v1/evaluation_aggregates_v2.py': 'd7ad2762a7f06c2bd66ab3a25071ba7a232b59ef',
 'scripts/hcsn_conservative_round2_v1/evaluation_inputs_v2.py': '8d5c85817ca55383100a84932cef94ae435f1beb',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_EVALUATION_SOURCE_V1.py': 'ab7ab3f7fc8b959542d790dd84cfa78a637b4081',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_SELECTION_SOURCE_V1.py': 'ee79570ac1b8ef125b93ca2d47830d11fa3ff81d',
 'scripts/hcsn_conservative_round2_v1/input_io.py': '1d051a1ff680dfff26206b519feb7aece685b1fc',
 'scripts/hcsn_conservative_round2_v1/make_private_manifest_round2.py': '67e03862519aaf0050f0399b18319539b3ad3d12',
 'scripts/hcsn_conservative_round2_v1/patch_models.py': '5cc92c815dad2eb0e10495e2363f1908c6f86846',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/config.py': '2d8cece354840fc1aa952d3d54ea67e97fe9d892',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/model.py': '36f6c71d0b01cfab16bb28f2d6e22041587444cd',
 'scripts/hcsn_conservative_round2_v1/plan_kth_round2.py': 'c6411c715ddb85f7eca1ba87ffc7434b7db08ccc',
 'scripts/hcsn_conservative_round2_v1/run_round2.py': 'e0a53c3a8082c1854ee3731cd9c539f83a5ea69b',
 'scripts/hcsn_conservative_round2_v1/video_metrics.py': '554551189d94df594eb6060e8709306f07659031',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': 'ab522556aa9885884ef7ca1ff6bb6bb7f3ef340d',
 'trillionnium/crates/trnm-pon-node/src/lib.rs': 'fa18e4c2bee3f9b206c8f7eb7aec0720adb8aee3',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1.rs': '1af6ff92377049a024015e0ddc55b255eaf23a00',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1/tests.rs': '38552588a70bdefbc8fff07a23e1269cfa5fd4a7',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs': 'cec859c195aa55d7cd07ec23e812031f4ca7c4b1',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata.rs': '060b46a86300cd404950b145b1b7207c2307dc57',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata/tests.rs': 'bb00728f8267351db239247dbc31e4dd96e5f694',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history.rs': 'e86fbdc0331225cf7f8287401f81aa6227603b08',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history/versioned_v2.rs': '34f18c48a389ed83fc6b60a30c5d25e7fcd854f7',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/task_delivery/intents.rs': '74025661211827fbf11ae2932a661bda211862a8'}
MAX_ADVANCEMENTS = 818


def delta_map(prior_manifest, current_manifest):
    prior, now = path_blob_roster(prior_manifest), path_blob_roster(current_manifest)
    require(set(prior) <= set(now), "previous v25 reviewed path omitted")
    return {path: {"previous_blob": prior.get(path), "current_blob": blob}
            for path, blob in now.items() if prior.get(path) != blob}


def _validate_review(prior_review, manifest, review, original_pins, delta):
    """Validate new rows and preserve every unchanged historical row and receipt."""
    exact_fields(review, prior_review.keys(), "review")
    require(review["schema"] == REVIEW_SCHEMA and all(
        review[key] == manifest[key] for key in ("reviewed_source_commit", "reviewed_source_tree")),
        "review/source identity mismatch")
    digest(manifest["review_ledger_sha256"], HEX64, "review ledger identity")
    require(sha(canonical(review)) == manifest["review_ledger_sha256"],
            "review ledger bytes differ from bound identity")
    rows, receipts = review["rows"], review["receipt_index"]
    bindings = {**manifest["source_advancements"], **manifest["new_coverage_paths"]}
    require(type(rows) is dict and set(rows) == set(bindings), "unreviewed/extra path")
    require(type(receipts) is dict and 0 < len(receipts) <= MAX_ADVANCEMENTS * 8,
            "missing/excessive independent receipt index")
    for identity, record in receipts.items():
        digest(identity, HEX64, "receipt identity")
        exact_fields(record, ("kind", "scope", "tested_source_commit", "log_sha256",
                              "observation", "limitations"), "receipt contents")
        require(sha(canonical(record)) == identity, "receipt contents differ from bound identity")
        require(record["kind"] in ("actual-test-log-digest", "test-observation-without-raw-log",
                                  "manual-static-delta-review"), "unknown validation evidence kind")
        require(type(record["scope"]) is str and 10 <= len(record["scope"]) <= 300,
                "invalid receipt scope")
        if record["tested_source_commit"] is not None:
            digest(record["tested_source_commit"], HEX40, "tested receipt source commit")
        if record["kind"] == "actual-test-log-digest":
            digest(record["log_sha256"], HEX64, "actual raw log digest")
        else:
            require(record["log_sha256"] is None, "non-log observation cannot claim raw log digest")
        for key in ("observation", "limitations"):
            require(type(record[key]) is str and 10 <= len(record[key]) <= 4000,
                    "missing receipt observation or limitations")
    used = set()
    for path, binding in bindings.items():
        exact_fields(binding, ("old_blob", "new_blob", "review_row_sha256"), "path binding")
        digest(binding["new_blob"], HEX40, "new Git blob")
        digest(binding["review_row_sha256"], HEX64, "review row identity")
        require(binding["old_blob"] == original_pins.get(path)
                and binding["new_blob"] != binding["old_blob"],
                "wrong original pin or unchanged advancement")
        row = rows[path]
        exact_fields(row, ("path", "old_blob", "new_blob", "origin_commit", "source_diff_sha256",
                           "review_scope", "review_notes", "validation_receipts"), "review row")
        require(row["path"] == path and row["old_blob"] == binding["old_blob"]
                and row["new_blob"] == binding["new_blob"]
                and sha(canonical(row)) == binding["review_row_sha256"],
                "review row not bound to exact path identities")
        if path not in delta:
            require(canonical(row) == canonical(prior_review["rows"][path]),
                    "unchanged prior v25 review row substituted")
        digest(row["origin_commit"], HEX40, "review origin")
        digest(row["source_diff_sha256"], HEX64, "exact source delta")
        require(row["review_scope"] == "current-source-identity-and-bounded-review",
                "unsupported review scope")
        require(type(row["review_notes"]) is str and 20 <= len(row["review_notes"]) <= 4000,
                "missing path review explanation")
        refs = row["validation_receipts"]
        require(type(refs) is list and 0 < len(refs) <= 32, "missing validation receipts")
        for ref in refs:
            exact_fields(ref, ("scope", "sha256"), "validation receipt")
            digest(ref["sha256"], HEX64, "validation receipt digest")
            require(ref["sha256"] in receipts and ref["scope"] == receipts[ref["sha256"]]["scope"],
                    "unbound or mismatched validation receipt")
            if path not in delta:
                require(ref["sha256"] in prior_review["receipt_index"]
                        and canonical(receipts[ref["sha256"]])
                        == canonical(prior_review["receipt_index"][ref["sha256"]]),
                        "unchanged prior v25 receipt substituted")
            used.add(ref["sha256"])
    require(used == set(receipts), "unused review receipt")


def validate_successor(predecessor, *raw_and_current):
    """Extend validated V25 by the exact reviewed finite ordinary-source roster.

    The frozen V25 validator retains all older source groups and refusal rules.
    This successor supplies no new historical, provider, formal or evidence route.
    """
    require(len(raw_and_current) == 51, "exact V2-through-V25 raw metadata pairs required")
    *prior_raw, manifest, review, expected_current_delta_sha256 = raw_and_current
    manifest_raw, review_raw = prior_raw[-2:]
    require(type(manifest_raw) is bytes and type(review_raw) is bytes,
            "previous v25 raw identity required")
    require(sha(manifest_raw) == PREVIOUS_V25["manifest_sha256"]
            and original._git_blob(manifest_raw) == PREVIOUS_V25["manifest_blob"]
            and sha(review_raw) == PREVIOUS_V25["review_sha256"]
            and original._git_blob(review_raw) == PREVIOUS_V25["review_blob"],
            "previous v25 frozen manifest/review differs")
    require(v25.MAX_ADVANCEMENTS == PREVIOUS_V25["exact_entry_count"],
            "previous v25 original exact bound changed")
    prior, prior_review = strict_json(manifest_raw), strict_json(review_raw)
    old_effective = v25.validate_successor(
        predecessor, *prior_raw[:-2], prior, prior_review, PREVIOUS_V25["current_delta_sha256"])
    require(len(path_blob_roster(prior)) == PREVIOUS_V25["exact_entry_count"],
            "previous v25 exact roster differs")
    exact_fields(manifest, set(prior) | {"previous_v25"}, "successor")
    require(manifest["schema"] == SCHEMA, "unsupported current successor schema")
    mutable = {"schema", "reviewed_source_commit", "reviewed_source_tree", "source_advancements",
               "new_coverage_paths", "review_ledger_sha256", "current_delta_sha256"}
    require(canonical({key: manifest[key] for key in prior if key not in mutable})
            == canonical({key: prior[key] for key in prior if key not in mutable}),
            "previous frozen envelope or contract differs")
    require(canonical(manifest["previous_v25"]) == canonical(PREVIOUS_V25),
            "previous frozen envelope identity differs")
    require(canonical(manifest["source_base_bridge"]) == canonical(SOURCE_BASE_BRIDGE),
            "source base bridge identity differs")
    require(not CURRENT_DELTA_PATHS & set(SOURCE_BASE_BRIDGE["added_paths"]),
            "source delta cannot rewrite the frozen document bridge")
    require(all(value is False for value in manifest["qualification"].values()),
            "qualification promotion")
    for key in ("reviewed_source_commit", "reviewed_source_tree"):
        digest(manifest[key], HEX40, key)
    diff, new = manifest["source_advancements"], manifest["new_coverage_paths"]
    require(type(diff) is dict and type(new) is dict and not set(diff) & set(new)
            and len(diff) + len(new) == MAX_ADVANCEMENTS, "invalid successor path roster")
    pins = predecessor["pinned_blobs"]
    require(set(diff) <= set(pins) and not set(new) & set(pins),
            "old pin omitted or replaced by new-path declaration")
    delta = delta_map(prior, manifest)
    require(set(path_blob_roster(manifest)) == set(path_blob_roster(prior)) | ADDED_SOURCE_PATHS,
            "new source coverage differs from the exact reviewed extension")
    require(set(delta) == CURRENT_DELTA_PATHS,
            "partial, extra, or substituted current v26 delta roster")
    digest(expected_current_delta_sha256, HEX64, "trusted exact current v26 delta digest")
    require(manifest["current_delta_sha256"] == expected_current_delta_sha256,
            "external exact current v26 delta identity differs")
    require(sha(canonical(delta)) == expected_current_delta_sha256,
            "exact current v26 path/blob delta differs")
    require(set(EXACT_DONOR_CURRENT_BLOBS) == CURRENT_DELTA_PATHS - CYCLIC_SOURCE_PATHS,
            "fixed donor roster differs from the complete non-cyclic source delta")
    for path, oid in EXACT_DONOR_CURRENT_BLOBS.items():
        require(delta[path]["current_blob"] == oid, "explicit current donor blob differs: " + path)
    _validate_review(prior_review, manifest, review, pins, delta)
    # The predecessor was fully validated above. Only the finite ordinary-source
    # map changes here; every historical byte and semantic declaration persists.
    effective = dict(old_effective)
    effective["pinned_blobs"] = {**old_effective["pinned_blobs"],
                                **{path: row["current_blob"] for path, row in delta.items()}}
    effective["required_paths"] = predecessor["required_paths"] + sorted(new)
    require(all(effective["pinned_blobs"][path] == oid
                for path, oid in pins.items()
                if path.startswith(("formal/", "qualification/", "evidence/"))),
            "historical pin substituted")
    return effective


def source_diff_bytes(root, path, checkpoint):
    return v2.git_metadata(root,"diff","--binary","--full-index","--no-color",
                           "--no-ext-diff","--no-textconv","--no-renames",
                           PREVIOUS_V25["commit"],checkpoint,"--",path)


verify_source_base_bridge = v25.verify_source_base_bridge


def verify_current_source_base(root, previous, bridge_previous, bridge):
    """Keep the historical bridge and the current V25 parent as separate checks."""
    historical = verify_source_base_bridge(root, bridge_previous, bridge)
    metadata = v2.git_metadata
    require(metadata(root, "rev-parse", previous["commit"] + "^{tree}").decode().strip()
            == previous["tree"], "frozen previous source tree differs")
    metadata(root, "merge-base", "--is-ancestor", historical["commit"], previous["commit"])
    return {"commit": previous["commit"], "tree": previous["tree"]}


def verify_source_checkpoint(root,expected_head,expected_tree,manifest,review,effective):
    """Bind the direct source checkpoint and exact metadata-only child without raw evidence."""
    metadata=v2.git_metadata;safe=original._safe_regular
    require(root.resolve(strict=True)==root and
            metadata(root,"rev-parse","--show-toplevel").decode().strip()==str(root),
            "aliased or wrong worktree")
    require(metadata(root,"rev-parse","HEAD").decode().strip()==expected_head and
            metadata(root,"rev-parse","HEAD^{tree}").decode().strip()==expected_tree,
            "current HEAD/tree differs from independently supplied identity")
    source_base = verify_current_source_base(
        root, PREVIOUS_V25, HISTORICAL_BRIDGE_PREVIOUS, SOURCE_BASE_BRIDGE)
    checkpoint=manifest["reviewed_source_commit"]
    require(metadata(root,"rev-parse",checkpoint+"^{tree}").decode().strip()==manifest["reviewed_source_tree"],
            "reviewed source checkpoint tree mismatch")
    require(metadata(root,"rev-list","--parents","-n","1",checkpoint).decode().split()==[checkpoint,source_base["commit"]],
            "reviewed source checkpoint is not direct source-base child")
    require(metadata(root,"rev-list","--parents","-n","1",expected_head).decode().split()==[expected_head,checkpoint],
            "current metadata commit is not direct reviewed source child")
    def changed(a,b):
        return {p.decode("utf-8") for p in metadata(root,"diff-tree","-r","--no-commit-id",
                    "--no-renames","--name-only","-z",a,b).split(b"\0") if p}
    require(changed(source_base["commit"],checkpoint)==CURRENT_DELTA_PATHS,
            "reviewed source checkpoint path set differs")
    require(changed(checkpoint,expected_head)=={MANIFEST,REVIEW_LEDGER},
            "unexpected metadata-child source change")
    entries=v2.committed_entries(root,expected_head)
    source_entries=v2.committed_entries(root,checkpoint)
    inventory_count=verify_inventory_roster(root,entries)
    roster=path_blob_roster(manifest)
    for p in sorted(CURRENT_DELTA_PATHS):
        row=review["rows"][p];oid=roster[p]
        require(row["origin_commit"]==checkpoint,"current delta origin checkpoint differs: "+p)
        require(sha(source_diff_bytes(root,p,checkpoint))==row["source_diff_sha256"],
                "reviewed source delta bytes differ: "+p)
        require(source_entries.get(p)==entries.get(p) and entries[p][2]==oid and
                original._git_blob(safe(root,p))==oid,
                "current delta working/committed source differs: "+p)
    # Check exact current committed metadata even in structure-only mode.
    for p in (MANIFEST,REVIEW_LEDGER):
        require(entries.get(p,())[:2] in (("100644","blob"),("100755","blob")) and
                original._git_blob(safe(root,p))==entries[p][2],
                "current working metadata is not the committed object: "+p)
    # Preserve effective committed non-evidence pins and enumerate source
    # coverage by immutable tree metadata. Original raw historical bytes are
    # outside this check and remain required for the full overlay validator.
    pins=effective["pinned_blobs"]
    for p,oid in pins.items():
        require(p in entries and entries[p][:2] in (("100644","blob"),("100755","blob")),
                "committed pin path missing or nonregular: "+p)
        if not p.startswith("evidence/"):
            require(entries[p][2]==oid,"current committed source pin differs: "+p)
    for directory in original.PQ_SOURCE_DIRS:
        for path,entry in entries.items():
            if not path.startswith(directory+"/"):
                continue
            rel=Path(path[len(directory)+1:])
            if rel.suffix not in (".rs",".py",".c") or (
                    directory not in original.COMPLETE_OWNER_SOURCE_DIRS and
                    not original.is_pq_source(rel.parts)):
                continue
            require(entry[:2] in (("100644","blob"),("100755","blob")) and pins.get(path)==entry[2],
                    "unreviewed committed current PQ coverage path: "+path)
    return inventory_count



def inspect(root, expected_head, expected_tree, expected_manifest_sha256,
            expected_review_sha256, expected_current_delta_sha256, *, structure_only=False):
    root = Path(root).absolute()
    for value, pattern, label in (
        (expected_head, HEX40, "trusted expected head"),
        (expected_tree, HEX40, "trusted expected tree"),
        (expected_manifest_sha256, HEX64, "trusted V26 manifest"),
        (expected_review_sha256, HEX64, "trusted V26 review"),
        (expected_current_delta_sha256, HEX64, "trusted V26 delta"),
    ):
        digest(value, pattern, label)
    metadata, safe = v2.git_metadata, original._safe_regular
    previous_versions = PRIOR_VERSIONS
    old_bytes = []
    prior_raw = []
    for prior, module in previous_versions:
        metadata(root, "merge-base", "--is-ancestor", prior["commit"], expected_head)
        require(metadata(root, "rev-parse", prior["commit"]+"^{tree}").decode().strip() == prior["tree"],
                "previous historical source tree differs")
        for path, key in ((module.MANIFEST, "manifest_blob"), (module.REVIEW_LEDGER, "review_blob")):
            require(metadata(root, "rev-parse", prior["commit"]+":"+path).decode().strip() == prior[key],
                    "previous frozen committed metadata differs")
            raw = safe(root, path)
            old_bytes.append((path, raw))
            prior_raw.append(raw)
    predecessor_raw = safe(root, original.REL_MANIFEST)
    require(original._git_blob(predecessor_raw) == REVIEWED_PREDECESSOR_BLOB,
            "predecessor corpus working bytes changed")
    manifest_raw, review_raw = safe(root, MANIFEST), safe(root, REVIEW_LEDGER)
    require(sha(manifest_raw) == expected_manifest_sha256 and sha(review_raw) == expected_review_sha256,
            "external reviewed V26 manifest/review digest mismatch")
    predecessor, manifest, review = map(strict_json, (predecessor_raw, manifest_raw, review_raw))
    require(manifest["review_ledger_sha256"] == expected_review_sha256, "review ledger identity mismatch")
    effective = validate_successor(predecessor, *prior_raw, manifest, review, expected_current_delta_sha256)
    inventory_count = verify_source_checkpoint(root, expected_head, expected_tree, manifest, review, effective)
    result = {
        "schema": "trnm-pq-current-source-successor-check-v26",
        "tested_commit": expected_head, "tested_tree": expected_tree,
        "manifest_sha256": expected_manifest_sha256, "review_ledger_sha256": expected_review_sha256,
        "current_delta_sha256": expected_current_delta_sha256,
        "previous_v25_manifest_sha256": PREVIOUS_V25["manifest_sha256"],
        "previous_v25_exact_bound": PREVIOUS_V25["exact_entry_count"],
        "source_base_commit": PREVIOUS_V25["commit"],
        "source_base_tree": PREVIOUS_V25["tree"],
        "historical_source_base_bridge_commit": SOURCE_BASE_BRIDGE["commit"],
        "source_base_bridge_verified": True,
        "current_delta_entries": len(CURRENT_DELTA_PATHS),
        "committed_native_inventory_paths": inventory_count,
        "current_source_advancements": len(manifest["source_advancements"]),
        "new_source_coverage_paths": len(manifest["new_coverage_paths"]),
        "full_original_private_validator_executed": False,
        "full_physical_worktree_verified": False,
        "review_owner_authenticated_here": False,
        "historical_semantics_qualified": False,
        "cryptographic_acceptance": False, "production_activation": False,
        "whole_chain_pq_qualified": False, "public_projection_substitution_used": False,
        "native_runtime_executed_here": False, "original_failed_ci_reclassified": False,
    }
    if structure_only:
        require(not metadata(root, "diff", "--no-ext-diff", "--no-renames", "--name-only", "-z")
                and not metadata(root, "diff", "--cached", "--name-only", "-z")
                and not metadata(root, "ls-files", "--others", "--exclude-standard", "-z"),
                "structural-only verification requires clean tracked inputs")
        result["status"] = "PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO"
        return result
    selected = v2.overlay_scope(root, expected_head, expected_tree, manifest, effective)
    provider = v2.current_provider_lock(root)
    observed = original._check_manifest(root, effective, expected_provider_version=PROVIDER_PROFILE["current_version"])
    require(observed["status"] == "HOLD_NO_GO" and observed["cryptographic_acceptance"] is False,
            "original complete validator did not retain HOLD")
    all_bytes = [(original.REL_MANIFEST, predecessor_raw), *old_bytes, (MANIFEST, manifest_raw), (REVIEW_LEDGER, review_raw)]
    require(all(safe(root, path) == raw for path, raw in all_bytes),
            "metadata changed during complete verification")
    require(v2.overlay_scope(root, expected_head, expected_tree, manifest, effective) == selected,
            "private overlay/source identity changed during original verification")
    result.update(status="PASS_CURRENT_SUCCESSOR_CONTRACT_HOLD_NO_GO",
                  full_original_private_validator_executed=True,
                  private_original_overlay_paths=len(selected),
                  original_corpus_unchanged=True, original_complete_validator=observed,
                  explicit_current_provider=provider,
                  independent_review_identity_supplied_externally=True)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--expected-head",required=True)
    p.add_argument("--expected-tree",required=True)
    p.add_argument("--expected-manifest-sha256",required=True)
    p.add_argument("--expected-review-sha256",required=True)
    p.add_argument("--expected-current-delta-sha256",required=True)
    p.add_argument("--structure-only",action="store_true",help="Verify only reviewed Git source identity, never original private overlay acceptance.")
    a=p.parse_args()
    try:
        result=inspect(a.root,a.expected_head,a.expected_tree,a.expected_manifest_sha256,
                       a.expected_review_sha256,a.expected_current_delta_sha256,structure_only=a.structure_only)
    except (SuccessorError,original.IntegrityError,OSError,subprocess.SubprocessError,ValueError,
            KeyError,TypeError,RecursionError,UnicodeError) as exc:
        print(json.dumps({"status":"REFUSE_CURRENT_SUCCESSOR_V26","reason":str(exc),
                          "whole_chain_pq_qualified":False,"production_activation":False},sort_keys=True),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
