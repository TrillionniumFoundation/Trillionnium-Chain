#!/usr/bin/env python3
"""Exact V27 ordinary-source continuation from the published V26 metadata child.

The fixed V19 document bridge remains historical; it cannot replace the V26
parent of the new source checkpoint. This finite contract binds source identity
and review only. All existing qualification and activation refusals remain.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import check_pq_current_source_successor_v26 as v26

v2 = v26.v2
original = v26.original
require, canonical, sha = v26.require, v26.canonical, v26.sha
strict_json, exact_fields, digest = v26.strict_json, v26.exact_fields, v26.digest
SuccessorError = v26.SuccessorError
HEX40, HEX64 = v26.HEX40, v26.HEX64
REVIEWED_PREDECESSOR_BLOB = v26.REVIEWED_PREDECESSOR_BLOB
PROVIDER_PROFILE = v26.PROVIDER_PROFILE
INVENTORY_PATH = v26.INVENTORY_PATH
path_blob_roster = v26.path_blob_roster
verify_inventory_roster = v26.verify_inventory_roster

SCHEMA = "trnm-pq-current-source-successor-v27"
REVIEW_SCHEMA = "trnm-pq-current-source-successor-review-v27"
MANIFEST = "config/pon/pq-current-source-successor-v27.json"
REVIEW_LEDGER = "docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V27.json"
PREVIOUS_V26 = {'commit': '8ec1f0edb1258f0a66386e58aba0ddc1a3df585c',
 'current_delta_sha256': 'e4353a7af51fad24695ccc1ca916c8fd68f8747ce2d0fa3143968a9d35f64489',
 'exact_entry_count': 818,
 'manifest_blob': '3600399f1fcd9af72e477a7adee1ea4ce3c50fe6',
 'manifest_sha256': '87d4dae0fe384cf2d0a7c8493040577ab08882226783d86e999fa272ae175206',
 'review_blob': 'd5974e422521cf810c33147233d6919cde316b3b',
 'review_sha256': '445cd0f56aae9e378f91f523022fb21cbd084e02ee7cbd57d1bfc7a6bc4f3148',
 'tree': '3ffd163a4a083887192e5bd7cc45b739eb4bce95'}
SOURCE_BASE_BRIDGE = v26.SOURCE_BASE_BRIDGE
HISTORICAL_BRIDGE_PREVIOUS = v26.HISTORICAL_BRIDGE_PREVIOUS
PRIOR_VERSIONS = v26.PRIOR_VERSIONS + ((PREVIOUS_V26, v26),)
CURRENT_DELTA_PATHS = frozenset(['docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
 'docs/development/specs/pon/PNRL1_BOUNDED_READER_V2.md',
 'scripts/ci/check_pq_current_source_successor_v27.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v27.py',
 'scripts/ci/test_project_boundary.py',
 'scripts/ci/test_throughput_cost_coverage.py',
 'scripts/ci/throughput_cost_coverage.py',
 'scripts/pon_native_risk_reader_v2.py',
 'scripts/test_pon_native_risk_reader_v2.py',
 'trillionnium/crates/trnm-data-availability/examples/cell_cache_read_observer_v1.rs',
 'trillionnium/crates/trnm-data-availability/src/cell/cache_read_statement_tests.rs',
 'trillionnium/crates/trnm-data-availability/src/cell/store.rs',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_completion_binding.rs',
 'trillionnium/crates/trnm-pon-node/src/store.rs',
 'trillionnium/crates/trnm-pon-node/src/store/canonical_snapshot.rs',
 'trillionnium/crates/trnm-pon-node/src/store/header_projection_inline_tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/completion_readback.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_completion.rs'])
# First successor-review coverage, including existing original-pinned Git files.
ADDED_SOURCE_PATHS = frozenset(['docs/development/specs/pon/PNRL1_BOUNDED_READER_V2.md',
 'scripts/ci/check_pq_current_source_successor_v27.py',
 'scripts/ci/test_pq_current_source_successor_v27.py',
 'scripts/ci/test_throughput_cost_coverage.py',
 'scripts/ci/throughput_cost_coverage.py',
 'scripts/pon_native_risk_reader_v2.py',
 'scripts/test_pon_native_risk_reader_v2.py',
 'trillionnium/crates/trnm-data-availability/examples/cell_cache_read_observer_v1.rs',
 'trillionnium/crates/trnm-data-availability/src/cell/cache_read_statement_tests.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_completion_binding.rs',
 'trillionnium/crates/trnm-pon-node/src/store/canonical_snapshot.rs',
 'trillionnium/crates/trnm-pon-node/src/store/header_projection_inline_tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/completion_readback.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_completion.rs'])
CYCLIC_SOURCE_PATHS = frozenset(['scripts/ci/check_pq_current_source_successor_v27.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v27.py',
 'scripts/ci/test_project_boundary.py'])
EXACT_DONOR_CURRENT_BLOBS = {'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': '4e320d7f6a3f66af301057e6cffdef008f96e90a',
 'docs/development/specs/pon/PNRL1_BOUNDED_READER_V2.md': '6d59349282336eda2b973d4c9471955edf59683f',
 'scripts/ci/test_throughput_cost_coverage.py': 'b544307d334b5b1df67115a1faf97b0b229a2d48',
 'scripts/ci/throughput_cost_coverage.py': '5e9e30a64e5c65e9697038de0b34cbd37d524f68',
 'scripts/pon_native_risk_reader_v2.py': '45c58a6c94031b69dfef4058b12dd3fabaa1ced8',
 'scripts/test_pon_native_risk_reader_v2.py': '353bfed6f87461a6850cbd0ece81e4209c18e704',
 'trillionnium/crates/trnm-data-availability/examples/cell_cache_read_observer_v1.rs': '4208069a66453b655b32a8d8b9d10d2e1100833e',
 'trillionnium/crates/trnm-data-availability/src/cell/cache_read_statement_tests.rs': '50459ff6eb905064b1d8a1807d6ce73c3e9e5018',
 'trillionnium/crates/trnm-data-availability/src/cell/store.rs': 'd85c4e780beb36c1b7fdc7f18c765f7d93c4c54e',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': 'aa815d5c1d7c638a23d5769274761e6e926b63c3',
 'trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1.rs': '4f76382dfe21fa7ee7c9265727d2f14ec74221f7',
 'trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_completion_binding.rs': '0a86bdde21c217223ea567ce13d0dbc0dc2e4512',
 'trillionnium/crates/trnm-pon-node/src/store.rs': '27ef8335822736d1fe76b755908d6cb20fed80b6',
 'trillionnium/crates/trnm-pon-node/src/store/canonical_snapshot.rs': 'f0b4707aa3e0dcc847fe7b1670f2833726246c6a',
 'trillionnium/crates/trnm-pon-node/src/store/header_projection_inline_tests.rs': '4c635b2147e5e41ca268653f869a564f793227b8',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs': '97d56bde2cdc53540a877065a6552c0ce214b765',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/completion_readback.rs': '80a88873933a1fdb282da13e802593c737811aa3',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests.rs': '2319b4fcd1c66ac7c38bc9f40ba9f16883383ac2',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_completion.rs': 'dcd40b78deab307b748755d9f786e74ea7a60dba'}
MAX_ADVANCEMENTS = 832


def delta_map(prior_manifest, current_manifest):
    prior, now = path_blob_roster(prior_manifest), path_blob_roster(current_manifest)
    require(set(prior) <= set(now), "previous v26 reviewed path omitted")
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
                    "unchanged prior v26 review row substituted")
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
                        "unchanged prior v26 receipt substituted")
            used.add(ref["sha256"])
    require(used == set(receipts), "unused review receipt")


def validate_successor(predecessor, *raw_and_current):
    """Extend validated V26 by the exact reviewed finite ordinary-source roster.

    The frozen V26 validator retains all older source groups and refusal rules.
    This successor supplies no new historical, provider, formal or evidence route.
    """
    require(len(raw_and_current) == 53, "exact V2-through-V26 raw metadata pairs required")
    *prior_raw, manifest, review, expected_current_delta_sha256 = raw_and_current
    manifest_raw, review_raw = prior_raw[-2:]
    require(type(manifest_raw) is bytes and type(review_raw) is bytes,
            "previous v26 raw identity required")
    require(sha(manifest_raw) == PREVIOUS_V26["manifest_sha256"]
            and original._git_blob(manifest_raw) == PREVIOUS_V26["manifest_blob"]
            and sha(review_raw) == PREVIOUS_V26["review_sha256"]
            and original._git_blob(review_raw) == PREVIOUS_V26["review_blob"],
            "previous v26 frozen manifest/review differs")
    require(v26.MAX_ADVANCEMENTS == PREVIOUS_V26["exact_entry_count"],
            "previous v26 original exact bound changed")
    prior, prior_review = strict_json(manifest_raw), strict_json(review_raw)
    old_effective = v26.validate_successor(
        predecessor, *prior_raw[:-2], prior, prior_review, PREVIOUS_V26["current_delta_sha256"])
    require(len(path_blob_roster(prior)) == PREVIOUS_V26["exact_entry_count"],
            "previous v26 exact roster differs")
    exact_fields(manifest, set(prior) | {"previous_v26"}, "successor")
    require(manifest["schema"] == SCHEMA, "unsupported current successor schema")
    mutable = {"schema", "reviewed_source_commit", "reviewed_source_tree", "source_advancements",
               "new_coverage_paths", "review_ledger_sha256", "current_delta_sha256"}
    require(canonical({key: manifest[key] for key in prior if key not in mutable})
            == canonical({key: prior[key] for key in prior if key not in mutable}),
            "previous frozen envelope or contract differs")
    require(canonical(manifest["previous_v26"]) == canonical(PREVIOUS_V26),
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
            "partial, extra, or substituted current v27 delta roster")
    digest(expected_current_delta_sha256, HEX64, "trusted exact current v27 delta digest")
    require(manifest["current_delta_sha256"] == expected_current_delta_sha256,
            "external exact current v27 delta identity differs")
    require(sha(canonical(delta)) == expected_current_delta_sha256,
            "exact current v27 path/blob delta differs")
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
                           PREVIOUS_V26["commit"],checkpoint,"--",path)


verify_source_base_bridge = v26.verify_source_base_bridge


def verify_current_source_base(root, previous, bridge_previous, bridge):
    """Keep the historical bridge and the current V26 parent as separate checks."""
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
        root, PREVIOUS_V26, HISTORICAL_BRIDGE_PREVIOUS, SOURCE_BASE_BRIDGE)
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
        (expected_manifest_sha256, HEX64, "trusted V27 manifest"),
        (expected_review_sha256, HEX64, "trusted V27 review"),
        (expected_current_delta_sha256, HEX64, "trusted V27 delta"),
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
            "external reviewed V27 manifest/review digest mismatch")
    predecessor, manifest, review = map(strict_json, (predecessor_raw, manifest_raw, review_raw))
    require(manifest["review_ledger_sha256"] == expected_review_sha256, "review ledger identity mismatch")
    effective = validate_successor(predecessor, *prior_raw, manifest, review, expected_current_delta_sha256)
    inventory_count = verify_source_checkpoint(root, expected_head, expected_tree, manifest, review, effective)
    result = {
        "schema": "trnm-pq-current-source-successor-check-v27",
        "tested_commit": expected_head, "tested_tree": expected_tree,
        "manifest_sha256": expected_manifest_sha256, "review_ledger_sha256": expected_review_sha256,
        "current_delta_sha256": expected_current_delta_sha256,
        "previous_v26_manifest_sha256": PREVIOUS_V26["manifest_sha256"],
        "previous_v26_exact_bound": PREVIOUS_V26["exact_entry_count"],
        "source_base_commit": PREVIOUS_V26["commit"],
        "source_base_tree": PREVIOUS_V26["tree"],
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
        print(json.dumps({"status":"REFUSE_CURRENT_SUCCESSOR_V27","reason":str(exc),
                          "whole_chain_pq_qualified":False,"production_activation":False},sort_keys=True),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
