#!/usr/bin/env python3
"""Exact V31 ordinary-source continuation from the published V30 metadata child.

The fixed V19 document bridge remains historical; it cannot replace the V30
parent of the new source checkpoint. This finite contract binds source identity
and review only. All existing qualification and activation refusals remain.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import check_pq_current_source_successor_v30 as v30

v2 = v30.v2
original = v30.original
require, canonical, sha = v30.require, v30.canonical, v30.sha
strict_json, exact_fields, digest = v30.strict_json, v30.exact_fields, v30.digest
SuccessorError = v30.SuccessorError
HEX40, HEX64 = v30.HEX40, v30.HEX64
REVIEWED_PREDECESSOR_BLOB = v30.REVIEWED_PREDECESSOR_BLOB
PROVIDER_PROFILE = v30.PROVIDER_PROFILE
INVENTORY_PATH = v30.INVENTORY_PATH
path_blob_roster = v30.path_blob_roster
verify_inventory_roster = v30.verify_inventory_roster

SCHEMA = "trnm-pq-current-source-successor-v31"
REVIEW_SCHEMA = "trnm-pq-current-source-successor-review-v31"
MANIFEST = "config/pon/pq-current-source-successor-v31.json"
REVIEW_LEDGER = "docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V31.json"
PREVIOUS_V30 = {'commit': '720d318ed183b0fd8cc5da7d19731a9f8021a954',
 'current_delta_sha256': '1ddf5b7f18d27c21e9b6e011cd12ef45ffa2215630efad26e6f074117f43e2c1',
 'exact_entry_count': 846,
 'manifest_blob': 'c5f806b9e223b35cf6dbc3fa2c4a592380375366',
 'manifest_sha256': 'e2fc8864340ba9adbe54e8c558e05aedf2c0f3181f347a20cf4d90aacd6b443f',
 'review_blob': '1f139db9c2344d62f4a0e7de0a93886268f47cfe',
 'review_sha256': '90e61a45ee961aa3f66e464208fbdf44d06c693120a34d025822a835ebc34a1c',
 'tree': '4c7ba23413d7ea9c34ee8df42dfaf093e2744e4f'}
SOURCE_BASE_BRIDGE = v30.SOURCE_BASE_BRIDGE
HISTORICAL_BRIDGE_PREVIOUS = v30.HISTORICAL_BRIDGE_PREVIOUS
PRIOR_VERSIONS = v30.PRIOR_VERSIONS + ((PREVIOUS_V30, v30),)
CURRENT_DELTA_PATHS = frozenset(['.github/workflows/chain-hepta-closure-candidate.yml',
 'docs/development/evidence/chain-cell-audit-20261231/CHAIN_AUDIT_20261231.md',
 'docs/development/evidence/chain-cell-audit-20261231/MEAN_BENEFIT_PROOF.md',
 'docs/development/evidence/chain-cell-audit-20261231/ci_confirmation_diagnosis.json',
 'docs/development/evidence/chain-cell-audit-20261231/ci_failure_readback.json',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-0.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-1.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-2.stdout.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_after.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_before.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_descriptor_derivation.json',
 'docs/development/evidence/chain-cell-audit-20261231/closure_final_execution.json',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-0.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-1.stdout.txt',
 'docs/development/evidence/chain-cell-audit-20261231/final_execution.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_bound.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_repository.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_tests.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_continuity_review.json',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_mean_review.json',
 'scripts/ci/check_pq_current_source_successor_v31.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v31.py',
 'scripts/ci/test_pq_proof_profile_binding.py',
 'scripts/ci/test_project_boundary.py',
 'scripts/ci/test_w1_upstream_security.py',
 'scripts/ci/w1_upstream_security.py',
 'scripts/dev_fixed_mean_benefit_v1.py',
 'scripts/probe_mean_benefit_v1.py',
 'scripts/test_fixed_mean_benefit_v1.py',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/kernel_cpu_observation.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/observation.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/sample_coverage.rs',
 'trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero.rs',
 'trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero/request_cost.rs'])
# First coverage adds 28 exact records, including the existing unreviewed kernel CPU module.
# All preceding coverage remains exact; Git presence alone is not prior review coverage.
ADDED_SOURCE_PATHS = frozenset(['docs/development/evidence/chain-cell-audit-20261231/CHAIN_AUDIT_20261231.md',
 'docs/development/evidence/chain-cell-audit-20261231/MEAN_BENEFIT_PROOF.md',
 'docs/development/evidence/chain-cell-audit-20261231/ci_confirmation_diagnosis.json',
 'docs/development/evidence/chain-cell-audit-20261231/ci_failure_readback.json',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-0.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-1.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-2.stdout.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_after.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_before.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_descriptor_derivation.json',
 'docs/development/evidence/chain-cell-audit-20261231/closure_final_execution.json',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-0.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-1.stdout.txt',
 'docs/development/evidence/chain-cell-audit-20261231/final_execution.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_bound.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_repository.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_tests.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_continuity_review.json',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_mean_review.json',
 'scripts/ci/check_pq_current_source_successor_v31.py',
 'scripts/ci/test_pq_current_source_successor_v31.py',
 'scripts/dev_fixed_mean_benefit_v1.py',
 'scripts/probe_mean_benefit_v1.py',
 'scripts/test_fixed_mean_benefit_v1.py',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/kernel_cpu_observation.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/sample_coverage.rs',
 'trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero/request_cost.rs'])
CYCLIC_SOURCE_PATHS = frozenset(['scripts/ci/check_pq_current_source_successor_v31.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v31.py',
 'scripts/ci/test_project_boundary.py'])
EXACT_DONOR_CURRENT_BLOBS = {'.github/workflows/chain-hepta-closure-candidate.yml': 'c55454d67b36fdd29e67c667b532c3e582abab33',
 'docs/development/evidence/chain-cell-audit-20261231/CHAIN_AUDIT_20261231.md': '42d44c8a055e1c3be7690688af268d2dbeb48272',
 'docs/development/evidence/chain-cell-audit-20261231/MEAN_BENEFIT_PROOF.md': '00d0397b784102818512ffc1e8e6a67bafeabc6b',
 'docs/development/evidence/chain-cell-audit-20261231/ci_confirmation_diagnosis.json': 'fd2f50f0ad7f07923bc4c36fabbebd2938a97834',
 'docs/development/evidence/chain-cell-audit-20261231/ci_failure_readback.json': '608221b936150efa3e70aadcc1b223fb8b967a50',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-0.stderr.txt': 'aa7232ed2c9611c414bc352b1666439d73296f24',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-1.stderr.txt': '32dc6c3d883ec852008e6d8bc85d1e2f41804b25',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-2.stdout.txt': '7fc731ab4f3f203b96c809c817a25b32df8aab77',
 'docs/development/evidence/chain-cell-audit-20261231/closure_after.stderr.txt': 'f6c764054503d3d0c5ce274c7d031f0ed8b95266',
 'docs/development/evidence/chain-cell-audit-20261231/closure_before.stderr.txt': '18ad6be119fde9711b509a8a203c7668031129d9',
 'docs/development/evidence/chain-cell-audit-20261231/closure_descriptor_derivation.json': '68b53d5b99b2ece544ed41a50606ddc4722f7a74',
 'docs/development/evidence/chain-cell-audit-20261231/closure_final_execution.json': 'cb0eba2cae01c34864eb59521754ee8e8d1606de',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-0.stderr.txt': '6a39e40cb8ba1f052d08eb4293cf5626c260f12e',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-1.stdout.txt': '4126d59f707646c0c3f9d0f6cfd8950952f33fb8',
 'docs/development/evidence/chain-cell-audit-20261231/final_execution.json': '8326df0b48f5ee6875d1b99049dd1056547efcfb',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe.json': '1a793e8f8c8de7c1bd9774ec6b2d7f0ba1db7d03',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_bound.json': '1f307b3bc14d026715e579354b75f07c51b10370',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_repository.json': '51e526aa29ae7d5c5aa51788ce7b5696e0f580e0',
 'docs/development/evidence/chain-cell-audit-20261231/mean_tests.stderr.txt': 'a31d497d087600bd634b5f494bc4e158a1b159ff',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_continuity_review.json': '91e312d2415d518039d602f87e38bb946f30ca3c',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_mean_review.json': '1cb000961a10d0f73b5a69cc9244e50abebdcc99',
 'scripts/ci/test_pq_proof_profile_binding.py': 'b8b1ddaedd2ce2811d225c91abe02aac648a4b0e',
 'scripts/ci/test_w1_upstream_security.py': 'fc1775137076c6e1b25355bb71c513dca839e7a5',
 'scripts/ci/w1_upstream_security.py': '1013553a6b2dbf23ab66acfe9f342c4f974207b7',
 'scripts/dev_fixed_mean_benefit_v1.py': 'e89de8c454de1be328279c41ac092afd2d2c4a11',
 'scripts/probe_mean_benefit_v1.py': '59584804663d25c000acda9c26047b116d1dd90d',
 'scripts/test_fixed_mean_benefit_v1.py': '2e9bd9fa8c204181b15084d5fef37b7564993a4c',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '863c49878d856eb3f2d99f9ab5b5d80d266a3641',
 'trillionnium/crates/trnm-pon-node/src/ingress.rs': '05007ffaa38d9d188039e94bb182250e0f4ff36c',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import.rs': '2fb9d04fcdc55424241fb26d4653ca1ec8d9788e',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/kernel_cpu_observation.rs': '9d634ebf93284c05f8bcd2c5a88261311736d4ca',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/observation.rs': '988e0a62004560c8dc410c27dd898ab644ef89e1',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/sample_coverage.rs': '15e12a6e6694cf0469c1db1c2014074a2e0ab51d',
 'trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero.rs': 'af362c380409fbd5922a5bf823272d0c7f8ddc21',
 'trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero/request_cost.rs': '1f8101a37b284c1c2cc7e10d1645262ba51aabe2'}
MAX_ADVANCEMENTS = 874


def delta_map(prior_manifest, current_manifest):
    prior, now = path_blob_roster(prior_manifest), path_blob_roster(current_manifest)
    require(set(prior) <= set(now), "previous v30 reviewed path omitted")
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
                    "unchanged prior v30 review row substituted")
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
                        "unchanged prior v30 receipt substituted")
            used.add(ref["sha256"])
    require(used == set(receipts), "unused review receipt")


def validate_successor(predecessor, *raw_and_current):
    """Extend validated V30 by the exact reviewed finite ordinary-source roster.

    The frozen V30 validator retains all older source groups and refusal rules.
    This successor supplies no new historical, provider, formal or evidence route.
    """
    require(len(raw_and_current) == 61, "exact V2-through-V30 raw metadata pairs required")
    *prior_raw, manifest, review, expected_current_delta_sha256 = raw_and_current
    manifest_raw, review_raw = prior_raw[-2:]
    require(type(manifest_raw) is bytes and type(review_raw) is bytes,
            "previous v30 raw identity required")
    require(sha(manifest_raw) == PREVIOUS_V30["manifest_sha256"]
            and original._git_blob(manifest_raw) == PREVIOUS_V30["manifest_blob"]
            and sha(review_raw) == PREVIOUS_V30["review_sha256"]
            and original._git_blob(review_raw) == PREVIOUS_V30["review_blob"],
            "previous v30 frozen manifest/review differs")
    require(v30.MAX_ADVANCEMENTS == PREVIOUS_V30["exact_entry_count"],
            "previous v30 original exact bound changed")
    prior, prior_review = strict_json(manifest_raw), strict_json(review_raw)
    old_effective = v30.validate_successor(
        predecessor, *prior_raw[:-2], prior, prior_review, PREVIOUS_V30["current_delta_sha256"])
    require(len(path_blob_roster(prior)) == PREVIOUS_V30["exact_entry_count"],
            "previous v30 exact roster differs")
    exact_fields(manifest, set(prior) | {"previous_v30"}, "successor")
    require(manifest["schema"] == SCHEMA, "unsupported current successor schema")
    mutable = {"schema", "reviewed_source_commit", "reviewed_source_tree", "source_advancements",
               "new_coverage_paths", "review_ledger_sha256", "current_delta_sha256"}
    require(canonical({key: manifest[key] for key in prior if key not in mutable})
            == canonical({key: prior[key] for key in prior if key not in mutable}),
            "previous frozen envelope or contract differs")
    require(canonical(manifest["previous_v30"]) == canonical(PREVIOUS_V30),
            "previous frozen envelope identity differs")
    require(canonical(manifest["source_base_bridge"]) == canonical(SOURCE_BASE_BRIDGE),
            "source base bridge identity differs")
    require(not CURRENT_DELTA_PATHS & set(SOURCE_BASE_BRIDGE["added_paths"]),
            "source delta cannot rewrite the frozen document bridge")
    require(not any(path.startswith(("formal/", "qualification/", "evidence/"))
                    for path in CURRENT_DELTA_PATHS),
            "no historical/formal/qualification advancement allowed")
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
            "partial, extra, or substituted current v31 delta roster")
    digest(expected_current_delta_sha256, HEX64, "trusted exact current v31 delta digest")
    require(manifest["current_delta_sha256"] == expected_current_delta_sha256,
            "external exact current v31 delta identity differs")
    require(sha(canonical(delta)) == expected_current_delta_sha256,
            "exact current v31 path/blob delta differs")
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
                           PREVIOUS_V30["commit"],checkpoint,"--",path)


verify_source_base_bridge = v30.verify_source_base_bridge


def verify_current_source_base(root, previous, bridge_previous, bridge):
    """Keep the historical bridge and the current V30 parent as separate checks."""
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
        root, PREVIOUS_V30, HISTORICAL_BRIDGE_PREVIOUS, SOURCE_BASE_BRIDGE)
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
        (expected_manifest_sha256, HEX64, "trusted V31 manifest"),
        (expected_review_sha256, HEX64, "trusted V31 review"),
        (expected_current_delta_sha256, HEX64, "trusted V31 delta"),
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
            "external reviewed V31 manifest/review digest mismatch")
    predecessor, manifest, review = map(strict_json, (predecessor_raw, manifest_raw, review_raw))
    require(manifest["review_ledger_sha256"] == expected_review_sha256, "review ledger identity mismatch")
    effective = validate_successor(predecessor, *prior_raw, manifest, review, expected_current_delta_sha256)
    inventory_count = verify_source_checkpoint(root, expected_head, expected_tree, manifest, review, effective)
    result = {
        "schema": "trnm-pq-current-source-successor-check-v31",
        "tested_commit": expected_head, "tested_tree": expected_tree,
        "manifest_sha256": expected_manifest_sha256, "review_ledger_sha256": expected_review_sha256,
        "current_delta_sha256": expected_current_delta_sha256,
        "previous_v30_manifest_sha256": PREVIOUS_V30["manifest_sha256"],
        "previous_v30_exact_bound": PREVIOUS_V30["exact_entry_count"],
        "source_base_commit": PREVIOUS_V30["commit"],
        "source_base_tree": PREVIOUS_V30["tree"],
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
        print(json.dumps({"status":"REFUSE_CURRENT_SUCCESSOR_V31","reason":str(exc),
                          "whole_chain_pq_qualified":False,"production_activation":False},sort_keys=True),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
