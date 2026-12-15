"""Exact source and complete test domains for measured persisted Ack values."""
from pathlib import Path
import re

from hia.platform.worker_ingress_consumer_v8 import contract as previous
from . import transform

original = previous.original
ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-persisted-values-qualification.v9"
PACKAGE_SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-persisted-values-package.v9"
ROLES = previous.ROLES + ("persisted",)
SUITES = original.SUITES
COUNTS = {"reference": dict(previous.COUNTS["reference"]),
          "candidate": dict(zip(SUITES, (458, 5, 5)))}
DEADLINES, RUST_NEEDED = original.DEADLINES, original.RUST_NEEDED
RETAINED_LOG_TESTS = previous.RETAINED_LOG_TESTS
PERSISTED_GLOBALS = sorted(transform.SYMBOLS.values())
PERSISTED_TEST_PREFIX = "native_ack_lookup_v2::persisted::authentic_tests::"
PERSISTED_TESTS = sorted(PERSISTED_TEST_PREFIX + name for name in (
    "reverse_independent_slots_match_the_original_resolver",
    "unicode_receipts_and_full_opaque_values_match_original",
    "dynamic_lengths_exceed_the_old_fixed_span_domains",
    "measurement_ignores_unrelated_fields_and_other_tasks",
    "owned_results_survive_the_actual_input_owner_release",
    "missing_empty_and_ordinary_read_errors_match_original",
    "concurrent_resolution_keeps_independent_owners_and_workspace",
))
require, identity, read, save = (original.require, original.identity,
                                original.read_source, original.save)
read_source = read


def capture(root, role):
    result = original.capture(root, role)
    prefix = transform.OWN
    own = {name: value for name, value in result["sources"].items() if name.startswith(prefix)}
    require(all(prefix + name in own for name in (
        "transform.py", "build.rs", "package.py", "native.py", "contract.py",
        "worker.py", "qualify.py", "README.md", "rust_boundary.rs",
        "records_extension.rs", "worker_adapter.rs")), "Incomplete persisted-value qualifier source")
    result["retained_private_qualifier_sources"] = result["qualifier_sources"]
    result["qualifier_sources"] = own
    return result


def native_roster(native):
    require(native["status"] == "PASS" and native["source_unchanged"]
            and set(native["components"]) == set(ROLES),
            "Persisted-value native composition is incomplete")
    part = native["components"]["persisted"]
    require(native["persisted_native_object_count"] == 2
            and part["defined_globals"] == part["public"] == PERSISTED_GLOBALS
            and part["runtime_imports"] == [], "Measured persisted-value native roster changed")
    retained = dict(native)
    retained["components"] = {role: native["components"][role] for role in previous.ROLES}
    retained["native_object_count"] = native["native_object_count"] - 2
    retained["defined_globals"] = sorted(name for role in previous.ROLES
                                         for name in native["components"][role]["defined_globals"])
    old = previous.native_roster(retained)
    combined = sorted(retained["defined_globals"] + PERSISTED_GLOBALS)
    public = sorted(name for role in ROLES for name in native["components"][role]["public"])
    require(len(combined) == len(set(combined)) == 116
            and native["defined_globals"] == combined
            and native["public"] == sorted(set(public))
            and native["native_object_count"] == old["native_objects"] + 2 == 49,
            "Complete persisted-value native public/global/object domain differs")
    return {**old,
            "objects_by_role": {**old["objects_by_role"], "persisted": 2},
            "native_objects": 49,
            "globals_by_role": {**old["globals_by_role"], "persisted": 2},
            "native_globals": 116, "roles": list(ROLES)}


def additions(root):
    retained = previous.additions(root)
    source = read(root, transform.ADAPTER)
    marker = b"#[cfg(test)]\nmod authentic_tests {"
    require(source.count(marker) == 1, "Persisted Ack test module changed")
    before, body = source.split(marker)
    require(b"#[test]" not in before, "Unbound persisted Ack test module")
    names = re.findall(rb"(?m)^    #\[test\]\n    fn ([a-z0-9_]+)\(\) \{", body)
    current = sorted(PERSISTED_TEST_PREFIX + name.decode() for name in names)
    require(len(names) == len(set(names)) == 7 and current == PERSISTED_TESTS,
            "The seven persisted Ack regression names changed")
    require(len(retained) == len(set(retained)) == 61 and not set(retained) & set(current),
            "Retained and persisted Ack regression domains overlap")
    result = sorted(retained + current)
    require(len(result) == len(set(result)) == 68, "Persisted Ack test names overlap")
    return result


def effective_admission(root, role):
    if role == "reference":
        return original.reference_admission(root)
    require(role == "candidate", "Unknown persisted-value Worker source role")
    frozen = original.manifest(root)
    data = original.original.unique_json(read(root, transform.ARTIFACT_ROOT + "manifest.json"))
    require(data["schema"] == PACKAGE_SCHEMA and data["profile"] == transform.PROFILE_VALUE
            and data["feature"] == transform.FEATURE,
            "Unexpected private/read/CAS/flush/task-lock/Ack/Log/lookup/persisted-value native package")
    require(len(data["candidate_sources"]) == transform.SOURCE_COUNT
            and set(transform.ORIGINALS) <= set(data["candidate_sources"])
            and set(data["overwritten_reference_sources"]) == set(transform.ORIGINALS)
            and set(data["archives"]) == set(data["scripts"]) == set(ROLES),
            "Persisted-value source or artifact role roster changed")
    effective = {**data["sources"], **data["candidate_sources"]}
    for name, wanted in effective.items():
        require(identity(read(root, name)) == wanted, "Persisted-value effective source drift: " + name)
    restored = transform.inverse({name: read(root, name) for name in data["candidate_sources"]}, root)
    require(set(restored) == set(transform.ORIGINALS) and len(restored) == 7,
            "Persisted-value inverse does not recover the exact seven originals")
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
                "Complete original and persisted-value test-name relation differs: " + name)
        if name == "trnm-worker-agent":
            require(set(RETAINED_LOG_TESTS) <= set(old) & set(new)
                    and not set(RETAINED_LOG_TESTS) & set(extra),
                    "The seven original Log tests are absent from the actual baseline")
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
