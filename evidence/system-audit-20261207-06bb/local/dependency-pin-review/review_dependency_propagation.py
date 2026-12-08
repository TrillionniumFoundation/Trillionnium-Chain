#!/usr/bin/env python3
"""Read-only independent verification of the 14-file current-pin propagation."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import tomllib

ROOT = Path("/workspace/scratch/06bb2df7942e/chain-audit")
OUT = Path(__file__).resolve().parent
BASE = "a1ec973d8be0927f2ad3ee877074f67cc8e27770"
LOCAL = ROOT / "evidence/system-audit-20261207-06bb/local"
OLD_LOCK = "a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e"
NEW_LOCK = "ec9579d6471ee53e9494423c36fdc51baed76f3563e1c6727ba2bfd876e177da"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def old(path):
    return subprocess.check_output(["git", "show", BASE + ":" + path], cwd=ROOT)


def unique(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, key
        result[key] = value
    return result


def load(raw):
    return json.loads(raw, object_pairs_hook=unique)


def delta(a, b, path=()):
    if type(a) is dict and type(b) is dict:
        rows = []
        for key in sorted(set(a) | set(b)):
            if key not in a:
                rows.append((path + (key,), {"absent": True}, b[key]))
            elif key not in b:
                rows.append((path + (key,), a[key], {"absent": True}))
            else:
                rows.extend(delta(a[key], b[key], path + (key,)))
        return rows
    if type(a) is list and type(b) is list and len(a) == len(b):
        return [row for index, (x, y) in enumerate(zip(a, b))
                for row in delta(x, y, path + (index,))]
    return [] if type(a) is type(b) and a == b else [(path, a, b)]


def main():
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                   text=True).strip() == BASE
    receipt_path = LOCAL / "dependency-pin-propagation.json"
    receipt_raw = receipt_path.read_bytes()
    receipt = load(receipt_raw)
    records = {entry["path"]: entry for entry in receipt["files"]}
    assert len(records) == len(receipt["files"]) == 14
    qrom = "config/pon/w1-qrom-implementation-current-v2.json"
    lifetime = "config/pon/w1-lifetime-current-source-v2.json"
    register = "config/pon/pq-root-dependency-register-v3.json"
    binding = "config/pon/pq-proof-profile-binding-v1.json"
    current = {path: (ROOT / path).read_bytes() for path in records}
    before = {path: old(path) for path in records}
    qindex = next(i for i, row in enumerate(load(before[qrom])["local_path_closure"]["files"])
                  if row["path"] == "trillionnium/Cargo.lock")
    lindex = next(i for i, row in enumerate(load(before[lifetime])["sources"])
                  if row["path"] == "trillionnium/Cargo.lock")
    route = "config/pon/w1-stark-route-registry-v1.json"
    rindex = next(i for i, row in enumerate(load(before[route])["source_inputs"])
                  if row["path"] == qrom)
    allowed = {
        "config/pon/hash-use-contract-v1.json": {("source_files", binding, "sha256"): sha(current[binding])},
        "config/pon/joint-consensus-qualification-v1.json": {("source_sha256", "trillionnium/Cargo.lock"): NEW_LOCK},
        binding: {("mapping_contract", "sha256"): sha(current[qrom]),
                  ("mapping_contract", "bytes"): len(current[qrom])},
        register: {("source_files_sha256", "trillionnium/Cargo.lock"): NEW_LOCK},
        "config/pon/pq128-lifetime-composition-current-v3.json": {("input_manifests", "root", "sha256"): sha(current[register])},
        lifetime: {("sources", lindex, "current_sha256"): NEW_LOCK},
        qrom: {("local_path_closure", "files", qindex, "sha256"): NEW_LOCK,
               ("reviewed_changes", "serde_json_security_20261207"): None},
        route: {("source_inputs", rindex, "sha256"): sha(current[qrom]),
                ("source_inputs", rindex, "bytes"): len(current[qrom])},
        "config/pon/w1-upstream-security-v1.json": {
            ("mapping_contract", "sha256"): sha(current[qrom]),
            ("mapping_contract", "bytes"): len(current[qrom])},
    }
    code_pairs = {
        "scripts/ci/pq_lifetime_composition.py": [(sha(before[register]), sha(current[register]))],
        "scripts/ci/test_pq_proof_profile_binding.py": [
            ("'bytes': " + str(len(before[qrom])) + ",", "'bytes': " + str(len(current[qrom])) + ","),
            (sha(before[qrom]), sha(current[qrom]))],
        "scripts/ci/test_w1_lifetime_current_observation.py": [(OLD_LOCK, NEW_LOCK)],
        "scripts/w1_lifetime_current_observation.py": [(sha(before[lifetime]), sha(current[lifetime]))],
        "scripts/w1_qrom_current_implementation_audit.py": [(sha(before[qrom]), sha(current[qrom]))],
    }
    assert set(records) == set(allowed) | set(code_pairs)
    results = []
    for path, entry in records.items():
        assert sha(before[path]) == entry["old_sha256"] and len(before[path]) == entry["old_bytes"]
        assert sha(current[path]) == entry["new_sha256"] and len(current[path]) == entry["new_bytes"]
        if path in allowed:
            a, b = load(before[path]), load(current[path])
            assert (json.dumps(b, indent=2) + "\n").encode() == current[path]
            changes = delta(a, b)
            assert {row[0] for row in changes} == set(allowed[path]), path
            for key, previous, value in changes:
                if path == qrom and key == ("reviewed_changes", "serde_json_security_20261207"):
                    assert previous == {"absent": True} and isinstance(value, str)
                    assert "require their separate evidence" in value and "no execution attestation" in value
                else:
                    assert value == allowed[path][key], (path, key)
            recorded = [(tuple(row["json_path"]), row["old"], row["new"]) for row in entry["changes"]]
            assert changes == recorded
            count = len(changes)
            claim = "exact allowed JSON leaves only; all other values including nulls unchanged"
        else:
            pairs = code_pairs[path]
            reverted = current[path].decode()
            for previous, value in reversed(pairs):
                assert reverted.count(value) == 1
                reverted = reverted.replace(value, previous, 1)
            assert reverted.encode() == before[path]
            assert ast.dump(ast.parse(reverted)) == ast.dump(ast.parse(before[path].decode()))
            assert entry["changes"] == [{"old_literal": a, "new_literal": b} for a, b in pairs]
            count = len(pairs)
            claim = "only exact identity/size literals differ; restored text and AST equal baseline"
        results.append({"path": path, "changes": count, "sha256": sha(current[path]), "check": claim})
    lock_checks = []
    for path in ("trillionnium/Cargo.lock", "tests/fuzz/Cargo.lock"):
        a, b = tomllib.loads(old(path).decode()), tomllib.loads((ROOT / path).read_text())
        assert len(a["package"]) == len(b["package"])
        changed = [(x, y) for x, y in zip(a["package"], b["package"]) if x != y]
        assert len(changed) == 1
        x, y = changed[0]
        assert x["name"] == y["name"] == "serde_json"
        assert x["version"] == "1.0.149" and y["version"] == "1.0.157"
        assert {k: v for k, v in x.items() if k not in ("version", "checksum")} == {
            k: v for k, v in y.items() if k not in ("version", "checksum")}
        restored = dict(b); restored["package"] = a["package"]
        assert restored == a
        lock_checks.append({"path": path, "package_count": len(a["package"]),
                            "only_changed_package": "serde_json", "dependency_edges_unchanged": True,
                            "sha256": sha((ROOT / path).read_bytes())})
    manifest = "tests/fuzz/Cargo.toml"
    assert (ROOT / manifest).read_bytes().replace(b'serde_json = "=1.0.157"', b'serde_json = "=1.0.149"') == old(manifest)
    assert sha((ROOT / "trillionnium/Cargo.lock").read_bytes()) == NEW_LOCK
    corpus = "config/pon/pq-corpus-current-source-v2.json"
    frozen = load(old(corpus))["frozen_inputs_sha256"]
    assert not set(frozen) & set(records)
    for path, digest in frozen.items():
        assert sha((ROOT / path).read_bytes()) == digest == sha(old(path)), path
    for path in records:
        assert (ROOT / path).read_bytes() == current[path], "concurrent source drift: " + path
    result = {
        "schema": "trnm-independent-dependency-pin-propagation-review-v1",
        "reviewer": "weight_storage", "baseline": BASE,
        "propagation_receipt_sha256": sha(receipt_raw),
        "propagation_script_sha256": sha((LOCAL / "refresh_dependency_pins.py").read_bytes()),
        "status": "PASS_BOUNDED_READ_ONLY_REVIEW", "files": results,
        "json_files": len(allowed), "python_files": len(code_pairs),
        "json_leaf_changes": sum(x["changes"] for x in results if x["path"] in allowed),
        "code_literal_changes": sum(x["changes"] for x in results if x["path"] in code_pairs),
        "locked_graphs": lock_checks, "frozen_inputs_verified": frozen,
        "reader_guard_logic_changed": False, "qualification_granted": False,
        "declared_features_changed": False,
        "limits": ["four complete host guards still require their retained execution evidence",
                   "two old before guards refused the lock; two refused missing original fixtures first",
                   "corpus rebind whitelist is a separate pending review",
                   "upstream parser behavior, features and compiled dependency validation are separate gates"],
    }
    (OUT / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    (OUT / "reviewed-14-file.diff").write_bytes(subprocess.check_output(["git", "diff", "--", *records], cwd=ROOT))
    print(json.dumps({key: value for key, value in result.items() if key != "files"}, indent=2))


if __name__ == "__main__":
    main()
