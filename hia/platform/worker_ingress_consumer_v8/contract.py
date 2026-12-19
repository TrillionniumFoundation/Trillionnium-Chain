"""Exact source and full test domains for the eight-owner ordinary Worker."""
from pathlib import Path
import re

from hia.platform.worker_ingress_consumer_v5 import contract as ack_consumer
from hia.platform.worker_ingress_consumer_v6 import contract as log_consumer
from hia.platform.worker_ingress_consumer_v7 import contract as lookup_consumer
from hia.platform.worker_journal_ack_lookup_v2 import contract as lookup_owner
from . import transform

original = ack_consumer.original
ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-qualification.v8"
PACKAGE_SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-package.v8"
ROLES = ("private", "ingress", "replace", "flush", "task_lock", "ack", "log", "ack_lookup")
SUITES = original.SUITES
COUNTS = {"reference": dict(zip(SUITES, (390, 5, 5))),
          "candidate": dict(zip(SUITES, (451, 5, 5)))}
DEADLINES, RUST_NEEDED = original.DEADLINES, original.RUST_NEEDED
FLUSH_TEST_PREFIX = ack_consumer.FLUSH_TEST_PREFIX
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
LOG_TEST_PREFIX = "flush_submission::native_log_append::"
LOG_AUTHENTIC_TEST_PREFIX = LOG_TEST_PREFIX + "authentic_error_tests::"
LOG_AUTHENTIC_TESTS = sorted(LOG_AUTHENTIC_TEST_PREFIX + name for name in (
    "event_same_read_json_error_survives_unlinked_path",
    "progress_same_read_utf8_error_survives_replaced_path",
    "mixed_ack_log_failure_owners_keep_independent_views",
    "concurrent_ack_event_progress_calls_share_one_native_cache_gate",
))
RETAINED_LOG_TESTS = sorted(LOG_TEST_PREFIX + "consumer_tests::" + name for name in (
    "flush_all_early_progress_branches_match_original_bytes_and_clock_counts",
    "flush_all_early_progress_errors_preserve_original_effect_order",
    "flush_processing_error_prevents_command_ack_and_later_timestamps",
    "flush_terminal_states_write_event_final_progress_and_three_original_timestamps",
    "flush_ingress_failure_keeps_ack_and_prevents_event_and_final_progress",
    "flush_event_failure_keeps_ack_and_ingress_before_final_progress",
    "flush_final_progress_failure_keeps_ack_ingress_event_and_three_calls",
))
LOG_PUBLIC = [
    "trnm_worker_journal_append_log_borrowed_v2",
    "trnm_worker_journal_log_append_event_v2",
    "trnm_worker_journal_log_append_progress_v2",
]
LOG_GLOBALS = sorted(LOG_PUBLIC + ["wjla2_encode_hia"])
LOG_IMPORTS = ["trnm_worker_journal_append_v2"]
LOOKUP_MEMBERS = tuple(lookup_owner.MEMBERS)
LOOKUP_GLOBALS = list(lookup_owner.GLOBALS)
LOOKUP_PUBLIC = list(lookup_owner.PUBLIC)
LOOKUP_IMPORTS = list(lookup_owner.RUNTIME_IMPORTS)
LOOKUP_TEST_PREFIX = "native_ack_lookup_v2::authentic_tests::"
LOOKUP_TESTS = sorted(LOOKUP_TEST_PREFIX + name for name in (
    "accepted_projection_preserves_exact_status_and_unsigned_ids",
    "direct_membership_rereads_and_rejects_late_malformed_records",
    "same_read_typed_errors_survive_unlinked_original_path",
    "same_read_utf8_error_survives_replaced_original_path",
    "interleaved_set_and_failure_owners_keep_independent_views",
    "ordinary_reader_errors_preserve_original_types_and_context",
    "concurrent_load_and_direct_queries_share_lookup_image_gate",
    "actual_flush_lock_after_query_observes_new_accepted_ack",
))
RECORDS_TEST_PREFIX = "native_ack_lookup_v2::records::authentic_tests::"
RECORDS_TESTS = sorted(RECORDS_TEST_PREFIX + name for name in (
    'complete_fields_options_and_original_record_order_match',
    'original_sequence_unknown_and_line_domains_have_no_fixture_caps',
    'full_original_limits_allow_a_decoded_view_larger_than_raw_limit',
    'late_typed_failure_precedes_complete_persisted_hash_resolution',
    'actual_failed_read_errors_survive_path_change_and_owner_release',
    'record_set_and_failure_owners_keep_independent_lifetimes',
    'persisted_reverse_resolution_matches_the_independent_original',
    'concurrent_complete_reads_share_the_existing_lookup_image_gate',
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
        "worker.py", "qualify.py", "README.md")), "Incomplete eight-owner qualifier source")
    result["retained_private_qualifier_sources"] = result["qualifier_sources"]
    result["qualifier_sources"] = own
    return result


