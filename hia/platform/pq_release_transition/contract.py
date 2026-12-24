"""Exact source/image binding and complete original/native history readback."""
from pathlib import Path
import hashlib
import json
from hia.platform.pq_release_owner import contract as initial

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
IMAGE = {"bytes": 1089976, "sha256": "9a71ab9052492df11fa2d6b8355a6c2e7def1a8e43f8e57a85752900fb0d2e3c"}
OBJECT = {"bytes": 12672, "sha256": "e2c1b000de8899ec1b4370f58b616fe139687e1a5cd31787017c55f92d7a1bc7"}
COUNTS = {"rows": 8309, "resets": 4, "accepts": 8287, "checks": 18, "accepted": 8205,
          "refused": 82, "actual_signatures": 8229, "unique_history_accepts": 4096,
          "retained_content_renewals": 4096}
LIMITS = {"retained_role_content_pairs": 4096, "accepted_events": 8192,
          "keys_per_role": 16, "metadata_message_bytes": 184, "typed_metadata_bytes": 184,
          "mutable_owner_bytes": 164352, "fixture_wall_seconds": 480,
          "native_replay_wall_seconds": 240, "original_observer_wall_seconds": 240}
OPEN = {"whole_chain_native": False, "node_integration_complete": False,
        "retirement_accepted": False, "production_activation": False, "whole_ci": False,
        "complete_release_authority": False, "root_rotation_ported": False,
        "recovery_ported": False, "accept_bundle_ported": False, "durable_authority_ported": False,
        "constant_time_qualified": False, "allocation_failure_equivalence_qualified": False}
require = initial.require
identity = initial.identity
file_identity = initial.file_identity
require_identity = initial.require_identity


def require_source_pins(root=ROOT):
    initial.require_source_pins(root)
    pins = json.loads((HERE / "source-pins.json").read_text())
    for name, expected in pins.items():
        require(file_identity(root / name)["sha256"] == expected, "Transition source changed: " + name)


def sources():
    paths = set(initial.sources())
    paths.update("hia/platform/pq_auth/" + name for name in (
        "README.md", "emit_owned.py", "owned.map", "owned_emitter.hepta", "owned_exports.json", "pq_auth.h"))
    paths.update("hia/src/crypto/" + name for name in (
        "pq_auth_owner.hepta", "pq_auth_verify.hepta", "pq_frame.hepta", "pq_profile_auth.hepta", "sha256_stream.hepta"))
    paths.add("hia/tests/test_pq_release_transition.py")
    for path in HERE.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            paths.add(path.relative_to(ROOT).as_posix())
    return {name: file_identity(ROOT / name) for name in sorted(paths)}


def compare(original, native, inputs):
    require(len(inputs) == len(original) == len(native) == COUNTS["rows"], "Incomplete transition history")
    names = [row["id"] for row in inputs]
    require(len(set(names)) == len(names), "Duplicate transition case")
    require([row["id"] for row in original] == names == [row["id"] for row in native], "Changed history ordering")
    accepted = refused = checks = resets = 0
    for expected, observed, case in zip(original, native, inputs, strict=True):
        require(expected == observed, "Original/native transition differs: " + case["id"])
        if case["kind"] == "reset":
            resets += 1
            require(expected["state"]["versions"] == [0] * 4 and expected["state"]["current"] == [None] * 4,
                    "Initial state differs")
            continue
        error = case["expected_error"]
        if error is not None:
            require(expected["result"] == {"error": error, "display": "PQ release rejected: " + error},
                    "Independent original error expectation differs: " + case["id"])
        else:
            require("error" not in expected["result"], "Expected genuine transition/check success")
        if case["kind"] == "check":
            checks += 1
            if error is None:
                require(expected["result"] == {"ok": True}, "Incomplete check result")
        else:
            require(case["kind"] == "accept", "Unknown corpus operation")
            require(expected["message"] == case["message"] and len(bytes.fromhex(case["message"])) == 184,
                    "Actual original signing message differs")
            if error is not None:
                refused += 1
            else:
                accepted += 1
                meta = case["metadata"]
                require(expected["result"]["role"] == meta["role"]
                        and expected["result"]["version"] == meta["version"]
                        and expected["result"]["content"] == meta["content"], "Incomplete accepted observation")
                require(expected["result"]["checkpoint"] == expected["state"]["checkpoint"], "Frontier publication differs")
    require((resets, checks, accepted, refused) == (4, 18, 8205, 82), "Incomplete operation roster")
    by_name = {row["id"]: row for row in original}
    for prefix in ("history-unique-", "history-renewal-"):
        require(all(prefix + str(index) in by_name for index in range(4096)), "Truncated natural history")
    last_unique = by_name["history-unique-4095"]["state"]
    last_renewal = by_name["history-renewal-4095"]["state"]
    require(last_unique["versions"] == [0, 4096, 0, 0] and last_renewal["versions"] == [0, 8192, 0, 0],
            "Original capacity was not reached by actual accepts")
    require(last_unique["current"] == last_renewal["current"] and last_unique["checkpoint"] != last_renewal["checkpoint"],
            "Actual same-content renewals were not retained")
    for name in ("event-limit-before-clock-and-shape", "event-limit-before-otherwise-valid"):
        require(by_name[name]["result"]["error"] == "HistoryFull" and by_name[name]["state"] == last_renewal,
                "Event limit priority or atomic refusal changed")
    return {"status": "PASS", "cases": 8309, "accepted_transitions": 8205, "refused_transitions": 82,
            "current_checks": 18, "full_history_unique": 4096, "full_history_renewals": 4096}


