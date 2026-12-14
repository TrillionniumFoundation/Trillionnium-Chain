"""Source and outcome controls; these do not substitute for native execution."""
from __future__ import annotations

import copy
import unittest
from unittest import mock

from hia.platform.worker_ingress_consumer_v7 import contract as c, transform

LOG_ADAPTER = transform.WORKER + "src/native_log_append_v2.rs"


class EightOwnerSourceTests(unittest.TestCase):
    def test_seven_exact_originals_and_all_thirty_nine_changed_paths(self):
        original = transform.originals(transform.ROOT)
        effective = transform.preview()
        self.assertEqual(len(original), 7)
        self.assertEqual(set(original), set(transform.ORIGINALS))
        self.assertEqual(len(effective), 21)
        self.assertEqual(transform.inverse(effective), original)
        self.assertEqual({name: transform.read(transform.ROOT, name) for name in original}, original)
        self.assertEqual(len(transform.ARTIFACT_NAMES), 18)
        self.assertFalse(set(effective) & set(transform.ARTIFACT_NAMES))
        self.assertEqual(len(set(effective) | set(transform.ARTIFACT_NAMES)), 39)
        self.assertEqual(set(original) & set(effective), set(original))
        self.assertIn(transform.WORKER + "src/worker_journal_cas_v2.rs", effective)
        self.assertNotIn(transform.WORKER + "src/worker_journal.rs", effective)
        self.assertNotEqual(effective[transform.previous.ack.ADAPTER], original[transform.previous.ack.ADAPTER])
        self.assertEqual(effective[LOG_ADAPTER], transform.previous.log_adapter(transform.ROOT))
        self.assertEqual(effective[transform.previous.ack.GENERATED_ADAPTER],
                         transform.previous.ack.ack_adapter(transform.ROOT))
        self.assertEqual(effective[transform.previous.GENERATED_ACK_BOUNDARY],
                         transform.previous.ack_wrapper(transform.ROOT))
        self.assertEqual(effective[transform.previous.GENERATED_ACK_BOUNDARY],
                         transform.read(transform.ROOT, transform.previous.ack.BOUNDARY)
                         + transform.previous.ack_boundary_suffix())
        baseline_cfg = b'println!("cargo::rustc-cfg=worker_log_consumer_tests");'
        self.assertEqual(original[transform.WORKER + "build.rs"].count(baseline_cfg), 1)
        self.assertEqual(effective[transform.WORKER + "build.rs"].count(baseline_cfg), 1)
        self.assertIn((transform.FEATURE + " = []\n").encode(),
                      effective[transform.WORKER + "Cargo.toml"])
        self.assertNotIn((transform.previous.ack.FEATURE + " = []\n").encode(),
                         effective[transform.WORKER + "Cargo.toml"])
        self.assertEqual(effective[transform.WORKER + "private_submission_v6_build.rs"],
                         transform.read(transform.ROOT, "hia/platform/worker_private_consumer_v3/build.rs"))

    def test_changed_original_flush_body_is_refused(self):
        effective = transform.preview()
        old = b"let Some(_task_lock) = try_acquire_task_lock(ack_log, rec.task_id)? else {"
        new = b"let Some(_task_lock) = try_acquire_task_lock(ack_log, 0)? else {"
        self.assertEqual(effective[transform.previous.ack.ADAPTER].count(old), 1)
        effective[transform.previous.ack.ADAPTER] = effective[transform.previous.ack.ADAPTER].replace(old, new, 1)
        with self.assertRaises(ValueError):
            transform.inverse(effective)

    def test_missing_or_changed_generated_log_source_is_refused(self):
        effective = transform.preview()
        del effective[LOG_ADAPTER]
        with self.assertRaises((KeyError, ValueError)):
            transform.inverse(effective)
        effective = transform.preview()
        effective[LOG_ADAPTER] += b"// unexpected adapter bytes\n"
        with self.assertRaises(ValueError):
            transform.inverse(effective)
        effective = transform.preview()
        del effective[transform.previous.GENERATED_ACK_BOUNDARY]
        with self.assertRaises((KeyError, ValueError)):
            transform.inverse(effective)
        effective = transform.preview()
        effective[transform.previous.GENERATED_ACK_BOUNDARY] += b"// unexpected shared boundary bytes\n"
        with self.assertRaisesRegex(ValueError, "Composed Ack boundary"):
            transform.inverse(effective)

    def test_modified_original_body_cannot_be_recovered(self):
        effective = transform.preview()
        name = transform.WORKER + "src/main.rs"
        effective[name] = effective[name].replace(b"let bytes = worker_journal::read_raw(path)?;",
                                                 b"let bytes = Vec::new();", 1)
        with self.assertRaises(ValueError):
            transform.inverse(effective)

    def test_missing_selection_or_changed_library_is_refused(self):
        effective = transform.preview()
        effective[transform.LIBRARY] += b"// unexpected current source\n"
        with self.assertRaises(ValueError):
            transform.inverse(effective)
        effective = transform.preview()
        effective[transform.previous.ack.ADAPTER] = transform.originals(transform.ROOT)[transform.previous.ack.ADAPTER]
        with self.assertRaises(ValueError):
            transform.inverse(effective)

    def test_exact_fifty_three_additions_exclude_all_seven_original_log_tests(self):
        added = c.additions(transform.ROOT)
        self.assertEqual(len(added), len(set(added)))
        self.assertEqual(len(added), 53)
        self.assertEqual(sum(name.startswith("ingress_snapshot_consumer_v1::") for name in added), 6)
        self.assertEqual(sum(name.startswith("ingress_replace_consumer_v2::") for name in added), 8)
        self.assertEqual(sum(name.startswith("private_submission_consumer_tests::") for name in added), 8)
        self.assertEqual({name.removeprefix(c.FLUSH_TEST_PREFIX) for name in added
                          if name.startswith(c.FLUSH_TEST_PREFIX)}, {
            "native_ingress_all_terminal_transitions_match_original_errors",
            "native_ingress_preserves_all_fields_and_provenance_options",
            "native_ingress_none_and_empty_fields_remain_distinct",
            "native_ingress_no_match_leaves_snapshot_and_digest_unchanged",
            "native_ingress_first_state_error_and_long_display_are_exact",
            "native_ingress_flush_keeps_durable_ack_before_state_failure",
        })
        self.assertEqual({name.removeprefix(c.TASK_LOCK_TEST_PREFIX) for name in added
                          if name.startswith(c.TASK_LOCK_TEST_PREFIX)}, {
            "native_and_original_owners_share_one_inode_lock",
            "native_guard_releases_during_caller_unwind",
            "native_failure_preserves_original_io_and_domain_errors",
            "actual_flush_consumer_observes_original_lock_contention",
            "actual_flush_error_drops_native_guard_before_return",
        })
        self.assertEqual({name.removeprefix(c.ACK_TEST_PREFIX) for name in added
                          if name.startswith(c.ACK_TEST_PREFIX)}, {
            "error_tests::nul_path_error_preserves_all_original_standard_observations",
            "consumer_tests::actual_flush_writes_complete_native_ack_before_followup_effects",
            "consumer_tests::actual_flush_ack_deadline_preserves_history_and_releases_outer_lock",
            "consumer_tests::actual_flush_followup_failure_retains_the_completed_native_ack",
            "authentic_error_tests::same_read_utf8_error_survives_replaced_path",
            "authentic_error_tests::same_read_json_error_keeps_whitespace_after_unlink",
            "authentic_error_tests::independent_failure_owners_release_without_crossing_views",
            "authentic_error_tests::concurrent_safe_ack_calls_share_one_native_cache_gate",
        })
        self.assertEqual(len(c.RETAINED_LOG_TESTS), 7)
        self.assertFalse(set(c.RETAINED_LOG_TESTS) & set(added))
        log_added = [name for name in added if name.startswith(c.LOG_TEST_PREFIX)]
        self.assertEqual(log_added, c.LOG_AUTHENTIC_TESTS)
        self.assertEqual(len(log_added), 4)
        self.assertTrue(all(name.startswith(c.LOG_AUTHENTIC_TEST_PREFIX) for name in log_added))
        lookup_added = [name for name in added if name.startswith(c.LOOKUP_TEST_PREFIX)]
        self.assertEqual(lookup_added, c.LOOKUP_TESTS)
        self.assertEqual(len(lookup_added), 8)
        self.assertEqual(set(added) - set(lookup_added), set(c.log_consumer.additions(transform.ROOT)))
        self.assertEqual(set(added) - set(log_added) - set(lookup_added),
                         set(c.ack_consumer.additions(transform.ROOT)))

    def test_original_lookup_functions_keep_one_independent_lexical_scope(self):
        effective = transform.preview()
        oracle = effective[transform.GENERATED_ORIGINAL]
        self.assertEqual(oracle, transform.reference_source())
        self.assertTrue(all(oracle.count(body) == 1 for body in transform.ORIGINAL_FUNCTIONS.values()))
        self.assertNotIn(b"native_ack_lookup_v2", oracle)
        self.assertNotIn(b"crate::load_acked", oracle)
        self.assertIn(b"Ok(load_acked(ack_log)?.contains(&task_id))", oracle)
        main = effective[transform.MAIN]
        self.assertEqual(main.count(transform.LOAD_ACK_RECORDS), 1)
        self.assertEqual(main.count(transform.ORIGINAL_MODULE), 1)
        self.assertEqual(main.count(transform.NATIVE_MODULE), 1)
        self.assertEqual(main.count(transform.ORIGINAL_EXPORTS), 1)
        self.assertTrue(all(main.count(body) == 1 for body in transform.WRAPPERS.values()))
        self.assertEqual(effective[transform.GENERATED_ADAPTER], transform.lookup_adapter(transform.ROOT))
        self.assertTrue(effective[transform.LIBRARY].endswith(transform.library_suffix()))
        self.assertEqual(effective[transform.previous.ack.ADAPTER],
                         transform.previous.preview()[transform.previous.ack.ADAPTER])

    def test_missing_changed_lookup_oracle_adapter_and_boundary_are_refused(self):
        for path in (transform.GENERATED_ORIGINAL, transform.GENERATED_ADAPTER):
            effective = transform.preview()
            del effective[path]
            with self.assertRaises((KeyError, ValueError)):
                transform.inverse(effective)
            effective = transform.preview()
            effective[path] += b"// changed lookup input\n"
            with self.assertRaises(ValueError):
                transform.inverse(effective)
        read = transform.read
        for name in (transform.BOUNDARY, transform.ADAPTER_TEMPLATE):
            def altered(root, path):
                value = read(root, path)
                return value + b"// changed bound Rust input\n" if path == name else value
            with mock.patch.object(transform, "read", side_effect=altered):
                with self.assertRaises(ValueError):
                    transform.lookup_adapter(transform.ROOT)

    def test_lookup_profile_cfg_and_separate_construction_deadline_are_explicit(self):
        effective = transform.preview()
        build = effective[transform.BUILDER]
        self.assertIn(transform.PROFILE_VALUE.encode(), build)
        self.assertIn(transform.FEATURE.encode(), build)
        for cfg in (b"worker_log_append_hia", b"worker_ack_lookup_v2_hia"):
            self.assertIn(b"cargo::rustc-cfg=" + cfg, build)
            self.assertIn(b"cargo::rustc-check-cfg=cfg(" + cfg + b")", build)
        qualification = transform.read(transform.ROOT, transform.OWN + "qualify.py")
        self.assertIn(b'commands.run("fresh-eight-owner-package"', qualification)
        self.assertIn(b"cwd=c.ROOT, timeout=900, env=c.original.qualification_environment()", qualification)
        self.assertEqual(c.DEADLINES, c.log_consumer.DEADLINES)


