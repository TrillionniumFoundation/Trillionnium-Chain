"""Source and outcome controls; these do not substitute for native execution."""
from __future__ import annotations

import copy
import unittest

from hia.platform.worker_ingress_consumer_v2 import contract as c, transform


class JointSourceTests(unittest.TestCase):
    def test_complete_original_inverse_and_separate_native_selection(self):
        original = transform.private._admit_originals(transform.ROOT)
        effective = transform.preview()
        self.assertEqual(len(effective), 13)
        self.assertEqual(transform.inverse(effective), original)
        self.assertEqual({name: transform.read(transform.ROOT, name) for name in original}, original)
        main = effective[transform.WORKER + "src/main.rs"]
        self.assertEqual(main.count(transform.SELECTION + transform.MARKER), 1)
        self.assertEqual(len(transform.ARTIFACT_NAMES), 8)
        self.assertIn(transform.read_consumer.SELECTION, main)
        self.assertIn(b"worker_journal::replace(path, &snapshot.records, snapshot.digest)", main)
        self.assertEqual(effective[transform.WORKER + "private_submission_v6_build.rs"],
                         transform.read(transform.ROOT, "hia/platform/worker_private_consumer_v3/build.rs"))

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
        name = transform.WORKER + "src/main.rs"
        effective[name] = effective[name].replace(transform.MODULE, b"", 1)
        with self.assertRaises(ValueError):
            transform.inverse(effective)

    def test_exact_twenty_two_additional_test_names_are_bound(self):
        added = c.additions(transform.ROOT)
        self.assertEqual(len(added), len(set(added)))
        self.assertEqual(len(added), 22)
        self.assertEqual(sum(name.startswith("ingress_snapshot_consumer_v1::") for name in added), 6)
        self.assertEqual(sum(name.startswith("ingress_replace_consumer_v2::") for name in added), 8)

    def test_derived_journal_retains_reference_functions_for_tests(self):
        original = transform.read(transform.ROOT, transform.JOURNAL_ORIGINAL)
        selected = transform.preview()[transform.JOURNAL_SELECTED]
        self.assertEqual(transform.identity(original), transform.JOURNAL_IDENTITY)
        self.assertEqual(transform.journal_inverse(selected), original)
        self.assertEqual(selected.count(transform.JOURNAL_REFERENCE_CFG), 3)
        self.assertIn(transform.JOURNAL_SELECTED_IMPORT, selected)
        for marker in transform.JOURNAL_FUNCTIONS:
            self.assertIn(transform.JOURNAL_REFERENCE_CFG + marker, selected)
        self.assertNotIn(b"allow(dead_code)", selected)
        self.assertNotIn(b"expect(dead_code)", selected)
        self.assertIn(transform.JOURNAL_SELECTION,
                      transform.preview()[transform.WORKER + "src/main.rs"])

    def test_changed_journal_body_or_test_visibility_is_refused(self):
        effective = transform.preview()
        for old, new in ((transform.JOURNAL_REFERENCE_CFG,
                          b"#[cfg(not(worker_ingress_replace_v2_hia))]\n"),
                         (b"let bytes = encode(records)?;", b"let bytes = Vec::new();"),
                         (b"use serde::Serialize;\n", b"use serde::Serialize as Lost;\n")):
            altered = dict(effective)
            altered[transform.JOURNAL_SELECTED] = altered[transform.JOURNAL_SELECTED].replace(old, new, 1)
            self.assertNotEqual(altered, effective)
            with self.assertRaises(ValueError):
                transform.inverse(altered)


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


class JointOutcomeTests(unittest.TestCase):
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
