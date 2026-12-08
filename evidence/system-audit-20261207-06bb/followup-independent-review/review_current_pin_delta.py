#!/usr/bin/env python3
"""Independent bounded metadata review, not a cryptographic qualification.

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
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in allowed):
            name = node.targets[0].id
            if name in extracted:
                raise ValueError("duplicate constant: " + name)
            extracted[name] = ast.literal_eval(node.value)
            node.value = ast.Constant("<reviewed-source-identity-placeholder>")
    if set(extracted) != set(allowed):
        raise ValueError("missing reviewed constants")
    return ast.dump(tree, include_attributes=False), extracted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    checks = []
    identities = {}

    def check(name, condition, details=None):
        checks.append({"name": name, "passed": bool(condition), "details": details})

    def old(path):
        return subprocess.check_output(["git", "show", BASE + ":" + path], cwd=root)

    def now(path):
        raw = (root / path).read_bytes()
        identities[path] = {"bytes": len(raw), "sha256": sha(raw), "git_blob": blob(raw)}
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
    })
    _, use = compare_json(HASH_USE, {
        ("source_files", CELL, "bytes"), ("source_files", CELL, "sha256"),
        ("source_files", LIB, "bytes"), ("source_files", LIB, "sha256"),
    })
    constants = {}
    for path, allowed in (
        (LIFE_READER, {"EXPECTED_MAP_SHA256", "EXPECTED_CURRENT_FILES_SHA256"}),
        (COMPOSITION_READER, {"CURRENT_CORRESPONDENCE"}),
        (HASH_READER, {"REVIEWED_SOURCE_MAP_SHA256"}),
        (CORPUS_READER, {"EXPECTED_MAP_SHA256", "EXPECTED_CURRENT_BLOBS_SHA256"}),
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
          == constants[LIFE_READER]["EXPECTED_CURRENT_FILES_SHA256"]
          and sha(now(LIFETIME)) == constants[LIFE_READER]["EXPECTED_MAP_SHA256"])
    correspondence = {"path": LIFETIME, "sha256": sha(now(LIFETIME)),
                      "source_snapshot_sha256": snapshot}
    check("composition forwards only current correspondence identities",
          comp["current_lifetime_correspondence"] == correspondence
          == constants[COMPOSITION_READER]["CURRENT_CORRESPONDENCE"])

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
          sha(canonical(use["source_files"])) == constants[HASH_READER]["REVIEWED_SOURCE_MAP_SHA256"])
    check("original 19-use semantic digest remains unchanged",
          sha(canonical({k: v for k, v in use.items() if k != "source_files"}))
          == "29189f8e96a255472577479d46204b2b403a1f8e27806da6aa616e417ced0b5b")

    plan_before, plan_after = old(PLAN), now(PLAN)
    check("sole development plan is append-only", plan_after.startswith(plan_before) and len(plan_after) > len(plan_before))
    corpus_before, corpus_after = json.loads(old(CORPUS)), json.loads(now(CORPUS))
    changed_paths = {LIFETIME, LIFE_READER, COMPOSITION, COMPOSITION_READER,
                     HASH_USE, HASH_READER, PLAN}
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
    check("corpus changes only the seven reviewed rows and derived snapshot",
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
          == constants[CORPUS_READER]["EXPECTED_CURRENT_BLOBS_SHA256"]
          and sha(now(CORPUS)) == constants[CORPUS_READER]["EXPECTED_MAP_SHA256"])
    for path in (
        "config/pon/pq128-lifetime-budget-v1.json",
        "config/pon/pq128-source-lock-v1.json",
        "config/pon/pq128-lifetime-composition-v2.json",
        "scripts/ci/pq_lifetime_budget.py", "scripts/ci/pq_source_reader.py",
    ):
        check("frozen/current reader support input unchanged: " + path, now(path) == old(path))

    output = {
        "schema": "independent-current-pin-delta-review-v1", "base_commit": BASE,
        "candidate_head_observed": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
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