def native_metadata_fixture():
    # These source controls inspect roster data, never executable native owners.
    globals_by_role = {role: [role + "_fixture_" + str(index).zfill(2) for index in range(count)]
                       for role, count in (("private", 43), ("ingress", 17), ("replace", 14))}
    globals_by_role["flush"] = ["trnm_worker_ingress_flush_update_hia_v1"]
    globals_by_role["task_lock"] = list(c.TASK_LOCK_GLOBALS)
    globals_by_role["ack"] = list(c.ACK_GLOBALS)
    globals_by_role["log"] = list(c.LOG_GLOBALS)
    globals_by_role["ack_lookup"] = list(c.LOOKUP_GLOBALS)
    interfaces = {
        "task_lock": {"public": list(c.TASK_LOCK_PUBLIC), "runtime_imports": []},
        "ack": {"public": list(c.ACK_PUBLIC), "runtime_imports": list(c.ACK_IMPORTS)},
        "log": {"public": list(c.LOG_PUBLIC), "runtime_imports": list(c.LOG_IMPORTS)},
        "ack_lookup": {"public": list(c.LOOKUP_PUBLIC), "runtime_imports": list(c.LOOKUP_IMPORTS)},
    }
    return {"status": "PASS", "source_unchanged": True,
            "components": {role: {"defined_globals": rows, **interfaces.get(role, {"public": [], "runtime_imports": []})}
                           for role, rows in globals_by_role.items()},
            "private_native_object_count": 19, "ingress_native_object_count": 6,
            "replace_native_object_count": 4, "flush_native_object_count": 1,
            "task_lock_native_object_count": 2, "ack_native_object_count": 6,
            "log_native_object_count": 2, "ack_lookup_native_object_count": len(c.LOOKUP_MEMBERS),
            "runtime_imports": sorted(set(c.ACK_IMPORTS + c.LOOKUP_IMPORTS)),
            "resolved_native_dependencies": {"log": {"trnm_worker_journal_append_v2": "ack"}},
            "native_object_count": 40 + len(c.LOOKUP_MEMBERS),
            "defined_globals": sorted(name for rows in globals_by_role.values() for name in rows)}


