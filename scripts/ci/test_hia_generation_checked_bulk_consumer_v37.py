#!/usr/bin/env python3
"""Reject incomplete or mislabeled checked-fold consumer observations.

These are data and source-roster controls. They do not claim that Cargo, a Node,
an M12 consumer, or any of the funded original tests executed.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CI = Path(__file__).resolve().parent
sys.path.insert(0, str(CI))
import run_generation_checked_bulk_consumer_v37 as runner

runner.inputs.require(Path(runner.__file__).resolve(strict=True) ==
                      CI / "run_generation_checked_bulk_consumer_v37.py",
                      "Consumer control imported a foreign runner")


class ActualFeatureObservation(unittest.TestCase):
    def setUp(self):
        self.native = ["default", runner.PREPARE, runner.LOCAL, runner.BULK]
        self.boundary = ["default", "native", "local-mutation", "checked-bulk-fold"]

    def test_complete_explicit_closure_is_accepted_without_mutation(self):
        original = copy.deepcopy(self.native)
        for package in ("m12", "node"):
            runner.verify_feature_profile(self.native, "checked-bulk", package)
        self.assertEqual(self.native, original)

    def test_default_contains_no_generation_activation(self):
        runner.verify_feature_profile(["default"], None, "m12")
        runner.verify_feature_profile(["default", "pq-native-openssl"], None, "node")
        for feature in (runner.PREPARE, runner.LOCAL, runner.BULK):
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                runner.verify_feature_profile(["default", feature], None, "node")

    def test_no_part_of_the_native_closure_may_be_omitted(self):
        for feature in (runner.PREPARE, runner.LOCAL, runner.BULK):
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                runner.verify_feature_profile([name for name in self.native if name != feature],
                                              "checked-bulk", "m12")

    def test_unreviewed_generation_features_are_rejected(self):
        with self.assertRaises(ValueError):
            runner.verify_feature_profile(self.native + ["hia-generation-unreviewed-native"],
                                          "checked-bulk", "node")

    def test_boundary_requires_both_implementation_and_selection(self):
        runner.verify_feature_profile(self.boundary, "checked-bulk", "provider")
        for feature in ("native", "local-mutation", "checked-bulk-fold"):
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                runner.verify_feature_profile([name for name in self.boundary if name != feature],
                                              "checked-bulk", "provider")

    def test_default_boundary_cannot_emit_native_code(self):
        runner.verify_feature_profile(["default"], None, "provider")
        for feature in ("native", "local-mutation", "checked-bulk-fold"):
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                runner.verify_feature_profile(["default", feature], None, "provider")

    def test_duplicate_or_nonstring_observations_are_rejected(self):
        for value in (self.native + [runner.BULK], self.native + [None], {}, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                runner.verify_feature_profile(value, "checked-bulk", "m12")

    def test_old_mode_cannot_label_the_new_profile(self):
        for mode in ("local-only", "combined", "direct", ""):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                runner.verify_feature_profile(self.native, mode, "m12")

    def test_native_cli_selects_one_explicit_profile_and_retains_node_pq(self):
        self.assertEqual(runner.feature_selection("checked-bulk", "m12"), [runner.BULK])
        self.assertEqual(runner.feature_selection("checked-bulk", "node"),
                         ["pq-native-openssl", runner.BULK])
        self.assertEqual(runner.feature_selection(None, "m12"), [])
        self.assertEqual(runner.feature_selection(None, "node"), ["pq-native-openssl"])

    def test_unknown_configuration_cannot_use_default_fallback(self):
        for mode, package in (("combined", "m12"), ("direct", "node"),
                              ("checked-bulk", "unknown"), (None, "unknown")):
            with self.subTest(mode=mode, package=package), self.assertRaises(ValueError):
                runner.feature_selection(mode, package)


class ActualRequiredSourceRoster(unittest.TestCase):
    def test_all_existing_combined_required_tests_remain_selected(self):
        for kind, count in (("m12", 27), ("node", 8)):
            expected = sorted(set(runner.declarations(runner.LOCAL_TESTS[kind])) |
                              set(runner.shared.declared_tests(kind)))
            observed = runner.declared_tests(kind)
            self.assertEqual(set(observed), {"checked-bulk"})
            self.assertEqual(observed["checked-bulk"], expected)
            self.assertEqual(len(expected), count)

    def test_provider_registry_remains_the_original_source_roster(self):
        observed = runner.declared_tests("provider")
        self.assertEqual(observed, runner.shared.declared_tests("provider"))
        self.assertEqual(len(observed), 21)

    def test_funded_ignored_registry_is_unchanged_and_not_qualified_here(self):
        self.assertEqual(runner.ORIGINAL_NODE_IGNORED, runner.shared.ORIGINAL_NODE_IGNORED)
        self.assertEqual(len(runner.ORIGINAL_NODE_IGNORED), 4)
        self.assertEqual(runner.ORIGINAL_NODE_IGNORED_BLOB,
                         "c285cf344adb93f297d65cd9188b9b74236e41ea")

    def test_final_entry_roster_contains_the_actual_new_fold(self):
        self.assertEqual(runner.ENTRIES, {"fold": "trnm_g34_fold_step",
                         "prepare": "trnm_g32_prepare_step", "mutation": "trnm_g33_mutate_step"})
        self.assertEqual(runner.OBJECT_FILES, {"fold": "g34-fold.o", "prepare": "g32-prepare.o",
                                             "mutation": "mutation.o"})
        self.assertEqual(runner.RAW_FILES, {"fold": "g34-fold-raw.o", "prepare": "g32-prepare-raw.o"})


class FailedSuiteDiagnostics(unittest.TestCase):
    """Formatting controls only; no original or candidate Rust suite is executed."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="v37-diagnostic-control-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.source = self.directory / "source"
        self.source.mkdir()

    def describe(self, context, process, names=()):
        message = runner.suite_failure_message(context, self.source, "trnm-pon-node",
                                               "async_w1_generation_v2", "node", process, names)
        prefix = "Actual required Rust suite failed: node; "
        self.assertTrue(message.startswith(prefix))
        return json.loads(message[len(prefix):])

    def test_real_command_metadata_and_paths_are_reported_without_rewriting(self):
        context = self.directory / "reference-default"
        process = runner.inputs.run(context, "node-execute", [sys.executable, "-B", "-c",
            "print('diagnostic formatter control only'); raise SystemExit(7)"],
            cwd=self.source, env=dict(os.environ), timeout=10, check=False)
        folder = context / "commands/node-execute"
        before = {path.name: path.read_bytes() for path in folder.iterdir()}
        recorded = json.loads(before["command.json"])
        result = self.describe(context, process)
        self.assertEqual(result["context"], "reference-default")
        self.assertEqual(result["context_path"], str(context))
        self.assertEqual(result["source_root"], str(self.source))
        self.assertEqual(result["package"], "trnm-pon-node")
        self.assertEqual(result["selector"], "async_w1_generation_v2")
        self.assertEqual(result["returncode"], 7)
        self.assertEqual(result["failed_tests_from_stdout"], "unknown")
        for key, name in (("command_json", "command.json"), ("stdout_path", "stdout.raw"),
                          ("stderr_path", "stderr.raw")):
            self.assertEqual(result[key], str(folder / name))
        summary = result["recorded_command_summary"]
        self.assertEqual(summary, {key: recorded[key] for key in (
            "exit_code", "timed_out", "timeout_seconds", "seconds", "stdout", "stderr")})
        self.assertEqual(summary["stdout"], runner.inputs.identity(folder / "stdout.raw"))
        self.assertEqual(summary["stderr"], runner.inputs.identity(folder / "stderr.raw"))
        self.assertEqual(before, {path.name: path.read_bytes() for path in folder.iterdir()})

    def test_each_actual_context_keeps_its_own_evidence_paths(self):
        process = subprocess.CompletedProcess([], 1, b"", b"")
        for name in ("reference-default", "current-default", "direct-checked-bulk",
                     "selfhost-checked-bulk"):
            with self.subTest(context=name):
                context = self.directory / name
                result = self.describe(context, process)
                self.assertEqual(result["context"], name)
                self.assertEqual(result["command_json"], str(context / "commands/node-execute/command.json"))
                self.assertEqual(result["recorded_command_summary"],
                                 {"status": "unknown", "error_type": "FileNotFoundError"})
                self.assertEqual(result["failed_tests_from_stdout"], "unknown")

    def test_only_registered_libtest_status_lines_supply_failed_names(self):
        # Explicit formatting fixtures, not output from the historical failed job.
        stdout = (b"test formatting_control::one ... FAILED\n"
                  b"test formatting_control::two ... FAILED\r\n"
                  b"test unregistered::name ... FAILED\n"
                  b"ordinary output mentions FAILED but has no test status\n")
        process = subprocess.CompletedProcess([], 101, stdout,
            b"test formatting_control::stderr_only ... FAILED\n")
        result = self.describe(self.directory / "current-default", process,
            ("formatting_control::one", "formatting_control::two", "formatting_control::stderr_only"))
        self.assertEqual(result["returncode"], 101)
        self.assertEqual(result["failed_tests_from_stdout"],
                         ["formatting_control::one", "formatting_control::two"])

    def test_unreadable_metadata_does_not_replace_the_original_failure(self):
        process = subprocess.CompletedProcess([], -9, b"\xff no test status\n", b"")
        for index, (payload, error) in enumerate(((b"{", "JSONDecodeError"),
                                                (b"[]", "ValueError"),
                                                (b"\xff", "UnicodeDecodeError"))):
            with self.subTest(error=error):
                context = self.directory / ("broken-receipt-" + str(index))
                folder = context / "commands/node-execute"
                folder.mkdir(parents=True)
                path = folder / "command.json"
                path.write_bytes(payload)
                result = self.describe(context, process)
                self.assertEqual(result["returncode"], -9)
                self.assertEqual(result["failed_tests_from_stdout"], "unknown")
                self.assertEqual(result["recorded_command_summary"],
                                 {"status": "unknown", "error_type": error})
                self.assertEqual(path.read_bytes(), payload)

    def test_failed_names_are_canonical_and_bounded_without_exposing_other_metadata(self):
        context = self.directory / "direct-checked-bulk"
        folder = context / "commands/node-execute"
        folder.mkdir(parents=True)
        private = "private-formatting-fixture-must-not-be-printed"
        (folder / "command.json").write_text(json.dumps({
            "exit_code": 101, "timed_out": False, "timeout_seconds": 2400, "seconds": 1.25,
            "argv": [private], "environment": {"CONTROL": private},
            "stdout": {"bytes": 0, "sha256": "a" * 64, "extra": private},
            "stderr": {"bytes": 0, "sha256": private}}), encoding="utf-8")
        ordinary = ["formatting_control::case_" + str(index).zfill(3) for index in range(40)]
        names = ordinary + ["formatting_control::" + "a" * 300, "noncanonical name"]
        stdout = "".join("test " + name + " ... FAILED\n" for name in names).encode()
        result = self.describe(context, subprocess.CompletedProcess([], 101, stdout, b""), names)
        self.assertEqual(result["failed_tests_from_stdout"], ordinary[:32])
        self.assertEqual(result["failed_test_names_omitted"], 9)
        self.assertNotIn(private, json.dumps(result))
        self.assertEqual(result["recorded_command_summary"]["stdout"], {"bytes": 0, "sha256": "a" * 64})
        self.assertEqual(result["recorded_command_summary"]["stderr"], "unknown")

    def test_recorded_timeout_and_unknown_fields_remain_explicit(self):
        context = self.directory / "selfhost-checked-bulk"
        folder = context / "commands/node-execute"
        folder.mkdir(parents=True)
        # This is metadata-format coverage, not an executed timeout observation.
        (folder / "command.json").write_text(json.dumps({
            "exit_code": None, "timed_out": True, "timeout_seconds": 2400}), encoding="utf-8")
        result = self.describe(context, subprocess.CompletedProcess([], None, b"", b""))
        self.assertIsNone(result["returncode"])
        self.assertEqual(result["failed_tests_from_stdout"], "unknown")
        self.assertEqual(result["recorded_command_summary"], {
            "exit_code": None, "timed_out": True, "timeout_seconds": 2400,
            "seconds": "unknown", "stdout": "unknown", "stderr": "unknown"})


