#!/usr/bin/env python3
"""Bind only the fifteen reviewed follow-up inputs on frozen 34890752.

This one-use evidence wrapper preserves the selected corpus roster, original
reader logic, historical files and all qualification statements. It refuses
every undeclared source mismatch; it is not an automatic acceptance tool.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[3]
BASE = "34890752f3a6ca87af7b3f571e6143dec72ff093"
MAP = "config/pon/pq-corpus-current-source-v2.json"
READER = "scripts/ci/pq_corpus_current_v2.py"
UPDATED = frozenset((
    ".github/workflows/chain-hepta-closure-candidate.yml",
    "config/pon/hash-use-contract-v1.json",
    "config/pon/joint-consensus-qualification-v1.json",
    "config/pon/pq-root-dependency-register-v3.json",
    "config/pon/pq128-lifetime-composition-current-v3.json",
    "config/pon/pq128-source-correspondence-current-v2.json",
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    "formal/pon-nakamoto-v1/joint_consensus_qualification.py",
    "scripts/ci/hash_use_contract.py",
    "scripts/ci/pq_lifetime_composition.py",
    "scripts/ci/pq_lifetime_current_v2.py",
    "scripts/ci/pq_root_dependency_register.py",
    "scripts/ci/test_pq_proof_profile_binding.py",
    "scripts/ci/test_pq_root_dependency_register.py",
    "scripts/w1_stark_route_audit.py",
))
FROZEN = {
    "config/pon/pq-cross-branch-corpus-v1.json": "ceb3f8d7adb519e4d2cfa5644f7686d61bd3c4976245e069e0a9d7a04068f176",
    "config/pon/pq128-lifetime-budget-v1.json": "0315e07ca2988b3b209a6fd2980ca6d9aa22a5bb3aa98b5444a041852b2f0afd",
    "config/pon/pq128-lifetime-composition-v2.json": "5b527fbd56885bf7a7cba7516a45f0f911479b0d2867d03ff5361ee3e7a8b052",
    "config/pon/pq128-source-lock-v1.json": "094dcae805f3872ee621d6554ab26a7a3a34c498e21be669740949ada424ccb2",
    "scripts/ci/check_pq_research_integration.py": "912314a9c13ce8d882ec88ee52926de9aa02613b5f8225b3aa09f5b59885221f",
    "scripts/ci/pq_source_reader.py": "b3eb3f23b42c012dc1a5a07daa479db5e2982b2a20006f047552c9f13e1a65cb",
    "scripts/ci/test_pq_research_integration.py": "3e28aa336967d1916612d9a62d2ea0726e1b7211cbdfdac58d0a3219b17ea3d0",
}


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def blob(raw: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()


def git_bytes(path: str) -> bytes:
    return subprocess.check_output(["git", "show", BASE + ":" + path], cwd=ROOT)


def atomic(path: Path, raw: bytes) -> None:
    pending = path.with_name(path.name + ".followup-06bb-pending")
    with pending.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    pending.chmod(path.stat().st_mode & 0o777)
    pending.replace(path)


def main() -> None:
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                   text=True).strip() == BASE
    output = ROOT / "evidence/system-audit-20261207-06bb/local/followup-current-source-rebind.json"
    assert not output.exists()
    before_raw = (ROOT / MAP).read_bytes()
    before_reader = (ROOT / READER).read_bytes()
    assert before_raw == git_bytes(MAP)
    assert before_reader == git_bytes(READER)
    assert sha(before_raw) == "1312430a67608b46f059089902afef7750b0aa06fe2c7ea9ec96812b16e82825"
    assert sha(before_reader) == "d56d514721b9f9cbd1ce495b32e8b545c3ca12334312514ae652469d953d2896"
    for path, expected in FROZEN.items():
        assert sha((ROOT / path).read_bytes()) == expected
        assert (ROOT / path).read_bytes() == git_bytes(path)
    before = json.loads(before_raw)
    after = deepcopy(before)
    assert before["status"] == "HOLD"
    frozen = json.loads((ROOT / "config/pon/pq-cross-branch-corpus-v1.json").read_bytes())["pinned_blobs"]
    old_current = dict(frozen)
    for group in ("replacements", "additions"):
        old_current.update({p: row["current_git_blob"] for p, row in before[group].items()})
    assert len(old_current) == 2670 and len(UPDATED) == 15
    assert UPDATED <= set(old_current)
    assert before["current_git_blob_map_sha256"] == sha(canonical(old_current))
    updates = {}
    for path in sorted(UPDATED):
        group = "replacements" if path in before["replacements"] else "additions"
        assert path in before[group]
        raw = (ROOT / path).read_bytes()
        assert blob(raw) != old_current[path]
        row = deepcopy(before[group][path])
        row["current_git_blob"] = blob(raw)
        row["current_sha256"] = sha(raw)
        after[group][path] = row
        updates[path] = {"before": before[group][path], "after": row}
    current = dict(frozen)
    for group in ("replacements", "additions"):
        assert set(before[group]) == set(after[group])
        current.update({p: row["current_git_blob"] for p, row in after[group].items()})
    assert set(current) == set(old_current)
    assert {p for p in current if current[p] != old_current[p]} == UPDATED
    # Grade example bytes are bound by the whole checkout and final ELF, not by
    # silently expanding the scope of this separately reviewed PQ source map.
    for path in ("trillionnium/crates/trnm-pon-node/examples/hepta_head_grade.rs",
                 "trillionnium/crates/trnm-pon-node/examples/support/hepta_head_grading.rs"):
        assert path not in current
    for path, expected in sorted(current.items()):
        source = ROOT / path
        assert source.is_file() and not source.is_symlink()
        assert blob(source.read_bytes()) == expected, path + " has an unreviewed mismatch"
    after["current_git_blob_map_sha256"] = sha(canonical(current))
    restored = deepcopy(after)
    for path in UPDATED:
        group = "replacements" if path in before["replacements"] else "additions"
        restored[group][path] = before[group][path]
    restored["current_git_blob_map_sha256"] = before["current_git_blob_map_sha256"]
    assert restored == before
    after_raw = (json.dumps(after, sort_keys=True, indent=2) + "\n").encode()
    reader = before_reader.decode()
    reader_replacements = {}
    for name, value in (("EXPECTED_MAP_SHA256", sha(after_raw)),
                        ("EXPECTED_CURRENT_BLOBS_SHA256", after["current_git_blob_map_sha256"])):
        pattern = name + r' = "([0-9a-f]{64})"'
        matches = re.findall(pattern, reader)
        assert len(matches) == 1
        old = matches[0]
        reader, count = re.subn(pattern, name + ' = "' + value + '"', reader)
        assert count == 1
        reader_replacements[name] = {"before": old, "after": value}
    reverted_reader = reader
    for name, row in reader_replacements.items():
        old = name + ' = "' + row["after"] + '"'
        new = name + ' = "' + row["before"] + '"'
        assert reverted_reader.count(old) == 1
        reverted_reader = reverted_reader.replace(old, new, 1)
    assert reverted_reader.encode() == before_reader
    atomic(ROOT / MAP, after_raw)
    atomic(ROOT / READER, reader.encode())
    assert {p: sha((ROOT / p).read_bytes()) for p in FROZEN} == FROZEN
    receipt = {
        "schema": "trnm-audit-followup-current-source-rebind-v1",
        "base_commit": BASE, "old_map_sha256": sha(before_raw),
        "new_map_sha256": sha(after_raw), "new_reader_sha256": sha(reader.encode()),
        "current_git_blob_map_sha256": after["current_git_blob_map_sha256"],
        "updated_inputs": updates, "reader_constant_replacements": reader_replacements,
        "current_declared_path_count": len(current), "new_paths": [], "removed_paths": [],
        "frozen_sha256": FROZEN, "frozen_inputs_unchanged": True,
        "only_declared_current_rows_and_derived_hashes_changed": True,
        "reader_logic_unchanged": True, "qualification_unchanged": True,
        "status": after["status"],
    }
    with output.open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"changed_inputs": len(UPDATED), "current_paths": len(current),
                      "map_sha256": sha(after_raw), "reader_sha256": sha(reader.encode()),
                      "status": after["status"]}))


if __name__ == "__main__":
    main()
