#!/usr/bin/env python3
"""Exact V16 ordinary Cell source continuation of immutable V2 through V15.

This file validates source identity and review correspondence. It does not
analyze cryptographic algorithms, qualify model benefits, or activate a system.
Historical metadata, private evidence requirements and refusal states persist.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_pq_current_source_successor_v15 as v15
v14 = v15.v14
v13 = v15.v13
v12 = v15.v12
v11 = v15.v11
v10 = v15.v10
v9 = v15.v9
v8 = v15.v8
v7 = v15.v7
v6 = v15.v6
v5 = v15.v5
v4 = v15.v4
v3 = v15.v3
v2 = v15.v2

original = v15.original
require, canonical, sha = v15.require, v15.canonical, v15.sha
strict_json, exact_fields, digest = v15.strict_json, v15.exact_fields, v15.digest
safe_source, SuccessorError = v15.safe_source, v15.SuccessorError
HEX40, HEX64 = v15.HEX40, v15.HEX64
HISTORICAL_CORPUS_COMMIT = v15.HISTORICAL_CORPUS_COMMIT
HISTORICAL_CORPUS_BLOB = v15.HISTORICAL_CORPUS_BLOB
REVIEWED_PREDECESSOR_BLOB = v15.REVIEWED_PREDECESSOR_BLOB
PROVIDER_PROFILE = v15.PROVIDER_PROFILE
NEW_FORMAL_SOURCE_PATHS = v15.NEW_FORMAL_SOURCE_PATHS
NEW_FORMAL_CONFIG_PATH = v15.NEW_FORMAL_CONFIG_PATH
NEW_RETAINED_HOST_SOURCE_PATHS = v15.NEW_RETAINED_HOST_SOURCE_PATHS
NEW_CURRENT_HOST_LOCK_BLOBS = v15.NEW_CURRENT_HOST_LOCK_BLOBS
NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS = v15.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS
NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS = v15.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS
NEW_TAIL_CONFIDENCE_FORMAL_BLOBS = v15.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS
NEW_W1_RECEIPT_FORMAL_BLOBS = v15.NEW_W1_RECEIPT_FORMAL_BLOBS
NEW_JOINT_LIFETIME_FORMAL_BLOBS = v15.NEW_JOINT_LIFETIME_FORMAL_BLOBS
NEW_NATIVE_CREDIT_FORMAL_BLOBS = v15.NEW_NATIVE_CREDIT_FORMAL_BLOBS
NEW_REVOCATION_FORMAL_BLOBS = v15.NEW_REVOCATION_FORMAL_BLOBS
NEW_MM3_QUALIFICATION_BLOBS = v15.NEW_MM3_QUALIFICATION_BLOBS
NEW_MM3_REPLAY_QUALIFICATION_BLOBS = v15.NEW_MM3_REPLAY_QUALIFICATION_BLOBS
PREVIOUS_V2 = v15.PREVIOUS_V2
PREVIOUS_V3 = v15.PREVIOUS_V3
PREVIOUS_V4 = v15.PREVIOUS_V4
PREVIOUS_V5 = v15.PREVIOUS_V5
PREVIOUS_V6 = v15.PREVIOUS_V6
PREVIOUS_V7 = v15.PREVIOUS_V7
PREVIOUS_V8 = v15.PREVIOUS_V8
PREVIOUS_V9 = v15.PREVIOUS_V9
PREVIOUS_V10 = v15.PREVIOUS_V10
PREVIOUS_V11 = v15.PREVIOUS_V11
PREVIOUS_V12 = v15.PREVIOUS_V12
PREVIOUS_V13 = v15.PREVIOUS_V13
PREVIOUS_V14 = v15.PREVIOUS_V14

SCHEMA = "trnm-pq-current-source-successor-v16"
REVIEW_SCHEMA = "trnm-pq-current-source-successor-review-v16"
MANIFEST = "config/pon/pq-current-source-successor-v16.json"
REVIEW_LEDGER = "docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V16.json"
PREVIOUS_V15 = {'commit': '1abac952215f75b797f7310232481ec464a22efd', 'tree': 'e5bac255d18d84ad606664ec903ff6673ceb455b', 'manifest_blob': '6800cea87f840c61c5f055c9ff756adb4029dc6b', 'manifest_sha256': '94cad8b2201ade57c96bb28bdbdc84221568b2636de35fadec22e7dddeaf1cb8', 'review_blob': '796dfd5cc1e1ce2cc6803f25e295b8be22458217', 'review_sha256': '0214271d318a33a6b7a0cbef4623d9cc77becc67f2fa31b3a57c3fdd96a5c3ce', 'current_delta_sha256': 'fea6fa2742d8735208f8b0a61cc1ce854198164b33523806566dc64feb6baadc', 'exact_entry_count': 669}
CURRENT_DELTA_PATHS = frozenset(['docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'docs/development/specs/pon/NATIVE_HEAD_NEXT_USE_PAIR_V1.md', 'scripts/ci/check_pq_current_source_successor_v16.py', 'scripts/ci/project_boundary.py', 'scripts/ci/run_cell_learning_business_readback.py', 'scripts/ci/test_cell_learning_business_collector_roster.py', 'scripts/ci/test_pq_current_source_successor_v16.py', 'scripts/ci/test_project_boundary.py', 'scripts/dev_native_head_next_use_pair.py', 'scripts/test_dev_native_head_next_use_pair.py', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'])
EXACT_DONOR_CURRENT_BLOBS = {'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': '7292ee082b09470ff666829fab316efe6796c813', 'docs/development/specs/pon/NATIVE_HEAD_NEXT_USE_PAIR_V1.md': 'fdca7805139a4e965262bb3c538dcec32dbb6721', 'scripts/ci/run_cell_learning_business_readback.py': '6a602e62b3e6542555b4e1d6b2d7c1c3818312f3', 'scripts/ci/test_cell_learning_business_collector_roster.py': '70cf1a24bc8eb2b5a158cf92a6348841d6a0a72f', 'scripts/dev_native_head_next_use_pair.py': '6306ee432bbf56d1bb4f25b42c9893c93260b372', 'scripts/test_dev_native_head_next_use_pair.py': '70839353738093e4dd8d4f0274b6a601a164041d', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '70ae05df3ff7613752f502b876cd87bfe1ef59df'}
NEW_CURRENT_DOCUMENT_BLOBS = {'README.md': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391', 'docs/audit/CELL_TRAJECTORY_CIRCUIT_AUDIT_20261227.md': '27ec71abbd84af688cf10fbccc652beaffdd845a', 'docs/development/specs/pon/NATIVE_HEAD_EVALUATION_V1.md': '63f87c408cb1ccffc51453d9ab302a8e058d8fdb', 'docs/development/specs/pon/examples/native_head_admission_v1.json': '24a360144977b3f482947f8dac41e49eed25e7f7', 'docs/development/specs/pon/examples/native_head_request_v1.json': 'f7d7afd6bfefebf82fc7a0c7cf97410da4255d0d', 'docs/development/specs/pon/NATIVE_HEAD_PROVENANCE_CLUSTER_REVIEW_V1.md': 'fdcc2766dcc40bfa667f4be92d7f975d95041551', 'docs/development/specs/pon/CELL_LEARNING_COMPLETION_REDACTED_VIEW_V1.md': 'cc4824da08f5ce17afdea98eabf1a5302f5309bb', 'docs/development/specs/pon/NATIVE_HEAD_NEXT_USE_PAIR_V1.md': 'fdca7805139a4e965262bb3c538dcec32dbb6721'}
ADVANCED_CURRENT_DOCUMENT_BLOBS = {'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': '7292ee082b09470ff666829fab316efe6796c813'}
MAX_ADVANCEMENTS = 675
INVENTORY_PATH = v15.INVENTORY_PATH
path_blob_roster = v15.path_blob_roster
verify_inventory_roster = v15.verify_inventory_roster

def _validate_current(predecessor, manifest, review):
    """Check structural and exact review correspondence; no source-byte claims."""
    exact_fields(manifest, ("schema","status","historical_corpus_commit",
                            "historical_corpus_blob","predecessor_corpus_blob",
                            "reviewed_source_commit","reviewed_source_tree",
                            "source_advancements","new_coverage_paths",
                            "review_ledger_sha256","provider_contract","qualification","previous_v2","previous_v3","previous_v4","previous_v5","previous_v6","previous_v7","previous_v8","previous_v9","previous_v10","previous_v11","previous_v12","previous_v13","previous_v14","previous_v15","current_delta_sha256"), "successor")
    require(manifest["schema"]==SCHEMA and manifest["status"]=="research-only-hold-no-go",
            "unsupported current successor status")
    require(manifest["historical_corpus_commit"]==HISTORICAL_CORPUS_COMMIT
            and manifest["historical_corpus_blob"]==HISTORICAL_CORPUS_BLOB
            and manifest["predecessor_corpus_blob"]==REVIEWED_PREDECESSOR_BLOB,
            "historical/predecessor identity changed")
    for key in ("reviewed_source_commit","reviewed_source_tree"):
        digest(manifest[key],HEX40,key)
    require(canonical(manifest["provider_contract"])==canonical(PROVIDER_PROFILE),
            "unreviewed current canonical provider profile")
    q={"historical_corpus_qualified":False,"whole_chain_pq_qualified":False,
       "cryptographic_acceptance":False,"production_activation":False,
       "public_projection_substitutes_original":False}
    require(canonical(manifest["qualification"])==canonical(q),"qualification promotion")
    require(predecessor.get("schema")=="trnm-pq-cross-branch-corpus-v1"
            and predecessor.get("status")=="research-only-hold-no-go",
            "invalid predecessor HOLD corpus")
    pins=predecessor.get("pinned_blobs");required=predecessor.get("required_paths")
    require(type(pins) is dict and type(required) is list and set(required)<=set(pins),
            "invalid predecessor roster")
    diff,new=manifest["source_advancements"],manifest["new_coverage_paths"]
    require(type(diff) is dict and type(new) is dict and len(diff)+len(new)==MAX_ADVANCEMENTS
            and not set(diff)&set(new), "invalid successor path roster")
    require(set(diff)<=set(pins) and not set(new)&set(pins),
            "old pin omitted or replaced by new-path declaration")
    # This isolated opt-in scope is complete or absent, never a partial claim.
    # All pre-existing formal pins still follow the original frozen rule below.
    selected_formal = set(new) & NEW_FORMAL_SOURCE_PATHS
    require(not selected_formal or selected_formal == NEW_FORMAL_SOURCE_PATHS,
            "incomplete isolated new formal source coverage")
    require((NEW_FORMAL_CONFIG_PATH in new) == bool(selected_formal),
            "isolated new formal source/configuration correspondence differs")
    selected_retained_host = set(new) & NEW_RETAINED_HOST_SOURCE_PATHS
    require(not selected_retained_host or selected_retained_host == NEW_RETAINED_HOST_SOURCE_PATHS,
            "incomplete distinct retained-host source coverage")
    for group in (NEW_CURRENT_HOST_LOCK_BLOBS, NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS,
                  NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS, NEW_TAIL_CONFIDENCE_FORMAL_BLOBS,
                  NEW_W1_RECEIPT_FORMAL_BLOBS, NEW_JOINT_LIFETIME_FORMAL_BLOBS,
                  NEW_NATIVE_CREDIT_FORMAL_BLOBS, NEW_REVOCATION_FORMAL_BLOBS,
                  NEW_MM3_QUALIFICATION_BLOBS, NEW_MM3_REPLAY_QUALIFICATION_BLOBS,
                  NEW_CURRENT_DOCUMENT_BLOBS):
        selected = set(new) & set(group)
        require(not selected or selected == set(group),
                "incomplete exact new-only reviewed source group")
        for path in selected:
            require(type(new[path]) is dict and new[path].get("new_blob") == group[path],
                    "exact new-only reviewed source blob differs")
    require(bool(set(new) & set(NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS))
            == bool(set(new) & set(NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS)),
            "current utility and attribution scopes must be reviewed together")
    # Existing predecessor documents remain advancements; they cannot enter the
    # new-only group or acquire a different original pin.
    for path, blob in ADVANCED_CURRENT_DOCUMENT_BLOBS.items():
        require(path in diff and type(diff[path]) is dict and diff[path].get("new_blob") == blob,
                "exact advanced document source differs")
    digest(manifest["review_ledger_sha256"],HEX64,"review ledger identity")
    exact_fields(review,("schema","reviewed_source_commit","reviewed_source_tree","rows","receipt_index"),"review")
    require(review["schema"]==REVIEW_SCHEMA and
            review["reviewed_source_commit"]==manifest["reviewed_source_commit"] and
            review["reviewed_source_tree"]==manifest["reviewed_source_tree"],
            "review/source identity mismatch")
    rows=review["rows"]
    require(type(rows) is dict and set(rows)==set(diff)|set(new),"unreviewed/extra path")
    receipt_index=review["receipt_index"]
    require(type(receipt_index) is dict and 0<len(receipt_index)<=MAX_ADVANCEMENTS*8,
            "missing/excessive independent receipt index")
    for identity,record in receipt_index.items():
        digest(identity,HEX64,"receipt identity")
        exact_fields(record,("kind","scope","tested_source_commit","log_sha256",
                             "observation","limitations"),"receipt contents")
        require(sha(canonical(record))==identity,"receipt contents differ from bound identity")
        require(record["kind"] in ("actual-test-log-digest","test-observation-without-raw-log",
                                   "manual-static-delta-review"),"unknown validation evidence kind")
        require(type(record["scope"]) is str and 10<=len(record["scope"])<=300,
                "invalid receipt scope")
        if record["tested_source_commit"] is not None:
            digest(record["tested_source_commit"],HEX40,"tested receipt source commit")
        if record["kind"]=="actual-test-log-digest":
            digest(record["log_sha256"],HEX64,"actual raw log digest")
        else:
            require(record["log_sha256"] is None,"non-log observation cannot claim raw log digest")
        for key in ("observation","limitations"):
            require(type(record[key]) is str and 10<=len(record[key])<=4000,
                    "missing receipt observation or limitations")
    used_receipts=set()
    merged=dict(pins)
    for path,pin in sorted({**diff,**new}.items()):
        require(safe_source(path) or path in ADVANCED_CURRENT_DOCUMENT_BLOBS
                or path in NEW_CURRENT_DOCUMENT_BLOBS or (path in new and path in
                (NEW_FORMAL_SOURCE_PATHS | NEW_RETAINED_HOST_SOURCE_PATHS
                 | set(NEW_CURRENT_HOST_LOCK_BLOBS) | set(NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
                 | set(NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS) | set(NEW_TAIL_CONFIDENCE_FORMAL_BLOBS)
                 | set(NEW_W1_RECEIPT_FORMAL_BLOBS) | set(NEW_JOINT_LIFETIME_FORMAL_BLOBS)
                 | set(NEW_NATIVE_CREDIT_FORMAL_BLOBS)
                 | set(NEW_REVOCATION_FORMAL_BLOBS) | set(NEW_MM3_QUALIFICATION_BLOBS)
                 | set(NEW_MM3_REPLAY_QUALIFICATION_BLOBS) | set(NEW_CURRENT_DOCUMENT_BLOBS))),
                "non-current-source/evidence advancement refused")
        exact_fields(pin,("old_blob","new_blob","review_row_sha256"),"path binding")
        digest(pin["new_blob"],HEX40,"new Git blob")
        digest(pin["review_row_sha256"],HEX64,"review row identity")
        require(pin["old_blob"]==pins.get(path) and pin["new_blob"]!=pin["old_blob"],
                "wrong original pin or unchanged advancement")
        row=rows[path]
        exact_fields(row,("path","old_blob","new_blob","origin_commit",
                          "source_diff_sha256","review_scope","review_notes",
                          "validation_receipts"),"review row")
        require(row["path"]==path and row["old_blob"]==pin["old_blob"] and
                row["new_blob"]==pin["new_blob"] and
                sha(canonical(row))==pin["review_row_sha256"],
                "review row not bound to exact path identities")
        digest(row["origin_commit"],HEX40,"review origin")
        digest(row["source_diff_sha256"],HEX64,"exact source delta")
        require(row["review_scope"]=="current-source-identity-and-bounded-review",
                "unsupported review scope")
        require(type(row["review_notes"]) is str and 20<=len(row["review_notes"])<=4000,
                "missing path review explanation")
        receipts=row["validation_receipts"]
        require(type(receipts) is list and 0<len(receipts)<=32,"missing validation receipts")
        for r in receipts:
            exact_fields(r,("scope","sha256"),"validation receipt")
            require(type(r["scope"]) is str and 10<=len(r["scope"])<=300,"invalid receipt scope")
            digest(r["sha256"],HEX64,"validation receipt digest")
            require(r["sha256"] in receipt_index and
                    receipt_index[r["sha256"]]["scope"]==r["scope"],
                    "unbound or mismatched validation receipt")
            used_receipts.add(r["sha256"])
        merged[path]=pin["new_blob"]
    require(used_receipts==set(receipt_index),"unused review receipt")
    result=dict(predecessor)
    result["pinned_blobs"]=merged
    result["required_paths"]=required+sorted(new)
    historic=predecessor.get("native_network_owner_slice_v2")
    require(type(historic) is dict and
            historic.get("canonical_provider")==PROVIDER_PROFILE["historical_provider"],
            "historical provider contract identity differs")
    candidate=dict(historic)
    candidate["canonical_provider"]=PROVIDER_PROFILE["current_provider"]
    result["native_network_owner_slice_v2"]=candidate
    require(all(result[k]==predecessor[k] for k in predecessor if k not in
                ("pinned_blobs","required_paths","native_network_owner_slice_v2")),
            "predecessor semantic declaration changed")
    require({k for k in historic if historic[k]!=candidate[k]}=={"canonical_provider"},
            "non-provider historical contract field changed")
    require(all(merged[p]==oid for p,oid in pins.items() if p.startswith(("evidence/","formal/","qualification/"))),
            "historical pin substituted")
    return result


def delta_map(prior_manifest,current_manifest):
    prior,now=path_blob_roster(prior_manifest),path_blob_roster(current_manifest)
    require(set(prior)<=set(now),"previous v15 reviewed path omitted")
    return {p:{"previous_blob":prior.get(p),"current_blob":blob}
            for p,blob in now.items() if prior.get(p)!=blob}


def validate_successor(predecessor, *raw_and_current):
    """Require immutable V2 through V15 and only the finite V16 source delta."""
    require(len(raw_and_current)==31,"exact V2-through-V15 raw metadata pairs required")
    *prior_raw,manifest,review,expected_current_delta_sha256=raw_and_current
    prior_manifest_raw,prior_review_raw=prior_raw[-2:]
    require(type(prior_manifest_raw) is bytes and type(prior_review_raw) is bytes,
            "previous v15 raw identity required")
    require(sha(prior_manifest_raw)==PREVIOUS_V15["manifest_sha256"]
            and original._git_blob(prior_manifest_raw)==PREVIOUS_V15["manifest_blob"]
            and sha(prior_review_raw)==PREVIOUS_V15["review_sha256"]
            and original._git_blob(prior_review_raw)==PREVIOUS_V15["review_blob"],
            "previous v15 frozen manifest/review differs")
    require(v15.MAX_ADVANCEMENTS==PREVIOUS_V15["exact_entry_count"],
            "previous v15 original exact bound changed")
    pm,pr=strict_json(prior_manifest_raw),strict_json(prior_review_raw)
    old_effective=v15.validate_successor(predecessor,*prior_raw[:-2],pm,pr,
                                        PREVIOUS_V15["current_delta_sha256"])
    require(len(path_blob_roster(pm))==PREVIOUS_V15["exact_entry_count"],
            "previous v15 exact roster differs")
    previous_versions=(PREVIOUS_V2,PREVIOUS_V3,PREVIOUS_V4,PREVIOUS_V5,PREVIOUS_V6,
                       PREVIOUS_V7,PREVIOUS_V8,PREVIOUS_V9,PREVIOUS_V10,PREVIOUS_V11,
                       PREVIOUS_V12,PREVIOUS_V13,PREVIOUS_V14,PREVIOUS_V15)
    require(all(manifest.get("previous_v"+str(version))==identity
                for version,identity in enumerate(previous_versions,2)),
            "previous frozen envelope identity differs")
    digest(expected_current_delta_sha256,HEX64,"trusted exact current v16 delta digest")
    require(manifest.get("current_delta_sha256")==expected_current_delta_sha256,
            "external exact current v16 delta identity differs")
    effective=_validate_current(predecessor,manifest,review)
    delta=delta_map(pm,manifest)
    require(set(delta)==CURRENT_DELTA_PATHS,"partial, extra, or substituted current v16 delta roster")
    require(sha(canonical(delta))==expected_current_delta_sha256,
            "exact current v16 path/blob delta differs")
    for path,blob in EXACT_DONOR_CURRENT_BLOBS.items():
        require(delta[path]["current_blob"]==blob,"explicit current donor blob differs: "+path)
    require(all(effective["pinned_blobs"][p]==oid for p,oid in old_effective["pinned_blobs"].items()
                if p not in delta),"unreviewed prior effective byte changed")
    require(all(review["rows"][p]==row for p,row in pr["rows"].items() if p not in delta),
            "unchanged prior v15 review row substituted")
    for path,row in pr["rows"].items():
        if path not in delta:
            require(all(review["receipt_index"][item["sha256"]]==pr["receipt_index"][item["sha256"]]
                        for item in row["validation_receipts"]),"unchanged prior v15 receipt substituted")
    return effective


def source_diff_bytes(root, path, checkpoint):
    return v2.git_metadata(root,"diff","--binary","--full-index","--no-color",
                           "--no-ext-diff","--no-textconv","--no-renames",
                           PREVIOUS_V15["commit"],checkpoint,"--",path)


def verify_source_checkpoint(root,expected_head,expected_tree,manifest,review,effective):
    """Bind the direct source checkpoint and exact metadata-only child without raw evidence."""
    metadata=v2.git_metadata;safe=original._safe_regular
    require(root.resolve(strict=True)==root and
            metadata(root,"rev-parse","--show-toplevel").decode().strip()==str(root),
            "aliased or wrong worktree")
    require(metadata(root,"rev-parse","HEAD").decode().strip()==expected_head and
            metadata(root,"rev-parse","HEAD^{tree}").decode().strip()==expected_tree,
            "current HEAD/tree differs from independently supplied identity")
    checkpoint=manifest["reviewed_source_commit"]
    require(metadata(root,"rev-parse",checkpoint+"^{tree}").decode().strip()==manifest["reviewed_source_tree"],
            "reviewed source checkpoint tree mismatch")
    require(metadata(root,"rev-list","--parents","-n","1",checkpoint).decode().split()==[checkpoint,PREVIOUS_V15["commit"]],
            "reviewed source checkpoint is not direct V15 child")
    require(metadata(root,"rev-list","--parents","-n","1",expected_head).decode().split()==[expected_head,checkpoint],
            "current metadata commit is not direct reviewed source child")
    def changed(a,b):
        return {p.decode("utf-8") for p in metadata(root,"diff-tree","-r","--no-commit-id",
                    "--no-renames","--name-only","-z",a,b).split(b"\0") if p}
    require(changed(PREVIOUS_V15["commit"],checkpoint)==CURRENT_DELTA_PATHS,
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
        (expected_manifest_sha256, HEX64, "trusted V16 manifest"),
        (expected_review_sha256, HEX64, "trusted V16 review"),
        (expected_current_delta_sha256, HEX64, "trusted V16 delta"),
    ):
        digest(value, pattern, label)
    metadata, safe = v2.git_metadata, original._safe_regular
    previous_versions = (
        (PREVIOUS_V2, v2), (PREVIOUS_V3, v3), (PREVIOUS_V4, v4),
        (PREVIOUS_V5, v5), (PREVIOUS_V6, v6), (PREVIOUS_V7, v7),
        (PREVIOUS_V8, v8), (PREVIOUS_V9, v9), (PREVIOUS_V10, v10),
        (PREVIOUS_V11, v11), (PREVIOUS_V12, v12), (PREVIOUS_V13, v13),
        (PREVIOUS_V14, v14), (PREVIOUS_V15, v15),
    )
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
            "external reviewed V16 manifest/review digest mismatch")
    predecessor, manifest, review = map(strict_json, (predecessor_raw, manifest_raw, review_raw))
    require(manifest["review_ledger_sha256"] == expected_review_sha256, "review ledger identity mismatch")
    effective = validate_successor(predecessor, *prior_raw, manifest, review, expected_current_delta_sha256)
    inventory_count = verify_source_checkpoint(root, expected_head, expected_tree, manifest, review, effective)
    result = {
        "schema": "trnm-pq-current-source-successor-check-v16",
        "tested_commit": expected_head, "tested_tree": expected_tree,
        "manifest_sha256": expected_manifest_sha256, "review_ledger_sha256": expected_review_sha256,
        "current_delta_sha256": expected_current_delta_sha256,
        "previous_v15_manifest_sha256": PREVIOUS_V15["manifest_sha256"],
        "previous_v15_exact_bound": PREVIOUS_V15["exact_entry_count"],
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
        print(json.dumps({"status":"REFUSE_CURRENT_SUCCESSOR_V16","reason":str(exc),
                          "whole_chain_pq_qualified":False,"production_activation":False},sort_keys=True),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