class EightOwnerMetadataTests(unittest.TestCase):
    def test_complete_metadata_is_reconciled_without_execution_claim(self):
        result = c.native_roster(native_metadata_fixture())
        self.assertEqual(result["native_objects"], 40 + len(c.LOOKUP_MEMBERS))
        self.assertEqual(result["native_globals"], 95 + len(c.LOOKUP_GLOBALS))
        self.assertEqual(result["objects_by_role"], {"private": 19, "ingress": 6, "replace": 4,
                                                     "flush": 1, "task_lock": 2, "ack": 6, "log": 2,
                                                     "ack_lookup": len(c.LOOKUP_MEMBERS)})
        self.assertEqual(result["log_native_imports_resolved_by_ack"], c.LOG_IMPORTS)
        self.assertEqual(result["external_imports"], sorted(set(c.ACK_IMPORTS + c.LOOKUP_IMPORTS)))
        self.assertNotIn("full_worker_accepted", result)

    def test_missing_role_overlapping_globals_and_wrong_owner_or_imports_are_refused(self):
        for role in ("task_lock", "ack", "log", "ack_lookup"):
            value = native_metadata_fixture()
            del value["components"][role]
            with self.assertRaises(ValueError):
                c.native_roster(value)
        value = native_metadata_fixture()
        value["components"]["replace"]["defined_globals"][0] = "private_fixture_00"
        value["components"]["replace"]["defined_globals"].sort()
        value["defined_globals"] = sorted(name for row in value["components"].values()
                                          for name in row["defined_globals"])
        with self.assertRaises(ValueError):
            c.native_roster(value)
        value = native_metadata_fixture()
        value["components"]["flush"]["defined_globals"] = ["another_flush_owner"]
        with self.assertRaises(ValueError):
            c.native_roster(value)
        value = native_metadata_fixture()
        value["components"]["task_lock"]["defined_globals"][0] = "another_task_lock_owner"
        value["components"]["task_lock"]["defined_globals"].sort()
        value["defined_globals"] = sorted(name for row in value["components"].values()
                                          for name in row["defined_globals"])
        with self.assertRaises(ValueError):
            c.native_roster(value)
        for field, replacement in (("public", c.TASK_LOCK_PUBLIC[:2]),
                                   ("runtime_imports", ["unexpected_host_call"])):
            value = native_metadata_fixture()
            value["components"]["task_lock"][field] = replacement
            with self.assertRaises(ValueError):
                c.native_roster(value)

        value = native_metadata_fixture()
        value["components"]["ack"]["defined_globals"][0] = "another_ack_owner"
        value["components"]["ack"]["defined_globals"].sort()
        value["defined_globals"] = sorted(name for row in value["components"].values()
                                          for name in row["defined_globals"])
        with self.assertRaises(ValueError):
            c.native_roster(value)
        for field, replacement in (("public", c.ACK_PUBLIC[:5]),
                                   ("runtime_imports", c.ACK_IMPORTS[:1]),
                                   ("runtime_imports", [*c.ACK_IMPORTS, "unexpected_host_call"])):
            value = native_metadata_fixture()
            value["components"]["ack"][field] = replacement
            with self.assertRaises(ValueError):
                c.native_roster(value)

        value = native_metadata_fixture()
        value["components"]["log"]["defined_globals"][-1] = "another_log_encoder"
        value["components"]["log"]["defined_globals"].sort()
        value["defined_globals"] = sorted(name for row in value["components"].values()
                                          for name in row["defined_globals"])
        with self.assertRaises(ValueError):
            c.native_roster(value)
        for field, replacement in (("public", c.LOG_PUBLIC[:2]),
                                   ("runtime_imports", []),
                                   ("runtime_imports", [*c.LOG_IMPORTS, "unexpected_host_call"])):
            value = native_metadata_fixture()
            value["components"]["log"][field] = replacement
            with self.assertRaises(ValueError):
                c.native_roster(value)
        value = native_metadata_fixture()
        value["runtime_imports"] = sorted([*c.ACK_IMPORTS, *c.LOG_IMPORTS, *c.LOOKUP_IMPORTS])
        with self.assertRaisesRegex(ValueError, "one shared Ack owner"):
            c.native_roster(value)
        for role in ("private", "ingress", "replace", "flush", "task_lock", "ack"):
            value = native_metadata_fixture()
            value["components"][role]["runtime_imports"] = sorted(
                [*value["components"][role]["runtime_imports"], c.LOG_PUBLIC[0]])
            with self.assertRaises(ValueError):
                c.native_roster(value)
        value = native_metadata_fixture()
        value["resolved_native_dependencies"] = {}
        with self.assertRaisesRegex(ValueError, "sole native dependency"):
            c.native_roster(value)

    def test_lookup_native_interface_must_match_the_complete_actual_roster(self):
        for field, replacement in (("public", c.LOOKUP_PUBLIC[:-1]),
                                   ("runtime_imports", []),
                                   ("runtime_imports", ["another_runtime_call"]),
                                   ("defined_globals", c.LOOKUP_GLOBALS[:-1])):
            value = native_metadata_fixture()
            value["components"]["ack_lookup"][field] = replacement
            with self.assertRaises(ValueError):
                c.native_roster(value)
        value = native_metadata_fixture()
        value["components"]["ack_lookup"]["defined_globals"][0] = c.ACK_GLOBALS[0]
        value["components"]["ack_lookup"]["defined_globals"].sort()
        value["defined_globals"] = sorted(name for part in value["components"].values()
                                          for name in part["defined_globals"])
        with self.assertRaises(ValueError):
            c.native_roster(value)

    def test_incomplete_counts_or_failed_construction_are_refused(self):
        original = native_metadata_fixture()
        for change in ({"flush_native_object_count": 0}, {"replace_native_object_count": 5},
                       {"task_lock_native_object_count": 0}, {"task_lock_native_object_count": 3},
                       {"ack_native_object_count": 0}, {"ack_native_object_count": 5},
                       {"log_native_object_count": 0}, {"log_native_object_count": 1},
                       {"ack_lookup_native_object_count": 0}, {"ack_lookup_native_object_count": len(c.LOOKUP_MEMBERS) - 1},
                       {"native_object_count": 39 + len(c.LOOKUP_MEMBERS)}, {"status": "FAIL"}, {"source_unchanged": False}):
            value = copy.deepcopy(original)
            value.update(change)
            with self.assertRaises(ValueError):
                c.native_roster(value)