def validate(directory, *, current_source=True):
    out = Path(directory)
    proof = json.loads((out / "report.json").read_text())
    require(proof["schema"] == "trnm.pq-release-transition-qualification.v1" and proof["status"] == "PASS",
            "Incomplete transition qualification")
    require(proof["limits"] == LIMITS and proof["open_scope"] == OPEN, "Transition scope/limits changed")
    before = json.loads((out / "source-before.json").read_text())
    initial.require_qualification_sources(before)
    require(before == proof["source_inputs"] == proof["source_after"], "Source closure changed")
    if current_source:
        require_source_pins()
        require(sources() == before, "Current transition source differs from evidence")
    for name, expected in before.items():
        require_identity(out / "source" / name, expected)
    from hia.platform.pq_release_transition.qualification import readback, readback_controls, native_readback
    require(native_readback.validate(out, before, IMAGE, OBJECT) == proof["retained_native_build"],
            "Fresh native build readback summary differs")
    require(readback.original_execution(out, before) == proof["retained_original_execution"],
            "Original retained execution summary differs")
    require(readback.native_controls(out, IMAGE) == proof["retained_native_controls"],
            "Native retained execution summary differs")
    require(readback_controls.validate(out / "readback-controls") == proof["readback_controls"],
            "Retained evidence mutation controls differ")
    readback.retained_inventory(out, proof["retained_files"])
    build = json.loads((out / "native/build.json").read_text())
    require(build["status"] == "PASS" and build["source_before"] == build["source_after"], "Incomplete native build")
    require(build["final_image"] == IMAGE and build["emitted_object"] == build["reference_object"] == OBJECT,
            "Transition native image/object differs")
    require_identity(out / "native/pq-release-transition.so", IMAGE)
    require(len(build["exports"]) == 94 and build["exports"] == sorted(json.loads((HERE / "owned_exports.json").read_text())["exports"]),
            "Native export surface differs")
    require(len(build["native_invocations"]) == 4 and len(build["builds"]) == 1, "Incomplete actual native compiler calls")
    require(build["builds"][0]["name"] == "transition-emitter", "Wrong compiler unit")
    for row in build["native_invocations"] + build["stages"]:
        require(row["exit_code"] == 0 and row["timed_out"] is False, "Native stage failed")
    for row in build["builds"]:
        require(row["receipt"]["claims"]["fallback_used"] is False
                and row["receipt"]["claims"]["python_emitter_used"] is False, "Compiler fallback")
    from hia.platform.pq_release_transition.build import require_initial_receipt
    require_initial_receipt(out / "native/initial-dependency")
    from hia.platform.pq_tuf_owner.build import require_pq_receipt
    require_pq_receipt(json.loads((out / "native/pq-dependency/build.json").read_text()),
                       "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54")
    original = json.loads((out / "original-public/report.json").read_text())
    native = json.loads((out / "native-public/report.json").read_text())
    fixture = json.loads((out / "fixtures/report.json").read_text())
    require(original["status"] == native["status"] == fixture["status"] == "PASS", "Incomplete original/native run")
    require(original["fresh_public_observer_compiled"] is True and original["original_production_bytes_preserved"] is True,
            "Original public caller not freshly compiled")
    require(original["source_after"] == original["artifacts_after"] == "PASS", "Original inputs changed")
    require(original["passed"] == 67 and original["doctests"] == 0, "Incomplete original release tests")
    require(fixture["full_history"] is True and fixture["counts"] == COUNTS, "Incomplete genuine fixture history")
    require(original["cases"] == native["cases"] == 8309 and native["owned_handles_remaining"] == 0,
            "Incomplete observations or live result leak")
    inputs = [json.loads(line) for line in (out / "fixtures/corpus.jsonl").read_bytes().splitlines()]
    first = [json.loads(line) for line in (out / "original-public/observations.jsonl").read_bytes().splitlines()]
    second = [json.loads(line) for line in (out / "native-public/observations.jsonl").read_bytes().splitlines()]
    require(compare(first, second, inputs) == proof["comparison"], "Changed comparison summary")
    controls = json.loads((out / "normal-controls/report.json").read_text())
    require(controls["status"] == "PASS" and controls["controls"] == 11 and len(controls["rows"]) == 11
            and all(row["status"] == "PASS" for row in controls["rows"])
            and controls["owned_handles_remaining"] == 0 and controls["runtime_fault_injection"] is False,
            "Incomplete normal ABI/lifetime controls")
    emitter = json.loads((out / "emitter-controls/report.json").read_text())
    require(emitter["status"] == "PASS" and emitter["controls"] == 10, "Incomplete emitter controls")
    require(proof["full_original"]["tests"] == 343 and proof["full_original"]["doctests"] == 2,
            "Missing complete original crypto prerequisite")
    require(proof["actual_public_original_and_native"] is True and proof["runtime_host_business_proxy"] is False,
            "Wrong runtime authority")
    require(proof["source_integrity_controls"]["status"] == "PASS" and proof["source_integrity_controls"]["controls"] >= 12,
            "Missing negative source/evidence controls")
    return proof
