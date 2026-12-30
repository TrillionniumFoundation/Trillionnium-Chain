#!/usr/bin/env python3
"""Exact V20 ordinary source continuation with an immutable V19 document bridge.

This finite successor validates only source identity and bounded review.
It does not analyze cryptographic algorithms or promote historical evidence,
native execution, useful-work rewards, or production authority.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import check_pq_current_source_successor_v19 as v19

v2 = v19.v2
original = v19.original
require, canonical, sha = v19.require, v19.canonical, v19.sha
strict_json, exact_fields, digest = v19.strict_json, v19.exact_fields, v19.digest
SuccessorError = v19.SuccessorError
HEX40, HEX64 = v19.HEX40, v19.HEX64
REVIEWED_PREDECESSOR_BLOB = v19.REVIEWED_PREDECESSOR_BLOB
PROVIDER_PROFILE = v19.PROVIDER_PROFILE
INVENTORY_PATH = v19.INVENTORY_PATH
path_blob_roster = v19.path_blob_roster
verify_inventory_roster = v19.verify_inventory_roster

SCHEMA = "trnm-pq-current-source-successor-v20"
REVIEW_SCHEMA = "trnm-pq-current-source-successor-review-v20"
MANIFEST = "config/pon/pq-current-source-successor-v20.json"
REVIEW_LEDGER = "docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V20.json"
PREVIOUS_V19 = {
    "commit": "9ba0a3103fa9459869c774d0821e5491d46ab20d",
    "tree": "5fb615f6b6ae78308bea843fc8f8318c76342fd9",
    "manifest_blob": "f458c5dff0fd5e09dcf1f241d34f2bdea7c46c04",
    "manifest_sha256": "0b7874a89de2ba9be2779657083f9f5d35da02814b1f622d5c01bb4b4f248373",
    "review_blob": "dbc5fbf8da14c770586fb631603faa6d13f0fad6",
    "review_sha256": "8e7e606e2b7465d35555f20adf0662226db514af1c5c970b0239ec7fe6753044",
    "current_delta_sha256": "d48c5013bb18872891631e5862443a6eb85451a94281e585d3f592a33b4ca16b",
    "exact_entry_count": 685
}
SOURCE_BASE_BRIDGE = {
    "previous_commit": "9ba0a3103fa9459869c774d0821e5491d46ab20d",
    "previous_tree": "5fb615f6b6ae78308bea843fc8f8318c76342fd9",
    "commit": "b5a8c4b0008c5edbda7e9388089b24716eccae2d",
    "tree": "f4f4d12b13faa9698953b95c698399f69a49e226",
    "parent": "9ba0a3103fa9459869c774d0821e5491d46ab20d",
    "added_paths": {
        "docs/development/evidence/native_confirmation_c19_readback_20261228/README.zh-CN.md": {
            "mode": "100644",
            "blob": "ad360e5478d41f043618f078d81178642946fe92"
        },
        "docs/development/evidence/native_confirmation_c19_readback_20261228/SOURCE_MANIFEST.json": {
            "mode": "100644",
            "blob": "0eb43f5767bf44aa19dfd68db8e852cc7698c585"
        },
        "docs/development/evidence/native_confirmation_c19_readback_20261228/functional_readback.json": {
            "mode": "100644",
            "blob": "93191f62c825d39c3a08b53add4130d44c52888f"
        },
        "docs/development/evidence/native_confirmation_c19_readback_20261228/process_cost_readback.json": {
            "mode": "100644",
            "blob": "b825cbf8a47e8c535fa2067f7dc79a5b5471d62c"
        }
    }
}
PRIOR_VERSIONS = v19.PRIOR_VERSIONS + ((PREVIOUS_V19, v19),)
CURRENT_DELTA_PATHS = frozenset([
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    "docs/development/specs/pon/CELL_RECOVERY_AND_PFT_RECEIPT_V1.md",
    "docs/development/specs/pon/NODE_LOCAL_CELL_ADOPTION_V1.md",
    "scripts/ci/check_pq_current_source_successor_v20.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_pq_current_source_successor_v20.py",
    "scripts/ci/test_project_boundary.py",
    "scripts/dev_tca1_recovery_state_model.py",
    "trillionnium/crates/trnm-data-availability/src/bin/trnm-cell-adoption.rs",
    "trillionnium/crates/trnm-data-availability/src/cell.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/store.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/tests.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/process_crash.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/receipt_query.rs",
    "trillionnium/crates/trnm-data-availability/tests/cell_adoption_cli.rs",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs",
    "trillionnium/crates/trnm-pon-node/src/lib.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_consumption_binding_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/consumption.rs",
    "trillionnium/crates/trnm-service-settlement/src/engine.rs",
    "trillionnium/crates/trnm-service-settlement/src/engine/receipt_builder.rs",
    "trillionnium/crates/trnm-service-settlement/src/store.rs",
    "trillionnium/crates/trnm-service-settlement/src/store/receipt_builder.rs"
])
ADDED_SOURCE_PATHS = frozenset([
    "docs/development/specs/pon/CELL_RECOVERY_AND_PFT_RECEIPT_V1.md",
    "docs/development/specs/pon/NODE_LOCAL_CELL_ADOPTION_V1.md",
    "scripts/ci/check_pq_current_source_successor_v20.py",
    "scripts/ci/test_pq_current_source_successor_v20.py",
    "scripts/dev_tca1_recovery_state_model.py",
    "trillionnium/crates/trnm-data-availability/src/bin/trnm-cell-adoption.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/store.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/tests.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/process_crash.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/receipt_query.rs",
    "trillionnium/crates/trnm-data-availability/tests/cell_adoption_cli.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_consumption_binding_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/consumption.rs",
    "trillionnium/crates/trnm-service-settlement/src/engine.rs",
    "trillionnium/crates/trnm-service-settlement/src/engine/receipt_builder.rs",
    "trillionnium/crates/trnm-service-settlement/src/store.rs",
    "trillionnium/crates/trnm-service-settlement/src/store/receipt_builder.rs"
])
CYCLIC_SOURCE_PATHS = frozenset([
    "scripts/ci/check_pq_current_source_successor_v20.py",
    "scripts/ci/test_pq_current_source_successor_v20.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_project_boundary.py"
])
EXACT_DONOR_CURRENT_BLOBS = {
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md": "a6c5d663430834b74d2dfbaf3a6f4c246e13cadb",
    "docs/development/specs/pon/CELL_RECOVERY_AND_PFT_RECEIPT_V1.md": "6a0ceef66fa6d85a18218e22b44dc4e06c8b2699",
    "docs/development/specs/pon/NODE_LOCAL_CELL_ADOPTION_V1.md": "0d4db0c56047b0a794cb3ffbfc8aa79f8c8018d8",
    "scripts/dev_tca1_recovery_state_model.py": "575f762b6cce73ae944160fb1cea1efbfc9ed904",
    "trillionnium/crates/trnm-data-availability/src/bin/trnm-cell-adoption.rs": "d4f13d68868481a221876f144c13b6e0b0b1d35a",
    "trillionnium/crates/trnm-data-availability/src/cell.rs": "2fda8404b20944f5cba88b1515b13b5667041593",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption.rs": "381ea1b2677acb94e0441c0e5d0b11439604a011",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/store.rs": "8065817183d5462abb43432b265f3e93ca56a09a",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/tests.rs": "3fa06455efefc691e57d75795d81b9410584be73",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/process_crash.rs": "4703712c55d69207d338dd869c4c8c2df960c1e6",
    "trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/receipt_query.rs": "55e9cb06b3312506222ca3b023100b9a8fa10143",
    "trillionnium/crates/trnm-data-availability/tests/cell_adoption_cli.rs": "7a47ec571b42d471ca85c5af96000774838ec4d4",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs": "9efee2e733f1f3997d579758dbab462be34dd313",
    "trillionnium/crates/trnm-pon-node/src/lib.rs": "bc2ba76a6bf8ec98d645ed2fb8e59c4a2efbc3ba",
    "trillionnium/crates/trnm-pon-node/src/pft_consumption_binding_v1.rs": "e95ce2736006e72e638ee14b7f6298d0149777fd",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests.rs": "12ab43f6ba4115a4835ac6dae7210a53c398b458",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/consumption.rs": "d88bab01fd491494ad9423a2b15476dbd162978e",
    "trillionnium/crates/trnm-service-settlement/src/engine.rs": "289339f9057b0ee3ce4a30757109d98c03aa534f",
    "trillionnium/crates/trnm-service-settlement/src/engine/receipt_builder.rs": "6c515d2fc9a14ff3b79c33c37135f2bc755a4d21",
    "trillionnium/crates/trnm-service-settlement/src/store.rs": "6799853521e9a6c941a7c86c868fbc4daeec3099",
    "trillionnium/crates/trnm-service-settlement/src/store/receipt_builder.rs": "dc790577d330d3da167d6c2ca8c9e37e5345820d"
}
MAX_ADVANCEMENTS = 703


def delta_map(prior_manifest, current_manifest):
    prior, now = path_blob_roster(prior_manifest), path_blob_roster(current_manifest)
    require(set(prior) <= set(now), "previous v19 reviewed path omitted")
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
                    "unchanged prior v19 review row substituted")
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
                        "unchanged prior v19 receipt substituted")
            used.add(ref["sha256"])
    require(used == set(receipts), "unused review receipt")


def validate_successor(predecessor, *raw_and_current):
    """Extend validated V19 by the exact reviewed finite ordinary-source roster.

    The frozen V19 validator retains all older source groups and refusal rules.
    This successor supplies no new historical, provider, formal or evidence route.
    """
    require(len(raw_and_current) == 39, "exact V2-through-V19 raw metadata pairs required")
    *prior_raw, manifest, review, expected_current_delta_sha256 = raw_and_current
    manifest_raw, review_raw = prior_raw[-2:]
    require(type(manifest_raw) is bytes and type(review_raw) is bytes,
            "previous v19 raw identity required")
    require(sha(manifest_raw) == PREVIOUS_V19["manifest_sha256"]
            and original._git_blob(manifest_raw) == PREVIOUS_V19["manifest_blob"]
            and sha(review_raw) == PREVIOUS_V19["review_sha256"]
            and original._git_blob(review_raw) == PREVIOUS_V19["review_blob"],
            "previous v19 frozen manifest/review differs")
    require(v19.MAX_ADVANCEMENTS == PREVIOUS_V19["exact_entry_count"],
            "previous v19 original exact bound changed")
    prior, prior_review = strict_json(manifest_raw), strict_json(review_raw)
    old_effective = v19.validate_successor(
        predecessor, *prior_raw[:-2], prior, prior_review, PREVIOUS_V19["current_delta_sha256"])
    require(len(path_blob_roster(prior)) == PREVIOUS_V19["exact_entry_count"],
            "previous v19 exact roster differs")
    exact_fields(manifest, set(prior) | {"previous_v19", "source_base_bridge"}, "successor")
    require(manifest["schema"] == SCHEMA, "unsupported current successor schema")
    mutable = {"schema", "reviewed_source_commit", "reviewed_source_tree", "source_advancements",
               "new_coverage_paths", "review_ledger_sha256", "current_delta_sha256"}
    require(canonical({key: manifest[key] for key in prior if key not in mutable})
            == canonical({key: prior[key] for key in prior if key not in mutable}),
            "previous frozen envelope or contract differs")
    require(canonical(manifest["previous_v19"]) == canonical(PREVIOUS_V19),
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
            "partial, extra, or substituted current v20 delta roster")
    digest(expected_current_delta_sha256, HEX64, "trusted exact current v20 delta digest")
    require(manifest["current_delta_sha256"] == expected_current_delta_sha256,
            "external exact current v20 delta identity differs")
    require(sha(canonical(delta)) == expected_current_delta_sha256,
            "exact current v20 path/blob delta differs")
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
                           SOURCE_BASE_BRIDGE["commit"],checkpoint,"--",path)


def verify_source_base_bridge(root, previous, bridge):
    """Verify an exact immutable docs-only child, not a replacement V19 head.

    Production callers supply the fixed V19 and bridge identities above.
    Explicit identities also allow isolated real-Git refusal fixtures without
    replacing the Git reader or the checks.
    """
    exact_fields(bridge, ("previous_commit", "previous_tree", "commit", "tree",
                          "parent", "added_paths"), "source base bridge")
    require(bridge["previous_commit"] == previous["commit"]
            and bridge["previous_tree"] == previous["tree"]
            and bridge["parent"] == previous["commit"],
            "source base bridge predecessor identity differs")
    for key in ("previous_commit", "previous_tree", "commit", "tree", "parent"):
        digest(bridge[key], HEX40, "source base bridge " + key)
    added = bridge["added_paths"]
    require(type(added) is dict and set(added) == set(SOURCE_BASE_BRIDGE["added_paths"]),
            "source base bridge requires the exact four document paths")
    for path, entry in added.items():
        require(type(path) is str and path.startswith(
            "docs/development/evidence/native_confirmation_c19_readback_20261228/"),
            "source base bridge document path differs")
        exact_fields(entry, ("mode", "blob"), "source base bridge entry")
        require(entry["mode"] == "100644", "source base bridge document mode differs")
        digest(entry["blob"], HEX40, "source base bridge document blob")
    metadata = v2.git_metadata
    require(metadata(root, "rev-parse", previous["commit"] + "^{tree}").decode().strip()
            == previous["tree"], "source base bridge previous tree differs")
    header = metadata(root, "cat-file", "commit", bridge["commit"]).split(b"\n\n", 1)[0]
    parents = [line[7:].decode("ascii") for line in header.splitlines()
               if line.startswith(b"parent ")]
    require(parents == [previous["commit"]], "source base bridge is not the exact direct child")
    require(metadata(root, "rev-parse", bridge["commit"] + "^{tree}").decode().strip()
            == bridge["tree"], "source base bridge tree differs")
    changed = {p.decode("utf-8") for p in metadata(
        root, "diff-tree", "-r", "--no-commit-id", "--no-ext-diff", "--no-textconv",
        "--no-renames", "--name-only", "-z", previous["commit"], bridge["commit"]).split(b"\0") if p}
    require(changed == set(added), "source base bridge path set differs")
    before = v2.committed_entries(root, previous["commit"])
    after = v2.committed_entries(root, bridge["commit"])
    for path, entry in added.items():
        require(path not in before and after.get(path) == (entry["mode"], "blob", entry["blob"]),
                "source base bridge added mode/blob differs: " + path)
    return {"commit": bridge["commit"], "tree": bridge["tree"]}


def verify_source_checkpoint(root,expected_head,expected_tree,manifest,review,effective):
    """Bind the direct source checkpoint and exact metadata-only child without raw evidence."""
    metadata=v2.git_metadata;safe=original._safe_regular
    require(root.resolve(strict=True)==root and
            metadata(root,"rev-parse","--show-toplevel").decode().strip()==str(root),
            "aliased or wrong worktree")
    require(metadata(root,"rev-parse","HEAD").decode().strip()==expected_head and
            metadata(root,"rev-parse","HEAD^{tree}").decode().strip()==expected_tree,
            "current HEAD/tree differs from independently supplied identity")
    source_base = verify_source_base_bridge(root, PREVIOUS_V19, SOURCE_BASE_BRIDGE)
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
        (expected_manifest_sha256, HEX64, "trusted V20 manifest"),
        (expected_review_sha256, HEX64, "trusted V20 review"),
        (expected_current_delta_sha256, HEX64, "trusted V20 delta"),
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
            "external reviewed V20 manifest/review digest mismatch")
    predecessor, manifest, review = map(strict_json, (predecessor_raw, manifest_raw, review_raw))
    require(manifest["review_ledger_sha256"] == expected_review_sha256, "review ledger identity mismatch")
    effective = validate_successor(predecessor, *prior_raw, manifest, review, expected_current_delta_sha256)
    inventory_count = verify_source_checkpoint(root, expected_head, expected_tree, manifest, review, effective)
    result = {
        "schema": "trnm-pq-current-source-successor-check-v20",
        "tested_commit": expected_head, "tested_tree": expected_tree,
        "manifest_sha256": expected_manifest_sha256, "review_ledger_sha256": expected_review_sha256,
        "current_delta_sha256": expected_current_delta_sha256,
        "previous_v19_manifest_sha256": PREVIOUS_V19["manifest_sha256"],
        "previous_v19_exact_bound": PREVIOUS_V19["exact_entry_count"],
        "source_base_commit": SOURCE_BASE_BRIDGE["commit"],
        "source_base_tree": SOURCE_BASE_BRIDGE["tree"],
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
        print(json.dumps({"status":"REFUSE_CURRENT_SUCCESSOR_V20","reason":str(exc),
                          "whole_chain_pq_qualified":False,"production_activation":False},sort_keys=True),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
