#!/usr/bin/env python3
"""Refuse incomplete V41 comparison qualifications without claiming execution."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from hia.platform.generation_streaming_payment_v41 import compare_original as reader


MISSING = object()
NOT_TRUE = (MISSING, False, None, 0, 1, 1.0, "true", "True", "false", "1", [], [True], {}, {"value": True})


def qualified_metadata():
    """Synthetic admission inputs only; artifact checks remain in compare()."""
    native = {
        "status": "ACTUAL_NATIVE_PAYMENT_AND_MACHINE_READBACK_PASS",
        "producer_native_execution_qualified": True,
        "source_interval_unchanged": True,
        "observer_and_readback_inputs_captured": True,
        "backends": {"direct": {"cases": 40}, "selfhost": {"cases": 40}},
    }
    original = {
        "status": "ORIGINAL_PUBLIC_PAYMENT_EXECUTED",
        "strict_clippy_passed": True,
        "original_public_method_executed": True,
        "source_interval_unchanged": True,
        "registry_interval_unchanged": True,
        "caller_inputs_captured": True,
        "cases": 40,
        "original_head": "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c",
        "actual_original_source_files": 20,
        "actual_compiled_caller": ["src/main.rs"],
    }
    return native, original


def replace(report, name, value):
    if value is MISSING:
        report.pop(name, None)
    else:
        report[name] = value


def actual_failed_metadata():
    """Admission fields from recovered original-02, which executed before Clippy failed.

