#!/usr/bin/env python3
"""V43 admission refusal controls; synthetic metadata is not executed evidence."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.generation_streaming_reobserve_v43 import compare_original as reader
MISSING = object()
NOT_TRUE = (MISSING, False, None, 0, 1, 1.0, "true", "True", "false", [], [True], {}, {"value": True})
NATIVE_FLAGS = ("producer_native_execution_qualified", "source_interval_unchanged", "observer_and_readback_inputs_captured")
ORIGINAL_FLAGS = ("strict_clippy_passed", "original_public_method_executed", "source_interval_unchanged",
                  "registry_interval_unchanged", "caller_inputs_captured", "original_callback_appends_observed",
                  "new_caller_compiled", "protected_cache_inputs_unchanged")

def qualified_metadata():
    native = dict.fromkeys(NATIVE_FLAGS, True)
    native.update(status="ACTUAL_NATIVE_REOBSERVE_AND_MACHINE_READBACK_PASS",
                  backends={"direct": {"cases": 64}, "selfhost": {"cases": 64}})
    original = dict.fromkeys(ORIGINAL_FLAGS, True)
    original.update(status="ORIGINAL_PUBLIC_REOBSERVE_EXECUTED", cases=64,
        original_head="a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c",
        rust_commit="59807616e1fa2540724bfbac14d7976d7e4a3860",
        build_profiles=[{"debug_assertions": True, "debuginfo": 2, "opt_level": "0",
                         "overflow_checks": True, "test": False}],
        actual_original_source_files=20, actual_compiled_dep_info=63,
        actual_compiled_caller=["src/main.rs"])
    return native, original

def replace(report, key, value):
    if value is MISSING:
        report.pop(key, None)
    else:
        report[key] = value

class QualificationAdmission(unittest.TestCase):
    def refused(self, reports):
        with self.assertRaises(ValueError):
            reader.require_qualified_metadata(*reports)

    def test_completed_metadata_format_is_admitted(self):
        self.assertIsNone(reader.require_qualified_metadata(*qualified_metadata()))

    def test_metadata_must_be_objects(self):
        for side in (0, 1):
            for value in (None, False, True, 1, "true", []):
                with self.subTest(side=side, value=value):
                    reports = list(qualified_metadata())
                    reports[side] = value
                    self.refused(reports)

    def test_failure_or_missing_status_cannot_reuse_success_flags(self):
        for side in (0, 1):
            for value in (MISSING, None, True, 1, "", "true", "FAIL", "FAILED", "RUNNING"):
                with self.subTest(side=side, value=value):
                    reports = qualified_metadata()
                    replace(reports[side], "status", value)
                    self.refused(reports)

    def test_every_original_flag_requires_literal_true(self):
        for key in ORIGINAL_FLAGS:
            for value in NOT_TRUE:
                with self.subTest(key=key, value=value):
                    reports = qualified_metadata()
                    replace(reports[1], key, value)
                    self.refused(reports)

    def test_every_native_flag_requires_literal_true(self):
        for key in NATIVE_FLAGS:
            for value in NOT_TRUE:
                with self.subTest(key=key, value=value):
                    reports = qualified_metadata()
                    replace(reports[0], key, value)
                    self.refused(reports)

    def test_original_source_and_compiler_identities_are_required(self):
        for key in ("original_head", "rust_commit"):
            for value in (MISSING, None, "", "0" * 40, True):
                with self.subTest(key=key, value=value):
                    reports = qualified_metadata()
                    replace(reports[1], key, value)
                    self.refused(reports)

    def test_source_and_actual_depinfo_counts_are_positive_integers(self):
        for key in ("actual_original_source_files", "actual_compiled_dep_info"):
            for value in (MISSING, None, False, True, 0, -1, 1.0, "20", []):
                with self.subTest(key=key, value=value):
                    reports = qualified_metadata()
                    replace(reports[1], key, value)
                    self.refused(reports)

    def test_compiled_caller_requires_named_input_in_a_list(self):
        for value in (MISSING, None, False, True, "src/main.rs", {"src/main.rs": True}, [], ["other.rs"]):
            with self.subTest(value=value):
                reports = qualified_metadata()
                replace(reports[1], "actual_compiled_caller", value)
                self.refused(reports)

    def test_profile_container_and_exact_original_fields_are_required(self):
        for value in (MISSING, None, False, {}, [], [None], [{}], qualified_metadata()[1]["build_profiles"] * 2):
            with self.subTest(value=value):
                reports = qualified_metadata()
                replace(reports[1], "build_profiles", value)
                self.refused(reports)
        for key in qualified_metadata()[1]["build_profiles"][0]:
            reports = qualified_metadata()
            reports[1]["build_profiles"][0].pop(key)
            with self.subTest(missing=key):
                self.refused(reports)
        reports = qualified_metadata()
        reports[1]["build_profiles"][0]["extra"] = True
        self.refused(reports)

    def test_profile_flags_reject_equal_integer_substitutes(self):
        for key, values in (("debug_assertions", (MISSING, False, None, 1, 1.0, "true")),
                            ("overflow_checks", (MISSING, False, None, 1, 1.0, "true")),
                            ("test", (MISSING, True, None, 0, 0.0, "false"))):
            for value in values:
                with self.subTest(key=key, value=value):
                    reports = qualified_metadata()
                    replace(reports[1]["build_profiles"][0], key, value)
                    self.refused(reports)

    def test_profile_rejects_reduced_or_noninteger_debug_and_changed_optimization(self):
        for key, values in (("debuginfo", (MISSING, None, False, True, 0, 1, 2.0, "2")),
                            ("opt_level", (MISSING, None, False, True, 0, 0.0, "1", "2", "3"))):
            for value in values:
                with self.subTest(key=key, value=value):
                    reports = qualified_metadata()
                    replace(reports[1]["build_profiles"][0], key, value)
                    self.refused(reports)

    def test_original_case_inventory_is_exact_integer(self):
        for value in (MISSING, None, False, True, 0, 63, 65, 64.0, "64"):
            with self.subTest(value=value):
                reports = qualified_metadata()
                replace(reports[1], "cases", value)
                self.refused(reports)

    def test_backend_counts_and_inventory_cannot_be_truncated_or_extended(self):
        for backend in ("direct", "selfhost"):
            for value in (MISSING, None, False, True, 0, 63, 65, 64.0, "64"):
                with self.subTest(backend=backend, value=value):
                    reports = qualified_metadata()
                    replace(reports[0]["backends"][backend], "cases", value)
                    self.refused(reports)
        for names in ((), ("direct",), ("selfhost",), ("direct", "selfhost", "fallback")):
            with self.subTest(names=names):
                reports = qualified_metadata()
                reports[0]["backends"] = {name: {"cases": 64} for name in names}
                self.refused(reports)

    def test_backend_metadata_requires_objects(self):
        for value in (MISSING, None, False, True, 1, "", [], ["direct", "selfhost"]):
            with self.subTest(container=value):
                reports = qualified_metadata()
                replace(reports[0], "backends", value)
                self.refused(reports)
        for backend in ("direct", "selfhost"):
            for value in (None, False, True, 64, [], "64"):
                with self.subTest(backend=backend, value=value):
                    reports = qualified_metadata()
                    reports[0]["backends"][backend] = value
                    self.refused(reports)

    def test_compare_refuses_bad_metadata_before_artifacts_or_output(self):
        cases = []
        for side, names in ((0, NATIVE_FLAGS), (1, ORIGINAL_FLAGS)):
            for key in names:
                reports = copy.deepcopy(qualified_metadata())
                reports[side][key] = 1
                cases.append(reports)
            reports = qualified_metadata()
            reports[side]["status"] = "FAIL"
            cases.append(reports)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            folders = (root / "native", root / "original")
            for folder in folders:
                folder.mkdir()
            for index, reports in enumerate(cases):
                with self.subTest(case=index):
                    for folder, report in zip(folders, reports):
                        (folder / "result.json").write_text(json.dumps(report))
                    output = root / (str(index) + ".json")
                    with self.assertRaises(ValueError):
                        reader.compare(*folders, output)
                    self.assertFalse(output.exists())

if __name__ == "__main__":
    unittest.main()
