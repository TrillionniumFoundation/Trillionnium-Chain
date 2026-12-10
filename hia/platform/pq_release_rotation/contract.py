"""Exact native/source identity and complete public rotation/recovery evidence."""
from pathlib import Path
import hashlib
import json
import struct
from hia.platform.pq_release_transition import contract as transition

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
IMAGE = {"bytes": 1104552, "sha256": "4d2deeda04d7c3e552911cbd368d78fb4bac406750016b9794ad652a5e749549"}
OBJECT = {"bytes": 16880, "sha256": "b090f03db983c37a9da33ee611112b33fd2a3b15392f4b88f289f5fbd3678bf1"}
COUNTS = {"rows": 8266, "resets": 3, "rotations": 95, "accepts": 8146, "checks": 9, "recoveries": 13,
          "accepted_rotations": 56, "accepted_releases": 8145, "refused_operations": 54,
          "successful_recoveries": 4, "actual_signatures": 8278,
          "natural_retired_keys": 4096, "natural_limit_events": 8192}
LIMITS = {"retired_key_ids": 4096, "accepted_events": 8192, "keys_per_role": 16,
          "wrapper_bytes": 131136, "inner_authority_bytes": 164352, "typed_event_bytes": 56,
          "root_message_bytes": 94, "fixture_wall_seconds": 480,
          "native_replay_wall_seconds": 240, "original_observer_wall_seconds": 240}
OPEN = {"whole_chain_native": False, "node_integration_complete": False,
        "retirement_accepted": False, "production_activation": False, "whole_ci": False,
        "complete_release_authority": False, "root_rotation_ported": True,
        "recovery_ported": True, "accept_bundle_ported": False, "durable_authority_ported": False,
        "constant_time_qualified": False, "allocation_failure_equivalence_qualified": False}
require = transition.require
identity = transition.identity
file_identity = transition.file_identity
require_identity = transition.require_identity


def require_source_pins(root=ROOT):
    transition.require_source_pins(root)
    pins = json.loads((HERE / "source-pins.json").read_text())
    for name, expected in pins.items():
        require(file_identity(root / name)["sha256"] == expected, "Rotation source changed: " + name)


def sources():
    paths = set(transition.sources())
    paths.add("hia/tests/test_pq_release_rotation.py")
    for path in HERE.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            paths.add(path.relative_to(ROOT).as_posix())
    return {name: file_identity(ROOT / name) for name in sorted(paths)}


def typed_root(raw):
    """Independent bounded structural readback of natural-history input roots."""
    at = 0
    def take(size):
        nonlocal at
        require(0 <= size <= len(raw) - at, "Truncated retained typed root")
        value = raw[at:at + size]
        at += size
        return value
    def number():
        return int.from_bytes(take(8), "little")
    def keys():
        threshold = int.from_bytes(take(2), "little")
        count = number()
        require(1 <= count <= 16 and 1 <= threshold <= count, "Natural root role bounds differ")
        values = [(take(32), take(number())) for _ in range(count)]
        require([key for key, _ in values] == sorted({key for key, _ in values}), "Natural root typed key order differs")
        return threshold, values
    require(take(8) == b"RLPROOT1", "Retained root transport differs")
    result = {"network": take(32), "generation": number(), "expiry": number(), "previous": take(32),
              "offline": keys()}
    require(number() == 4, "Natural root role count differs")
    roles = {}
    for wanted in range(1, 5):
        require(take(1) == bytes([wanted]), "Natural root role ordering differs")
        roles[wanted] = keys()
    result["roles"] = roles
    require(at == len(raw), "Retained root has trailing bytes")
    ids = [key for _, values in (result["offline"], *roles.values()) for key, _ in values]
    require(len(ids) == len(set(ids)), "Natural root repeats a key across roles")
    return result, set(ids)


