#!/usr/bin/env python3
"""Independent bounded metadata review, not a cryptographic qualification.

Review v3 explicitly records the separately owned audit report; v2 original failed
whole-diff bookkeeping receipt is retained.
Review v2 adds the separately discovered 46/23 maps and STARK route guard.
Compare the root candidate against the original 34890752 checkpoint.  This
does not edit the repository or regenerate its pins.  It verifies only the
explicit source-map repair and its immediate current-corpus dependants.
"""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
import subprocess


BASE = "34890752f3a6ca87af7b3f571e6143dec72ff093"
CELL = "trillionnium/crates/trnm-data-availability/src/cell.rs"
LIB = "trillionnium/crates/trnm-pon-node/src/lib.rs"
LIFETIME = "config/pon/pq128-source-correspondence-current-v2.json"
LIFE_READER = "scripts/ci/pq_lifetime_current_v2.py"
COMPOSITION = "config/pon/pq128-lifetime-composition-current-v3.json"
COMPOSITION_READER = "scripts/ci/pq_lifetime_composition.py"
HASH_USE = "config/pon/hash-use-contract-v1.json"
HASH_READER = "scripts/ci/hash_use_contract.py"
CORPUS = "config/pon/pq-corpus-current-source-v2.json"
CORPUS_READER = "scripts/ci/pq_corpus_current_v2.py"
PLAN = "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
ROOT_MAP = "config/pon/pq-root-dependency-register-v3.json"
ROOT_READER = "scripts/ci/pq_root_dependency_register.py"
JOINT_MAP = "config/pon/joint-consensus-qualification-v1.json"
JOINT_READER = "formal/pon-nakamoto-v1/joint_consensus_qualification.py"
ROUTE_READER = "scripts/w1_stark_route_audit.py"
ROUTE_REGISTRY = "config/pon/w1-stark-route-registry-v1.json"
PROFILE_WORKFLOW = ".github/workflows/chain-hepta-closure-candidate.yml"
PROFILE_TEST = "scripts/ci/test_pq_proof_profile_binding.py"
OLD_DESCRIPTOR = "ec0905baff7184b9a4a5d2a2359e04af8ee8feaea28707988a7e89fcacadaff1"
NEW_DESCRIPTOR = "c3074df02745de28e77204572bd853d20cfe154eddc12d395fcd577b0193699c"
ROOT_TEST = "scripts/ci/test_pq_root_dependency_register.py"
OLD_ROOT_SNAPSHOT = "ec3e249662ee9ad8492b37e327f9d95c11cc2d798003847686a619f9b62ff8d7"
NEW_ROOT_SNAPSHOT = "59c66e42d409ed49d4cab914835325354ab87ef669ce333ed5f0eb85e71278a2"
GRADE_ENTRY = "trillionnium/crates/trnm-pon-node/examples/hepta_head_grade.rs"
GRADE_SUPPORT = "trillionnium/crates/trnm-pon-node/examples/support/hepta_head_grading.rs"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def changes(old, new, path=()):
    if type(old) is not type(new):
        return [path]
    if isinstance(old, dict):
        if set(old) != set(new):
            return [path + ("<key-set>",)]
        return [item for key in old for item in changes(old[key], new[key], path + (key,))]
    if isinstance(old, list):
        if len(old) != len(new):
            return [path + ("<length>",)]
        return [item for i in range(len(old)) for item in changes(old[i], new[i], path + (i,))]
    return [] if old == new else [path]


