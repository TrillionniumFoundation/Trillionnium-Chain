"""Real process scheduling, failure, completeness and native-observation controls."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest

from hia.tools import qualify, worker_suite

A = "hia.tests.worker_suite_fixture_a."
B = "hia.tests.worker_suite_fixture_b."


class WorkerSuiteProcesses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        destination = os.environ.get("HIA_WORKER_SUITE_EVIDENCE")
        if destination:
            cls.directory = Path(destination)
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory(prefix="trnm-worker-suite-")
            cls.addClassCleanup(temporary.cleanup)
            cls.directory = Path(temporary.name)
        cls.before = qualify.sources()
        cls.head = worker_suite.head()
        worker_suite.write_new(cls.directory / "sources-before.json", cls.before)

    @classmethod
    def tearDownClass(cls):
        after = qualify.sources()
        worker_suite.write_new(cls.directory / "sources-after.json", after)
        if cls.before != after or cls.head != worker_suite.head():
            raise AssertionError("Controller qualification sources changed")

    def execute(self, names):
        directory = self.directory / self._testMethodName
        fixture = directory / "fixture"
        fixture.mkdir(parents=True)
        environment = {**os.environ, "HIA_WORKER_SUITE_FIXTURE": str(fixture)}
        suite = unittest.defaultTestLoader.loadTestsFromNames(names)
        return worker_suite.run_parallel_suite(suite, self.before, self.head,
                                               directory / "processes", environ=environment)

    def test_two_processes_complete_and_capture_actual_native(self):
        names = [A + "OverlapNative.test_barrier_and_actual_native_call", B + "Overlap.test_barrier"]
        result, builds, calls, linked, report = self.execute(names)
        self.assertTrue(result.wasSuccessful(), result.errors + result.failures)
        self.assertEqual(result.testsRun, 2)
        self.assertEqual(sorted(result.started_tests), sorted(names))
        self.assertEqual(sorted(result.finished_tests), sorted(names))
        self.assertTrue(report["all_process_receipts_validated"])
        self.assertEqual(len({row["pid"] for row in report["modules"]}), 2)
        self.assertEqual(calls[("selfhost", "returned")], 1)
        self.assertEqual(len(builds), 1)
        self.assertFalse(linked)
        self.assertEqual(builds[0]["source"], "hia/src/worker_agent/journal_lines_plan.hepta")
        qualify.validate_build_provenance(builds[0], self.before)

    def test_failure_and_setup_failure_remain_incomplete(self):
        names = [A + "Failure.test_failure", A + "SetupFailure.test_not_started"]
        result, _, _, _, report = self.execute(names)
        self.assertFalse(result.wasSuccessful())
        self.assertEqual(result.testsRun, 1)
        self.assertEqual(result.started_tests, [names[0]])
        self.assertEqual(result.finished_tests, [names[0]])
        self.assertEqual(len(result.failures), 1)
        self.assertEqual(len(result.errors), 1)
        self.assertIn("deliberate controller fixture failure", result.failures[0][1])
        self.assertIn("deliberate controller setup failure", result.errors[0][1])
        self.assertTrue(report["all_process_receipts_validated"])
        self.assertEqual(report["modules"][0]["returncode"], 1)

    def test_skip_and_unittest_failure_categories_preserved(self):
        names = [A + "Skip.test_skip", A + "ExpectedFailure.test_expected_failure",
                 A + "UnexpectedSuccess.test_unexpected_success"]
        result, _, _, _, report = self.execute(names)
        self.assertEqual(result.testsRun, 3)
        self.assertEqual(len(result.skipped), 1)
        self.assertEqual(len(result.expectedFailures), 1)
        self.assertEqual(len(result.unexpectedSuccesses), 1)
        self.assertFalse(result.wasSuccessful())
        self.assertTrue(report["all_process_receipts_validated"])
        self.assertEqual(report["modules"][0]["returncode"], 1)

    def test_changed_receipts_cannot_claim_completion(self):
        result, _, _, _, report = self.execute([A + "Pass.test_pass"])
        self.assertTrue(result.wasSuccessful())
        directory = self.directory / self._testMethodName / "processes"
        row = report["modules"][0]
        request_path = directory / row["request"]
        request = json.loads(request_path.read_bytes())
        receipt = json.loads((directory / row["receipt"]).read_bytes())
        variants = []
        for key, value in (("nonce", "stale"), ("selected", []), ("source_set_sha256", "0" * 64),
                           ("pid", row["pid"] + 1), ("request_sha256", "0" * 64),
                           ("all_selected_completed", False), ("builds", None)):
            changed = deepcopy(receipt)
            changed[key] = value
            variants.append(changed)
        for key, value in (("run", 0), ("finished", ["unselected.case"]), ("successful", False)):
            changed = deepcopy(receipt)
            changed["result"][key] = value
            variants.append(changed)
        for changed in variants:
            with self.assertRaises(ValueError):
                worker_suite.validate_receipt(changed, request,
                    worker_suite.checksum(request_path.read_bytes()), row["pid"], row["returncode"], self.before)
        worker_suite.write_new(directory / "offline-refusal-summary.json", {"variants_refused": len(variants)})

    def test_missing_receipt_is_failure_without_invented_test_starts(self):
        result, _, _, _, report = self.execute([A + "NoReceipt.test_exit_without_receipt"])
        self.assertFalse(result.wasSuccessful())
        self.assertEqual(result.testsRun, 0)
        self.assertEqual(result.started_tests, [])
        self.assertEqual(result.finished_tests, [])
        self.assertEqual(len(result.errors), 1)
        self.assertFalse(report["all_process_receipts_validated"])
        self.assertEqual(report["modules"][0]["returncode"], 23)