def compare(original, native, inputs):
    require(len(inputs) == len(original) == len(native) == COUNTS["rows"], "Incomplete rotation/recovery history")
    names = [row["id"] for row in inputs]
    require(len(names) == len(set(names)) and [row["id"] for row in original] == names
            == [row["id"] for row in native], "Changed event/observation ordering")
    operations = {"reset": 0, "rotate": 0, "accept": 0, "check": 0, "recover": 0}
    successes = {"rotate": 0, "accept": 0, "recover": 0}
    refused = 0
    prior = None
    for first, second, case in zip(original, native, inputs, strict=True):
        name, kind = case["id"], case["kind"]
        require(first == second, "Original/native rotation differs: " + name)
        require(kind in operations, "Unknown retained operation")
        operations[kind] += 1
        state = first["state"]
        if kind == "reset":
            require(state["versions"] == [0] * 4 and state["current"] == [None] * 4
                    and state["generation"] == 1 and state["root_digest"] == case["pin"], "Fresh owner differs")
            prior = state
            continue
        error = case["expected_error"]
        result = first["result"]
        if error is not None:
            require(result == {"error": error, "display": "PQ release rejected: " + error},
                    "Independent expected refusal differs: " + name)
            require(state == prior, "Refused operation changed public owner state")
            refused += 1
        else:
            require("error" not in result, "Expected actual native/original success: " + name)
            if kind in successes:
                successes[kind] += 1
        if kind == "rotate" and error is None:
            candidate, _ = typed_root(bytes.fromhex(case["root"]))
            require(result == {"checkpoint": state["checkpoint"]} and state["generation"] == candidate["generation"]
                    and state["versions"] == prior["versions"] and state["current"] == prior["current"],
                    "Incomplete root/state publication")
        elif kind == "accept":
            require(first["message"] == case["message"] and len(bytes.fromhex(case["message"])) == 184,
                    "Actual original release signing message differs")
            if error is None:
                meta = case["metadata"]
                require(result == {"role": meta["role"], "version": meta["version"], "content": meta["content"],
                                   "checkpoint": state["checkpoint"]}, "Incomplete actual acceptance")
        elif kind == "check" and error is None:
            require(result == {"ok": True} and state == prior, "Current check changed state")
        elif kind == "recover" and error is None:
            require(set(result) == {"state"} and result["state"]["checkpoint"] == case["checkpoint"],
                    "Recovery did not bind independent final checkpoint")
            require(state == (result["state"] if case["install"] else prior), "Recovered owner publication differs")
        prior = state
    require(operations == {"reset": 3, "rotate": 95, "accept": 8146, "check": 9, "recover": 13}
            and successes == {"rotate": 56, "accept": 8145, "recover": 4} and refused == 54,
            "Incomplete complete-operation roster")
    observations = {row["id"]: row for row in original}
    cases = {row["id"]: row for row in inputs}
    current, previous_keys = typed_root(bytes.fromhex(cases["complete-retired-key-history"]["root"]))
    require(len(previous_keys) == 80 and current["generation"] == 1, "Natural retirement bootstrap differs")
    retired = set()
    journal = []
    for index in range(1, 53):
        name = "retire-eighty-" + str(index) if index < 52 else "retire-sixteen-to-exact-4096"
        require(name in cases, "Truncated natural retirement history")
        candidate, ids = typed_root(bytes.fromhex(cases[name]["root"]))
        require(candidate["generation"] == index + 1 and len(ids) == 80
                and not ids.intersection(retired), "Natural retired keys were reused")
        removed = previous_keys - ids
        require(len(removed) == (80 if index < 52 else 16), "Natural removed-key cardinality differs")
        retired.update(removed)
        current, previous_keys = candidate, ids
        journal.append(name)
    require(len(retired) == 4096, "Original retired capacity was not naturally reached")
    capacity = cases["retired-capacity-rejects-one-more-before-signatures"]
    _, too_many = typed_root(bytes.fromhex(capacity["root"]))
    require(len(previous_keys - too_many) == 1 and not too_many.intersection(retired)
            and observations[capacity["id"]]["result"]["error"] == "HistoryFull",
            "Retired capacity refusal did not require one genuine extra removal")
    after_roots = observations["retire-sixteen-to-exact-4096"]["state"]
    require(after_roots["generation"] == 53 and after_roots["versions"] == [0] * 4, "Natural root frontier differs")
    content = hashlib.sha256(b"release-rotation-event-limit-content-v1").hexdigest()
    checkpoint = after_roots["checkpoint"]
    for index in range(8140):
        name = "event-fill-" + str(index)
        require(name in cases, "Truncated genuine event filling")
        row, observed = cases[name], observations[name]
        meta = row["metadata"]
        require(row["kind"] == "accept" and meta["role"] == 2 and meta["generation"] == 53
                and meta["version"] == index + 1 and meta["content"] == content
                and meta["checkpoint"] == checkpoint and meta["previous"] == (content if index else None)
                and observed["state"]["versions"] == [0, index + 1, 0, 0],
                "Accepted event/checkpoint chain differs")
        checkpoint = observed["state"]["checkpoint"]
        journal.append(name)
    require(len(journal) == 8192 and cases["full-8192-event-recovery"]["events"] == journal,
            "Maximum recovery must replay every accepted signed event in order")
    terminal = observations["event-fill-8139"]["state"]
    require(observations["full-8192-event-recovery"]["result"] == {"state": terminal},
            "Complete recovered state differs from actual direct transitions")
    for name in ("event-capacity-before-clock-and-invalid-next-root",
                 "event-capacity-before-otherwise-valid-rotation", "recovered-event-limit-before-clock"):
        require(observations[name]["result"]["error"] == "HistoryFull" and observations[name]["state"] == terminal,
                "Original event-limit priority or refusal atomicity differs")
    excess = cases["recovery-8193-before-bootstrap-and-pin"]
    require(len(excess["events"]) == 8193 and excess["events"] == journal + [journal[-1]]
            and excess["pin"] == "00" * 32
            and observations[excess["id"]]["result"]["error"] == "HistoryFull", "Recovery input cap differs")
    return {"status": "PASS", "cases": 8266, "accepted_root_rotations": 56, "accepted_releases": 8145,
            "refusals": 54, "recoveries": 13, "successful_recoveries": 4, "current_checks": 9,
            "natural_retired_keys": 4096, "full_replayed_events": 8192}


