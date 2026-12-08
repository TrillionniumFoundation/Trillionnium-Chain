#!/usr/bin/env python3
"""One reviewed audit rebind on a1ec973d; preserve frozen inputs and all HOLDs.

Run only after the listed implementation, lockfiles and sole-plan entry have
been reviewed. This is an observation wrapper, not a general acceptance tool.
It changes derived current correspondence, never the original corpus or guards.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


BASE = "a1ec973d8be0927f2ad3ee877074f67cc8e27770"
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


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def blob(raw: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def atomic(path: Path, raw: bytes) -> None:
    pending = path.with_name(path.name + ".audit-06bb-pending")
    with pending.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    pending.chmod(path.stat().st_mode & 0o777)
    pending.replace(path)


def scrub_reader(text: str) -> str:
    for name in ("EXPECTED_REPLACEMENT_PATHS", "EXPECTED_ADDED_PATHS"):
        text = re.sub(name + r" = frozenset\(\(.*?\n\)\)", name + " = ROSTER", text, flags=re.S)
    return re.sub(r'EXPECTED_(?:MAP_SHA256|CURRENT_BLOBS_SHA256) = "[0-9a-f]{64}"',
                  "DERIVED_HASH", text)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    root = parser.parse_args().root.resolve()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=root, check=True)
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() == BASE
    map_path = root / "config/pon/pq-corpus-current-source-v2.json"
    reader_path = root / "scripts/ci/pq_corpus_current_v2.py"
    old_map = map_path.read_bytes()
    assert old_map == subprocess.check_output(
        ["git", "show", BASE + ":config/pon/pq-corpus-current-source-v2.json"], cwd=root)
    mapping = json.loads(old_map)
    qualification = canonical(mapping["qualification"])
    assert mapping["status"] == "HOLD"
    frozen_hashes = {p: sha((root / p).read_bytes()) for p in mapping["frozen_inputs_sha256"]}
    assert frozen_hashes == mapping["frozen_inputs_sha256"]
    frozen = json.loads((root / "config/pon/pq-cross-branch-corpus-v1.json").read_bytes())["pinned_blobs"]
    before_current = dict(frozen)
    for group in ("replacements", "additions"):
        before_current.update({p: row["current_git_blob"] for p, row in mapping[group].items()})
    assert ADDED.isdisjoint(before_current)
    updates = {}
    for path in sorted(UPDATED):
        item = root / path
        assert item.is_file() and not item.is_symlink()
        raw = item.read_bytes()
        row = {"current_git_blob": blob(raw), "current_sha256": sha(raw)}
        assert row["current_git_blob"] != before_current.get(path), path + " is not a changed input"
        if path in frozen:
            assert row["current_git_blob"] != frozen[path]
            row["frozen_git_blob"] = frozen[path]
            mapping["replacements"][path] = row
        else:
            mapping["additions"][path] = row
        updates[path] = {"previous_current_git_blob": before_current.get(path), **row}
    current = dict(frozen)
    for group in ("replacements", "additions"):
        current.update({p: row["current_git_blob"] for p, row in mapping[group].items()})
    assert set(current) - set(before_current) == ADDED
    assert not set(before_current) - set(current)
    # Refuse any unreviewed mismatch instead of automatically blessing all changes.
    for path, expected in sorted(current.items()):
        assert blob((root / path).read_bytes()) == expected, path + " has an unreviewed mismatch"
    current_hash = sha(canonical(current))
    mapping["current_git_blob_map_sha256"] = current_hash
    assert canonical(mapping["qualification"]) == qualification and mapping["status"] == "HOLD"
    new_map = (json.dumps(mapping, sort_keys=True, indent=2) + "\n").encode()
    map_hash = sha(new_map)
    old_reader = reader_path.read_text()
    assert old_reader.encode() == subprocess.check_output(
        ["git", "show", BASE + ":scripts/ci/pq_corpus_current_v2.py"], cwd=root)
    reader = old_reader
    for name, paths in (("EXPECTED_REPLACEMENT_PATHS", mapping["replacements"]),
                        ("EXPECTED_ADDED_PATHS", mapping["additions"])):
        replacement = name + " = frozenset((\n" + "".join(
            "    " + json.dumps(path) + ",\n" for path in sorted(paths)) + "))"
        reader, count = re.subn(name + r" = frozenset\(\(.*?\n\)\)",
                                lambda _: replacement, reader, flags=re.S)
        assert count == 1
    for name, value in (("EXPECTED_MAP_SHA256", map_hash),
                        ("EXPECTED_CURRENT_BLOBS_SHA256", current_hash)):
        reader, count = re.subn(name + r' = "[0-9a-f]{64}"', name + ' = "' + value + '"', reader)
        assert count == 1
    assert scrub_reader(reader) == scrub_reader(old_reader)
    atomic(map_path, new_map)
    atomic(reader_path, reader.encode())
    assert {p: sha((root / p).read_bytes()) for p in frozen_hashes} == frozen_hashes
    receipt = {
        "schema": "trnm-audit-current-source-rebind-v1", "base_commit": BASE,
        "old_map_sha256": sha(old_map), "new_map_sha256": map_hash,
        "current_git_blob_map_sha256": current_hash, "updated_inputs": updates,
        "frozen_input_hashes": frozen_hashes, "frozen_inputs_unchanged": True,
        "reader_logic_unchanged_except_derived_rosters_and_hashes": True,
        "qualification_unchanged": True, "current_declared_path_count": len(current),
    }
    output = root / "evidence/system-audit-20261207-06bb/local/current-source-rebind.json"
    with output.open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"changed_paths": len(updates), "new_paths": len(ADDED),
                      "map_sha256": map_hash, "status": "HOLD"}))


if __name__ == "__main__":
    main()
