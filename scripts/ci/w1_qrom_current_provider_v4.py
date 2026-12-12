#!/usr/bin/env python3
"""V4 structural re-evaluation; original V1/V2 contracts remain unchanged.

An actual V4 inspection is mandatory. Preserved V2 pure functions receive a
labelled V4 input view; their old report identity is not reused as acceptance.
No Cargo, native program, network operation or repository mutation is performed.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
from types import ModuleType

SELF = "scripts/ci/w1_qrom_current_provider_v4.py"
PROFILE = "config/pon/w1-qrom-current-provider-v4.json"
PROFILE_SHA256 = "9bd1416230c7c47c1cbe97354cc10eb2ef37d13d15e58629ed204110a6676709"
V2_PATH = "scripts/w1_qrom_current_implementation_audit.py"
V2_SHA256 = "d06d276193ae4df540466e7c8bb5cccad28a937178c25ddecc33348c12eb9c33"
V2_CONTRACT = "config/pon/w1-qrom-implementation-current-v2.json"
V2_CONTRACT_SHA256 = "d05a61be2ba0335b53c66327007fae470cf2eb9731c1ce14b2a06d3b2f100176"
V2_CANONICAL_SHA256 = "fefe0913de1b0cabba18aa369d42ce05c3fb34c6540f2d67498b43130c159665"
V4_PATH = "scripts/ci/check_pq_source_provider_candidate_v4.py"
V4_SHA256 = "57c13d38906aa3913ea2eb9d37d46af92ea8a56fba3b3df95bf8c929eba47776"
BASE_COMMIT = "948770dc3cc30e242afe8981d6940780ee961784"
BASE_TREE = "320ee2bc1aa9806e132313943be7848a879c8ce2"
SCHEMA = "TRNM-W1-QROM-CURRENT-PROVIDER-OBSERVATION4"
VIEW_SCHEMA = "TRNM-W1-QROM-V4-STRUCTURAL-INPUT-VIEW"
PROFILE_SCHEMA = "TRNM-W1-QROM-CURRENT-PROVIDER-PROFILE4"
SCOPE = "V4-structural-reevaluation-with-one-explicit-Serde-lock-delta-from-V3"
HISTORICAL_ORCHESTRATION = {
    V2_PATH: V2_SHA256, V2_CONTRACT: V2_CONTRACT_SHA256,
    "scripts/w1_qrom_implementation_audit.py": "c6fc6c36e4c2ce198c1dad465a7d36495253f844438f46df652715ea6dc8b354",
    "config/pon/w1-qrom-implementation-v1.json": "7761787fca9ea92c7b678186ccb302900bfabc974460b7f6793c7a0aabb6cf22",
}
PRESERVED_CURRENT_V3 = {'commit': 'd2bed08553068b44d2e93241d387d54f50fbdca4', 'tree': 'e98be43c0cfb3c9439486f8298922125ff62dc0e', 'preserved_files': {'scripts/ci/w1_qrom_current_provider_v3.py': 'f70536c59152791813cbf37743611f965994d91e7b91950d920fbdfbdaa37c11', 'config/pon/w1-qrom-current-provider-v3.json': '28c98bbfa39d7a6d1b382565eedd55cf8a2d6ab21b6348ec3ea8954dae848766', 'scripts/ci/test_w1_qrom_current_provider_v3.py': '0a49d6316315d4523ec173c96a0d54f78181374c4a35fb5d2d161e859a23b971', 'scripts/ci/w1_qrom_provider_ci_v3.py': 'f8863d2f2d8a2b16e745fced7f411e1076033a093ef2af18dea2478be8c9e41b', 'scripts/ci/test_w1_qrom_provider_ci_v3.py': 'cd5ab070136f56b57e20b07074f0dee505441962d4648d72927db77ee463b7a1', 'config/pon/w1-qrom-current-provider-tests-v3.json': '4f7110fae02e8d5a2fb265d6133fd5d71ae0ba31d226e7233c043675975c7399'}, 'profile': 'config/pon/w1-qrom-current-provider-v3.json', 'reader': 'scripts/ci/w1_qrom_current_provider_v3.py', 'reviewed_delta_paths': ['trillionnium/Cargo.lock'], 'expected_source_map_refusal': 'actual current map differs'}
DEPENDENCY_UPDATE_CANDIDATE = {'source_commit': None, 'kind': 'actual-external-Cargo-locked-source-candidate', 'candidate_baseline_commit': 'd2bed08553068b44d2e93241d387d54f50fbdca4', 'candidate_baseline_tree': 'e98be43c0cfb3c9439486f8298922125ff62dc0e', 'native_lock_sha256': '97ff9661eb8b3285221cecd698dcd41faddc32234b230a6c8ed15028df42446c', 'original_resolver_result_sha256': 'f0a68443d31a02c747e7e688e07ee0e096c8e6d9c808aa61baed3cf3d2cda7ac', 'metadata_or_native_qualification_transferred': False}
MAX_BYTES = 2 * 1024 * 1024
DELTA_PATHS = frozenset((
    "trillionnium/Cargo.lock", "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-crypto-primitives/Cargo.toml",
    "trillionnium/crates/trnm-protocol/Cargo.toml",
))
QUALIFICATION = {
    "production_activation": False, "consensus_admission": False,
    "native_cryptography_qualified": False, "whole_chain_pq_qualified": False,
    "post_quantum_soundness_qualified": False, "complete_w1_soundness_qualified": False,
    "quantum_work_qualified": False, "theorem_applicability_verified": False,
    "old_v2_qualification_transferred": False, "actual_lifetime_failure_bound": None,
}

class StructuralError(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise StructuralError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key: " + key)
            result[key] = value
        return result
    def nonfinite(value):
        raise StructuralError("nonfinite JSON value: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)

def read_regular(root, name, limit=MAX_BYTES):
    """Retain no-follow, regular-file, ancestor and before/after identity guards."""
    root = Path(root).absolute()
    require(root == root.resolve(strict=True), "source root/ancestor is an alias")
    relative = PurePosixPath(name)
    require(bool(relative.parts) and not relative.is_absolute() and str(relative) == name
            and all(part not in ("", ".", "..") for part in relative.parts),
            "noncanonical source path")
    require(type(limit) is int and 0 < limit <= MAX_BYTES, "invalid source byte budget")
    current = root
    for part in relative.parts[:-1]:
        current /= part
        require(stat.S_ISDIR(current.lstat().st_mode), "nonregular source ancestor: " + name)
    path = root / name
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= limit,
                "nonregular or oversized source: " + name)
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        after, visible = os.fstat(descriptor), path.lstat()
        identity = lambda v: (v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
        require(identity(before) == identity(after) == identity(visible)
                and len(raw) == before.st_size, "source changed during read: " + name)
        return raw
    finally:
        os.close(descriptor)

def read_executed_self(root):
    root = Path(root).absolute()
    require(Path(__file__).absolute() == root / SELF, "V4 reader executed from another path")
    return read_regular(root, SELF)

def validate_preserved_orchestration(baseline, current, working):
    require(set(baseline) == set(current) == set(working) == set(HISTORICAL_ORCHESTRATION),
            "preserved orchestration roster differs")
    for path, digest in HISTORICAL_ORCHESTRATION.items():
        require(type(working[path]) is bytes and working[path] == current[path] == baseline[path]
                and sha(working[path]) == digest, "preserved orchestration differs: " + path)

def declared_rows(contract):
    rows = {}
    groups = [contract["local_path_closure"]["files"], contract["project_files"],
              contract["audit_helpers"], contract["saved_v2_files"], [contract["upstream_snapshot"]]]
    for group in groups:
        for row in group:
            value = {key: row[key] for key in ("path", "bytes", "sha256")}
            require(type(value["bytes"]) is int and 0 < value["bytes"] <= MAX_BYTES,
                    "invalid preserved source row budget")
            require(value["path"] not in rows or rows[value["path"]] == value,
                    "conflicting preserved duplicate input")
            rows[value["path"]] = value
    require(len(rows) == 156, "preserved selected-input roster differs")
    return rows

def valid_identity(row):
    return (type(row) is dict and set(row) == {"git_blob", "mode", "bytes", "sha256"}
            and type(row["bytes"]) is int and 0 < row["bytes"] <= MAX_BYTES
            and row["mode"] in ("100644", "100755")
            and type(row["git_blob"]) is str and re.fullmatch("[0-9a-f]{40}", row["git_blob"])
            and type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", row["sha256"]))

def validate_profile(profile, historical):
    require(sha(canonical(historical)) == V2_CANONICAL_SHA256, "preserved historical contract differs")
    fields = {"schema", "status", "scope", "baseline_commit", "baseline_tree",
              "reviewed_input_observation", "historical_v2_contract", "baseline_inputs",
              "current_deltas", "historical_v2_refusal", "historical_v1_refusal",
              "historical_provider", "current_provider", "qualification",
              "preserved_current_v3", "dependency_update_candidate"}
    require(type(profile) is dict and set(profile) == fields, "V4 profile fields differ")
    require(profile["schema"] == PROFILE_SCHEMA and profile["status"] == "HOLD"
            and profile["scope"] == SCOPE, "V4 identity/scope differs")
    require((profile["baseline_commit"], profile["baseline_tree"]) == (BASE_COMMIT, BASE_TREE),
            "historical baseline changed")
    require(canonical(profile["qualification"]) == canonical(QUALIFICATION), "qualification widened")
    require(profile["historical_v2_contract"] == {"path": V2_CONTRACT, "bytes": 52806,
                                                 "sha256": V2_CONTRACT_SHA256},
            "historical V2 contract changed")
    require(canonical(profile["reviewed_input_observation"]) == canonical({
        "commit": "0238dcc20039f71b78c34eddfcbc848fd1cf6550",
        "tree": "533a79a6d11460dc97c4e8a734c7f5b806103deb",
        "is_runtime_tested_commit_claim": False}), "review lineage changed")
    require(profile["historical_provider"] == "RustCrypto/ml-dsa-0.1.1"
            and profile["current_provider"] == "RustCrypto/ml-dsa-0.1.3", "provider relabelled")
    require(profile["historical_v2_refusal"] ==
            "nonregular or oversized current source: trillionnium/Cargo.lock"
            and profile["historical_v1_refusal"] ==
            "input exceeds bound: formal/pon-nakamoto-v1/w1_v2_verifier/src/main.rs",
            "original refusal changed")
    require(canonical(profile["preserved_current_v3"]) == canonical(PRESERVED_CURRENT_V3),
            "preserved V3 ownership changed")
    require(canonical(profile["dependency_update_candidate"]) == canonical(DEPENDENCY_UPDATE_CANDIDATE),
            "dependency update provenance changed")
    rows = declared_rows(historical)
    require(type(profile["baseline_inputs"]) is dict and set(profile["baseline_inputs"]) == set(rows),
            "selected baseline input coverage differs")
    require(type(profile["current_deltas"]) is dict
            and set(profile["current_deltas"]) == DELTA_PATHS, "unreviewed delta set")
    local = {row["path"] for row in historical["local_path_closure"]["files"]}
    require(DELTA_PATHS <= local and DELTA_PATHS.isdisjoint(
        row["path"] for row in historical["project_files"]), "delta escaped local Cargo inputs")
    for path, row in rows.items():
        identity = profile["baseline_inputs"][path]
        require(valid_identity(identity) and identity["bytes"] == row["bytes"]
                and identity["sha256"] == row["sha256"], "baseline identity differs: " + path)
    for path, identity in profile["current_deltas"].items():
        require(valid_identity(identity) and identity != profile["baseline_inputs"][path]
                and identity["mode"] == profile["baseline_inputs"][path]["mode"],
                "invalid explicit current delta: " + path)
    return rows

PREVIOUS_PROFILE_CANONICAL_SHA256 = 'a7c4ea887bccf52871715e5267bcc02312e52ae46d6168909ceb42cff6ff0a50'

def validate_previous_v3(profile, previous):
    require(sha(canonical(previous)) == PREVIOUS_PROFILE_CANONICAL_SHA256,
            "preserved V3 profile changed")
    require(canonical(profile["baseline_inputs"]) == canonical(previous["baseline_inputs"]),
            "V3 baseline input map changed")
    require(set(profile["current_deltas"]) == set(previous["current_deltas"]) == DELTA_PATHS,
            "V3 four-Cargo delta roster changed")
    require(sorted(p for p in DELTA_PATHS if profile["current_deltas"][p] != previous["current_deltas"][p])
            == PRESERVED_CURRENT_V3["reviewed_delta_paths"], "unreviewed delta from V3")
    for field in previous:
        if field not in {"schema", "scope", "current_deltas"}:
            require(canonical(profile[field]) == canonical(previous[field]),
                    "unreviewed V3 profile field change: " + field)

def validate_execution_identity(actual_commit, actual_tree, expected_commit):
    require(type(expected_commit) is str and re.fullmatch("[0-9a-f]{40}", expected_commit),
            "exact expected current commit required")
    require(actual_commit == expected_commit and type(actual_tree) is str
            and re.fullmatch("[0-9a-f]{40}", actual_tree), "actual tested source identity differs")

def validate_actual_inputs(profile, baseline, current):
    require(set(baseline) == set(current) == set(profile["baseline_inputs"]), "actual input roster differs")
    require(canonical(baseline) == canonical(profile["baseline_inputs"]), "actual baseline map differs")
    expected = deepcopy(profile["baseline_inputs"])
    expected.update(profile["current_deltas"])
    require(canonical(current) == canonical(expected), "actual current map differs")
    require({path for path in current if current[path] != baseline[path]} == DELTA_PATHS,
            "actual current source contains an unreviewed fifth delta")

def validate_committed_local_inventory(contract, entries):
    """The complete committed tree, including paths omitted by sparse checkout."""
    closure = contract["local_path_closure"]
    expected = {row["path"] for row in closure["files"] if row["path"].endswith(".rs")}
    prefixes = tuple(root + "/" + kind + "/" for root in closure["crate_roots"]
                     for kind in ("src", "tests", "examples", "benches"))
    require(all(prefix[:-1] not in entries for prefix in prefixes),
            "committed source directory is a leaf")
    require(all(entry["kind"] == "blob" and entry["mode"] in ("100644", "100755")
                for path, entry in entries.items() if path.startswith(prefixes)),
            "nonregular committed entry under local source directory")
    actual = {path for path in entries if path.endswith(".rs") and path.startswith(prefixes)}
    require(actual == expected, "committed local Rust source inventory differs")
    require(all(entries[path]["kind"] == "blob" and entries[path]["mode"] in ("100644", "100755")
                for path in actual), "nonregular committed local Rust input")
    require(all(path not in entries for path in closure["absent_build_inputs"]),
            "new committed unreviewed build input")
    for path in closure["absent_build_inputs"]:
        require(all(parent.as_posix() not in entries for parent in PurePosixPath(path).parents
                    if parent.as_posix() != "."), "committed build-input ancestor is a leaf")

def derive_structural_view(historical, profile):
    validate_profile(profile, historical)
    view = deepcopy(historical)
    view["schema"] = VIEW_SCHEMA
    for row in view["local_path_closure"]["files"]:
        if row["path"] in profile["current_deltas"]:
            new = profile["current_deltas"][row["path"]]
            row.update(bytes=new["bytes"], sha256=new["sha256"])
    require(historical["schema"] == "TRNM-W1-QROM-IMPLEMENTATION-CONTRACT2",
            "historical contract namespace changed")
    return view

def validate_provider_observation(observed, provider, commit, tree):
    require(observed["schema"] == "trnm-pq-source-provider-candidate-result-v4"
            and observed["result"] == "PASS" and observed["status"] == "HOLD"
            and observed["source_commit"] == commit and observed["source_tree"] == tree
            and canonical(observed["qualification"]) == canonical(provider.QUALIFICATION),
            "fresh complete V4 inspector result/identity/scope differs")

def checked_module(root, path, digest, name):
    raw = read_regular(root, path)
    require(sha(raw) == digest, "preserved execution module changed: " + path)
    module = ModuleType(name)
    module.__file__ = str(root / path)
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module, raw

def inspect(root, expected_commit):
    root = Path(root).absolute()
    provider, provider_raw = checked_module(root, V4_PATH, V4_SHA256, "_qrom_v4_preserved_provider_v4")
    source = provider.GitSource(root, "HEAD")
    validate_execution_identity(source.commit, source.tree, expected_commit)
    self_raw = read_executed_self(root)
    require(source.read(SELF) == read_regular(root, SELF) == self_raw,
            "executed V4 reader differs from tested commit")
    require(source.read(V4_PATH) == provider_raw, "provider reader is not tested Git source")
    raw = read_regular(root, PROFILE)
    require(raw == source.read(PROFILE) and sha(raw) == PROFILE_SHA256, "unreviewed V4 profile")
    profile = strict_json(raw)
    baseline = provider.GitSource(root, BASE_COMMIT)
    require((baseline.commit, baseline.tree) == (BASE_COMMIT, BASE_TREE), "actual baseline tree differs")
    preserved = {p: read_regular(root, p) for p in HISTORICAL_ORCHESTRATION}
    validate_preserved_orchestration({p: baseline.read(p) for p in preserved},
                                    {p: source.read(p) for p in preserved}, preserved)
    old, old_raw = checked_module(root, V2_PATH, V2_SHA256, "_qrom_v4_preserved_v2")
    require(source.read(V2_PATH) == old_raw, "V2 reader is not tested Git source")
    audit, historical, historical_raw = old.load_current(root)
    require(historical_raw == source.read(V2_CONTRACT)
            and sha(historical_raw) == V2_CONTRACT_SHA256, "historical V2 contract changed")
    rows = validate_profile(profile, historical)
    previous_source = provider.GitSource(root, PRESERVED_CURRENT_V3["commit"])
    require(previous_source.tree == PRESERVED_CURRENT_V3["tree"], "V3 preservation baseline tree differs")
    previous_bytes = {}
    for path, digest in PRESERVED_CURRENT_V3["preserved_files"].items():
        value = read_regular(root, path)
        require(value == source.read(path) == previous_source.read(path) and sha(value) == digest,
                "preserved V3 current owner bytes changed: " + path)
        previous_bytes[path] = value
    previous_profile = strict_json(previous_bytes[PRESERVED_CURRENT_V3["profile"]])
    validate_previous_v3(profile, previous_profile)
    previous_reader, _ = checked_module(root, PRESERVED_CURRENT_V3["reader"],
        PRESERVED_CURRENT_V3["preserved_files"][PRESERVED_CURRENT_V3["reader"]], "_qrom_v4_preserved_v3")
    require(baseline.read(V2_CONTRACT) == historical_raw and baseline.read(V2_PATH) == old_raw,
            "historical contract/reader were not preserved from the fixed baseline")
    validate_committed_local_inventory(historical, baseline.entries)
    validate_committed_local_inventory(historical, source.entries)
    before = {}
    for path in rows:
        before[path] = source.read(path)
        require(read_regular(root, path) == before[path], "working input differs from committed input: " + path)
    validate_actual_inputs(profile, {p: baseline.identity(p) for p in rows},
                            {p: source.identity(p) for p in rows})
    try:
        previous_reader.validate_actual_inputs(previous_profile,
            {p: baseline.identity(p) for p in rows}, {p: source.identity(p) for p in rows})
    except previous_reader.StructuralError as error:
        require(str(error) == PRESERVED_CURRENT_V3["expected_source_map_refusal"],
                "unexpected preserved V3 source-map refusal")
    else:
        raise StructuralError("preserved V3 source map unexpectedly accepted the new lock")
    # A fresh real inspector invocation is mandatory; there is no supplied-result switch.
    observed = provider.inspect(root)
    validate_provider_observation(observed, provider, source.commit, source.tree)
    try:
        old.build_report(root)
    except old.AuditError as error:
        require(str(error) == profile["historical_v2_refusal"], "unexpected V2 refusal")
    else:
        raise StructuralError("historical V2 unexpectedly accepted current provider inputs")
    try:
        audit.build_report(root)
    except audit.AuditError as error:
        require(str(error) == profile["historical_v1_refusal"], "unexpected V1 refusal")
    else:
        raise StructuralError("historical V1 unexpectedly accepted current project inputs")
    frozen_contract_bytes = canonical(historical)
    view = derive_structural_view(historical, profile)
    local_before, graph_before = old.local_closure(root, view)
    mapped = old.map_current(audit, root, view, canonical(view))
    local_after, graph_after = old.local_closure(root, view)
    require(local_before == local_after and graph_before == graph_after,
            "V4 local closure changed during structural re-evaluation")
    require(canonical(historical) == frozen_contract_bytes, "historical contract object was changed")
    require(canonical(mapped["qualification"]) == canonical(audit.QUALIFICATION)
            and mapped["schema"] == "TRNM-W1-QROM-CURRENT-IMPLEMENTATION-AUDIT2"
            and mapped["result"] == "CURRENT_MAPPING_REPRODUCED_SECURITY_HOLD",
            "preserved pure mapping changed its qualification")
    # Remove the pure helper's legacy report identity; this is never V2 acceptance.
    components = {k: v for k, v in mapped.items()
                  if k not in {"schema", "result", "contract_sha256", "source_base_commit"}}
    for path, value in before.items():
        require(read_regular(root, path) == value == source.read(path), "source changed after mapping: " + path)
    for path, value in ((PROFILE, raw), (V2_CONTRACT, historical_raw), (V2_PATH, old_raw),
                        (V4_PATH, provider_raw), (SELF, self_raw)):
        require(read_regular(root, path) == value == source.read(path), "orchestration changed: " + path)
    validate_preserved_orchestration({p: baseline.read(p) for p in preserved},
                                    {p: source.read(p) for p in preserved},
                                    {p: read_regular(root, p) for p in preserved})
    require({p: read_regular(root, p) for p in preserved} == preserved,
            "historical orchestration changed during V4 execution")
    for path, value in previous_bytes.items():
        require(read_regular(root, path) == source.read(path) == previous_source.read(path) == value,
                "preserved V3 source changed during observation: " + path)
    previous_source.unchanged_head()
    source.unchanged_head()
    baseline.unchanged_head()
    return {
        "schema": SCHEMA, "result": "CURRENT_PROVIDER_STRUCTURAL_REEVALUATION", "status": "HOLD",
        "scope": SCOPE, "source_commit": source.commit, "source_tree": source.tree,
        "trigger_commit_or_merge_identity_inferred": False,
        "profile_sha256": sha(raw), "constructed_view_sha256": sha(canonical(view)),
        "preserved_v3_source_map": {"result": "INPUT_REJECTED",
            "reason": PRESERVED_CURRENT_V3["expected_source_map_refusal"],
            "old_profile_modified": False, "old_execution_qualification_transferred": False},
        "dependency_update_candidate": dict(DEPENDENCY_UPDATE_CANDIDATE),
        "historical_v2": {"contract_sha256": V2_CONTRACT_SHA256, "result": "INPUT_REJECTED",
                          "reason": profile["historical_v2_refusal"], "accepted_current_source": False},
        "historical_v1": {"result": "INPUT_REJECTED", "reason": profile["historical_v1_refusal"]},
        "fixed_baseline_commit": baseline.commit, "fixed_baseline_tree": baseline.tree,
        "selected_unique_inputs": len(rows), "unchanged_baseline_input_count": len(rows) - len(DELTA_PATHS),
        "explicit_current_delta_paths": sorted(DELTA_PATHS),
        "preserved_historical_orchestration": {p: source.identity(p) for p in preserved},
        "local_closure": {"input_count": len(local_before), "path_edges": graph_before,
                          "before_after_equal": True, "committed_rust_inventory_checked": True,
                          "committed_absent_build_inputs_checked": True,
                          "external_path_module_closure_proved": False},
        "pure_mapping_execution": "unchanged V2 functions with explicit V4 structural input view",
        "component_observations": components, "provider_v4_observation": observed,
        "whole_worktree_source_certified": False, "native_program_executed": False,
        "fresh_cryptographic_verification": False, "historical_positive_test_replay_established": False,
        "qualification": dict(QUALIFICATION),
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--expected-commit", required=True)
    args = parser.parse_args()
    try:
        report = inspect(args.root, args.expected_commit)
    except Exception as error:
        print(json.dumps({"schema": SCHEMA, "result": "REFUSE", "status": "HOLD",
                          "reason": str(error), "error_type": type(error).__name__,
                          "qualification": QUALIFICATION}, sort_keys=True), file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
