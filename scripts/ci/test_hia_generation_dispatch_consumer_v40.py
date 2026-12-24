#!/usr/bin/env python3
"""Data/refusal controls for the additive V40 full-library consumer runner.

Synthetic libtest records exercise admission only; these tests never report a
native execution or substitute themselves for the real Cargo/ELF qualification.
"""
from __future__ import annotations

import ast
import hashlib
import inspect
from pathlib import Path
import unittest

import run_generation_dispatch_consumer_v40 as runner


def execution(rows, passed, ignored, filtered=0):
    return ("\n".join("test " + name + " ... " + status for name, status in rows)
            + f"\n\ntest result: ok. {passed} passed; 0 failed; {ignored} ignored; "
            + f"0 measured; {filtered} filtered out; finished in 0.01s\n").encode()


class CompleteLibtestObservation(unittest.TestCase):
    names = ["module::active", "module::retained_ignored"]
    ignored = ["module::retained_ignored"]
    rows = [("module::active", "ok"), ("module::retained_ignored", "ignored, existing resource requirement")]

    def test_complete_current_registry_preserves_ignored_reason_without_qualifying_it(self):
        observed = runner.complete_execution(execution(self.rows, 1, 1), self.names, self.ignored)
        self.assertEqual((observed["registered"], observed["passed"], observed["ignored"], observed["filtered"]),
                         (2, 1, 1, 0))
        self.assertEqual(observed["tests"], ["module::active"])
        self.assertEqual(observed["preexisting_current_ignored"], {self.ignored[0]: self.rows[1][1]})
        self.assertFalse(observed["ignored_tests_qualified"])

    def test_an_ordinary_ignore_without_reason_is_preserved(self):
        rows = [(self.names[0], "ok"), (self.names[1], "ignored")]
        previous = {self.names[1]: "ignored"}
        runner.complete_execution(execution(rows, 1, 1), self.names, self.ignored, previous)

    def test_native_context_must_preserve_default_ignore_reason(self):
        with self.assertRaisesRegex(ValueError, "reason changed"):
            runner.complete_execution(execution(self.rows, 1, 1), self.names, self.ignored,
                                      {self.names[1]: "ignored, another reason"})

    def test_a_filtered_suite_cannot_claim_a_complete_library(self):
        for filtered in (1, 999):
            with self.subTest(filtered=filtered), self.assertRaisesRegex(ValueError, "zero filtered"):
                runner.complete_execution(execution(self.rows, 1, 1, filtered), self.names, self.ignored)

    def test_missing_or_duplicate_test_cannot_be_replaced_by_counts(self):
        for rows in (self.rows[:1], [self.rows[0], self.rows[0]], self.rows + [self.rows[0]]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                runner.complete_execution(execution(rows, 1, 1), self.names, self.ignored)

    def test_failure_or_new_ignore_cannot_count_as_execution(self):
        for status in ("FAILED", "ignored", "ignored, new reason", "ok (filtered)"):
            with self.subTest(status=status), self.assertRaises(ValueError):
                runner.complete_execution(execution([(self.names[0], status), self.rows[1]], 1, 1),
                                          self.names, self.ignored)

    def test_listed_ignored_test_cannot_silently_be_unignored(self):
        with self.assertRaises(ValueError):
            runner.complete_execution(execution([(self.names[0], "ok"), (self.names[1], "ok")], 2, 0),
                                      self.names, self.ignored)

    def test_wrong_or_duplicate_completion_counts_are_rejected(self):
        valid = execution(self.rows, 1, 1)
        for raw in (execution(self.rows, 2, 1), execution(self.rows, 1, 0), valid + valid.split(b"\n\n")[1],
                    valid.replace(b"test result: ok.", b"test result: FAILED.")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                runner.complete_execution(raw, self.names, self.ignored)

    def test_empty_duplicate_or_unregistered_ignore_rosters_are_rejected(self):
        for names, ignored in (([], []), (self.names + self.names[:1], self.ignored),
                               (self.names, self.ignored * 2), (self.names, ["missing::test"])):
            with self.subTest(names=names, ignored=ignored), self.assertRaises(ValueError):
                runner.complete_execution(execution(self.rows, 1, 1), names, ignored)

    def test_new_active_dispatch_tests_join_the_complete_current_registry(self):
        names = sorted([*self.names, "v40::dispatch"])
        rows = [*self.rows, ("v40::dispatch", "ok")]
        observed = runner.complete_execution(execution(rows, 2, 1), names, self.ignored,
                                             {self.names[1]: self.rows[1][1]})
        self.assertEqual(observed["tests"], ["module::active", "v40::dispatch"])


class ExplicitDispatchFeatureDomain(unittest.TestCase):
    def test_default_is_current_empty_generation_and_pq_selection(self):
        for kind in (*runner.PACKAGES, "boundary"):
            runner.verify_features([], False, kind)
            runner.verify_features(["default"], False, kind)
            for feature in (*runner.FEATURES, "pq-native-openssl", "hia-classical-auth-native"):
                with self.subTest(kind=kind, feature=feature), self.assertRaises(ValueError):
                    runner.verify_features([feature], False, kind)

    def test_complete_consumer_and_boundary_closures_are_required(self):
        for kind in runner.PACKAGES:
            runner.verify_features(list(runner.FEATURES), True, kind)
            for missing in runner.FEATURES:
                with self.subTest(kind=kind, missing=missing), self.assertRaises(ValueError):
                    runner.verify_features([name for name in runner.FEATURES if name != missing], True, kind)
        boundary = ["native", "local-mutation", "checked-bulk-fold", "dispatch"]
        runner.verify_features(boundary, True, "boundary")
        for missing in boundary:
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                runner.verify_features([name for name in boundary if name != missing], True, "boundary")

    def test_v39_or_pq_activation_cannot_label_a_dispatch_run(self):
        for extra in ("hia-generation-verify-native", "pq-native-openssl", "pq-root-v3"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                runner.verify_features([*runner.FEATURES, extra], True, "node")
        with self.assertRaises(ValueError):
            runner.verify_features(["native", "local-mutation", "checked-bulk-fold", "dispatch", "verify"],
                                   True, "boundary")

    def test_malformed_features_and_truthy_modes_are_rejected(self):
        for features in (None, {}, [None], [*runner.FEATURES, runner.FEATURE]):
            with self.subTest(features=features), self.assertRaises(ValueError):
                runner.verify_features(features, True, "m12")
        for native, kind in ((1, "m12"), ("direct", "node"), (True, "other")):
            with self.subTest(native=native, kind=kind), self.assertRaises(ValueError):
                runner.verify_features(list(runner.FEATURES), native, kind)

    def test_actual_generation_entry_roster_is_exact(self):
        native = {name: "T" for name in runner.ENTRIES}
        runner.verify_entries({**native, "ordinary_rust_function": "T"}, True)
        runner.verify_entries({"ordinary_rust_function": "T"}, False)
        for missing in runner.ENTRIES:
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                runner.verify_entries({name: value for name, value in native.items() if name != missing}, True)

    def test_other_hia_entries_and_nontext_dispatch_are_rejected(self):
        native = {name: "T" for name in runner.ENTRIES}
        for extra in ("trnm_g32_fold_step", "trnm_g39_verify_step", "trnm_g41_other_step"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                runner.verify_entries({**native, extra: "T"}, True)
        for kind in ("U", "t", "D"):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                runner.verify_entries({**native, runner.ENTRY: kind}, True)
        with self.assertRaises(ValueError):
            runner.verify_entries(native, False)


class CurrentDeclaredDispatchTests(unittest.TestCase):
    def test_every_declared_test_is_required_without_a_manual_count(self):
        source = "#[test]\nfn first() {}\n#[test]\nfn second() {}\n"
        self.assertEqual(runner.declared_names(source, "v40::"), ["v40::first", "v40::second"])

    def test_empty_duplicate_and_unaccounted_declarations_are_rejected(self):
        sources = ("", "#[test]\nfn x() {}\n#[test]\nfn x() {}",
                   "#[test]\nfn x() {}\n#[test]\nasync fn not_accounted() {}")
        for source in sources:
            with self.subTest(source=source), self.assertRaises(ValueError):
                runner.declared_names(source, "v40::")

    def test_new_ignored_dispatch_tests_cannot_enter_the_roster(self):
        for ignored in ("#[ignore]", '#[ignore = "deferred"]'):
            with self.subTest(ignored=ignored), self.assertRaises(ValueError):
                runner.declared_names(ignored + "\n#[test]\nfn required() {}", "v40::")


class ActualCommandScope(unittest.TestCase):
    env = {"TRNM_HIA_RUSTC": "/ordinary/rust/bin/rustc"}

    def test_test_builds_select_the_whole_library_with_locked_offline_inputs(self):
        for kind, package in runner.PACKAGES.items():
            for native in (False, True):
                argv = runner.cargo_arguments(self.env, "test", native, kind)
                self.assertEqual(argv[0], Path("/ordinary/rust/bin/cargo"))
                self.assertIn(package, argv)
                for argument in ("--lib", "--no-run", "--locked", "--offline", "--no-default-features"):
                    self.assertIn(argument, argv)
                self.assertEqual(runner.FEATURE in argv, native)
                self.assertNotIn("--", argv)

    def test_strict_clippy_covers_both_actual_packages_and_all_targets(self):
        for native in (False, True):
            argv = runner.cargo_arguments(self.env, "clippy", native)
            self.assertEqual(argv[-4:], ["--all-targets", "--", "-D", "warnings"])
            self.assertTrue(set(runner.PACKAGES.values()) <= set(argv))
            self.assertEqual(runner.FEATURE in argv, native)

    def test_invalid_modes_cannot_fall_back_to_default(self):
        for operation, native, kind in (("bench", False, "m12"), ("test", True, None),
                                        ("test", "selfhost", "node"), ("clippy", True, "m12")):
            with self.subTest(operation=operation, native=native, kind=kind), self.assertRaises(ValueError):
                runner.cargo_arguments(self.env, operation, native, kind)

    def test_real_execution_and_registry_argv_have_no_test_filter(self):
        tree = ast.parse(inspect.getsource(runner.library_suite))
        executable_lists = [node for node in ast.walk(tree) if isinstance(node, ast.List)
                            and node.elts and isinstance(node.elts[0], ast.Name)
                            and node.elts[0].id == "executable"]
        argv = [tuple(ast.literal_eval(value) for value in node.elts[1:]) for node in executable_lists]
        self.assertCountEqual(argv, [("--list", "--format", "terse"),
            ("--ignored", "--list", "--format", "terse"), ("--test-threads=1", "--format", "pretty")])


class AdditivePublicRoute(unittest.TestCase):
    def test_old_v39_runner_and_workflow_remain_byte_identical(self):
        frozen = {
            "scripts/ci/run_generation_verify_consumer_v39.py":
                "9f129619f3c576f763697c95a49d9c84752135ea4a74fa37875a4e7d2423d1ef",
            ".github/workflows/generation-verify-consumer-v39.yml":
                "f34d2fc4d6771d43a5b7f345d350f6fcb55f70c0e58a1ab0a4ed2fe5c0c358fe",
        }
        for name, digest in frozen.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((runner.ROOT / name).read_bytes()).hexdigest(), digest)

    def test_workflow_uses_new_reader_for_preparation_and_failure_archive(self):
        workflow = (runner.ROOT / ".github/workflows/generation-dispatch-consumer-v40.yml").read_text()
        self.assertIn("scripts/ci/hia_exact_ci_inputs_v40.py prepare", workflow)
        self.assertIn("scripts/ci/hia_exact_ci_inputs_v40.py archive", workflow)
        self.assertIn("scripts/ci/run_generation_dispatch_consumer_v40.py \\", workflow)
        self.assertNotIn("run_generation_verify_consumer_v39.py", workflow)
        self.assertNotIn("hia_exact_ci_inputs_v32.py", workflow)
        self.assertNotIn("prepare-reference", workflow)
        self.assertNotIn("prepare_pq_provider.sh", workflow)
        self.assertIn("contents: read", workflow)
        self.assertIn("cancel-in-progress: false", workflow)
        self.assertEqual(workflow.count("if: always()"), 2)

    def test_fresh_component_and_exact_v6_reader_are_called_by_the_driver(self):
        source = inspect.getsource(runner.qualify)
        self.assertIn("compat.load_reader(ROOT, expected_head)", source)
        self.assertIn('"trnm.hia-public-exact-ci-inputs.v6"', source)
        self.assertIn('ROOT / PROFILE / "qualify.py"', source)
        self.assertIn('reader.producer_graph(ROOT, expected_head)', source)
        self.assertIn('shared.compiled_dependencies(ROOT, target, before, extra_before)', source)
        self.assertIn('"current-default-metadata"', source)

    def test_scope_never_claims_ignored_historical_or_whole_chain_qualification(self):
        source = inspect.getsource(runner.qualify)
        for name in ("historical_v39_qualification_reused", "historical_original_full_libraries_compared",
                     "all_retained_native_objects_requalified", "ignored_tests_qualified",
                     "whole_chain_native", "production_activation"):
            with self.subTest(name=name):
                self.assertIn('"' + name + '": False', source)
        self.assertEqual(runner.CONTEXTS, (("current-default", None), ("direct-dispatch", "direct"),
                                         ("selfhost-dispatch", "selfhost")))


if __name__ == "__main__":
    unittest.main()
