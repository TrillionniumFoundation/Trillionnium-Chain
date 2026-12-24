"""Exact source and full test domains for the private/read/CAS/flush/task-lock/Ack Worker."""
from pathlib import Path
import re

from hia.platform.worker_ingress_consumer_v4 import contract as task_lock_consumer
from . import transform

original = task_lock_consumer.original
ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-qualification.v5"
PACKAGE_SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-package.v5"
ROLES = ("private", "ingress", "replace", "flush", "task_lock", "ack")
SUITES = original.SUITES
COUNTS = {"reference": dict(zip(SUITES, (390, 5, 5))),
          "candidate": dict(zip(SUITES, (431, 5, 5)))}
DEADLINES, RUST_NEEDED = original.DEADLINES, original.RUST_NEEDED
FLUSH_TEST_PREFIX = task_lock_consumer.FLUSH_TEST_PREFIX
TASK_LOCK_TEST_PREFIX = "flush_submission::native_task_lock::tests::"
TASK_LOCK_PUBLIC = ["trnm_worker_task_lock_acquire_v1", "trnm_worker_task_lock_release_v1",
                    "trnm_worker_task_lock_snapshot_v1"]
TASK_LOCK_GLOBALS = TASK_LOCK_PUBLIC + ["wtl_path_hia"]
ACK_TEST_PREFIX = "flush_submission::native_ack_append::"
ACK_AUTHENTIC_TEST_PREFIX = ACK_TEST_PREFIX + "authentic_error_tests::"
ACK_PUBLIC = [
    "trnm_worker_journal_append_ack_borrowed_v2",
    "trnm_worker_journal_append_ack_v2",
    "trnm_worker_journal_append_diagnostic_context_v2",
    "trnm_worker_journal_append_diagnostic_release_v2",
    "trnm_worker_journal_append_diagnostic_view_v2",
    "trnm_worker_journal_append_v2",
]
ACK_GLOBALS = sorted(ACK_PUBLIC + [
    "wja2_policy_hia", "wja2_reader_image", "wja2_reader_state",
    "wjaa2_encode_hia", "wjaa2_millis_hia", "wjaa2_now_ms",
])
ACK_IMPORTS = ["__errno_location", "clock_gettime"]
require, identity, read, save = (original.require, original.identity,
                                original.read_source, original.save)
read_source = read


def capture(root, role):
    result = original.capture(root, role)
    prefix = transform.OWN
    own = {name: value for name, value in result["sources"].items() if name.startswith(prefix)}
    require(all(prefix + name in own for name in (
        "transform.py", "build.rs", "package.py", "native.py", "contract.py",
        "worker.py", "qualify.py", "README.md")), "Incomplete six-owner qualifier source")
    result["retained_private_qualifier_sources"] = result["qualifier_sources"]
    result["qualifier_sources"] = own
    return result


def additions(root):
    previous = task_lock_consumer.additions(root)
    raw = transform.ack_adapter(root)
    modules = list(re.finditer(
        rb"(?m)^mod (error_tests|consumer_tests|authentic_error_tests) \{", raw))
    require([row.group(1) for row in modules] ==
            [b"error_tests", b"consumer_tests", b"authentic_error_tests"],
            "The retained/new Ack regression module boundaries changed")
    current = []
    for index, row in enumerate(modules):
        end = modules[index + 1].start() if index + 1 < len(modules) else len(raw)
        names = re.findall(rb"(?m)^    #\[test\]\n    fn ([a-z0-9_]+)\(\) \{",
                           raw[row.end():end])
        require(len(names) == len(set(names)) == (1, 3, 4)[index],
                "The four retained plus four same-read Ack test additions changed")
        current.extend(ACK_TEST_PREFIX + row.group(1).decode() + "::" + name.decode()
                       for name in names)
    require(len(previous) == len(set(previous)) == 33 and len(current) == 8,
            "The retained thirty-three plus eight Ack additions changed")
    result = sorted(previous + current)
    require(len(result) == len(set(result)) == 41, "Six-owner test names overlap")
    return result


