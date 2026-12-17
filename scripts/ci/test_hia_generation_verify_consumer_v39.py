#!/usr/bin/env python3
"""Reject incomplete or mislabeled verify consumer observations.

These are data and source-roster controls. They do not claim that Cargo, a Node,
an M12 consumer, or any of the funded original tests executed.
"""
from __future__ import annotations

import copy
import os
from pathlib import Path
import sys
import unittest

CI = Path(__file__).resolve().parent
sys.path.insert(0, str(CI))
import run_generation_verify_consumer_v39 as runner

runner.inputs.require(Path(runner.__file__).resolve(strict=True) ==
                      CI / "run_generation_verify_consumer_v39.py",
                      "Consumer control imported a foreign runner")


class ActualFeatureObservation(unittest.TestCase):
    def setUp(self):
        self.native = ["default", runner.PREPARE, runner.LOCAL, runner.BULK, runner.VERIFY]
        self.boundary = ["default", "native", "local-mutation", "checked-bulk-fold", "verify"]

    def test_complete_explicit_closure_is_accepted_without_mutation(self):
        original = copy.deepcopy(self.native)
        for package in ("m12", "node"):
            runner.verify_feature_profile(self.native, "verify", package)
        self.assertEqual(self.native, original)

    def test_default_contains_no_generation_activation(self):
        runner.verify_feature_profile(["default"], None, "m12")
        runner.verify_feature_profile(["default", "pq-native-openssl"], None, "node")
        for feature in (runner.PREPARE, runner.LOCAL, runner.BULK, runner.VERIFY):
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                runner.verify_feature_profile(["default", feature], None, "node")

    def test_no_part_of_the_native_closure_may_be_omitted(self):
        for feature in (runner.PREPARE, runner.LOCAL, runner.BULK, runner.VERIFY):
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                runner.verify_feature_profile([name for name in self.native if name != feature],
                                              "verify", "m12")

    def test_unreviewed_generation_features_are_rejected(self):
        with self.assertRaises(ValueError):
            runner.verify_feature_profile(self.native + ["hia-generation-unreviewed-native"],
                                          "verify", "node")

    def test_boundary_requires_both_implementation_and_selection(self):
        runner.verify_feature_profile(self.boundary, "verify", "provider")
        for feature in ("native", "local-mutation", "checked-bulk-fold", "verify"):
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                runner.verify_feature_profile([name for name in self.boundary if name != feature],
                                              "verify", "provider")

    def test_default_boundary_cannot_emit_native_code(self):
        runner.verify_feature_profile(["default"], None, "provider")
        for feature in ("native", "local-mutation", "checked-bulk-fold", "verify"):
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                runner.verify_feature_profile(["default", feature], None, "provider")

    def test_unreviewed_boundary_feature_is_rejected(self):
        for feature in ("payment", "settlement", "unreviewed"):
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                runner.verify_feature_profile(self.boundary + [feature], "verify", "provider")

    def test_duplicate_or_nonstring_observations_are_rejected(self):
        for value in (self.native + [runner.VERIFY], self.native + [None], {}, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                runner.verify_feature_profile(value, "verify", "m12")

    def test_old_mode_cannot_label_the_new_profile(self):
        for mode in ("local-only", "combined", "direct", ""):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                runner.verify_feature_profile(self.native, mode, "m12")

    def test_native_cli_selects_one_explicit_profile_and_retains_node_pq(self):
        self.assertEqual(runner.feature_selection("verify", "m12"), [runner.VERIFY])
        self.assertEqual(runner.feature_selection("verify", "node"),
                         ["pq-native-openssl", runner.VERIFY])
        self.assertEqual(runner.feature_selection(None, "m12"), [])
        self.assertEqual(runner.feature_selection(None, "node"), ["pq-native-openssl"])

    def test_unknown_configuration_cannot_use_default_fallback(self):
        for mode, package in (("combined", "m12"), ("direct", "node"),
                              ("verify", "unknown"), (None, "unknown")):
            with self.subTest(mode=mode, package=package), self.assertRaises(ValueError):
                runner.feature_selection(mode, package)


class ActualEntryObservation(unittest.TestCase):
    def test_all_four_real_native_entries_are_required(self):
        symbols = {entry: "T" for entry in runner.ENTRIES.values()}
        runner.verify_entry_profile({**symbols, "ordinary_rust_symbol": "T"}, "verify")
        for entry in symbols:
            changed = {name: kind for name, kind in symbols.items() if name != entry}
            with self.subTest(missing=entry), self.assertRaises(ValueError):
                runner.verify_entry_profile(changed, "verify")

    def test_old_fold_or_additional_native_entry_is_rejected(self):
        symbols = {entry: "T" for entry in runner.ENTRIES.values()}
        for entry in ("trnm_g32_fold_step", "trnm_g38_payment_step"):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                runner.verify_entry_profile({**symbols, entry: "T"}, "verify")

    def test_default_requires_no_native_entry(self):
        runner.verify_entry_profile({"ordinary_rust_symbol": "T"}, None)
        for entry in runner.ENTRIES.values():
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                runner.verify_entry_profile({entry: "T"}, None)

    def test_verify_entry_must_be_defined_text(self):
        symbols = {entry: "T" for entry in runner.ENTRIES.values()}
        for kind in ("U", "t", "D"):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                runner.verify_entry_profile({**symbols, runner.ENTRIES["verify"]: kind}, "verify")

    def test_unreviewed_mode_and_malformed_symbol_records_are_rejected(self):
        with self.assertRaises(ValueError):
            runner.verify_entry_profile({}, "checked-bulk")
        for value in (None, [], {"symbol": None}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                runner.verify_entry_profile(value, "verify")


class ActualRequiredSourceRoster(unittest.TestCase):
    def test_all_existing_combined_required_tests_remain_selected(self):
        for kind, count in (("m12", 38), ("node", 13)):
            expected = sorted(set(runner.declarations(runner.LOCAL_TESTS[kind])) |
                              set(runner.shared.declared_tests(kind)) |
                              set(runner.declarations(runner.VERIFY_TESTS[kind])))
            observed = runner.declared_tests(kind)
            self.assertEqual(set(observed), {"verify"})
            self.assertEqual(observed["verify"], expected)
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
                         "prepare": "trnm_g32_prepare_step", "mutation": "trnm_g33_mutate_step",
                         "verify": "trnm_g39_verify_step"})
        self.assertEqual(runner.OBJECT_FILES, {"fold": "g34-fold.o", "prepare": "g32-prepare.o",
                                             "mutation": "mutation.o", "verify": "verify.o"})
        self.assertEqual(runner.RAW_FILES, {"fold": "g34-fold-raw.o", "prepare": "g32-prepare-raw.o"})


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
