#!/usr/bin/env python3
"""Explicit reviewed current-source successor; preserve original PQ corpus gate.

The predecessor corpus is never rewritten and the original default checker
continues to fail closed on any byte mismatch. This separate entry requires
a caller-pinned successor manifest and exact review ledger, retains all
original evidence pins, and executes the *same entire original validation*
against an independently reviewed current source binding. It is intended for
an authorized private overlay only; public redaction is not raw evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import tomllib
from pathlib import Path
import re
import sys

import check_pq_research_integration as original

SCHEMA = "trnm-pq-current-source-successor-v2"
REVIEW_SCHEMA = "trnm-pq-current-source-successor-review-v2"
HISTORICAL_CORPUS_BLOB = "b90978c1461d4f4ba2bedd750b12ded8718ead8b"
HISTORICAL_CORPUS_COMMIT = "59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88"
REVIEWED_PREDECESSOR_BLOB = "4e6380685b4a82a23f722425bbb7ee401c2b8093"
MANIFEST = "config/pon/pq-current-source-successor-v2.json"
REVIEW_LEDGER = "docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V2.json"
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
SOURCE_PREFIXES = (".github/", "config/", "docs/", "scripts/", "tests/", "trillionnium/")
# An independently reviewed isolated formal research package may be bound only
# as the exact complete set of *new* paths. Existing formal/evidence pins can
# never advance, and no other formal path is admitted by this exception.
NEW_FORMAL_CONFIG_PATH = "config/pon/w1-risc0-migration-current-v3.json"
NEW_FORMAL_SOURCE_PATHS = frozenset((
    "formal/pon-nakamoto-v1/w1_current_v3/Cargo.lock",
    "formal/pon-nakamoto-v1/w1_current_v3/Cargo.toml",
    "formal/pon-nakamoto-v1/w1_current_v3/README.md",
    "formal/pon-nakamoto-v1/w1_current_v3/SOURCE_RECONCILIATION.md",
    "formal/pon-nakamoto-v1/w1_current_v3/src/main.rs",
    "formal/pon-nakamoto-v1/w1_current_v3/src/profile.rs",
))
# Separate retained-host research lock and reconciliation record. Never an
# alternative identity of the pre-existing historical prover or guest lock.
NEW_RETAINED_HOST_SOURCE_PATHS = frozenset((
    "formal/pon-nakamoto-v1/w1_zkvm/Cargo.current-retained-host.lock",
    "formal/pon-nakamoto-v1/w1_zkvm/HOST_LOCK_RECONCILIATION.md",
))
# Exact complete new-only source groups, independently qualified.
# Neither group can alias an original frozen pin or a different blob.
NEW_CURRENT_HOST_LOCK_BLOBS = {
    "formal/pon-nakamoto-v1/W1_CURRENT_HOST_LOCKS_RESEARCH.md": "6b24b684b13ec331966964b45b4da749ed8cb9fb",
    "formal/pon-nakamoto-v1/w1_native_cost/Cargo.current-host.lock": "054753f10b1f1547d6cb40d8c175e949bcd79bd9",
    "formal/pon-nakamoto-v1/w1_v2_verifier/Cargo.current-host.lock": "852092ffa28e0fafa3c88bde4eeb457b2af4fe3e",
}
PREVIOUS_ORDINARY_UTILITY_QUALIFICATION_BLOBS = {
    "qualification/trajectory-useful-learning/README.md": "52071089bfa54e41b3d44f9009e7e0d9fa8b6641",
    "qualification/trajectory-useful-learning/checkpoint_history_codec.py": "68c752a1ecfc815875585abfe6c9024f74ad6cb2",
    "qualification/trajectory-useful-learning/checkpoint_history_objects.py": "44c05783384b3127ce2ec7afd7aac00d34198444",
    "qualification/trajectory-useful-learning/checkpoint_owner.py": "fecbe5044ac49899a3914b2292e5879739e99bba",
    "qualification/trajectory-useful-learning/checkpoint_transport.py": "3a57510fff22a09b2a0b2af02e2155ad529255a6",
    "qualification/trajectory-useful-learning/durable_owner_evidence/run_002/checkpoint_transport.py.source": "d5ebfb90bfab70ac8a34a4003d585f0f1f0b1337",
    "qualification/trajectory-useful-learning/hepta_g4_trial_bridge.py": "fe86c9f91d6e444c69b3707b55787c7be0a745a9",
    "qualification/trajectory-useful-learning/hepta_g4_trial_record.py": "1b7f3ec9389537053573391cef184cbdf596ca9b",
    "qualification/trajectory-useful-learning/test_checkpoint_completion.py": "42fd68f29f370147027d48d85910528ab5f2505b",
    "qualification/trajectory-useful-learning/test_checkpoint_owner.py": "6c751480b0a61a2806da9a196f4b36cc093c66a0",
    "qualification/trajectory-useful-learning/test_checkpoint_shared_history.py": "4161fe81caea7bac32bdbe353959b490de287965",
    "qualification/trajectory-useful-learning/test_checkpoint_transport.py": "cb1e824ddd46f52ce59da44b2483458a6a5b6a9c",
    "qualification/trajectory-useful-learning/test_hepta_g4_trial_bridge.py": "1903899580775dc1ecdb083c54d2eedb64494dc9",
    "qualification/trajectory-useful-learning/test_hepta_g4_trial_native_owner.py": "bbac6401f4e56032c874dc6f3eb9df424ba23517",
    "qualification/trajectory-useful-learning/test_useful_learning_gate.py": "a2b4ca5f985bead53fcdc92d8ad817275043d9b2",
    "qualification/trajectory-useful-learning/useful_learning_gate.py": "874493d788e764ee424b13b06ae39f28b0d3598a",
}
# Latest reviewed utility ancestry only advances two newly admitted current
# paths, not the original frozen corpus. The prior 4f2 identity is retained
# explicitly above; it is not eligible as today's current source.
NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS = {
    **PREVIOUS_ORDINARY_UTILITY_QUALIFICATION_BLOBS,
    "qualification/trajectory-useful-learning/README.md": "181b1608279f75e33b54d28cf3233f3ba146c0c4",
    "qualification/trajectory-useful-learning/useful_learning_gate.py": "ebce7b5e4cd81be01aae27430dae160630812974",
}
NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS = {
    "formal/pon-nakamoto-v1/ADOPTED_ATTRIBUTION.md": "f267f792b6a2fb1bbd8e1f2646cfb2311463ebc3",
    "formal/pon-nakamoto-v1/adopted_attribution.py": "3057081ae0c11f9ac654012139a5c272079ac1ae",
    "formal/pon-nakamoto-v1/test_adopted_attribution.py": "9e20754cbbe85a050873e598b40e105fb7f1388b",
}
NEW_TAIL_CONFIDENCE_FORMAL_BLOBS = {
    "formal/throughput-v1/TAIL_CONFIDENCE_V1.md": "1777bb9b0ee49335fe0cfeef4b6b68f20f61055c",
    "formal/throughput-v1/tail_confidence.py": "27e1264ccfa6f83581e2d18c649f0741f72a6810",
    "formal/throughput-v1/test_tail_confidence.py": "1d651fcc89c5c6046d5b53980cd6fbb704934bf7",
}
# Independent original continuation sources, exact and new-only.
NEW_W1_RECEIPT_FORMAL_BLOBS = {'formal/pon-nakamoto-v1/w1_execution_receipt_bridge_v1.py': '8e6c50cedfbdf31ec0ada54682ad8e5000b2e70c', 'formal/pon-nakamoto-v1/test_w1_execution_receipt_bridge_v1.py': 'ae53ffe7eb79861f54ac2a9e39923a75f20a3d06'}
NEW_JOINT_LIFETIME_FORMAL_BLOBS = {'formal/pon-nakamoto-v1/joint_lifetime_service_v1.py': 'dd7bd2dc1ba4fbcbf8e25413baee189b85173361', 'formal/pon-nakamoto-v1/test_joint_lifetime_service_v1.py': '8cc71805ffebeb78dbfb287c987274ed31a96b0c'}
NEW_REPOSITORY_ENTRY_BLOBS = {'README.md': '1022ee00f68f2dc4f4164e1381f9b1b4681f2666'}
NEW_NATIVE_CREDIT_FORMAL_BLOBS = {
    "formal/pon-nakamoto-v1/native_target_credit_moments_v1.py": "89a74cf2d6ecc7a5e01b4db1c4e357b86fc6fe0b",
    "formal/pon-nakamoto-v1/test_native_target_credit_moments_v1.py": "47877af52e626104ecc526d304b8f199dba51253",
}
MAX_ADVANCEMENTS = 512
PROJECTION_SUMMARY = "docs/security/public-evidence-redaction-20261224-r004.json"
PROJECTION_SUMMARY_BLOB = "39a96ca509420cb2c7dd1ed040d38b2d566ba441"
PROJECTION_SOURCE = "821b87f24c26478a6a29614a90dbbebe47647d22"
EXPECTED_OVERLAY_PATH_COUNT = 208
MAX_GIT_METADATA = 32 * 1024 * 1024
PROVIDER_PROFILE = {
    "historical_version": "=0.1.1",
    "historical_provider": "RustCrypto/ml-dsa-0.1.1",
    "current_version": "=0.1.3",
    "current_provider": "RustCrypto/ml-dsa-0.1.3",
    "registry_source": "registry+https://github.com/rust-lang/crates.io-index",
    "registry_archive_sha256": "38e28827319205698f363692c269e81a627ed8a4817b0e2e94e26a062c39614f",
    "features": ["alloc", "zeroize"],
    "default_features": False,
    "optional": False,
    "independent_openssl": "pq-native-openssl-differential-only-no-fallback",
    "historical_provider_evidence_requalified": False,
    "qualification_scope": "current-provider-source-and-lock-correspondence-only",
}


class SuccessorError(ValueError):
    pass


def require(ok, msg):
    if not ok:
        raise SuccessorError(msg)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_fields(value, fields, label):
    require(type(value) is dict and set(value)==set(fields), "invalid fields: "+label)


def digest(value, pattern, label):
    require(type(value) is str and pattern.fullmatch(value) is not None, "invalid digest: "+label)


def strict_json(raw):
    def unique(pairs):
        result = {}
        for k,v in pairs:
            require(k not in result, "duplicate JSON key")
            result[k]=v
        return result
    def nonfinite(_):
        raise SuccessorError("nonfinite JSON")
    try:
        value=json.loads(raw,object_pairs_hook=unique,parse_constant=nonfinite)
    except (UnicodeError,json.JSONDecodeError,RecursionError) as exc:
        raise SuccessorError("invalid JSON") from exc
    require(type(value) is dict, "manifest must be object")
    return value


def safe_source(path):
    # Only current non-evidence source surfaces may advance. Historic
    # evidence/formal/qualification pin substitutions are not admitted here.
    return (type(path) is str and path.startswith(SOURCE_PREFIXES)
            and "\\" not in path and "\x00" not in path
            and all(k not in ("", ".", "..") for k in path.split("/")))


def validate_successor(predecessor, manifest, review):
    """Check structural and exact review correspondence; no source-byte claims."""
    exact_fields(manifest, ("schema","status","historical_corpus_commit",
                            "historical_corpus_blob","predecessor_corpus_blob",
                            "reviewed_source_commit","reviewed_source_tree",
                            "source_advancements","new_coverage_paths",
                            "review_ledger_sha256","provider_contract","qualification"), "successor")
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
    require(type(diff) is dict and type(new) is dict and len(diff)+len(new)<=MAX_ADVANCEMENTS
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
                  NEW_W1_RECEIPT_FORMAL_BLOBS, NEW_JOINT_LIFETIME_FORMAL_BLOBS, NEW_REPOSITORY_ENTRY_BLOBS,
                  NEW_NATIVE_CREDIT_FORMAL_BLOBS):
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
                 | set(NEW_W1_RECEIPT_FORMAL_BLOBS) | set(NEW_JOINT_LIFETIME_FORMAL_BLOBS) | set(NEW_REPOSITORY_ENTRY_BLOBS)
                 | set(NEW_NATIVE_CREDIT_FORMAL_BLOBS))),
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


def git_metadata(root, *args):
    env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0")
    p=subprocess.run(["git","--no-replace-objects","-c","protocol.allow=never",
                      "-C",str(root),*args],env=env,capture_output=True,
                     timeout=120,check=False)
    require(p.returncode==0 and len(p.stdout)<=MAX_GIT_METADATA,
            "Git source identity unavailable or oversized")
    return p.stdout


def committed_entries(root, commit):
    out={}
    for x in git_metadata(root,"ls-tree","-r","-z","--full-tree",commit).split(b"\0"):
        if not x: continue
        meta,p=x.split(b"\t",1)
        mode,kind,oid=meta.decode("ascii").split()
        path=p.decode("utf-8")
        require(path not in out and not path.startswith("/") and
                all(k not in ("",".","..") for k in path.split("/")),
                "invalid committed path")
        digest(oid,HEX40,"committed object")
        out[path]=(mode,kind,oid)
    return out


def overlay_scope(root, expected_head, expected_tree, manifest, effective):
    """Verify exact current Git source and only original evidence private substitutions."""
    digest(expected_head,HEX40,"trusted expected head")
    digest(expected_tree,HEX40,"trusted expected tree")
    require(root.resolve(strict=True)==root and
            git_metadata(root,"rev-parse","--show-toplevel").decode().strip()==str(root),
            "aliased or wrong worktree")
    require(git_metadata(root,"rev-parse","HEAD").decode().strip()==expected_head and
            git_metadata(root,"rev-parse","HEAD^{tree}").decode().strip()==expected_tree,
            "current HEAD/tree differs from independently supplied identity")
    git_metadata(root,"merge-base","--is-ancestor",manifest["reviewed_source_commit"],expected_head)
    require(git_metadata(root,"rev-parse",manifest["reviewed_source_commit"]+"^{tree}").decode().strip()
            ==manifest["reviewed_source_tree"],"reviewed source checkpoint tree mismatch")
    entries=committed_entries(root,expected_head)
    pins=effective["pinned_blobs"]
    # No sparse checkout omission can evade original PQ source coverage:
    # enumerate immutable tree metadata as well as original worktree traversal.
    for directory in original.PQ_SOURCE_DIRS:
        for path,entry in entries.items():
            if not path.startswith(directory+"/"):
                continue
            rel=Path(path[len(directory)+1:])
            if rel.suffix not in (".rs",".py",".c") or (
                    directory not in original.COMPLETE_OWNER_SOURCE_DIRS and
                    not original.is_pq_source(rel.parts)):
                continue
            require(entry[:2] in (("100644","blob"),("100755","blob")) and
                    pins.get(path)==entry[2],
                    "unreviewed committed current PQ coverage path: "+path)
    for path,oid in pins.items():
        require(path in entries and entries[path][:2] in (("100644","blob"),("100755","blob")),
                "committed pin path missing or nonregular: "+path)
        if not path.startswith("evidence/"):
            require(entries[path][2]==oid,"current committed source pin differs: "+path)
    # Read only public metadata for overlay roster. Actual historical raw byte
    # identity is still checked by the complete original validator below.
    summary_raw=original._safe_regular(root,PROJECTION_SUMMARY)
    require(original._git_blob(summary_raw)==PROJECTION_SUMMARY_BLOB,
            "public projection summary changed")
    summary=strict_json(summary_raw)
    require(summary.get("source_ref")==PROJECTION_SOURCE and len(summary.get("batches",[]))==34,
            "historical projection anchor/manifest roster")
    projected=set()
    for row in summary["batches"]:
        raw=original._safe_regular(root,row["path"])
        require(original._git_blob(raw)==row["blob"],"projection manifest changed")
        b=strict_json(raw)
        require(b["source_ref"]==PROJECTION_SOURCE and len(b["paths"])==row["paths"],
                "projection batch identity")
        for item in b["paths"]:
            require(item["path"] not in projected,"duplicate projection path")
            projected.add(item["path"])
    require(len(projected)==5000,"public projection roster changed")
    selected=set(pins)&projected
    require(len(selected)==EXPECTED_OVERLAY_PATH_COUNT and
            all(p.startswith("evidence/") and entries[p][2]!=pins[p] for p in selected),
            "historical raw overlay selection differs")
    changed={x.decode("utf-8") for x in git_metadata(root,"diff","--no-ext-diff","--no-renames",
                                                     "--name-only","-z").split(b"\0") if x}
    require(changed==selected,"private overlay changed paths not exact historical intersection")
    require(not git_metadata(root,"diff","--cached","--name-only","-z"),
            "private overlay index changed")
    require(not git_metadata(root,"ls-files","--others","--exclude-standard","-z"),
            "private overlay has untracked inputs")
    return selected


def current_provider_lock(root):
    """Read real exact current dependency declarations and both resolved locks."""
    def read(path):
        try:
            return tomllib.loads(original._safe_regular(root,path).decode("utf-8"))
        except (UnicodeError,tomllib.TOMLDecodeError) as exc:
            raise SuccessorError("current provider dependency metadata invalid") from exc
    for path in ("trillionnium/Cargo.lock","tests/fuzz/Cargo.lock"):
        matches=[x for x in read(path).get("package",[]) if x.get("name")=="ml-dsa"]
        require(len(matches)==1 and matches[0].get("version")=="0.1.3" and
                matches[0].get("source")==PROVIDER_PROFILE["registry_source"] and
                matches[0].get("checksum")==PROVIDER_PROFILE["registry_archive_sha256"],
                "current provider resolved lock differs: "+path)
    for crate,table in (("trnm-crypto-primitives","dependencies"),
                        ("trnm-data-availability","dev-dependencies")):
        m=read("trillionnium/crates/"+crate+"/Cargo.toml")
        v=m.get(table,{}).get("ml-dsa")
        require(type(v) is dict and v.get("version")==PROVIDER_PROFILE["current_version"]
                and v.get("default-features") is False
                and v.get("optional",False) is False
                and type(v.get("features")) is list
                and sorted(v["features"])==PROVIDER_PROFILE["features"],
                "current exact provider feature/selector differs: "+crate)
    m=read("trillionnium/crates/trnm-mvcc-fee/Cargo.toml")
    require(m.get("dev-dependencies",{}).get("ml-dsa")==PROVIDER_PROFILE["current_version"],
            "current MVCC dev-provider selector differs")
    return {"resolved_workspace_and_fuzz_graphs":True,
            "current_provider_registry_archive_sha256":PROVIDER_PROFILE["registry_archive_sha256"],
            "historical_provider_evidence_requalified":False}


def inspect(root, expected_head, expected_tree, expected_manifest_sha256, expected_review_sha256):
    """Caller must obtain the expected identities from independent trusted review,
    never by recomputing them from the candidate it is about to qualify."""
    root=Path(root).absolute()
    digest(expected_manifest_sha256,HEX64,"external expected manifest")
    digest(expected_review_sha256,HEX64,"external expected review ledger")
    predecessor_raw=original._safe_regular(root,original.REL_MANIFEST)
    require(original._git_blob(predecessor_raw)==REVIEWED_PREDECESSOR_BLOB,
            "unreviewed predecessor corpus identity")
    manifest_raw=original._safe_regular(root,MANIFEST)
    review_raw=original._safe_regular(root,REVIEW_LEDGER)
    require(sha(manifest_raw)==expected_manifest_sha256 and sha(review_raw)==expected_review_sha256,
            "external reviewed successor/ledger digest mismatch")
    predecessor=strict_json(predecessor_raw)
    manifest=strict_json(manifest_raw); review=strict_json(review_raw)
    require(manifest["review_ledger_sha256"]==expected_review_sha256,"review ledger identity mismatch")
    effective=validate_successor(predecessor,manifest,review)
    selected=overlay_scope(root,expected_head,expected_tree,manifest,effective)
    # Execute the entire original contract: every retained original pin
    # bytes, all current source bytes, all original coverage traversal,
    # native-provider, network, account, domain and HOLD constraints.
    provider=current_provider_lock(root)
    observed=original._check_manifest(root,effective,expected_provider_version=PROVIDER_PROFILE["current_version"])
    require(observed["status"]=="HOLD_NO_GO" and observed["cryptographic_acceptance"] is False,
            "original complete validator did not retain HOLD")
    require(original._safe_regular(root,original.REL_MANIFEST)==predecessor_raw
            and original._safe_regular(root,MANIFEST)==manifest_raw
            and original._safe_regular(root,REVIEW_LEDGER)==review_raw,
            "metadata changed during complete verification")
    require(overlay_scope(root,expected_head,expected_tree,manifest,effective)==selected,
            "private overlay/source identity changed during original verification")
    return {"schema":"trnm-pq-current-source-successor-check-v2",
            "status":"PASS_CURRENT_SUCCESSOR_CONTRACT_HOLD_NO_GO",
            "tested_commit":expected_head,"tested_tree":expected_tree,
            "private_original_overlay_paths":len(selected),
            "manifest_sha256":expected_manifest_sha256,
            "review_ledger_sha256":expected_review_sha256,
            "current_source_advancements":len(manifest["source_advancements"]),
            "new_source_coverage_paths":len(manifest["new_coverage_paths"]),
            "original_corpus_unchanged":True,
            "original_complete_validator":observed,
            "explicit_current_provider":provider,
            "historical_semantics_qualified":False,
            "independent_review_identity_supplied_externally":True,
            "review_owner_authenticated_here":False,
            "production_activation":False,"whole_chain_pq_qualified":False,
            "public_projection_substitution_used":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--expected-head",required=True)
    p.add_argument("--expected-tree",required=True)
    p.add_argument("--expected-manifest-sha256",required=True)
    p.add_argument("--expected-review-sha256",required=True)
    args=p.parse_args()
    try:
        result=inspect(args.root,args.expected_head,args.expected_tree,args.expected_manifest_sha256,args.expected_review_sha256)
    except (SuccessorError,original.IntegrityError,OSError,subprocess.SubprocessError,ValueError,KeyError,TypeError,RecursionError,UnicodeError) as exc:
        print(json.dumps({"status":"REFUSE_CURRENT_SUCCESSOR","reason":str(exc),
                          "whole_chain_pq_qualified":False,"production_activation":False},sort_keys=True),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True)); return 0


if __name__=="__main__":
    sys.exit(main())
