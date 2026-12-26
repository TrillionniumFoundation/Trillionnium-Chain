#!/usr/bin/env python3
"""Exact current V9 source continuation of immutable V2, V3, V4, V5, V6, V7 and V8.

The original independently bound previous V2 (512 limit) and V3 (539 exact rows) and V4 (603 exact rows) and V5 (606 exact rows) and V6 (608 exact rows) and V7 (611 exact rows) and V8 (616 exact rows) remain unchanged. V9 admits only the finite exact reviewed current
path/blob delta with separate externally supplied digest. The complete
original private historical corpus validator, source overlay scope and all
HOLD/authority/production refusals remain unchanged. Real prior aggregate
ancestry is required here; a later provider squash publication is a separate
exact-tree provenance operation and is not a false ancestor or fallback.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_pq_current_source_successor_v8 as v8
v7=v8.v7
v6=v7.v6
v5=v6.v5
v4=v5.v4
v3=v4.v3

v2=v3.v2
original=v3.original
require,canonical,sha=v3.require,v3.canonical,v3.sha
strict_json,exact_fields,digest=v3.strict_json,v3.exact_fields,v3.digest
safe_source,SuccessorError=v3.safe_source,v3.SuccessorError
HEX40,HEX64=v3.HEX40,v3.HEX64
HISTORICAL_CORPUS_COMMIT,HISTORICAL_CORPUS_BLOB=v3.HISTORICAL_CORPUS_COMMIT,v3.HISTORICAL_CORPUS_BLOB
REVIEWED_PREDECESSOR_BLOB,PROVIDER_PROFILE=v3.REVIEWED_PREDECESSOR_BLOB,v3.PROVIDER_PROFILE
NEW_FORMAL_SOURCE_PATHS,NEW_FORMAL_CONFIG_PATH=v3.NEW_FORMAL_SOURCE_PATHS,v3.NEW_FORMAL_CONFIG_PATH
NEW_RETAINED_HOST_SOURCE_PATHS=v3.NEW_RETAINED_HOST_SOURCE_PATHS
NEW_CURRENT_HOST_LOCK_BLOBS=v3.NEW_CURRENT_HOST_LOCK_BLOBS
NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS=v3.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS
NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS=v3.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS
NEW_TAIL_CONFIDENCE_FORMAL_BLOBS=v3.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS
NEW_W1_RECEIPT_FORMAL_BLOBS=v3.NEW_W1_RECEIPT_FORMAL_BLOBS
NEW_JOINT_LIFETIME_FORMAL_BLOBS=v3.NEW_JOINT_LIFETIME_FORMAL_BLOBS
NEW_NATIVE_CREDIT_FORMAL_BLOBS=v3.NEW_NATIVE_CREDIT_FORMAL_BLOBS
NEW_REVOCATION_FORMAL_BLOBS=v3.NEW_REVOCATION_FORMAL_BLOBS
NEW_MM3_QUALIFICATION_BLOBS=v3.NEW_MM3_QUALIFICATION_BLOBS
SCHEMA="trnm-pq-current-source-successor-v9"
REVIEW_SCHEMA="trnm-pq-current-source-successor-review-v9"
MANIFEST="config/pon/pq-current-source-successor-v9.json"
REVIEW_LEDGER="docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V9.json"
PREVIOUS_V2=v3.PREVIOUS_V2
PREVIOUS_V3={
    "commit":"91fa7f9b46085e0de5ac86ec05570e65043acc80",
    "tree":"37483d09be1a5fb0226342cddecd39bbbab1e890",
    "manifest_blob":"9de7a58896ec8554eee33c6476857b9e2f6cd162",
    "manifest_sha256":"96f4b6ddd1f2d31d1bb5b942fb2d29523c78b0efc49017386542314f48c5ec7c",
    "review_blob":"baf88a8fddab2c6000846951bf90faf102316c54",
    "review_sha256":"9d0cfe56cdf19dcb99c110ffe4812cc07b5d1ee28f80ae07b5f1a795e2ce3526",
    "current_delta_sha256":"520504246ae2026ff01d2ecc85b01a03ffe581a14a978150410adb26da499bdf",
    "exact_entry_count":539,
}
# Final reviewed exact V4 path roster and donor blob identities, not a
# generic new source family allowlist. The two V4 checker/test self paths
# are independently bound by the manifest and separately supplied delta hash.
NEW_MM3_REPLAY_QUALIFICATION_BLOBS = {
    "qualification/decentralized_learning_20261205/cell_relation_cost/compare_packing.py": "fddfb4b1d40b052de30bfbc754503003698ae70f",
    "qualification/decentralized_learning_20261205/cell_relation_cost/test_packed_comparison.py": "d1e310330c30c5337da435c65c9666e0faa21451"
}
PREVIOUS_V4 = {
    "commit": "fced39a872dafebc2e3b5f83e6c34d6c11d84f71",
    "current_delta_sha256": "6014112fdbaa83eebb1d65124f99b3ced3fa0a48df46e478ed8cb04fdaee4a9d",
    "exact_entry_count": 603,
    "manifest_blob": "3c44d00ef196d0ee16f9c12140e3c6eb74e7c39b",
    "manifest_sha256": "6a74ad6a384b18987596eaa95502900212a4bccd40c9f47c175628c2dc872b29",
    "review_blob": "4c8a3555a219dfa1b14318b015373f920d41f799",
    "review_sha256": "6d1d802bb77cee359e5b9839403dea980cb1fbcc445ff715def26b93cec858b6",
    "tree": "8c93a09fdb826fa489061635118168dbd336ab68"
}
PREVIOUS_V5 = {
    "commit": "953114a9050953d57919ac002bd0c17dc15dfae1",
    "current_delta_sha256": "df072c6582f8c2be8469dc1af4c270bab7252f9391fcae212e8f40de11bc2280",
    "exact_entry_count": 606,
    "manifest_blob": "8f22d6bb1a8212253a05e85b324eb9f812816e68",
    "manifest_sha256": "45dd4997250b9802834fdda1fe1d5ef87b188f125ae987318ccf2c47153b9579",
    "review_blob": "01c7b5f0518e0444a57bb25a131a24e94c1f06df",
    "review_sha256": "30390eb524ad587797b16332ee4f0fc2f8c0fb991bf1f3965f068f8f00e9eccc",
    "tree": "876399e6e40e0abcf05e0a5807d0cc4f1a81678c"
}
PREVIOUS_V6 = {
    "commit": "21bae55ba7da08f79ac015caa4fdc52ea333d55c",
    "current_delta_sha256": "8e8b9891665b1be3d91ecab877ca9bcdb4a282d2bd5a939f74295a496109709e",
    "exact_entry_count": 608,
    "manifest_blob": "6dec9360549d0ab54a0a27d6895ac0d820151a3d",
    "manifest_sha256": "07f4ddcb0203168cfe771a1dad41adf8e4e5eb05d66e662e498beaf71d5612e2",
    "review_blob": "5fa98bdd373969b55804dca0a58a447642997807",
    "review_sha256": "d0b45c4bf134f822b674ee07fcdc3142fb57c595a261637f13d975bb8bff26cb",
    "tree": "015ecf5b1bbd34f456684b6cfbdd2535026a8c13"
}
PREVIOUS_V7 = {
    "commit": "85e6cfd547bc92c9f7c3d91d0bedadd24a277232",
    "current_delta_sha256": "cb4d537513fcd87aaae4ca712931babc572603dda9cccdb5f4405a1ee4e3b247",
    "exact_entry_count": 611,
    "manifest_blob": "2d424d5ccfc360979862dadbff13f57e67180297",
    "manifest_sha256": "2de5cf385c3e8626d49a334dcf6f282af8bd77ec7dff6a41d84083ee8734bb7c",
    "review_blob": "b129314b10cc2d7b85d5de092f2f13a328830911",
    "review_sha256": "70cdbb20c301611f7927fed067c24b2072cc5a4046eff481f490dc59dca4de44",
    "tree": "301db19dc1b62bb56531bb2e52df1f09596d5d0b"
}
PREVIOUS_V8 = {
    "commit": "56b7bce07de87ad83a063769ed6b27cc92496086",
    "current_delta_sha256": "1d57ff5f255bf8f04e096b953800096eea1ac617e8e999a15c20312610146ec9",
    "exact_entry_count": 616,
    "manifest_blob": "638f038b29dc9e00700c76408b4bec381347f5f9",
    "manifest_sha256": "8ed3d49f3a2f1edcd436b26549a4abfeba512b0468c978d7f55dda8aeb7c3c32",
    "review_blob": "706a2a345908876fd15153bf2a05ecae9e175b63",
    "review_sha256": "3871eaea1fb0512bcf9c0849cf6f7b158335ddd80996fdf0edf6ccb1ff6a16b6",
    "tree": "84099909dbc47dfc4b2ec3307bc28739d447fc69"
}
CURRENT_DELTA_PATHS = frozenset([
    "config/pon/pq-authority-effects-v1.json",
    "docs/security/PQ_AUTHORITY_EFFECT_REGISTER_V1.md",
    "scripts/ci/check_pq_current_source_successor_v9.py",
    "scripts/ci/pq_authority_effect_register.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_pq_authority_effect_register.py",
    "scripts/ci/test_pq_current_source_successor_v9.py",
    "scripts/ci/test_project_boundary.py",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release.rs",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/consume.rs",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/driver.rs",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/prepare.rs",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/serve.rs",
    "trillionnium/crates/trnm-data-availability/examples/real_model_retention.rs",
    "trillionnium/crates/trnm-data-availability/examples/real_model_retention/driver.rs",
    "trillionnium/crates/trnm-data-availability/examples/real_model_retention/observe.rs",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"
])
EXACT_DONOR_CURRENT_BLOBS = {
    "config/pon/pq-authority-effects-v1.json": "be3787e7d4abc63e21e76c1ccb2724aa4b2cb3e0",
    "docs/security/PQ_AUTHORITY_EFFECT_REGISTER_V1.md": "9c00ac5ff457a9ab6784dbcb40bc42a320860755",
    "scripts/ci/pq_authority_effect_register.py": "31947aa2ac47d0f35d7cdb4a40d5a280804ad48d",
    "scripts/ci/project_boundary.py": "ccfb7c7ddce7978070ff9d540b8335516c97712c",
    "scripts/ci/test_pq_authority_effect_register.py": "6b7f90f05072626a3eb96b1fad2b8a738405d7e1",
    "scripts/ci/test_project_boundary.py": "60e047af905a9657ebe216225cc181056684e352",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release.rs": "f66c79aef086eaca9e18fa896155b511d545dba2",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/consume.rs": "eeb1532f65b77a65db1b9473811b33f15d3aa489",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/driver.rs": "a3f37006199798950b66bc50807e9cf581ad9cee",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/prepare.rs": "7fd6ce445359c337d9b551029371afe95a9a8d94",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/serve.rs": "ae6d507dd82f368ea0c1463a912c7f0b626d9eba",
    "trillionnium/crates/trnm-data-availability/examples/real_model_retention.rs": "4d820c1cd2c717570b3d6d386f5d019d1dc47e6a",
    "trillionnium/crates/trnm-data-availability/examples/real_model_retention/driver.rs": "e11cb0bd4424400f2b7ac49f93904b59d4976839",
    "trillionnium/crates/trnm-data-availability/examples/real_model_retention/observe.rs": "0e4caa8fdb4ab292b696374786106edd7e9ef220",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs": "84f5858261b8c6851fab965509a2a4b1569d65ce"
}
MAX_ADVANCEMENTS = 626

def _validate_current(predecessor, manifest, review):
    """Check structural and exact review correspondence; no source-byte claims."""
    exact_fields(manifest, ("schema","status","historical_corpus_commit",
                            "historical_corpus_blob","predecessor_corpus_blob",
                            "reviewed_source_commit","reviewed_source_tree",
                            "source_advancements","new_coverage_paths",
                            "review_ledger_sha256","provider_contract","qualification","previous_v2","previous_v3","previous_v4","previous_v5","previous_v6","previous_v7","previous_v8","current_delta_sha256"), "successor")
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
                  NEW_MM3_QUALIFICATION_BLOBS, NEW_MM3_REPLAY_QUALIFICATION_BLOBS):
        selected = set(new) & set(group)
        require(not selected or selected == set(group),
                "incomplete exact new-only reviewed source group")
        for path in selected:
            require(type(new[path]) is dict and new[path].get("new_blob") == group[path],
                    "exact new-only reviewed source blob differs")
    require(bool(set(new) & set(NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS))
            == bool(set(new) & set(NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS)),
            "current utility and attribution scopes must be reviewed together")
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
        require(safe_source(path) or (path in new and path in
                (NEW_FORMAL_SOURCE_PATHS | NEW_RETAINED_HOST_SOURCE_PATHS
                 | set(NEW_CURRENT_HOST_LOCK_BLOBS) | set(NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
                 | set(NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS) | set(NEW_TAIL_CONFIDENCE_FORMAL_BLOBS)
                 | set(NEW_W1_RECEIPT_FORMAL_BLOBS) | set(NEW_JOINT_LIFETIME_FORMAL_BLOBS)
                 | set(NEW_NATIVE_CREDIT_FORMAL_BLOBS)
                 | set(NEW_REVOCATION_FORMAL_BLOBS) | set(NEW_MM3_QUALIFICATION_BLOBS)
                 | set(NEW_MM3_REPLAY_QUALIFICATION_BLOBS))),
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




path_blob_roster=v3.path_blob_roster


def delta_map(prior_manifest,current_manifest):
    prior,now=path_blob_roster(prior_manifest),path_blob_roster(current_manifest)
    require(set(prior)<=set(now),"previous v8 reviewed path omitted")
    return {p:{"previous_blob":prior.get(p),"current_blob":blob}
            for p,blob in now.items() if prior.get(p)!=blob}


def validate_successor(predecessor,prior_v2_manifest_raw,prior_v2_review_raw,
                       prior_v3_manifest_raw,prior_v3_review_raw,prior_v4_manifest_raw,prior_v4_review_raw,prior_v5_manifest_raw,prior_v5_review_raw,prior_v6_manifest_raw,prior_v6_review_raw,prior_v7_manifest_raw,prior_v7_review_raw,prior_v8_manifest_raw,prior_v8_review_raw,manifest,review,
                       expected_current_delta_sha256):
    """Require exact immutable V2/V3/V4/V5/V6/V7/V8 and the finite V9 correction."""
    require(type(prior_v8_manifest_raw) is bytes and type(prior_v8_review_raw) is bytes,
            "previous v8 raw identity required")
    require(sha(prior_v8_manifest_raw)==PREVIOUS_V8["manifest_sha256"]
            and original._git_blob(prior_v8_manifest_raw)==PREVIOUS_V8["manifest_blob"]
            and sha(prior_v8_review_raw)==PREVIOUS_V8["review_sha256"]
            and original._git_blob(prior_v8_review_raw)==PREVIOUS_V8["review_blob"],
            "previous v8 frozen manifest/review differs")
    require(v8.MAX_ADVANCEMENTS==PREVIOUS_V8["exact_entry_count"],
            "previous v8 original exact bound changed")
    pm,pr=strict_json(prior_v8_manifest_raw),strict_json(prior_v8_review_raw)
    old_effective=v8.validate_successor(predecessor,prior_v2_manifest_raw,prior_v2_review_raw,
                                        prior_v3_manifest_raw,prior_v3_review_raw,prior_v4_manifest_raw,prior_v4_review_raw,
                                        prior_v5_manifest_raw,prior_v5_review_raw,prior_v6_manifest_raw,prior_v6_review_raw,
                                        prior_v7_manifest_raw,prior_v7_review_raw,pm,pr,
                                        PREVIOUS_V8["current_delta_sha256"])
    require(len(path_blob_roster(pm))==PREVIOUS_V8["exact_entry_count"],
            "previous v8 exact roster differs")
    require(manifest.get("previous_v2")==PREVIOUS_V2 and manifest.get("previous_v3")==PREVIOUS_V3
            and manifest.get("previous_v4")==PREVIOUS_V4 and manifest.get("previous_v5")==PREVIOUS_V5 and manifest.get("previous_v6")==PREVIOUS_V6 and manifest.get("previous_v7")==PREVIOUS_V7 and manifest.get("previous_v8")==PREVIOUS_V8,
            "previous frozen envelope identity differs")
    digest(expected_current_delta_sha256,HEX64,"trusted exact current v9 delta digest")
    require(manifest.get("current_delta_sha256")==expected_current_delta_sha256,
            "external exact current v9 delta identity differs")
    effective=_validate_current(predecessor,manifest,review)
    delta=delta_map(pm,manifest)
    require(set(delta)==CURRENT_DELTA_PATHS,"partial, extra, or substituted current v9 delta roster")
    require(sha(canonical(delta))==expected_current_delta_sha256,
            "exact current v9 path/blob delta differs")
    for path,blob in EXACT_DONOR_CURRENT_BLOBS.items():
        require(delta[path]["current_blob"]==blob,"explicit current donor blob differs: "+path)
    require(all(effective["pinned_blobs"][p]==oid for p,oid in old_effective["pinned_blobs"].items()
                if p not in delta),"unreviewed prior effective byte changed")
    require(all(review["rows"][p]==row for p,row in pr["rows"].items() if p not in delta),
            "unchanged prior v8 review row substituted")
    return effective


def inspect(root,expected_head,expected_tree,expected_manifest_sha256,
            expected_review_sha256,expected_current_delta_sha256):
    root=Path(root).absolute()
    digest(expected_head,HEX40,"trusted expected head")
    digest(expected_tree,HEX40,"trusted expected tree")
    digest(expected_manifest_sha256,HEX64,"trusted current v9 manifest digest")
    digest(expected_review_sha256,HEX64,"trusted current v9 review digest")
    digest(expected_current_delta_sha256,HEX64,"trusted exact current v9 delta digest")
    metadata=v2.git_metadata;safe=original._safe_regular
    # These are real ancestry checks on the qualified archive/PR head,
    # never a claim that a later linear squash commit has the same ancestry.
    for prior,module in ((PREVIOUS_V2,v2),(PREVIOUS_V3,v3),(PREVIOUS_V4,v4),(PREVIOUS_V5,v5),(PREVIOUS_V6,v6),(PREVIOUS_V7,v7),(PREVIOUS_V8,v8)):
        metadata(root,"merge-base","--is-ancestor",prior["commit"],expected_head)
        require(metadata(root,"rev-parse",prior["commit"]+"^{tree}").decode().strip()==prior["tree"],
                "previous historical source tree differs")
        for path,key in ((module.MANIFEST,"manifest_blob"),(module.REVIEW_LEDGER,"review_blob")):
            require(metadata(root,"rev-parse",prior["commit"]+":"+path).decode().strip()==prior[key],
                    "previous frozen committed metadata differs")
    raw2m,raw2r=safe(root,v2.MANIFEST),safe(root,v2.REVIEW_LEDGER)
    raw3m,raw3r=safe(root,v3.MANIFEST),safe(root,v3.REVIEW_LEDGER)
    raw4m,raw4r=safe(root,v4.MANIFEST),safe(root,v4.REVIEW_LEDGER)
    raw5m,raw5r=safe(root,v5.MANIFEST),safe(root,v5.REVIEW_LEDGER)
    raw6m,raw6r=safe(root,v6.MANIFEST),safe(root,v6.REVIEW_LEDGER)
    raw7m,raw7r=safe(root,v7.MANIFEST),safe(root,v7.REVIEW_LEDGER)
    raw8m,raw8r=safe(root,v8.MANIFEST),safe(root,v8.REVIEW_LEDGER)
    predecessor_raw=safe(root,original.REL_MANIFEST)
    require(original._git_blob(predecessor_raw)==REVIEWED_PREDECESSOR_BLOB,
            "predecessor corpus working bytes changed")
    manifest_raw,review_raw=safe(root,MANIFEST),safe(root,REVIEW_LEDGER)
    require(sha(manifest_raw)==expected_manifest_sha256 and sha(review_raw)==expected_review_sha256,
            "external reviewed v9 manifest/review digest mismatch")
    predecessor,manifest,review=map(strict_json,(predecessor_raw,manifest_raw,review_raw))
    require(manifest["review_ledger_sha256"]==expected_review_sha256,"review ledger identity mismatch")
    effective=validate_successor(predecessor,raw2m,raw2r,raw3m,raw3r,raw4m,raw4r,raw5m,raw5r,raw6m,raw6r,raw7m,raw7r,raw8m,raw8r,
                                 manifest,review,expected_current_delta_sha256)
    selected=v2.overlay_scope(root,expected_head,expected_tree,manifest,effective)
    provider=v2.current_provider_lock(root)
    observed=original._check_manifest(root,effective,expected_provider_version=PROVIDER_PROFILE["current_version"])
    require(observed["status"]=="HOLD_NO_GO" and observed["cryptographic_acceptance"] is False,
            "original complete validator did not retain HOLD")
    require(all(safe(root,path)==raw for path,raw in
                ((original.REL_MANIFEST,predecessor_raw),(v2.MANIFEST,raw2m),(v2.REVIEW_LEDGER,raw2r),
                 (v3.MANIFEST,raw3m),(v3.REVIEW_LEDGER,raw3r),
                 (v4.MANIFEST,raw4m),(v4.REVIEW_LEDGER,raw4r),
                 (v5.MANIFEST,raw5m),(v5.REVIEW_LEDGER,raw5r),
                 (v6.MANIFEST,raw6m),(v6.REVIEW_LEDGER,raw6r),
                 (v7.MANIFEST,raw7m),(v7.REVIEW_LEDGER,raw7r),
                 (v8.MANIFEST,raw8m),(v8.REVIEW_LEDGER,raw8r),(MANIFEST,manifest_raw),(REVIEW_LEDGER,review_raw))),
            "metadata changed during complete verification")
    require(v2.overlay_scope(root,expected_head,expected_tree,manifest,effective)==selected,
            "private overlay/source identity changed during original verification")
    return {"schema":"trnm-pq-current-source-successor-check-v9",
            "status":"PASS_CURRENT_SUCCESSOR_CONTRACT_HOLD_NO_GO",
            "tested_commit":expected_head,"tested_tree":expected_tree,
            "private_original_overlay_paths":len(selected),
            "manifest_sha256":expected_manifest_sha256,"review_ledger_sha256":expected_review_sha256,
            "current_delta_sha256":expected_current_delta_sha256,
            "previous_v2_manifest_sha256":PREVIOUS_V2["manifest_sha256"],
            "previous_v3_manifest_sha256":PREVIOUS_V3["manifest_sha256"],
            "previous_v4_manifest_sha256":PREVIOUS_V4["manifest_sha256"],
            "previous_v5_manifest_sha256":PREVIOUS_V5["manifest_sha256"],
            "previous_v6_manifest_sha256":PREVIOUS_V6["manifest_sha256"],
            "previous_v7_manifest_sha256":PREVIOUS_V7["manifest_sha256"],
            "previous_v8_manifest_sha256":PREVIOUS_V8["manifest_sha256"],
            "previous_v2_bound":PREVIOUS_V2["maximum_advancements"],
            "previous_v3_exact_bound":PREVIOUS_V3["exact_entry_count"],
            "previous_v4_exact_bound":PREVIOUS_V4["exact_entry_count"],
            "previous_v5_exact_bound":PREVIOUS_V5["exact_entry_count"],
            "previous_v6_exact_bound":PREVIOUS_V6["exact_entry_count"],
            "previous_v7_exact_bound":PREVIOUS_V7["exact_entry_count"],
            "previous_v8_exact_bound":PREVIOUS_V8["exact_entry_count"],
            "current_source_advancements":len(manifest["source_advancements"]),
            "new_source_coverage_paths":len(manifest["new_coverage_paths"]),
            "current_delta_entries":len(CURRENT_DELTA_PATHS),
            "original_corpus_unchanged":True,"original_complete_validator":observed,
            "explicit_current_provider":provider,"historical_semantics_qualified":False,
            "independent_review_identity_supplied_externally":True,"review_owner_authenticated_here":False,
            "production_activation":False,"whole_chain_pq_qualified":False,
            "public_projection_substitution_used":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--expected-head",required=True)
    p.add_argument("--expected-tree",required=True)
    p.add_argument("--expected-manifest-sha256",required=True)
    p.add_argument("--expected-review-sha256",required=True)
    p.add_argument("--expected-current-delta-sha256",required=True)
    a=p.parse_args()
    try:
        result=inspect(a.root,a.expected_head,a.expected_tree,a.expected_manifest_sha256,
                       a.expected_review_sha256,a.expected_current_delta_sha256)
    except (SuccessorError,original.IntegrityError,OSError,subprocess.SubprocessError,ValueError,
            KeyError,TypeError,RecursionError,UnicodeError) as exc:
        print(json.dumps({"status":"REFUSE_CURRENT_SUCCESSOR_V9","reason":str(exc),
                          "whole_chain_pq_qualified":False,"production_activation":False},sort_keys=True),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