This projects the retained failed report's shape; it does not replace that report
or claim that these source controls performed its Rust execution.
"""
    return {
        "schema": "trnm.original-public-payment-observation.v41",
        "status": "FAIL",
        "failure": "ValueError('clippy failed; inspect retained original stdout/stderr')",
        "original_head": "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c",
        "original_public_method_executed": True,
        "source_interval_unchanged": True,
        "registry_interval_unchanged": True,
        "strict_clippy_passed": False,
        "actual_original_source_files": 20,
        "actual_registry_packages": 60,
        "cases": 40,
    }


class QualificationAdmission(unittest.TestCase):
    def test_completed_qualification_metadata_is_admitted(self):
        self.assertIsNone(reader.require_qualified_metadata(*qualified_metadata()))

    def test_actual_failed_report_shape_is_refused_despite_executed_semantics(self):
        native, _ = qualified_metadata()
        with self.assertRaisesRegex(ValueError, "Original public payment qualification did not finish"):
            reader.require_qualified_metadata(native, actual_failed_metadata())

    def test_final_failure_cannot_reuse_all_earlier_success_flags(self):
        native, original = qualified_metadata()
        original.update(status="FAIL", failure="final source check failed")
        with self.assertRaisesRegex(ValueError, "Original public payment qualification did not finish"):
            reader.require_qualified_metadata(native, original)

    def test_each_terminal_status_is_required(self):
        for side in (0, 1):
            for value in (MISSING, None, True, 1, "", "true", "FAIL", "FAILED", "RUNNING"):
                with self.subTest(side=side, value=value):
                    reports = qualified_metadata()
                    replace(reports[side], "status", value)
                    with self.assertRaisesRegex(ValueError, "did not finish successfully"):
                        reader.require_qualified_metadata(*reports)

    def test_every_original_qualification_flag_requires_literal_true(self):
        for name in ("strict_clippy_passed", "original_public_method_executed", "source_interval_unchanged",
                     "registry_interval_unchanged", "caller_inputs_captured"):
            for value in NOT_TRUE:
                with self.subTest(name=name, value=value):
                    native, original = qualified_metadata()
                    replace(original, name, value)
                    with self.assertRaisesRegex(ValueError, "Original qualification flag must be true: " + name):
                        reader.require_qualified_metadata(native, original)

    def test_every_native_qualification_flag_requires_literal_true(self):
        for name in ("producer_native_execution_qualified", "source_interval_unchanged",
                     "observer_and_readback_inputs_captured"):
            for value in NOT_TRUE:
                with self.subTest(name=name, value=value):
                    native, original = qualified_metadata()
                    replace(native, name, value)
                    with self.assertRaisesRegex(ValueError, "Native qualification flag must be true: " + name):
                        reader.require_qualified_metadata(native, original)

    def test_metadata_must_be_objects(self):
        for side in (0, 1):
            for value in (None, False, True, 1, "true", []):
                with self.subTest(side=side, value=value):
                    reports = list(qualified_metadata())
                    reports[side] = value
                    with self.assertRaisesRegex(ValueError, "must be JSON objects"):
                        reader.require_qualified_metadata(*reports)

    def test_original_identity_remains_required(self):
        for value in (MISSING, None, "", "0" * 40):
            with self.subTest(value=value):
                native, original = qualified_metadata()
                replace(original, "original_head", value)
                with self.assertRaisesRegex(ValueError, "original public implementation"):
                    reader.require_qualified_metadata(native, original)

    def test_actual_source_count_must_be_an_integer_count(self):
        for value in (MISSING, None, False, True, 0, -1, 1.0, "20", []):
            with self.subTest(value=value):
                native, original = qualified_metadata()
                replace(original, "actual_original_source_files", value)
                with self.assertRaisesRegex(ValueError, "source file count must be a positive integer"):
                    reader.require_qualified_metadata(native, original)

    def test_compiled_caller_requires_the_named_input_in_a_list(self):
        for value in (MISSING, None, False, True, "src/main.rs", {"src/main.rs": True}, [], ["other.rs"]):
            with self.subTest(value=value):
                native, original = qualified_metadata()
                replace(original, "actual_compiled_caller", value)
                with self.assertRaisesRegex(ValueError, "caller inputs were not captured"):
                    reader.require_qualified_metadata(native, original)

    def test_compare_refuses_failed_or_nonboolean_reports_before_artifact_reads(self):
        native, original = qualified_metadata()
        cases = [(native, actual_failed_metadata())]
        for side, name in ((0, "producer_native_execution_qualified"), (0, "source_interval_unchanged"),
                           (0, "observer_and_readback_inputs_captured"), (1, "strict_clippy_passed"),
                           (1, "original_public_method_executed"), (1, "source_interval_unchanged"),
                           (1, "registry_interval_unchanged"), (1, "caller_inputs_captured")):
            reports = copy.deepcopy((native, original))
            reports[side][name] = 1
            cases.append(reports)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            native_directory, original_directory = root / "native", root / "original"
            native_directory.mkdir()
            original_directory.mkdir()
            for index, reports in enumerate(cases):
                with self.subTest(index=index):
                    for folder, report in zip((native_directory, original_directory), reports):
                        (folder / "result.json").write_text(json.dumps(report))
                    output = root / (str(index) + ".json")
                    with self.assertRaisesRegex(ValueError, "did not finish successfully|flag must be true"):
                        reader.compare(native_directory, original_directory, output)
                    self.assertFalse(output.exists())

    def test_original_case_count_is_exact_integer(self):
        for value in (MISSING, None, False, True, 0, 39, 41, 40.0, "40"):
            with self.subTest(value=value):
                native, original = qualified_metadata()
                replace(original, "cases", value)
                with self.assertRaisesRegex(ValueError, "case count differs"):
                    reader.require_qualified_metadata(native, original)

    def test_both_backend_case_counts_are_exact_integers(self):
        for backend in ("direct", "selfhost"):
            for value in (MISSING, None, False, True, 0, 39, 41, 40.0, "40"):
                with self.subTest(backend=backend, value=value):
                    native, original = qualified_metadata()
                    replace(native["backends"][backend], "cases", value)
                    with self.assertRaisesRegex(ValueError, "case count differs"):
                        reader.require_qualified_metadata(native, original)

    def test_missing_spurious_or_nonobject_backend_is_refused(self):
        for names in ((), ("direct",), ("selfhost",), ("direct", "selfhost", "fallback")):
            with self.subTest(names=names):
                native, original = qualified_metadata()
                native["backends"] = {name: {"cases": 40} for name in names}
                with self.assertRaisesRegex(ValueError, "backend inventory differs"):
                    reader.require_qualified_metadata(native, original)
        for value in (None, False, ["direct", "selfhost"]):
            with self.subTest(value=value):
                native, original = qualified_metadata()
                native["backends"] = value
                with self.assertRaisesRegex(ValueError, "backend inventory differs"):
                    reader.require_qualified_metadata(native, original)
        for value in (None, False, 40, "40"):
            with self.subTest(value=value):
                native, original = qualified_metadata()
                native["backends"]["direct"] = value
                with self.assertRaisesRegex(ValueError, "case count differs"):
                    reader.require_qualified_metadata(native, original)


if __name__ == "__main__":
    unittest.main()
