#!/usr/bin/env python3
"""Propagate the reviewed serde_json lock identity through current mappings.

Only explicit current pins, their exact guards and one review note may change.
All historical materials, qualifications, unknowns, namespaces and executable
guard logic remain unchanged. The broader corpus is rebound separately.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
OLD_LOCK = "a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e"
NEW_LOCK = "ec9579d6471ee53e9494423c36fdc51baed76f3563e1c6727ba2bfd876e177da"
QROM = "config/pon/w1-qrom-implementation-current-v2.json"
LIFETIME = "config/pon/w1-lifetime-current-source-v2.json"
ROOT_REGISTER = "config/pon/pq-root-dependency-register-v3.json"
JOINT = "config/pon/joint-consensus-qualification-v1.json"
BINDING = "config/pon/pq-proof-profile-binding-v1.json"
NOTE = (
    "Reviewed audit continuation from a1ec973d8be0927f2ad3ee877074f67cc8e27770 "
    "updates only serde_json 1.0.149 to 1.0.157 in the original native and fuzz "
    "locked graphs, and the existing exact fuzz manifest pin, for "
    "RUSTSEC-2026-0649 and RUSTSEC-2026-0650. Other package records, dependency "
    "edges and declared features are unchanged. Rebind only the native lock "
    "within this selected local closure. Preserve historical proof material, "
    "all relation and framing source, original historical reader/contract, "
    "parameters, limits, current-use refusals and unresolved obligations. "
    "Feature-dependent parser semantics and exact native runs require their "
    "separate evidence. This map supplies no execution attestation, complete "
    "external implementation review, security theorem or production qualification."
)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def differences(a, b, path=()):
    if isinstance(a, dict) and isinstance(b, dict):
        rows = []
        for key in sorted(a.keys() | b.keys()):
            if key not in a:
                rows.append((path + (key,), {"absent": True}, b[key]))
            elif key not in b:
                rows.append((path + (key,), a[key], {"absent": True}))
            else:
                rows.extend(differences(a[key], b[key], path + (key,)))
        return rows
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [row for index, (old, new) in enumerate(zip(a, b))
                for row in differences(old, new, path + (index,))]
    return [] if type(a) is type(b) and a == b else [(path, a, b)]


def main():
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() == "a1ec973d8be0927f2ad3ee877074f67cc8e27770"
    assert sha((ROOT / "trillionnium/Cargo.lock").read_bytes()) == NEW_LOCK
    graph = json.loads((OUT / "dependency-pin-reference-graph.json").read_bytes())
    original = {row["path"]: (ROOT / row["path"]).read_bytes() for row in graph}
    for row in graph:
        assert sha(original[row["path"]]) == row["sha256"]
        assert subprocess.check_output(["git", "show", "HEAD:" + row["path"]], cwd=ROOT) == original[row["path"]]
    updated = {}
    changes = {}

    def edit_json(path, mutate):
        before = json.loads(original[path])
        assert (json.dumps(before, indent=2) + "\n").encode() == original[path]
        after = deepcopy(before)
        allowed = set(mutate(after))
        delta = differences(before, after)
        assert delta and {row[0] for row in delta} <= allowed, (path, delta)
        updated[path] = (json.dumps(after, indent=2) + "\n").encode()
        changes[path] = [{"json_path": list(p), "old": a, "new": b} for p, a, b in delta]

    def replace_code(path, pairs):
        text = original[path].decode()
        after = text
        for old, new in pairs:
            assert old != new and after.count(old) == 1, (path, old)
            after = after.replace(old, new, 1)
        restored = after
        for old, new in reversed(pairs):
            assert restored.count(new) == 1
            restored = restored.replace(new, old, 1)
        assert restored == text
        updated[path] = after.encode()
        changes[path] = [{"old_literal": old, "new_literal": new} for old, new in pairs]

    def qrom(obj):
        rows = obj["local_path_closure"]["files"]
        index = next(i for i, row in enumerate(rows) if row["path"] == "trillionnium/Cargo.lock")
        assert rows[index]["sha256"] == OLD_LOCK and rows[index]["bytes"] == 42127
        rows[index]["sha256"] = NEW_LOCK
        key = "serde_json_security_20261207"
        assert key not in obj["reviewed_changes"]
        obj["reviewed_changes"][key] = NOTE
        return {("local_path_closure", "files", index, "sha256"), ("reviewed_changes", key)}

    def lifetime(obj):
        index = next(i for i, row in enumerate(obj["sources"]) if row["path"] == "trillionnium/Cargo.lock")
        assert obj["sources"][index]["current_sha256"] == OLD_LOCK
        obj["sources"][index]["current_sha256"] = NEW_LOCK
        return {("sources", index, "current_sha256")}

    def direct_lock(obj, field):
        assert obj[field]["trillionnium/Cargo.lock"] == OLD_LOCK
        obj[field]["trillionnium/Cargo.lock"] = NEW_LOCK
        return {(field, "trillionnium/Cargo.lock")}

    edit_json(QROM, qrom)
    edit_json(LIFETIME, lifetime)
    edit_json(ROOT_REGISTER, lambda obj: direct_lock(obj, "source_files_sha256"))
    edit_json(JOINT, lambda obj: direct_lock(obj, "source_sha256"))
    replace_code("scripts/ci/test_w1_lifetime_current_observation.py", [(OLD_LOCK, NEW_LOCK)])
    replace_code("scripts/w1_lifetime_current_observation.py", [(sha(original[LIFETIME]), sha(updated[LIFETIME]))])
    replace_code("scripts/w1_qrom_current_implementation_audit.py", [(sha(original[QROM]), sha(updated[QROM]))])

    def mapping_contract(obj):
        row = obj["mapping_contract"]
        assert row == {"path": QROM, "bytes": len(original[QROM]), "sha256": sha(original[QROM])}
        row.update(bytes=len(updated[QROM]), sha256=sha(updated[QROM]))
        return {("mapping_contract", "bytes"), ("mapping_contract", "sha256")}

    edit_json("config/pon/w1-upstream-security-v1.json", mapping_contract)
    edit_json(BINDING, mapping_contract)

    def route(obj):
        index = next(i for i, row in enumerate(obj["source_inputs"]) if row["path"] == QROM)
        row = obj["source_inputs"][index]
        assert row["sha256"] == sha(original[QROM]) and row["bytes"] == len(original[QROM])
        row.update(bytes=len(updated[QROM]), sha256=sha(updated[QROM]))
        return {("source_inputs", index, "bytes"), ("source_inputs", index, "sha256")}

    edit_json("config/pon/w1-stark-route-registry-v1.json", route)
    replace_code("scripts/ci/test_pq_proof_profile_binding.py", [
        ("'bytes': " + str(len(original[QROM])) + ",", "'bytes': " + str(len(updated[QROM])) + ","),
        (sha(original[QROM]), sha(updated[QROM])),
    ])

    def composition(obj):
        row = obj["input_manifests"]["root"]
        assert row["path"] == ROOT_REGISTER and row["sha256"] == sha(original[ROOT_REGISTER])
        row["sha256"] = sha(updated[ROOT_REGISTER])
        return {("input_manifests", "root", "sha256")}

    edit_json("config/pon/pq128-lifetime-composition-current-v3.json", composition)
    replace_code("scripts/ci/pq_lifetime_composition.py", [(sha(original[ROOT_REGISTER]), sha(updated[ROOT_REGISTER]))])

    def hash_use(obj):
        row = obj["source_files"][BINDING]
        assert row == {"bytes": len(original[BINDING]), "sha256": sha(original[BINDING])}
        row.update(bytes=len(updated[BINDING]), sha256=sha(updated[BINDING]))
        return {("source_files", BINDING, "bytes"), ("source_files", BINDING, "sha256")}

    edit_json("config/pon/hash-use-contract-v1.json", hash_use)
    assert set(updated) == set(original) and len(updated) == 14
    frozen = json.loads((ROOT / "config/pon/pq-corpus-current-source-v2.json").read_bytes())["frozen_inputs_sha256"]
    assert set(updated).isdisjoint(frozen)
    assert {path: sha((ROOT / path).read_bytes()) for path in frozen} == frozen
    for path, raw in updated.items():
        assert (ROOT / path).read_bytes() == original[path]
        (ROOT / path).write_bytes(raw)
    receipt = {
        "schema": "trnm-audit-serde-current-pin-propagation-v1",
        "old_native_lock_sha256": OLD_LOCK, "new_native_lock_sha256": NEW_LOCK,
        "scope": "Exact current pin and derived guard changes plus one review note; no historical, schema, qualification, budget or acceptance-logic changes.",
        "files": [{"path": p, "old_sha256": sha(original[p]), "new_sha256": sha(updated[p]),
                   "old_bytes": len(original[p]), "new_bytes": len(updated[p]), "changes": changes[p]} for p in sorted(updated)],
        "frozen_inputs_unchanged": True,
    }
    with (OUT / "dependency-pin-propagation.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"updated_files": len(updated), "frozen_inputs_changed": False,
                      "qrom_current_map_bytes": len(updated[QROM]), "qualification_granted": False}))


if __name__ == "__main__":
    main()
