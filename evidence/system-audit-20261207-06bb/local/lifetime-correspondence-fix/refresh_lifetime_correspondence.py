#!/usr/bin/env python3
"""Repair one reviewed stale Cell export pin; preserve every security claim.

The original a1ec reader and the first audit commit both refuse this stale
map. The only Cell source delta from the pinned main file is public exports
for the already reviewed bounded transfer APIs. This does not add a proof,
cover their transitive implementation, or qualify the frozen lifetime model.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[4]
BASE = "34890752f3a6ca87af7b3f571e6143dec72ff093"
MAP = "config/pon/pq128-source-correspondence-current-v2.json"
COMPOSITION = "config/pon/pq128-lifetime-composition-current-v3.json"
READER = "scripts/ci/pq_lifetime_current_v2.py"
COMPOSITION_READER = "scripts/ci/pq_lifetime_composition.py"
CELL = "trillionnium/crates/trnm-data-availability/src/cell.rs"
OLD_CELL = "e017968bf65b9f47605b9235a17f56b61c3c5c7a7e6a888528b1e9aa58b89d3c"
NEW_CELL = "064110049d278b0aeded402590cdcd9e54b8ae0b400952caef939c033726328a"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()


def replace_literals(raw, pairs):
    before = raw.decode()
    after = before
    for old, new in pairs:
        assert old != new and after.count(old) == 1
        after = after.replace(old, new, 1)
    restored = after
    for old, new in reversed(pairs):
        assert restored.count(new) == 1
        restored = restored.replace(new, old, 1)
    assert restored == before
    return after.encode()


def main():
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                   text=True).strip() == BASE
    paths = (MAP, COMPOSITION, READER, COMPOSITION_READER)
    old = {p: (ROOT / p).read_bytes() for p in paths}
    for p in paths:
        assert old[p] == subprocess.check_output(["git", "show", BASE + ":" + p], cwd=ROOT)
    mapping = json.loads(old[MAP])
    composition = json.loads(old[COMPOSITION])
    for p, obj in ((MAP, mapping), (COMPOSITION, composition)):
        assert (json.dumps(obj, indent=2) + "\n").encode() == old[p]
    assert mapping["current_source_files_sha256"][CELL] == OLD_CELL
    assert sha((ROOT / CELL).read_bytes()) == NEW_CELL
    assert (ROOT / CELL).read_bytes() == subprocess.check_output(
        ["git", "show", "a1ec973d8be0927f2ad3ee877074f67cc8e27770:" + CELL], cwd=ROOT)
    mismatches = [p for p, expected in mapping["current_source_files_sha256"].items()
                  if sha((ROOT / p).read_bytes()) != expected]
    assert mismatches == [CELL]
    assert len(mapping["current_source_files_sha256"]) == 21
    new_map = deepcopy(mapping)
    new_map["current_source_files_sha256"][CELL] = NEW_CELL
    snapshot = sha(canonical(new_map["current_source_files_sha256"]))
    old_snapshot = mapping["current_source_snapshot_sha256"]
    assert old_snapshot == sha(canonical(mapping["current_source_files_sha256"]))
    new_map["current_source_snapshot_sha256"] = snapshot
    assert new_map["qualification"] == mapping["qualification"]
    assert new_map["frozen_model"] == mapping["frozen_model"]
    assert new_map["status"] == mapping["status"] == "HOLD"
    new_map_raw = (json.dumps(new_map, indent=2) + "\n").encode()
    old_pin = {"path": MAP, "sha256": sha(old[MAP]),
               "source_snapshot_sha256": old_snapshot}
    assert composition["current_lifetime_correspondence"] == old_pin
    new_composition = deepcopy(composition)
    new_composition["current_lifetime_correspondence"] = {
        "path": MAP, "sha256": sha(new_map_raw), "source_snapshot_sha256": snapshot}
    restored_composition = deepcopy(new_composition)
    restored_composition["current_lifetime_correspondence"] = old_pin
    assert restored_composition == composition
    pairs = [(sha(old[MAP]), sha(new_map_raw)), (old_snapshot, snapshot)]
    new = {
        MAP: new_map_raw,
        COMPOSITION: (json.dumps(new_composition, indent=2) + "\n").encode(),
        READER: replace_literals(old[READER], pairs),
        COMPOSITION_READER: replace_literals(old[COMPOSITION_READER], pairs),
    }
    frozen_paths = set(json.loads((ROOT / "config/pon/pq-corpus-current-source-v2.json").read_bytes())["frozen_inputs_sha256"])
    frozen_paths.update(("config/pon/pq128-lifetime-budget-v1.json",
                         "config/pon/pq128-source-lock-v1.json",
                         "config/pon/pq128-lifetime-composition-v2.json"))
    frozen = {p: sha((ROOT / p).read_bytes()) for p in frozen_paths}
    assert set(new).isdisjoint(frozen)
    for p, raw in new.items():
        assert (ROOT / p).read_bytes() == old[p]
        temporary = (ROOT / p).with_name(Path(p).name + ".audit-lifetime-pending")
        with temporary.open("xb") as stream:
            stream.write(raw)
        temporary.chmod((ROOT / p).stat().st_mode & 0o777)
        temporary.replace(ROOT / p)
    assert {p: sha((ROOT / p).read_bytes()) for p in frozen} == frozen
    receipt = {
        "schema": "trnm-audit-lifetime-current-pin-repair-v1", "base": BASE,
        "old_cell_sha256": OLD_CELL, "new_cell_sha256": NEW_CELL,
        "files": [{"path": p, "old_sha256": sha(old[p]), "new_sha256": sha(new[p]),
                   "bytes": len(new[p])} for p in paths],
        "old_snapshot_sha256": old_snapshot, "new_snapshot_sha256": snapshot,
        "old_map_sha256": sha(old[MAP]), "new_map_sha256": sha(new[MAP]),
        "frozen_sha256": frozen, "frozen_unchanged": True,
        "scope": "One reviewed stale public-export source pin and exact derived constants only; 21-path scope, reader logic, frozen bytes, qualifications, unknowns and budgets unchanged.",
        "qualification_granted": False,
    }
    output = Path(__file__).with_name("repair.json")
    with output.open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"updated_files": len(new), "new_map_sha256": sha(new[MAP]),
                      "qualification_granted": False}))


if __name__ == "__main__":
    main()
