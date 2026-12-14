"""Exact source and complete test domains for the private/read/CAS Worker."""
from pathlib import Path
import re

from hia.platform.worker_ingress_consumer_v1 import contract as read_consumer
from . import transform

original = read_consumer.original
ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-private-ingress-replace-qualification.v2"
PACKAGE_SCHEMA = "trnm.worker-private-ingress-replace-package.v2"
SUITES = original.SUITES
COUNTS = {"reference": dict(zip(SUITES, (390, 5, 5))),
          "candidate": dict(zip(SUITES, (412, 5, 5)))}
DEADLINES, RUST_NEEDED = original.DEADLINES, original.RUST_NEEDED
require, identity, read, save = (original.require, original.identity,
                                original.read_source, original.save)
read_source = read


def capture(root, role):
    result = original.capture(root, role)
    prefix = transform.OWN
    own = {name: value for name, value in result["sources"].items() if name.startswith(prefix)}
    require(all(prefix + name in own for name in (
        "transform.py", "build.rs", "package.py", "native.py", "adapter.rs", "regression_tests.rs",
        "contract.py", "worker.py", "qualify.py", "README.md")), "Incomplete CAS qualifier source")
    result["retained_private_qualifier_sources"] = result["qualifier_sources"]
    result["qualifier_sources"] = own
    return result


def additions(root):
    previous = read_consumer.additions(root)
    raw = read(root, transform.OWN + "regression_tests.rs")
    current = re.findall(rb"(?m)^fn (native_ingress_save_[a-z0-9_]+)\(", raw)
    require(len(current) == len(set(current)) == 8, "The exact eight CAS test additions changed")
    return sorted(previous + ["ingress_replace_consumer_v2::regression_tests::" + name.decode()
                              for name in current])


def effective_admission(root, role):
    if role == "reference":
        return original.reference_admission(root)
    require(role == "candidate", "Unknown CAS Worker source role")
    frozen = original.manifest(root)
    data = original.original.unique_json(read(root, transform.ARTIFACT_ROOT + "manifest.json"))
    require(data["schema"] == PACKAGE_SCHEMA and data["profile"] == transform.PROFILE_VALUE,
            "Unexpected private/read/CAS native package")
    require(len(data["candidate_sources"]) == 12
            and set(data["archives"]) == set(data["scripts"]) == {"private", "ingress", "replace"},
            "CAS source or artifact role roster changed")
    effective = {**data["sources"], **data["candidate_sources"]}
    for name, wanted in effective.items():
        require(identity(read(root, name)) == wanted, "CAS effective source drift: " + name)
    restored = transform.inverse({name: read(root, name) for name in data["candidate_sources"]})
    require(set(restored) == set(transform.private.ORIGINALS), "CAS original inverse roster changed")
    for name, wanted in frozen["sources"].items():
        observed = identity(restored[name]) if name in restored else identity(read(root, name))
        require(observed == wanted, "A frozen private v6 input changed: " + name)
    native = data["native"]
    replace_objects = native["replace_native_object_count"]
    replace_globals = native["components"]["replace"]["defined_globals"]
    require(type(replace_objects) is int and replace_objects > 0 and replace_globals
            and native["private_native_object_count"] == 19
            and native["ingress_native_object_count"] == 6
            and native["native_object_count"] == 25 + replace_objects
            and len(native["defined_globals"]) == 60 + len(replace_globals),
            "Incomplete actual private/read/CAS native owner roster")
    return {"schema": SCHEMA, "role": role, "source_count": len(effective),
            "sources": effective, "manifest": identity(read(root, transform.ARTIFACT_ROOT + "manifest.json")),
            "artifacts": {name: identity(read(root, name)) for name in transform.ARTIFACT_NAMES},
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
                "Complete original and CAS test-name relation differs: " + name)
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
            "equal_failures_are_acceptance": False, "retained_private_and_read_gates_modified": False}