def validate(directory, *, current_source=True):
    from hia.platform.pq_release_rotation.qualification import readback, readback_controls, native_readback
    out = Path(directory)
    proof = readback.document(out, "report.json")
    require(proof["schema"] == "trnm.pq-release-rotation-qualification.v1" and proof["status"] == "PASS",
            "Incomplete rotation/recovery qualification")
    require(proof["limits"] == LIMITS and proof["open_scope"] == OPEN, "Rotation scope/limits changed")
    before = readback.document(out, "source-before.json")
    transition.initial.require_qualification_sources(before)
    require(before == readback.document(out, "source-after.json") == proof["source_inputs"] == proof["source_after"],
            "Rotation source closure changed")
    if current_source:
        require_source_pins()
        require(sources() == before, "Current rotation source differs from evidence")
    for name, expected in before.items():
        require_identity(out / "source" / name, expected)
    require(native_readback.validate(out, before, IMAGE, OBJECT) == proof["retained_native_build"],
            "Fresh native build readback differs")
    require(readback.original_execution(out, before) == proof["retained_original_execution"],
            "Original retained execution summary differs")
    require(readback.native_controls(out, IMAGE) == proof["retained_native_controls"],
            "Native retained control summary differs")
    require(readback.corpus_execution(out, IMAGE) == proof["comparison"], "Complete root/recovery comparison differs")
    require(readback.outer_execution(out) == proof["retained_outer_execution"], "Actual qualification commands differ")
    require(readback_controls.validate(out / "readback-controls") == proof["readback_controls"],
            "Retained evidence mutation controls differ")
    readback.retained_inventory(out, proof["retained_files"])
    require(proof["image"] == IMAGE and proof["full_original"]["tests"] == 343
            and proof["full_original"]["doctests"] == 2, "Crypto prerequisite or native image differs")
    require(proof["full_original"]["report"] == file_identity(out / "full-original/report.json"),
            "Retained crypto prerequisite report differs")
    require(proof["actual_public_original_and_native"] is True and proof["runtime_host_business_proxy"] is False,
            "Wrong native runtime boundary")
    require(proof["source_integrity_controls"] == readback.source_controls(out),
            "Source-control summary differs")
    return proof