class NativeSelectorScope(unittest.TestCase):
    def setUp(self):
        self.previous = {name: os.environ.get(name) for name in runner.NATIVE_ENVIRONMENT_KEYS}

    def tearDown(self):
        for name, value in self.previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    def observed(self):
        return {name: os.environ.get(name) for name in runner.NATIVE_ENVIRONMENT_KEYS}

    def test_exact_actual_selector_values_are_exposed_and_restored(self):
        selected = {name: "synthetic-" + name for name in runner.NATIVE_ENVIRONMENT_KEYS}
        with runner.selected_native_environment(selected):
            self.assertEqual(self.observed(), selected)
        self.assertEqual(self.observed(), self.previous)

    def test_ambient_compiler_cannot_fill_an_absent_admitted_selector(self):
        os.environ["TRNM_HIA_PREPARE_COMPILER"] = "/synthetic-unadmitted-compiler"
        before = self.observed()
        with runner.selected_native_environment({"TRNM_HIA_PREPARE_BACKEND": "direct"}):
            self.assertEqual(os.environ["TRNM_HIA_PREPARE_BACKEND"], "direct")
            self.assertNotIn("TRNM_HIA_PREPARE_COMPILER", os.environ)
            self.assertNotIn("TRNM_HIA_PREPARE_COMPILER_SHA256", os.environ)
        self.assertEqual(self.observed(), before)

    def test_exception_restores_the_complete_previous_scope(self):
        before = self.observed()
        with self.assertRaisesRegex(RuntimeError, "intentional data control"):
            with runner.selected_native_environment({"TRNM_HIA_PREPARE_BACKEND": "selfhost"}):
                raise RuntimeError("intentional data control")
        self.assertEqual(self.observed(), before)

    def test_invalid_environment_is_rejected_before_any_mutation(self):
        before = self.observed()
        for selected in ({"TRNM_HIA_PREPARE_BACKEND": None}, {1: "direct"}, None):
            with self.subTest(selected=selected), self.assertRaises(ValueError):
                with runner.selected_native_environment(selected):
                    self.fail("Invalid selector scope entered")
            self.assertEqual(self.observed(), before)


if __name__ == "__main__":
    unittest.main()
