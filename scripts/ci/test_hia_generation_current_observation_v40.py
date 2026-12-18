#!/usr/bin/env python3
"""Read retained actual libtest bytes and refuse ambiguous synthetic observations.

These controls never execute a library or relabel the original a40 driver runs.
Both original driver failures remain failures, including its parser refusal of
the short-path run whose actual M12 library completed successfully.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run_generation_current_consumers_v40 as runner


class InterleavedLibtestObservation(unittest.TestCase):
    fixture = runner.ROOT / "scripts/ci/fixtures/generation-current-consumers-v40"
    names = ["module::child", "module::parent"]
    ignored = ["module::child"]

    @staticmethod
    def summary(passed=1, ignored=1, filtered=0, state="ok", failed=0):
        return (f"test result: {state}. {passed} passed; {failed} failed; {ignored} ignored; "
                f"0 measured; {filtered} filtered out; finished in 0.01s\n")

    def wrapped(self, middle):
        return ("running 2 tests\ntest module::child ... ignored, original child fixture\n"
                "test module::parent ... \n" + middle + self.summary()).encode()

    def actual_rosters(self):
        return (runner.shared.registered_tests((self.fixture / "ai395-a40-m12-registry.stdout.raw").read_bytes()),
                runner.shared.registered_tests((self.fixture / "ai395-a40-m12-ignored-registry.stdout.raw").read_bytes()))

    def test_actual_raw_failure_and_success_bytes_keep_their_recorded_identities(self):
        provenance = json.loads((self.fixture / "provenance.json").read_text())
        for name, identity in provenance["files"].items():
            with self.subTest(name=name):
                self.assertEqual(runner.ordinary(self.fixture / name), identity)
        self.assertFalse(provenance["failed_observation_is_a_success_fixture"])
        self.assertFalse(provenance["new_parser_control_relabels_original_driver_result"])

    def test_actual_failed_library_remains_refused(self):
        raw = (self.fixture / "ai395-a40-m12-default.stdout.raw").read_bytes()
        names, ignored = self.actual_rosters()
        self.assertEqual(len(names), 137)
        self.assertIn(b"135 passed; 1 failed; 1 ignored", raw)
        with self.assertRaisesRegex(ValueError, "failed"):
            runner.complete_execution(raw, names, ignored)

    def test_actual_short_path_library_preserves_every_named_outer_test(self):
        raw = (self.fixture / "ai395-a40-short-m12-default.stdout.raw").read_bytes()
        names, ignored = self.actual_rosters()
        self.assertIn(b"... \nrunning 1 test\n\nrunning 1 test\nok\n", raw)
        observed = runner.complete_execution(raw, names, ignored)
        self.assertEqual((observed["registered"], observed["passed"], observed["ignored"], observed["filtered"]),
                         (137, 136, 1, 0))
        self.assertIn("store::snapshot_tests::process_death_preserves_fail_closed_and_exact_retry", observed["tests"])
        self.assertFalse(observed["ignored_tests_qualified"])
        with self.assertRaisesRegex(ValueError, "disappeared"):
            runner.dispatch.complete_execution(raw, names, ignored)

    def test_completed_nested_test_is_not_counted_as_a_second_outer_test(self):
        nested = ("running 1 test\ntest module::child ... ok\n"
                  + self.summary(passed=1, ignored=0, filtered=1) + "ok\n")
        observed = runner.complete_execution(self.wrapped(nested), self.names, self.ignored)
        self.assertEqual(observed["registered"], 2)
        self.assertEqual(observed["tests"], ["module::parent"])

    def test_nested_failure_is_refused_even_if_outer_summary_claims_success(self):
        candidates = (
            "running 1 test\ntest module::child ... FAILED\nok\n",
            "running 1 test\ntest module::child ... ok\n"
                + self.summary(passed=1, ignored=0, filtered=1, state="FAILED") + "ok\n",
            "running 1 test\nFAILED\n",
        )
        for nested in candidates:
            with self.subTest(nested=nested), self.assertRaises(ValueError):
                runner.complete_execution(self.wrapped(nested), self.names, self.ignored)

    def test_a_bare_ok_requires_one_unique_pending_name(self):
        unknown = ("running 2 tests\ntest module::child ... ignored\nok\n" + self.summary()).encode()
        ambiguous = self.wrapped("running 1 test\ntest module::child ... \nok\nok\n")
        for raw in (unknown, ambiguous, self.wrapped("running 1 test\nok\nok\n")):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "unique named owner"):
                runner.complete_execution(raw, self.names, self.ignored)

    def test_child_counts_cannot_replace_named_results_or_its_completion(self):
        for nested in (
                "running 1 test\n" + self.summary(passed=1, ignored=0, filtered=1) + "ok\n",
                "running 1 test\ntest module::child ... ok\nok\n",
                "running 1 test\ntest module::child ... ok\nrunning 1 test\nok\n"):
            with self.subTest(nested=nested), self.assertRaises(ValueError):
                runner.complete_execution(self.wrapped(nested), self.names, self.ignored)

    def test_outer_counts_cannot_replace_a_missing_named_parent(self):
        for raw in (("running 2 tests\ntest module::child ... ignored\n" + self.summary()).encode(),
                    self.wrapped("running 1 test\n"),
                    self.wrapped("running 1 test\nok\n").replace(b"0 filtered out", b"1 filtered out")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                runner.complete_execution(raw, self.names, self.ignored)

    def test_unregistered_duplicate_and_unframed_child_results_are_refused(self):
        for nested in (
                "running 1 test\ntest foreign::test ... ok\nok\n",
                "running 1 test\ntest module::child ... ok\ntest module::child ... ok\nok\n",
                "test module::child ... ok\nok\n"):
            with self.subTest(nested=nested), self.assertRaises(ValueError):
                runner.complete_execution(self.wrapped(nested), self.names, self.ignored)

    def test_original_ignore_reasons_and_unique_outer_summary_remain_required(self):
        raw = self.wrapped("running 1 test\n\nrunning 1 test\nok\n")
        runner.complete_execution(raw, self.names, self.ignored,
                                  {"module::child": "ignored, original child fixture"})
        with self.assertRaisesRegex(ValueError, "reason changed"):
            runner.complete_execution(raw, self.names, self.ignored, {"module::child": "ignored, changed"})
        with self.assertRaisesRegex(ValueError, "after the outer"):
            runner.complete_execution(raw + self.summary().encode(), self.names, self.ignored)


class ShortTemporaryDirectory(unittest.TestCase):
    def setUp(self):
        # This Linux Unix-socket fixture needs a deliberately short root;
        # the prepared compiler TMPDIR may itself exceed the tested budget.
        self.temporary = tempfile.TemporaryDirectory(prefix="gc40-", dir="/tmp")
        self.addCleanup(self.temporary.cleanup)
        self.context = Path(self.temporary.name).resolve()

    def test_actual_path_budget_counts_filesystem_bytes_and_retained_rust_suffix(self):
        report = runner.temporary_path_scope(self.context)
        self.assertEqual(report["socket_path_bytes"], len(os.fsencode(self.context)) + 33)
        self.assertLessEqual(report["socket_path_bytes"], 107)
        for name in ("x" * 100, "界" * 30):
            path = self.context / name
            path.mkdir()
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "path budget"):
                runner.temporary_path_scope(path)

    def test_long_tmpdir_is_refused_before_opening_a_socket_and_failure_is_retained(self):
        path = self.context / ("x" * 100)
        path.mkdir()
        with patch.object(runner.socket, "socket") as opened, self.assertRaisesRegex(ValueError, "path budget"):
            runner.temporary_preflight(self.context, path)
        opened.assert_not_called()
        report = json.loads((self.context / "temporary-path-preflight.json").read_text())
        self.assertEqual(report["status"], "FAIL")
        self.assertFalse(report["bind_connect_accept_roundtrip"])

    def test_socket_denial_is_preserved_without_qualifying_the_host(self):
        with patch.object(runner.socket, "socket", side_effect=PermissionError("control: socket denied")), self.assertRaises(PermissionError):
            runner.temporary_preflight(self.context, self.context)
        report = json.loads((self.context / "temporary-path-preflight.json").read_text())
        self.assertEqual(report["status"], "FAIL")
        self.assertIn("socket denied", report["failure"])
        self.assertFalse((self.context / ".tmp000000").exists())

    def test_preexisting_probe_directory_is_never_removed(self):
        directory = self.context / ".tmp000000"
        directory.mkdir()
        with self.assertRaises(FileExistsError):
            runner.temporary_preflight(self.context, self.context)
        self.assertTrue(directory.is_dir())

    def test_workflow_uses_a_short_evidence_root_and_keeps_actual_tmp_inside_it(self):
        workflow = (runner.ROOT / ".github/workflows/generation-current-consumers-v40.yml").read_text()
        self.assertIn('evidence="/tmp/gc40-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"', workflow)
        self.assertIn('--output "$EVIDENCE/current"', workflow)
        self.assertIn('EVIDENCE=/tmp/gc40-%s-%s', workflow)


if __name__ == "__main__":
    unittest.main()