def additions(root):
    retained = lookup_consumer.additions(root)
    source = transform.records_adapter(root)
    marker = b"#[cfg(test)]\nmod authentic_tests {"
    require(source.count(marker) == 1, "Complete Ack record test module changed")
    before, body = source.split(marker)
    require(b"#[test]" not in before, "Unbound complete Ack record test module")
    names = re.findall(rb"(?m)^    #\[test\]\n    fn ([a-z0-9_]+)\(\) \{", body)
    current = sorted(RECORDS_TEST_PREFIX + name.decode() for name in names)
    require(len(names) == len(set(names)) == 8 and current == RECORDS_TESTS,
            "The eight complete Ack record regression names changed")
    require(len(retained) == len(set(retained)) == 53 and not set(retained) & set(current),
            "Retained and complete Ack record regression domains overlap")
    result = sorted(retained + current)
    require(len(result) == len(set(result)) == 61, "Complete Ack test names overlap")
    return result


def native_roster(native):
    """Reconcile the seven actual complete member/global/public/import domains."""
    require(native["status"] == "PASS" and native["source_unchanged"]
            and set(native["components"]) == set(ROLES),
            "Eight-owner native construction is incomplete")
    counts = {role: native[role + "_native_object_count"] for role in ROLES}
    require(all(type(value) is int and value > 0 for value in counts.values())
            and counts == {"private": 19, "ingress": 6, "replace": 4,
                           "flush": 1, "task_lock": 2, "ack": 6, "log": 2,
                           "ack_lookup": len(LOOKUP_MEMBERS)}
            and native["native_object_count"] == sum(counts.values()) == 40 + len(LOOKUP_MEMBERS),
            "Complete actual private/read/CAS/flush/task-lock/Ack/Log/lookup member roster changed")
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
            and globals_by_role["log"] == LOG_GLOBALS
            and native["components"]["log"]["public"] == LOG_PUBLIC
            and native["components"]["log"]["runtime_imports"] == LOG_IMPORTS
            and set(LOG_IMPORTS) <= set(globals_by_role["ack"])
            and globals_by_role["ack_lookup"] == LOOKUP_GLOBALS
            and native["components"]["ack_lookup"]["public"] == LOOKUP_PUBLIC
            and native["components"]["ack_lookup"]["runtime_imports"] == LOOKUP_IMPORTS
            and len(combined) == len(set(combined)) == 95 + len(LOOKUP_GLOBALS)
            and native["defined_globals"] == combined,
            "The complete eight-owner native globals, public entries or imports differ")
    imports = {role: native["components"][role]["runtime_imports"] for role in ROLES}
    require(all(isinstance(rows, list) and rows == sorted(set(rows))
                for rows in imports.values()), "Invalid native component import roster")
    providers = {name: role for role, names in globals_by_role.items() for name in names}
    resolved = {role: {name: providers[name] for name in names if name in providers}
                for role, names in imports.items() if set(names) & set(providers)}
    require(resolved == native["resolved_native_dependencies"] == {
        "log": {"trnm_worker_journal_append_v2": "ack"}},
        "The sole native dependency must be the actual Log to Ack append reference")
    external = sorted({name for rows in imports.values() for name in rows} - set(combined))
    require(native["runtime_imports"] == external and not set(LOG_IMPORTS) & set(external),
            "The Log append dependency was not resolved by the one shared Ack owner")
    return {"objects_by_role": counts, "native_objects": sum(counts.values()),
            "globals_by_role": {role: len(rows) for role, rows in globals_by_role.items()},
            "native_globals": len(combined), "roles": list(ROLES),
            "external_imports": external, "log_native_imports_resolved_by_ack": list(LOG_IMPORTS)}


def effective_admission(root, role):
    if role == "reference":
        return original.reference_admission(root)
    require(role == "candidate", "Unknown eight-owner Worker source role")
    frozen = original.manifest(root)
    data = original.original.unique_json(read(root, transform.ARTIFACT_ROOT + "manifest.json"))
    require(data["schema"] == PACKAGE_SCHEMA and data["profile"] == transform.PROFILE_VALUE
            and data["feature"] == transform.FEATURE,
            "Unexpected private/read/CAS/flush/task-lock/Ack/Log/lookup native package")
    require(len(data["candidate_sources"]) == transform.SOURCE_COUNT
            and set(transform.ORIGINALS) <= set(data["candidate_sources"])
            and set(data["overwritten_reference_sources"]) == set(transform.ORIGINALS)
            and set(data["archives"]) == set(data["scripts"]) == set(ROLES),
            "Eight-owner source or artifact role roster changed")
    effective = {**data["sources"], **data["candidate_sources"]}
    for name, wanted in effective.items():
        require(identity(read(root, name)) == wanted, "Eight-owner effective source drift: " + name)
    restored = transform.inverse({name: read(root, name) for name in data["candidate_sources"]})
    require(set(restored) == set(transform.ORIGINALS) and len(restored) == 7,
            "Eight-owner inverse does not recover the exact seven originals")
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
                "Complete original and eight-owner test-name relation differs: " + name)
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
