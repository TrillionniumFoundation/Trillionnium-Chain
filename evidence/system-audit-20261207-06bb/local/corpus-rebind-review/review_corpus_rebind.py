#!/usr/bin/env python3
"""Read-only independent postcondition check for the explicit 31-input rebind."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path("/workspace/scratch/06bb2df7942e/chain-audit")
OUT = Path(__file__).resolve().parent
BASE = "a1ec973d8be0927f2ad3ee877074f67cc8e27770"
MAP = "config/pon/pq-corpus-current-source-v2.json"
READER = "scripts/ci/pq_corpus_current_v2.py"
FROZEN = "config/pon/pq-cross-branch-corpus-v1.json"
UPDATED = frozenset((
    "config/pon/hash-use-contract-v1.json",
    "config/pon/joint-consensus-qualification-v1.json",
    "config/pon/pq-proof-profile-binding-v1.json",
    "config/pon/pq-root-dependency-register-v3.json",
    "config/pon/pq128-lifetime-composition-current-v3.json",
    "config/pon/w1-lifetime-current-source-v2.json",
    "config/pon/w1-qrom-implementation-current-v2.json",
    "config/pon/w1-stark-route-registry-v1.json",
    "config/pon/w1-upstream-security-v1.json",
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    "scripts/ci/chain_hepta_qualification.py",
    "scripts/ci/pq_lifetime_composition.py",
    "scripts/ci/test_chain_hepta_qualification.py",
    "scripts/ci/test_pq_proof_profile_binding.py",
    "scripts/ci/test_w1_lifetime_current_observation.py",
    "scripts/w1_lifetime_current_observation.py",
    "scripts/w1_qrom_current_implementation_audit.py",
    "tests/fuzz/Cargo.lock",
    "tests/fuzz/Cargo.toml",
    "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-data-availability/examples/parallel_throughput_observer.rs",
    "trillionnium/crates/trnm-data-availability/examples/parallel_throughput_observer/sources.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_peer.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/nonblocking.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel/setup.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/tests/window.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/tests/window/parallel_controls.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/tests/window/parallel_setup_controls.rs",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs",
))
ADDED = frozenset((
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel/setup.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/tests/window/parallel_setup_controls.rs",
))
DERIVED = {"EXPECTED_REPLACEMENT_PATHS", "EXPECTED_ADDED_PATHS",
           "EXPECTED_MAP_SHA256", "EXPECTED_CURRENT_BLOBS_SHA256"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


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


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def reader_ast(raw):
    tree = ast.parse(raw.decode())
    values = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name) and node.targets[0].id in DERIVED):
            name = node.targets[0].id
            assert name not in values
            if name.endswith("_PATHS"):
                value = node.value
                assert isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
                assert value.func.id == "frozenset" and len(value.args) == 1 and not value.keywords
                entries = ast.literal_eval(value.args[0])
                assert type(entries) is tuple and all(type(x) is str for x in entries)
                assert len(entries) == len(set(entries))
                values[name] = frozenset(entries)
            else:
                values[name] = ast.literal_eval(node.value)
            node.value = ast.Constant(value="DERIVED_" + name)
    assert set(values) == DERIVED
    return ast.dump(tree, include_attributes=False), values


def main():
    assert len(UPDATED) == 31 and len(ADDED) == 2
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                   text=True).strip() == BASE
    receipt_path = ROOT / "evidence/system-audit-20261207-06bb/local/current-source-rebind.json"
    receipt_raw = receipt_path.read_bytes()
    receipt = load(receipt_raw)
    before_raw = old(MAP)
    after_raw = (ROOT / MAP).read_bytes()
    before, after = load(before_raw), load(after_raw)
    frozen_raw = old(FROZEN)
    assert (ROOT / FROZEN).read_bytes() == frozen_raw
    frozen = load(frozen_raw)["pinned_blobs"]
    for path, digest in before["frozen_inputs_sha256"].items():
        assert sha((ROOT / path).read_bytes()) == digest == sha(old(path)), path
    assert not set(before["frozen_inputs_sha256"]) & UPDATED
    expected = deepcopy(before)
    previous = dict(frozen)
    for group in ("replacements", "additions"):
        previous.update({path: row["current_git_blob"] for path, row in before[group].items()})
    assert ADDED.isdisjoint(previous)
    changes = {}
    for path in sorted(UPDATED):
        item = ROOT / path
        assert item.is_file() and not item.is_symlink()
        raw = item.read_bytes()
        row = {"current_git_blob": blob(raw), "current_sha256": sha(raw)}
        assert row["current_git_blob"] != previous.get(path)
        if path in frozen:
            row["frozen_git_blob"] = frozen[path]
            expected["replacements"][path] = row
        else:
            expected["additions"][path] = row
        changes[path] = {"previous_current_git_blob": previous.get(path), **row}
    current = dict(frozen)
    for group in ("replacements", "additions"):
        current.update({path: row["current_git_blob"] for path, row in expected[group].items()})
    assert set(current) - set(previous) == ADDED
    assert not set(previous) - set(current)
    strong_current = {}
    for group in ("replacements", "additions"):
        strong_current.update({path: row["current_sha256"] for path, row in expected[group].items()})
    for path, digest in current.items():
        raw = (ROOT / path).read_bytes()
        assert blob(raw) == digest, path
        if path in strong_current:
            assert sha(raw) == strong_current[path], path
    current_hash = sha(canonical(current))
    expected["current_git_blob_map_sha256"] = current_hash
    assert after == expected, "map contains an unreviewed field change"
    assert after_raw == (json.dumps(expected, sort_keys=True, indent=2) + "\n").encode()
    assert after["qualification"] == before["qualification"] and after["status"] == before["status"] == "HOLD"
    before_tree, before_values = reader_ast(old(READER))
    reader_raw = (ROOT / READER).read_bytes()
    after_tree, after_values = reader_ast(reader_raw)
    assert before_tree == after_tree, "reader logic changed beyond four derived assignments"
    assert after_values == {
        "EXPECTED_REPLACEMENT_PATHS": frozenset(after["replacements"]),
        "EXPECTED_ADDED_PATHS": frozenset(after["additions"]),
        "EXPECTED_MAP_SHA256": sha(after_raw),
        "EXPECTED_CURRENT_BLOBS_SHA256": current_hash,
    }
    assert receipt["base_commit"] == BASE and receipt["old_map_sha256"] == sha(before_raw)
    assert receipt["new_map_sha256"] == sha(after_raw)
    assert receipt["current_git_blob_map_sha256"] == current_hash
    assert receipt["updated_inputs"] == changes and receipt["current_declared_path_count"] == len(current)
    assert receipt["frozen_input_hashes"] == before["frozen_inputs_sha256"]
    assert (ROOT / MAP).read_bytes() == after_raw and (ROOT / READER).read_bytes() == reader_raw
    result = {
        "schema": "trnm-independent-current-corpus-rebind-review-v1",
        "reviewer": "weight_storage", "base": BASE,
        "status": "PASS_EXACT_31_INPUT_REBIND_AND_READER_AST",
        "updated_inputs": changes, "added_paths": sorted(ADDED),
        "all_current_source_blobs_verified": len(current),
        "current_overlay_sha256_values_verified": len(strong_current),
        "old_map_sha256": sha(before_raw), "new_map_sha256": sha(after_raw),
        "reader_sha256": sha(reader_raw), "receipt_sha256": sha(receipt_raw),
        "current_git_blob_map_sha256": current_hash,
        "qualification": after["qualification"],
        "frozen_inputs_sha256": after["frozen_inputs_sha256"],
        "frozen_source_bytes_changed": False,
        "reader_ast_changed_except_four_derived_assignments": False,
        "prestate_independently_read_before_rebind": {
            "map_sha256": "354059ddb8b94877bd38569adeb5074ac30c7ebc60d16b645ae15c216c88dcdb",
            "reader_sha256": "d2048297a050a6e146516f7c172caab547115534d055d054e2aede176e7f25cb",
            "both_equal_base": True,
        },
        "limits": ["source correspondence and reader derivation only",
                   "not native execution, parser equivalence or theorem qualification",
                   "full negative/positive guard execution remains separate evidence"],
    }
    (OUT / "corpus-result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    (OUT / "reviewed-corpus-map-reader.diff").write_bytes(
        subprocess.check_output(["git", "diff", "--", MAP, READER], cwd=ROOT))
    print(json.dumps({key: value for key, value in result.items() if key != "updated_inputs"}, indent=2))


if __name__ == "__main__":
    main()