def phases():
    added = c.additions(transform.ROOT)
    result = {}
    for role in c.COUNTS:
        suites = {}
        for suite in c.SUITES:
            baseline = c.RETAINED_LOG_TESTS if suite == "trnm-worker-agent" else []
            old = [f"original_{index:03}" for index in
                   range(c.COUNTS["reference"][suite] - len(baseline))] + baseline
            roster = old + (added if role == "candidate" and suite == "trnm-worker-agent" else [])
            suites[suite] = {"roster": roster, "execution": {
                "status": "PASS", "exit_code": 0, "timed_out": False,
                "complete_roster_executed": True, "passed": len(roster), "failed": 0, "failed_names": [],
            }}
        result[role] = {"status": "PASS", "suites": suites}
    return result, added


class EightOwnerOutcomeTests(unittest.TestCase):
    def test_exact_complete_synthetic_outcome_can_be_compared(self):
        observed, added = phases()
        self.assertTrue(c.compare(observed["reference"], observed["candidate"], added)["full_worker_accepted"])

    def test_equal_failures_are_never_acceptance(self):
        observed, added = phases()
        for phase in observed.values():
            execution = phase["suites"]["trnm-worker-agent"]["execution"]
            execution.update(status="FAIL", exit_code=101, failed=1, failed_names=["original_000"])
            execution["passed"] -= 1
        result = c.compare(observed["reference"], observed["candidate"], added)
        self.assertTrue(result["suites"]["trnm-worker-agent"]["original_outcomes_equal"])
        self.assertFalse(result["full_worker_accepted"])

    def test_incomplete_timeout_or_phase_failure_stays_failed(self):
        original, added = phases()
        for alteration in ({"timed_out": True}, {"complete_roster_executed": False}, {"exit_code": 1}):
            observed = copy.deepcopy(original)
            observed["candidate"]["suites"]["private_submit_stdio"]["execution"].update(alteration)
            self.assertFalse(c.compare(observed["reference"], observed["candidate"], added)["full_worker_accepted"])
        observed = copy.deepcopy(original)
        observed["candidate"]["status"] = "FAIL"
        self.assertFalse(c.compare(observed["reference"], observed["candidate"], added)["full_worker_accepted"])
        for prefix in (c.FLUSH_TEST_PREFIX, c.TASK_LOCK_TEST_PREFIX,
                       c.ACK_TEST_PREFIX, c.ACK_AUTHENTIC_TEST_PREFIX, c.LOG_AUTHENTIC_TEST_PREFIX, c.LOOKUP_TEST_PREFIX):
            observed = copy.deepcopy(original)
            execution = observed["candidate"]["suites"]["trnm-worker-agent"]["execution"]
            name = next(name for name in added if name.startswith(prefix))
            execution.update(status="FAIL", exit_code=101, passed=442, failed=1, failed_names=[name])
            self.assertFalse(c.compare(observed["reference"], observed["candidate"], added)["full_worker_accepted"])

    def test_missing_duplicate_or_extra_names_are_refused(self):
        original, added = phases()
        for kind in ("missing", "duplicate", "extra", "missing_baseline"):
            observed = copy.deepcopy(original)
            roster = observed["candidate"]["suites"]["trnm-worker-agent"]["roster"]
            if kind == "missing":
                roster.pop()
            elif kind == "duplicate":
                roster[-1] = roster[0]
            elif kind == "extra":
                roster.append("unreviewed_addition")
            else:
                for phase in observed.values():
                    names = phase["suites"]["trnm-worker-agent"]["roster"]
                    names[names.index(c.RETAINED_LOG_TESTS[0])] = "original_relabelled_log_test"
            with self.assertRaises(ValueError):
                c.compare(observed["reference"], observed["candidate"], added)


if __name__ == "__main__":
    unittest.main()
