#!/usr/bin/env python3
"""Complete the explicitly reviewed current pin closure after real red gates.

Two export rows were stale before this audit. The first audit commit also
omitted aggregate guard/descriptor propagation after its dependency update.
Preserve both failures and every historical/security scope. This one-shot
repair is not a runtime auto-repin option and grants no security qualification.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
BASE = "34890752f3a6ca87af7b3f571e6143dec72ff093"
UPSTREAM = "a1ec973d8be0927f2ad3ee877074f67cc8e27770"
HASH = "config/pon/hash-use-contract-v1.json"
HASH_READER = "scripts/ci/hash_use_contract.py"
REGISTER = "config/pon/pq-root-dependency-register-v3.json"
REGISTER_READER = "scripts/ci/pq_root_dependency_register.py"
JOINT = "config/pon/joint-consensus-qualification-v1.json"
JOINT_READER = "formal/pon-nakamoto-v1/joint_consensus_qualification.py"
COMPOSITION = "config/pon/pq128-lifetime-composition-current-v3.json"
COMPOSITION_READER = "scripts/ci/pq_lifetime_composition.py"
ROUTE_READER = "scripts/w1_stark_route_audit.py"
WORKFLOW = ".github/workflows/chain-hepta-closure-candidate.yml"
PROFILE_TEST = "scripts/ci/test_pq_proof_profile_binding.py"
CELL = "trillionnium/crates/trnm-data-availability/src/cell.rs"
LIB = "trillionnium/crates/trnm-pon-node/src/lib.rs"
QROM = "config/pon/w1-qrom-implementation-current-v2.json"
BINDING = "config/pon/pq-proof-profile-binding-v1.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()


def original(ref, path):
    return subprocess.check_output(["git", "show", ref + ":" + path], cwd=ROOT)


def replacements(raw, pairs):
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
    paths = (HASH, HASH_READER, REGISTER, REGISTER_READER, JOINT, JOINT_READER,
             COMPOSITION, COMPOSITION_READER, ROUTE_READER, WORKFLOW, PROFILE_TEST)
    prior = json.loads((OUT / "repair.json").read_bytes())
    prior_hashes = {row["path"]: row["new_sha256"] for row in prior["files"]}
    old = {p: (ROOT / p).read_bytes() for p in paths}
    for p in paths:
        if p in (COMPOSITION, COMPOSITION_READER):
            assert sha(old[p]) == prior_hashes[p]
        else:
            assert old[p] == original(BASE, p)
    cell = (ROOT / CELL).read_bytes()
    lib = (ROOT / LIB).read_bytes()
    assert cell == original(UPSTREAM, CELL)
    assert sha(cell) == "064110049d278b0aeded402590cdcd9e54b8ae0b400952caef939c033726328a"
    assert lib == original(UPSTREAM, LIB)
    declaration = b"/// Absolute kernel CPU ceiling for an explicitly disposable process only.\npub mod process_cpu_ceiling;\n"
    assert len(declaration) == 104 and lib.count(declaration) == 1
    assert sha(lib.replace(declaration, b"", 1)) == "b58502defcf490f6844d1e775de8cd2dc14b6ab2dbbcb0b7c078b55830fa4fdb"
    updated = {}
    aggregates = {}

    def source_json(path, field, changed, sized, count):
        data = json.loads(old[path])
        assert (json.dumps(data, indent=2) + "\n").encode() == old[path]
        before = deepcopy(data[field])
        assert len(before) == count
        mismatches = set()
        for p, expected in before.items():
            raw = (ROOT / p).read_bytes()
            actual = {"bytes": len(raw), "sha256": sha(raw)} if sized else sha(raw)
            if actual != expected:
                mismatches.add(p)
        assert mismatches == set(changed), (path, mismatches)
        for p in changed:
            raw = (ROOT / p).read_bytes()
            data[field][p] = {"bytes": len(raw), "sha256": sha(raw)} if sized else sha(raw)
        restored = deepcopy(data)
        restored[field] = before
        assert restored == json.loads(old[path])
        updated[path] = (json.dumps(data, indent=2) + "\n").encode()
        return data[field]

    hash_map = source_json(HASH, "source_files", (CELL, LIB), True, 31)
    root_map = source_json(REGISTER, "source_files_sha256", (LIB,), False, 46)
    joint_map = source_json(JOINT, "source_sha256", (LIB,), False, 23)
    aggregates[HASH] = sha(canonical(hash_map))
    register_body = {"review_base_revision": "5c04c60e463462d9df8884786e0d5bb32af08a64",
                     "source_files_sha256": root_map}
    aggregates[REGISTER] = sha(canonical(register_body))
    aggregates[JOINT] = sha(canonical(joint_map))
    assert aggregates == {
        HASH: "b65fc730f5a5a97302815a3939f015598ec5b5b269066f75874147167bea33bf",
        REGISTER: "59c66e42d409ed49d4cab914835325354ab87ef669ce333ed5f0eb85e71278a2",
        JOINT: "c1484cdd446f4823d749d76175d3915c313a601a591118811a5fd01da8c12516",
    }
    for reader, prior_pin, path in (
        (HASH_READER, "9bc3c36e87e10fccdea567f3cefdafb74c2f9cc827d49ff6aa798f2c2c3346e4", HASH),
        (REGISTER_READER, "ec3e249662ee9ad8492b37e327f9d95c11cc2d798003847686a619f9b62ff8d7", REGISTER),
        (JOINT_READER, "8959272f34dff04bf660ed3a47390a1e84f4fe7ca5359c052cd1f09f3c4b194f", JOINT),
    ):
        updated[reader] = replacements(old[reader], [(prior_pin, aggregates[path])])
    composition = json.loads(old[COMPOSITION])
    assert composition["input_manifests"]["root"]["sha256"] == sha(old[REGISTER])
    composition["input_manifests"]["root"]["sha256"] = sha(updated[REGISTER])
    updated[COMPOSITION] = (json.dumps(composition, indent=2) + "\n").encode()
    updated[COMPOSITION_READER] = replacements(old[COMPOSITION_READER], [
        (sha(old[REGISTER]), sha(updated[REGISTER]))])

    route = json.loads((ROOT / "config/pon/w1-stark-route-registry-v1.json").read_bytes())
    assert len(route["source_inputs"]) == 18
    route_pin = sha(canonical(route["source_inputs"]))
    assert route_pin == "90508b040b4c2d3650d657a9eb32a46556edb498b6d16c562f48720411a8cff0"
    updated[ROUTE_READER] = replacements(old[ROUTE_READER], [
        ("a3c0e1d013e2b5675c9b0f8bad11512b90b43adc217540c6b345788608fbadba", route_pin),
        ("# Current QROM mapping includes the reviewed native Dalek lock continuation.",
         "# Current QROM mapping includes the reviewed native Dalek and serde_json lock continuations."),
    ])
    assert sha(updated[ROUTE_READER]) == "de2008fb34277754decf33d483bc4913fa823ecb2fc765443386195599baf99b"

    old_mapping_raw = original(UPSTREAM, QROM)
    new_mapping_raw = (ROOT / QROM).read_bytes()
    old_mapping, new_mapping = map(json.loads, (old_mapping_raw, new_mapping_raw))
    old_binding = json.loads(original(UPSTREAM, BINDING))
    new_binding = json.loads((ROOT / BINDING).read_bytes())
    assert old_binding["expected_identity"] == new_binding["expected_identity"]
    for field in ("project_files", "saved_v2_files", "audit_helpers", "upstream_snapshot"):
        assert old_mapping[field] == new_mapping[field]
    source_inputs = {row["path"]: row["sha256"]
                     for group in ("project_files", "saved_v2_files")
                     for row in old_mapping[group]}
    for p in source_inputs:
        before_id = subprocess.check_output(["git", "rev-parse", UPSTREAM + ":" + p], cwd=ROOT)
        assert before_id == subprocess.check_output(["git", "rev-parse", BASE + ":" + p], cwd=ROOT)
    descriptor = {
        "profile_id": new_binding["selected_profile_id"],
        "mapping_contract_sha256": sha(old_mapping_raw),
        "identity": new_binding["expected_identity"], "source_inputs": source_inputs,
        "upstream_snapshot_sha256": new_mapping["upstream_snapshot"]["sha256"],
    }
    old_descriptor = deepcopy(descriptor)
    old_digest = sha(canonical(descriptor))
    descriptor["mapping_contract_sha256"] = sha(new_mapping_raw)
    new_digest = sha(canonical(descriptor))
    assert old_digest == "ec0905baff7184b9a4a5d2a2359e04af8ee8feaea28707988a7e89fcacadaff1"
    assert new_digest == "c3074df02745de28e77204572bd853d20cfe154eddc12d395fcd577b0193699c"
    updated[WORKFLOW] = replacements(old[WORKFLOW], [(old_digest, new_digest)])
    test = replacements(old[PROFILE_TEST], [(old_digest, new_digest)]).decode()
    needle = "        for digest in ('0' * 64,\n"
    assert test.count(needle) == 1
    test = test.replace(needle, needle + "                       '" + old_digest + "',\n", 1)
    updated[PROFILE_TEST] = test.encode()
    descriptor_record = {
        "schema": "trnm-audit-profile-descriptor-rebind-v1",
        "old": old_descriptor, "new": descriptor,
        "old_sha256": old_digest, "new_sha256": new_digest,
        "only_mapping_contract_sha256_changed": True,
        "selected_source_git_blobs_unchanged": True,
        "original_full_host_reader_observation": "34890752-independent-red-evidence.tar.gz/current-references-independent-attempt-01/logs/12-pq_proof_profile_binding.stdout",
        "current_proof_use_eligible": False, "status": "PROFILE_BOUND_UPSTREAM_REVOKED_HOLD",
    }
    assert set(updated) == set(old)
    frozen = prior["frozen_sha256"]
    assert {p: sha((ROOT / p).read_bytes()) for p in frozen} == frozen
    for p, raw in updated.items():
        assert (ROOT / p).read_bytes() == old[p]
        pending = (ROOT / p).with_name(Path(p).name + ".audit-pin-pending")
        with pending.open("xb") as stream:
            stream.write(raw)
        pending.chmod((ROOT / p).stat().st_mode & 0o777)
        pending.replace(ROOT / p)
    assert {p: sha((ROOT / p).read_bytes()) for p in frozen} == frozen
    for filename, record in (("descriptor-comparison.json", descriptor_record),
        ("remaining-repair.json", {
            "schema": "trnm-audit-current-pin-closure-repair-v1", "base": BASE,
            "scope": "Explicit source/aggregate/descriptor pins and one additional old-descriptor refusal subcase. No runtime pin generation, guard weakening or qualification change.",
            "files": [{"path": p, "old_sha256": sha(old[p]),
                       "new_sha256": sha(updated[p])} for p in paths],
            "new_aggregates": aggregates, "frozen_unchanged": True,
            "qualification_granted": False,
        })):
        with (OUT / filename).open("x") as stream:
            json.dump(record, stream, indent=2, sort_keys=True)
            stream.write("\n")
    print(json.dumps({"updated_files": len(updated), "new_profile_descriptor": new_digest,
                      "qualification_granted": False}))


if __name__ == "__main__":
    main()