def native_roster(native):
    """Reconcile the six actual complete member/global/public/import domains."""
    require(native["status"] == "PASS" and native["source_unchanged"]
            and set(native["components"]) == set(ROLES),
            "Six-owner native construction is incomplete")
    counts = {role: native[role + "_native_object_count"] for role in ROLES}
    require(all(type(value) is int and value > 0 for value in counts.values())
            and counts == {"private": 19, "ingress": 6, "replace": 4,
                           "flush": 1, "task_lock": 2, "ack": 6}
            and native["native_object_count"] == sum(counts.values()) == 38,
            "Complete actual private/read/CAS/flush/task-lock/Ack member roster changed")
    globals_by_role = {role: native["components"][role]["defined_globals"] for role in ROLES}
    require(all(isinstance(rows, list) and rows == sorted(set(rows)) and rows
                for rows in globals_by_role.values()), "Invalid native component global roster")
    combined = sorted(name for rows in globals_by_role.values() for name in rows)
    require(len(globals_by_role["private"]) == 43 and len(globals_by_role["ingress"]) == 17
            and len(globals_by_role["replace"]) == 14
            and globals_by_role["flush"] == ["trnm_worker_ingress_flush_update_hia_v1"]
            and globals_by_role["task_lock"] == TASK_LOCK_GLOBALS
            and native["components"]["task_lock"]["public"] == TASK_LOCK_PUBLIC
            and native["components"]["task_lock"]["runtime_imports"] == []
            and globals_by_role["ack"] == ACK_GLOBALS
            and native["components"]["ack"]["public"] == ACK_PUBLIC
            and native["components"]["ack"]["runtime_imports"] == ACK_IMPORTS
            and len(combined) == len(set(combined)) == 91
            and native["defined_globals"] == combined,
            "The complete six-owner native globals, public entries or imports differ")
    return {"objects_by_role": counts, "native_objects": sum(counts.values()),
            "globals_by_role": {role: len(rows) for role, rows in globals_by_role.items()},
            "native_globals": len(combined), "roles": list(ROLES)}


def effective_admission(root, role):
    if role == "reference":
        return original.reference_admission(root)
    require(role == "candidate", "Unknown six-owner Worker source role")
    frozen = original.manifest(root)
    data = original.original.unique_json(read(root, transform.ARTIFACT_ROOT + "manifest.json"))
    require(data["schema"] == PACKAGE_SCHEMA and data["profile"] == transform.PROFILE_VALUE
            and data["feature"] == transform.FEATURE,
            "Unexpected private/read/CAS/flush/task-lock/Ack native package")
    require(len(data["candidate_sources"]) == 17
            and set(transform.ORIGINALS) <= set(data["candidate_sources"])
            and set(data["overwritten_reference_sources"]) == set(transform.ORIGINALS)
            and set(data["archives"]) == set(data["scripts"]) == set(ROLES),
            "Six-owner source or artifact role roster changed")
    effective = {**data["sources"], **data["candidate_sources"]}
    for name, wanted in effective.items():
        require(identity(read(root, name)) == wanted, "Six-owner effective source drift: " + name)
    restored = transform.inverse({name: read(root, name) for name in data["candidate_sources"]})
    require(set(restored) == set(transform.ORIGINALS) and len(restored) == 7,
            "Six-owner inverse does not recover the exact seven originals")
    for name in transform.ORIGINALS:
        require(identity(restored[name]) == data["sources"][name]
                == data["overwritten_reference_sources"][name],
                "An overwritten reference identity differs: " + name)
    for name, wanted in frozen["sources"].items():
        observed = identity(restored[name]) if name in restored else identity(read(root, name))
        require(observed == wanted, "A frozen private v6 input changed: " + name)
    roster = native_roster(data["native"])
    return {"schema": SCHEMA, "role": role, "source_count": len(effective),
            "sources": effective, "manifest": identity(read(root, transform.ARTIFACT_ROOT + "manifest.json")),
            "artifacts": {name: identity(read(root, name)) for name in transform.ARTIFACT_NAMES},
            "native_roster": roster, "recovered_original_count": len(restored),
            "original_private_manifest_unchanged": True, "complete_inverse_verified": True}


def compare(reference, candidate, added):
    suites = {}
    accepted = reference.get("status") == candidate.get("status") == "PASS"
    for name in SUITES:
        left, right = reference["suites"][name], candidate["suites"][name]
        old, new = left["roster"], right["roster"]
        extra = added if name == "trnm-worker-agent" else []
        require(len(old) == len(set(old)) == COUNTS["reference"][name]
                and len(new) == len(set(new)) == COUNTS["candidate"][name]
                and set(new) == set(old) | set(extra) and not set(old) & set(extra),
                "Complete original and six-owner test-name relation differs: " + name)
        first, second = left["execution"], right["execution"]
        complete = first["complete_roster_executed"] and second["complete_roster_executed"]
        old_failed, new_failed = set(first["failed_names"]), set(second["failed_names"])
        equal = complete and old_failed == new_failed & set(old)
        extra_pass = complete and not new_failed & set(extra)
        passed = all(run["status"] == "PASS" and run["exit_code"] == 0
                     and not run["timed_out"] and run["complete_roster_executed"]
                     and run["passed"] == len(roster) and run["failed"] == 0
                     and not run["failed_names"] for run, roster in ((first, old), (second, new)))
        accepted = accepted and equal and extra_pass and passed
        suites[name] = {"original_count": len(old), "candidate_count": len(new),
                        "complete_rosters_executed": complete, "original_outcomes_equal": equal,
                        "original_failed_names": sorted(old_failed), "candidate_failed_names": sorted(new_failed),
                        "added_tests": extra, "added_tests_passed": extra_pass,
                        "both_complete_suites_passed": passed}
    return {"suites": suites, "full_worker_accepted": bool(accepted),
            "equal_failures_are_acceptance": False, "retained_qualifiers_modified": False,
            "older_source_pair_results_reused": False}
