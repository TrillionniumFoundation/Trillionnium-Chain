"""Source and outcome controls; these do not substitute for native execution."""
from __future__ import annotations

import copy
import unittest

from hia.platform.worker_ingress_consumer_v3 import contract as c, transform


class FourOwnerSourceTests(unittest.TestCase):
    def test_five_exact_originals_and_all_twenty_four_changed_paths(self):
        original = transform.originals(transform.ROOT)
        effective = transform.preview()
        self.assertEqual(len(original), 5)
        self.assertEqual(set(original), set(transform.ORIGINALS))
        self.assertEqual(len(effective), 14)
        self.assertEqual(transform.inverse(effective), original)
        self.assertEqual({name: transform.read(transform.ROOT, name) for name in original}, original)
        self.assertEqual(len(transform.ARTIFACT_NAMES), 10)
        self.assertFalse(set(effective) & set(transform.ARTIFACT_NAMES))
        self.assertEqual(len(set(effective) | set(transform.ARTIFACT_NAMES)), 24)
        self.assertEqual(set(original) & set(effective), set(original))
        self.assertIn(transform.WORKER + "src/worker_journal_cas_v2.rs", effective)
        self.assertNotIn(transform.WORKER + "src/worker_journal.rs", effective)
        self.assertEqual(effective[transform.ADAPTER].count(transform.NEW_IMPORT), 1)
        self.assertNotIn(transform.OLD_IMPORT, effective[transform.ADAPTER])
        self.assertIn((transform.FEATURE + " = []\n").encode(),
                      effective[transform.WORKER + "Cargo.toml"])
        self.assertNotIn((transform.cas.FEATURE + " = []\n").encode(),
                         effective[transform.WORKER + "Cargo.toml"])
        self.assertEqual(effective[transform.WORKER + "private_submission_v6_build.rs"],
                         transform.read(transform.ROOT, "hia/platform/worker_private_consumer_v3/build.rs"))

    def test_changed_original_flush_body_is_refused(self):
        effective = transform.preview()
        old, new = b"let target = match ack_status {", b"let target = match different {"
        self.assertEqual(effective[transform.ADAPTER].count(old), 1)
        effective[transform.ADAPTER] = effective[transform.ADAPTER].replace(old, new, 1)
        with self.assertRaisesRegex(ValueError, "Flush adapter inverse differs"):
            transform.inverse(effective)

    def test_missing_flush_source_is_refused(self):
        effective = transform.preview()
        del effective[transform.ADAPTER]
        with self.assertRaises((KeyError, ValueError)):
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
        effective[transform.ADAPTER] = effective[transform.ADAPTER].replace(
            transform.NEW_IMPORT, transform.OLD_IMPORT, 1)
        with self.assertRaises(ValueError):
            transform.inverse(effective)

    def test_exact_twenty_eight_added_names_include_existing_flush_tests(self):
        added = c.additions(transform.ROOT)
        self.assertEqual(len(added), len(set(added)))
        self.assertEqual(len(added), 28)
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


def native_metadata_fixture():
    # Only roster parsing is exercised; these names are not executable native owners.
    globals_by_role = {role: [role + "_fixture_" + str(index).zfill(2) for index in range(count)]
                       for role, count in (("private", 43), ("ingress", 17), ("replace", 14))}
    globals_by_role["flush"] = ["trnm_worker_ingress_flush_update_hia_v1"]
    return {"status": "PASS", "source_unchanged": True,
            "components": {role: {"defined_globals": rows} for role, rows in globals_by_role.items()},
            "private_native_object_count": 19, "ingress_native_object_count": 6,
            "replace_native_object_count": 4, "flush_native_object_count": 1,
            "native_object_count": 30,
            "defined_globals": sorted(name for rows in globals_by_role.values() for name in rows)}


class FourOwnerMetadataTests(unittest.TestCase):
    def test_complete_metadata_is_reconciled_without_execution_claim(self):
        result = c.native_roster(native_metadata_fixture())
        self.assertEqual(result["native_objects"], 30)
        self.assertEqual(result["native_globals"], 75)
        self.assertEqual(result["objects_by_role"], {"private": 19, "ingress": 6, "replace": 4, "flush": 1})
        self.assertNotIn("full_worker_accepted", result)

    def test_missing_role_overlapping_globals_and_wrong_flush_owner_are_refused(self):
        value = native_metadata_fixture()
        del value["components"]["flush"]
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

    def test_incomplete_counts_or_failed_construction_are_refused(self):
        original = native_metadata_fixture()
        for change in ({"flush_native_object_count": 0}, {"replace_native_object_count": 5},
                       {"native_object_count": 29}, {"status": "FAIL"}, {"source_unchanged": False}):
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
            old = [f"original_{index:03}" for index in range(c.COUNTS["reference"][suite])]
            roster = old + (added if role == "candidate" and suite == "trnm-worker-agent" else [])
            suites[suite] = {"roster": roster, "execution": {
                "status": "PASS", "exit_code": 0, "timed_out": False,
                "complete_roster_executed": True, "passed": len(roster), "failed": 0, "failed_names": [],
            }}
        result[role] = {"status": "PASS", "suites": suites}
    return result, added


class FourOwnerOutcomeTests(unittest.TestCase):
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
        observed = copy.deepcopy(original)
        execution = observed["candidate"]["suites"]["trnm-worker-agent"]["execution"]
        name = next(name for name in added if name.startswith(c.FLUSH_TEST_PREFIX))
        execution.update(status="FAIL", exit_code=101, passed=417, failed=1, failed_names=[name])
        self.assertFalse(c.compare(observed["reference"], observed["candidate"], added)["full_worker_accepted"])

    def test_missing_duplicate_or_extra_names_are_refused(self):
        original, added = phases()
        for kind in ("missing", "duplicate", "extra"):
            observed = copy.deepcopy(original)
            roster = observed["candidate"]["suites"]["trnm-worker-agent"]["roster"]
            if kind == "missing":
                roster.pop()
            elif kind == "duplicate":
                roster[-1] = roster[0]
            else:
                roster.append("unreviewed_addition")
            with self.assertRaises(ValueError):
                c.compare(observed["reference"], observed["candidate"], added)


if __name__ == "__main__":
    unittest.main()
