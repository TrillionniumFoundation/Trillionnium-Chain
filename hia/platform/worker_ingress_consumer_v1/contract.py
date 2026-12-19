"""Actual source and test domains for the joint Worker selection."""
from __future__ import annotations

from pathlib import Path
import re

from hia.platform.worker_private_consumer_v3_qualification import contract as original
from . import transform

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-private-v6-ingress-v3-qualification.v1"
SUITES = original.SUITES
COUNTS = {"reference": dict(zip(SUITES, (390, 5, 5))),
          "candidate": dict(zip(SUITES, (404, 5, 5)))}
DEADLINES = original.DEADLINES
RUST_NEEDED = original.RUST_NEEDED
require, identity, read, save = original.require, original.identity, original.read_source, original.save
read_source = read


def capture(root, role):
    result = original.capture(root, role)
    prefix = "hia/platform/worker_ingress_consumer_v1/"
    own = {name: value for name, value in result["sources"].items() if name.startswith(prefix)}
    require(all(prefix + name in own for name in (
        "transform.py", "build.rs", "package.py", "native.py", "adapter.rs", "regression_tests.rs",
        "contract.py", "worker.py", "qualify.py", "README.md")), "Incomplete joint qualifier source")
    result["retained_private_qualifier_sources"] = result["qualifier_sources"]
    result["qualifier_sources"] = own
    return result


def additions(root):
    old = read(root, "hia/platform/worker_private_consumer_v3/consumer_tests.rs")
    new = read(root, "hia/platform/worker_ingress_consumer_v1/regression_tests.rs")
    first = re.findall(rb"(?m)^fn (private_consumer_[a-z_]+)\(", old)
    second = re.findall(rb"(?m)^fn (native_ingress_[a-z_]+)\(", new)
    require(len(first) == len(set(first)) == 8 and len(second) == len(set(second)) == 6,
            "The exact eight private plus six ingress additions changed")
    return sorted(["private_submission_consumer_tests::" + name.decode() for name in first]
                  + ["ingress_snapshot_consumer_v1::regression_tests::" + name.decode() for name in second])


def effective_admission(root, role):
    if role == "reference":
        return original.reference_admission(root)
    require(role == "candidate", "Unknown joint Worker role")
    frozen = original.manifest(root)
    data = original.original.unique_json(read(root, transform.ARTIFACT_ROOT + "manifest.json"))
    require(data["schema"] == "trnm.worker-private-v6-ingress-v3-package.v1"
            and data["profile"] == transform.PROFILE_VALUE, "Unexpected composed native package")
    effective = {**data["sources"], **data["candidate_sources"]}
    for name, expected in effective.items():
        require(identity(read(root, name)) == expected, "Composed effective source drift: " + name)
    restored = transform.inverse({name: read(root, name) for name in data["candidate_sources"]})
    require(set(restored) == set(transform.private.ORIGINALS), "Composed inverse source roster differs")
    for name, wanted in frozen["sources"].items():
        actual = identity(restored[name]) if name in restored else identity(read(root, name))
        require(actual == wanted, "A frozen private v6 input was replaced: " + name)
    require(data["native"]["native_object_count"] == 25
            and len(data["native"]["defined_globals"]) == 60, "Incomplete composed native owner")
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
                "Complete original and selected test-name relation differs: " + name)
        a, b = left["execution"], right["execution"]
        complete = a["complete_roster_executed"] and b["complete_roster_executed"]
        old_failed, new_failed = set(a["failed_names"]), set(b["failed_names"])
        equal = complete and old_failed == new_failed & set(old)
        extra_pass = complete and not new_failed & set(extra)
        passed = all(result["status"] == "PASS" and result["exit_code"] == 0
                     and not result["timed_out"] and result["complete_roster_executed"]
                     and result["passed"] == len(roster) and result["failed"] == 0
                     and not result["failed_names"] for result, roster in ((a, old), (b, new)))
        accepted = accepted and equal and extra_pass and passed
        suites[name] = {"original_count": len(old), "candidate_count": len(new),
                        "complete_rosters_executed": complete, "original_outcomes_equal": equal,
                        "original_failed_names": sorted(old_failed), "candidate_failed_names": sorted(new_failed),
                        "added_tests": extra, "added_tests_passed": extra_pass,
                        "both_complete_suites_passed": passed}
    return {"suites": suites, "full_worker_accepted": bool(accepted),
            "equal_failures_are_acceptance": False, "retained_private_gate_modified": False}