def ast_except_constants(raw, allowed):
    tree = ast.parse(raw.decode("utf-8"))
    extracted = {}
    for selector in allowed:
        name, *keys = selector
        candidates = [node for node in tree.body
                      if isinstance(node, ast.Assign) and len(node.targets) == 1
                      and isinstance(node.targets[0], ast.Name)
                      and node.targets[0].id == name]
        if len(candidates) != 1:
            raise ValueError("missing/duplicate reviewed assignment: " + name)
        owner, attribute = candidates[0], "value"
        value = owner.value
        for key in keys:
            if not isinstance(value, ast.Dict):
                raise ValueError("reviewed selector does not traverse a dict")
            indices = [i for i, node in enumerate(value.keys)
                       if isinstance(node, ast.Constant) and node.value == key]
            if len(indices) != 1:
                raise ValueError("missing/duplicate reviewed dict key")
            owner, attribute = value, indices[0]
            value = owner.values[attribute]
        extracted[tuple(selector)] = ast.literal_eval(value)
        placeholder = ast.Constant("<reviewed-source-identity-placeholder>")
        if isinstance(attribute, int):
            owner.values[attribute] = placeholder
        else:
            setattr(owner, attribute, placeholder)
    return ast.dump(tree, include_attributes=False), extracted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    checks = []
    identities = {}
    head_before = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()

    def check(name, condition, details=None):
        checks.append({"name": name, "passed": bool(condition), "details": details})

    def old(path):
        return subprocess.check_output(["git", "show", BASE + ":" + path], cwd=root)

    def now(path):
        local = root / path
        if local.exists():
            raw = local.read_bytes()
            mode = "present-worktree-file"
        else:
            tracked = subprocess.check_output(["git", "ls-files", "-v", "--", path], cwd=root, text=True)
            status = subprocess.check_output(["git", "status", "--porcelain", "--", path], cwd=root, text=True)
            if tracked != "S " + path + "\n" or status:
                raise ValueError("missing path is not an unchanged sparse omission: " + path)
            raw = subprocess.check_output(["git", "show", head_before + ":" + path], cwd=root)
            mode = "HEAD-object-for-unchanged-sparse-omission-not-live-file-inspection"
        row = {"bytes": len(raw), "sha256": sha(raw), "git_blob": blob(raw), "read_mode": mode}
        if path in identities and identities[path] != row:
            raise ValueError("source changed during independent review: " + path)
        identities[path] = row
        return raw

    def compare_json(path, allowed):
        before, after = json.loads(old(path)), json.loads(now(path))
        observed = set(changes(before, after))
        check(path + " only reviewed fields changed", observed == set(allowed),
              {"observed": [list(p) for p in sorted(observed)],
               "expected": [list(p) for p in sorted(allowed)]})
        return before, after

    _, life = compare_json(LIFETIME, {
        ("current_source_files_sha256", CELL), ("current_source_snapshot_sha256",),
    })
    before_comp, comp = compare_json(COMPOSITION, {
        ("current_lifetime_correspondence", "sha256"),
        ("current_lifetime_correspondence", "source_snapshot_sha256"),
        ("input_manifests", "root", "sha256"),
    })
    _, use = compare_json(HASH_USE, {
        ("source_files", CELL, "bytes"), ("source_files", CELL, "sha256"),
        ("source_files", LIB, "bytes"), ("source_files", LIB, "sha256"),
    })
    _, root_map = compare_json(ROOT_MAP, {("source_files_sha256", LIB)})
    _, joint_map = compare_json(JOINT_MAP, {("source_sha256", LIB)})
    constants = {}
    for path, allowed in (
        (LIFE_READER, {("EXPECTED_MAP_SHA256",), ("EXPECTED_CURRENT_FILES_SHA256",)}),
        (COMPOSITION_READER, {("CURRENT_CORRESPONDENCE", "sha256"),
                              ("CURRENT_CORRESPONDENCE", "source_snapshot_sha256"),
                              ("INPUTS", "root", "sha256")}),
        (HASH_READER, {("REVIEWED_SOURCE_MAP_SHA256",)}),
        (ROOT_READER, {("REVIEWED_SOURCE_SNAPSHOT_SHA256",)}),
        (JOINT_READER, {("REVIEWED_SOURCE_MAP_SHA256",)}),
        (ROUTE_READER, {("FROZEN_SOURCE_SET_SHA256",)}),
        (CORPUS_READER, {("EXPECTED_MAP_SHA256",), ("EXPECTED_CURRENT_BLOBS_SHA256",)}),
    ):
        before_ast, _ = ast_except_constants(old(path), allowed)
        after_ast, extracted = ast_except_constants(now(path), allowed)
        check(path + " executable AST unchanged except identity constants", before_ast == after_ast)
        constants[path] = extracted

    source_rows = []
    for path, expected in life["current_source_files_sha256"].items():
        raw = now(path)
        source_rows.append({"path": path, "matches": sha(raw) == expected,
                            "unchanged_since_3489": raw == old(path)})
    check("all 21 lifetime declared source bytes match and are unchanged since 3489",
          len(source_rows) == 21 and all(r["matches"] and r["unchanged_since_3489"] for r in source_rows),
          source_rows)
    snapshot = sha(canonical(life["current_source_files_sha256"]))
    check("lifetime map and independent snapshot identities match",
          snapshot == life["current_source_snapshot_sha256"]
          == constants[LIFE_READER][("EXPECTED_CURRENT_FILES_SHA256",)]
          and sha(now(LIFETIME)) == constants[LIFE_READER][("EXPECTED_MAP_SHA256",)])
    correspondence = {"path": LIFETIME, "sha256": sha(now(LIFETIME)),
                      "source_snapshot_sha256": snapshot}
    check("composition forwards only current correspondence identities",
          comp["current_lifetime_correspondence"] == correspondence
          and correspondence["sha256"] == constants[COMPOSITION_READER][("CURRENT_CORRESPONDENCE", "sha256")]
          and correspondence["source_snapshot_sha256"] == constants[COMPOSITION_READER][("CURRENT_CORRESPONDENCE", "source_snapshot_sha256")])

    hash_rows = []
    for path, expected in use["source_files"].items():
        raw = now(path)
        hash_rows.append({"path": path,
                          "matches": {"bytes": len(raw), "sha256": sha(raw)} == expected,
                          "unchanged_since_3489": raw == old(path)})
    check("all 31 hash-use source bytes match and are unchanged since 3489",
          len(hash_rows) == 31 and all(r["matches"] and r["unchanged_since_3489"] for r in hash_rows),
          hash_rows)
    check("hash-use current map literal matches reviewed 31-source map",
          sha(canonical(use["source_files"])) == constants[HASH_READER][("REVIEWED_SOURCE_MAP_SHA256",)])
    check("original 19-use semantic digest remains unchanged",
          sha(canonical({k: v for k, v in use.items() if k != "source_files"}))
          == "29189f8e96a255472577479d46204b2b403a1f8e27806da6aa616e417ced0b5b")

    for name, mapping, field, count, source_reader, constant in (
        ("root dependency", root_map, "source_files_sha256", 46, ROOT_READER, "REVIEWED_SOURCE_SNAPSHOT_SHA256"),
        ("joint consensus", joint_map, "source_sha256", 23, JOINT_READER, "REVIEWED_SOURCE_MAP_SHA256"),
    ):
        rows = []
        for path, expected in mapping[field].items():
            raw = now(path)
            rows.append({"path": path, "matches": sha(raw) == expected,
                         "unchanged_since_3489": raw == old(path)})
        check(name + " declared sources match and are unchanged since 3489",
              len(rows) == count and all(r["matches"] and r["unchanged_since_3489"] for r in rows), rows)
        digest_input = ({"review_base_revision": mapping["review_base_revision"],
                         "source_files_sha256": mapping[field]}
                        if source_reader == ROOT_READER else mapping[field])
        check(name + " independent source aggregate literal matches",
              sha(canonical(digest_input)) == constants[source_reader][(constant,)])
    check("composition forwards exact repaired root register raw identity",
          sha(now(ROOT_MAP)) == comp["input_manifests"]["root"]["sha256"]
          == constants[COMPOSITION_READER][("INPUTS", "root", "sha256")])
    route_raw = now(ROUTE_REGISTRY)
    route = json.loads(route_raw)
    check("route registry unchanged since 3489; semantic/source changes not permitted here", route_raw == old(ROUTE_REGISTRY))
    check("route guard matches exact 18-source current registry mapping",
          len(route["source_inputs"]) == 18
          and sha(canonical(route["source_inputs"])) == constants[ROUTE_READER][("FROZEN_SOURCE_SET_SHA256",)])
    check("route source mapping continuation retains reviewed expected digest",
          constants[ROUTE_READER][("FROZEN_SOURCE_SET_SHA256",)]
          == "90508b040b4c2d3650d657a9eb32a46556edb498b6d16c562f48720411a8cff0")

    workflow_old, workflow_new = old(PROFILE_WORKFLOW), now(PROFILE_WORKFLOW)
    check("candidate workflow only one exact descriptor flag literal changes",
          workflow_old.count(OLD_DESCRIPTOR.encode()) == 1
          and workflow_new == workflow_old.replace(OLD_DESCRIPTOR.encode(), NEW_DESCRIPTOR.encode()))
    test_old_ast = ast.parse(old(PROFILE_TEST).decode())
    test_new_ast = ast.parse(now(PROFILE_TEST).decode())
    methods = [node for node in ast.walk(test_new_ast)
               if isinstance(node, ast.FunctionDef)
               and node.name == "test_wrong_candidate_profile_descriptor_is_refused"]
    if len(methods) != 1:
        raise ValueError("missing/duplicate original wrong-candidate control method")
    loops = [node for node in ast.walk(methods[0])
             if isinstance(node, ast.For) and isinstance(node.target, ast.Name)
             and node.target.id == "digest" and isinstance(node.iter, ast.Tuple)]
    if len(loops) != 1:
        raise ValueError("wrong-candidate control is not the reviewed original tuple loop")
    extra = [node for node in loops[0].iter.elts
             if isinstance(node, ast.Constant) and node.value == OLD_DESCRIPTOR]
    check("old descriptor added exactly once to original negative tuple", len(extra) == 1)
    loops[0].iter.elts = [node for node in loops[0].iter.elts if node not in extra]
    new_positives = [node for node in ast.walk(test_new_ast)
                     if isinstance(node, ast.Constant) and node.value == NEW_DESCRIPTOR]
    check("one exact positive descriptor literal updated", len(new_positives) == 1)
    for node in new_positives:
        node.value = OLD_DESCRIPTOR
    check("proof profile test AST unchanged beyond positive pin and added old-pin rejection",
          ast.dump(test_old_ast, include_attributes=False)
          == ast.dump(test_new_ast, include_attributes=False))
    old_test_count = sum(isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
                         for node in ast.walk(test_old_ast))
    new_test_count = sum(isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
                         for node in ast.walk(test_new_ast))
    check("all original 39 profile control methods retained", old_test_count == new_test_count == 39)
    root_test_old, root_test_new = old(ROOT_TEST), now(ROOT_TEST)
    check("root dependency test only exact one positive snapshot literal changes",
          root_test_old.count(OLD_ROOT_SNAPSHOT.encode()) == 1
          and root_test_new == root_test_old.replace(OLD_ROOT_SNAPSHOT.encode(), NEW_ROOT_SNAPSHOT.encode()))

    plan_before, plan_after = old(PLAN), now(PLAN)
    check("sole development plan is append-only", plan_after.startswith(plan_before) and len(plan_after) > len(plan_before))
    corpus_before, corpus_after = json.loads(old(CORPUS)), json.loads(now(CORPUS))
    changed_paths = {LIFETIME, LIFE_READER, COMPOSITION, COMPOSITION_READER,
                     HASH_USE, HASH_READER, ROOT_MAP, ROOT_READER,
                     JOINT_MAP, JOINT_READER, ROUTE_READER, PLAN,
                     PROFILE_WORKFLOW, PROFILE_TEST, ROOT_TEST}
    expected_changes = {("current_git_blob_map_sha256",)}
    for path in sorted(changed_paths):
        sections = [section for section in ("replacements", "additions")
                    if path in corpus_before[section]]
        check("corpus retains reviewed row ownership: " + path, len(sections) == 1)
        if len(sections) != 1:
            continue
        section = sections[0]
        expected_changes.update({(section, path, "current_git_blob"),
                                 (section, path, "current_sha256")})
        row = corpus_after[section][path]
        raw = now(path)
        check("corpus current row matches exact bytes: " + path,
              row["current_sha256"] == sha(raw) and row["current_git_blob"] == blob(raw))
    actual_changes = set(changes(corpus_before, corpus_after))
    check("corpus changes only the fifteen reviewed rows and derived snapshot",
          actual_changes == expected_changes,
          {"observed": [list(p) for p in sorted(actual_changes)]})
    frozen_path = "config/pon/pq-cross-branch-corpus-v1.json"
    frozen_raw = now(frozen_path)
    check("frozen cross-branch corpus unchanged", frozen_raw == old(frozen_path))
    current = copy.deepcopy(json.loads(frozen_raw)["pinned_blobs"])
    for section in ("replacements", "additions"):
        current.update({path: row["current_git_blob"] for path, row in corpus_after[section].items()})
    check("corpus aggregate identities recompute exactly",
          sha(canonical(current)) == corpus_after["current_git_blob_map_sha256"]
          == constants[CORPUS_READER][("EXPECTED_CURRENT_BLOBS_SHA256",)]
          and sha(now(CORPUS)) == constants[CORPUS_READER][("EXPECTED_MAP_SHA256",)])
    check("two example warning repairs stay outside the selected PQ corpus",
          GRADE_ENTRY not in current and GRADE_SUPPORT not in current)
    entry_before, entry_after = old(GRADE_ENTRY), now(GRADE_ENTRY)
    old_declaration = b"mod hepta_head_grading;\n"
    check("grade entry only makes the original shared example module public",
          entry_before.count(old_declaration) == 1
          and entry_after == entry_before.replace(old_declaration, b"pub mod hepta_head_grading;\n"))
    support_before, support_after = old(GRADE_SUPPORT), now(GRADE_SUPPORT)
    reason = 'Only the retained target calls this helper; the standalone grading and process examples share the module.'
    first = ('#[allow(\n    dead_code,\n    reason = "' + reason + '"\n)]\n').encode()
    second = ('    #[allow(\n        dead_code,\n        reason = "' + reason + '"\n    )]\n').encode()
    first_target = b"pub(crate) fn validate_retained_labels("
    second_target = b"    pub(crate) fn retained_counts(self) -> RetainedGradeCounts {"
    support_expected = support_before.replace(first_target, first + first_target).replace(second_target, second + second_target)
    check("support only adds two function-scoped original dead-code exceptions",
          support_before.count(first_target) == support_before.count(second_target) == 1
          and support_after == support_expected)
    for path in (
        "config/pon/pq128-lifetime-budget-v1.json",
        "config/pon/pq128-source-lock-v1.json",
        "config/pon/pq128-lifetime-composition-v2.json",
        "scripts/ci/pq_lifetime_budget.py", "scripts/ci/pq_source_reader.py",
        "scripts/ci/pq_proof_profile_binding.py",
        "config/pon/pq-proof-profile-binding-v1.json",
        "config/pon/w1-qrom-implementation-current-v2.json",
        "config/pon/w1-upstream-security-v1.json",
    ):
        check("frozen/current reader support input unchanged: " + path, now(path) == old(path))

    for path in tuple(identities):
        now(path)
    check("all retained source/metadata identities unchanged during reread", True)
    head_after = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    check("HEAD stable during review", head_before == head_after)
    production_delta = set(subprocess.check_output(
        ["git", "diff", "--name-only", BASE, "--"], cwd=root, text=True).splitlines())
    production_delta = {path for path in production_delta if not path.startswith("evidence/")}
    audit_report_path = "docs/audit/20261207-06bb-system-audit/REPORT.zh-CN.md"
    now(audit_report_path)
    check("separately owned audit report stays outside PQ corpus; content not qualified here",
          audit_report_path not in current)
    check("only seventeen PQ/plan and two reviewed Rust files plus the named separate report changed outside evidence",
          production_delta == changed_paths | {CORPUS, CORPUS_READER, GRADE_ENTRY, GRADE_SUPPORT, audit_report_path},
          sorted(production_delta))
    output = {
        "schema": "independent-current-pin-delta-review-v3", "base_commit": BASE,
        "candidate_head_observed": head_before,
        "candidate_worktree_is_not_claimed_as_frozen_commit": True,
        "scope": "explicit metadata/source-identity propagation only; no test, runtime, deployment, theorem or full-callgraph qualification",
        "passed": all(row["passed"] for row in checks), "checks": checks,
        "observed_files": identities,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(output, indent=2, ensure_ascii=False) + "\n").encode()
    args.out.write_bytes(raw)
    print(json.dumps({"passed": output["passed"], "checks": len(checks),
                      "failed_checks": [r["name"] for r in checks if not r["passed"]],
                      "receipt_sha256": sha(raw), "receipt_path": str(args.out)}))
    return 0 if output["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
