#!/usr/bin/env python3
"""Admission and evidence-retention controls for the additive current V48 route.

Synthetic records and inert temporary files exercise refusal paths only. These
controls do not execute native code, qualify a library or replace the real CI.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import inspect
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import hia_native31_current_run_v1 as runner
import hia_native31_current_test_support_v1 as support


def feature_closure(mode, kind):
    roles = runner.MODES[mode]
    if not roles:
        return []
    if kind == "boundary":
        return [*runner.COMMON_BOUNDARY, *roles]
    return [*runner.COMMON_FEATURES, *(runner.FEATURES[role] for role in roles)]


def synthetic_contexts():
    contexts = {}
    for name, backend, mode in runner.CONTEXTS:
        names = sorted(["retained::active", "retained::ignored", *(
            role + "::active" for role in ((*runner.MODES[mode], "common") if mode != "default" else ()))])
        observed = {"registered": len(names), "passed": len(names) - 1, "failed": 0,
                    "ignored": 1, "filtered": 0, "ignored_tests_qualified": False,
                    "tests": [name for name in names if name != "retained::ignored"],
                    "preexisting_current_ignored": {"retained::ignored": "ignored, original resource requirement"}}
        suites = {kind: {"registry": names.copy(), "executed": copy.deepcopy(observed)} for kind in runner.PACKAGES}
        contexts[name] = {"status": "PASS", "backend": backend, "mode": mode, "fresh_target": True,
            "source_interval_unchanged": True, "suites": suites,
            "temporary_preflight": {"status": "PASS", "bind_connect_accept_roundtrip": True},
            "retained_target": {"rebuildable_target_removed": True},
            "coordinator_readback": {role: [{"actual_executed_library_readback": {
                kind: {"synthetic_admission_record": True, "complete_text_equal_after_exact_relocations": True,
                       "actual_native_targets_bound_inside_image": True} for kind in runner.readback_kinds(role)}}]
                for role in runner.selected_components(mode)}}
    return contexts


class ExplicitCurrentProfiles(unittest.TestCase):
    def test_exactly_thirty_one_default_and_native_contexts_are_required(self):
        self.assertEqual(len(runner.CONTEXTS), 31)
        self.assertEqual(runner.CONTEXTS[0], ("current-default", None, "default"))
        import itertools
        combinations = {"-".join(roles) for count in (1, 2, 3, 4)
                        for roles in itertools.combinations(("verify", "dispatch", "payment", "settlement"), count)}
        self.assertEqual(set(runner.CONTEXTS[1:]), {
            (backend + "-" + mode, backend, mode) for mode in combinations for backend in ("direct", "selfhost")})


    def test_each_actual_consumer_and_boundary_feature_closure_is_exact(self):
        for mode in runner.MODES:
            for kind in runner.PACKAGES:
                expected = feature_closure(mode, kind)
                with self.subTest(mode=mode, kind=kind):
                    runner.verify_features(expected, mode, kind)
                    runner.verify_features(["default", *expected], mode, kind)
                    for missing in expected:
                        with self.assertRaises(ValueError):
                            runner.verify_features([name for name in expected if name != missing], mode, kind)
                    for extra in ("pq-native-openssl", "hia-classical-auth-native", "unknown", *set(
                            feature_closure("verify-dispatch-payment-settlement", kind)) - set(expected)):
                        with self.assertRaises(ValueError):
                            runner.verify_features([*expected, extra], mode, kind)

    def test_malformed_features_and_implicit_modes_are_rejected(self):
        for features in (None, {}, [None], ["default", "default"]):
            with self.subTest(features=features), self.assertRaises(ValueError):
                runner.verify_features(features, "default", "m12")
        for mode in (True, False, None, "native", "verify+dispatch"):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                runner.selected(mode)

    def test_actual_elf_entries_match_every_selected_coordinator(self):
        for mode in runner.MODES:
            expected = {name: "T" for name in runner.entries(mode)}
            runner.verify_entries({**expected, "ordinary_rust_function": "T"}, mode)
            for missing in expected:
                with self.subTest(mode=mode, missing=missing), self.assertRaises(ValueError):
                    runner.verify_entries({name: value for name, value in expected.items() if name != missing}, mode)
            for extra in ("trnm_g32_fold_step", "trnm_g99_unknown_step", *set(
                    runner.entries("verify-dispatch-payment-settlement")) - set(expected)):
                with self.subTest(mode=mode, extra=extra), self.assertRaises(ValueError):
                    runner.verify_entries({**expected, extra: "T"}, mode)
            for entry in expected:
                for kind in ("U", "D", "t"):
                    with self.subTest(mode=mode, entry=entry, kind=kind), self.assertRaises(ValueError):
                        runner.verify_entries({**expected, entry: kind}, mode)

    def test_cargo_builds_use_whole_libraries_and_strict_clippy_without_profile_overrides(self):
        env = {"TRNM_HIA_RUSTC": "/ordinary/rust/bin/rustc"}
        for mode in runner.MODES:
            for kind, package in runner.PACKAGES.items():
                argv = runner.cargo_arguments(env, "test", mode, kind)
                self.assertEqual(argv[0], Path("/ordinary/rust/bin/cargo"))
                for item in (package, "--lib", "--no-run", "--locked", "--offline", "--no-default-features"):
                    self.assertIn(item, argv)
                self.assertNotIn("--", argv)
                self.assertNotIn("--profile", argv)
                self.assertNotIn("--release", argv)
                self.assertEqual("--features" in argv, mode != "default")
                if mode != "default":
                    self.assertEqual(argv[argv.index("--features") + 1].split(","),
                                     (list(runner.COMMON_BOUNDARY) + list(runner.MODES[mode]) if kind == "boundary"
                                      else [runner.FEATURES[role] for role in runner.MODES[mode]]))
            argv = runner.cargo_arguments(env, "clippy", mode)
            self.assertEqual(argv[-4:], ["--all-targets", "--", "-D", "warnings"])
            self.assertTrue(set(runner.PACKAGES.values()) <= set(argv))

    def test_real_execution_and_registry_commands_have_no_test_filter(self):
        tree = ast.parse(inspect.getsource(runner.library_suite))
        lists = [node for node in ast.walk(tree) if isinstance(node, ast.List)
                 and node.elts and isinstance(node.elts[0], ast.Name) and node.elts[0].id == "executable"]
        argv = [tuple(ast.literal_eval(value) for value in node.elts[1:]) for node in lists]
        self.assertCountEqual(argv, [("--list", "--format", "terse"),
            ("--ignored", "--list", "--format", "terse"), ("--test-threads=1", "--format", "pretty")])

    def test_actual_original_profile_rejects_reduced_debug_and_missing_or_coerced_fields(self):
        import hia_native31_current_join_v1 as join
        fixture = runner.CI_ROOT / "fixtures/generation-current-consumers-v41/ai395-a40-node-result-original.json"
        actual = json.loads(fixture.read_text())["original_test_profile"]
        runner.verify_test_profile(actual, "node")
        for kind in runner.PACKAGES:
            original = {**actual, "opt_level": "3" if kind == "node" else "0"}
            runner.verify_test_profile(original, kind)
            for field, values in (("debuginfo", (0, 1, "2", 2.0, True, None)),
                                  ("test", (False, 1, "true", None)),
                                  ("debug_assertions", (False, 1, "true", None)),
                                  ("overflow_checks", (False, 1, "true", None)),
                                  ("opt_level", ("1", "2", 0, 3, None))):
                for value in values:
                    with self.subTest(kind=kind, field=field, value=value), self.assertRaises(ValueError):
                        runner.verify_test_profile({**original, field: value}, kind)
                with self.subTest(kind=kind, missing=field), self.assertRaises(ValueError):
                    runner.verify_test_profile({key: value for key, value in original.items() if key != field}, kind)
        self.assertIn('verify_test_profile(artifact["profile"], kind)', inspect.getsource(runner.library_suite))
        self.assertIn('runner.verify_test_profile(artifact["profile"], kind)', inspect.getsource(join.validate_group))

    def test_reader_environment_removes_other_backend_selectors_and_restores_the_caller(self):
        old = {name: "previous-" + name for name in runner.READER_ENVIRONMENT}
        selected = {"HIA_TOOLCHAIN_ROOT": "/current/hepta", "TRNM_HIA_PREPARE_BACKEND": "direct"}
        with patch.dict(os.environ, old):
            with runner.reader_environment(selected):
                self.assertEqual({name: os.environ[name] for name in selected}, selected)
                self.assertTrue(all(name not in os.environ for name in runner.READER_ENVIRONMENT if name not in selected))
            self.assertEqual({name: os.environ[name] for name in old}, old)


    def test_payment_selects_both_objects_without_adding_a_fifth_feature(self):
        self.assertEqual(tuple(runner.FEATURES), ("verify", "dispatch", "payment", "settlement"))
        self.assertEqual(runner.selected_components("payment"), (*runner.COMMON_COMPONENTS, "payment", "reobserve"))
        self.assertEqual(runner.selected_components("verify-dispatch-payment-settlement"),
                         (*runner.COMMON_COMPONENTS, "verify", "dispatch", "payment", "reobserve", "settlement"))
        self.assertIn("trnm_g41_payment_step", runner.entries("payment"))
        self.assertIn("trnm_g43_reobserve_step", runner.entries("payment"))
        for mode in runner.MODES:
            features = runner.cargo_arguments({"TRNM_HIA_RUSTC": "/ordinary/rustc"}, "test", mode, "m12")
            if "--features" in features:
                selected = features[features.index("--features") + 1].split(",")
                self.assertEqual(len(selected), len(set(selected)))
                self.assertNotIn("hia-generation-reobserve-native", selected)

    def test_payment_cannot_finish_without_either_actual_library_object_readback(self):
        for component in ("payment", "reobserve"):
            contexts = synthetic_contexts()
            del contexts["direct-payment"]["coordinator_readback"][component]
            with self.subTest(component=component), self.assertRaisesRegex(ValueError, "readback is missing"):
                runner.complete_contexts(contexts)


class ScopedContextObservations(unittest.TestCase):
    def test_every_native_selection_requires_a_fresh_default_and_exact_one_native_context(self):
        for selected in runner.CONTEXTS:
            expected = ((runner.CONTEXTS[0],) if selected == runner.CONTEXTS[0]
                        else (runner.CONTEXTS[0], selected))
            self.assertEqual(runner.contexts_for_selection(selected[0]), expected)
            observations = {name: row for name, row in synthetic_contexts().items()
                            if name in {item[0] for item in expected}}
            runner.complete_observations(observations, expected)
            for missing in observations:
                with self.subTest(selection=selected[0], missing=missing), self.assertRaises(ValueError):
                    runner.complete_observations({name: row for name, row in observations.items()
                                                  if name != missing}, expected)

    def test_scoped_observations_never_set_the_two_full_qualification_flags(self):
        for selected, _, _ in runner.CONTEXTS:
            result = runner.completion_fields("all", selected)
            self.assertEqual(result["status"], runner.CONTEXT_SUCCESS)
            self.assertIs(result["requested_contexts_qualified"], True)
            self.assertIs(result["current_complete_active_libraries_qualified"], False)
            self.assertIs(result["current_verify_dispatch_payment_settlement_composition_qualified"], False)
        self.assertEqual(runner.completion_fields("all", None)["status"], runner.SUCCESS)
        for group in runner.GROUP_KEYS:
            self.assertEqual(runner.completion_fields(group, None)["status"], runner.GROUP_SUCCESS)

    def test_unknown_selections_and_combined_group_selection_are_refused(self):
        for value in (None, True, False, 1, "payment", "selfhost-reobserve", "../selfhost-payment"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                runner.contexts_for_selection(value)
        for group in ("part-a", "part-e", True, "unknown"):
            with self.subTest(group=group), self.assertRaises(ValueError):
                runner.completion_fields(group, "selfhost-payment")
        self.assertIn("add_mutually_exclusive_group()", inspect.getsource(runner.main))

    def test_scoped_payment_reuses_complete_execution_and_both_actual_object_requirements(self):
        selected = runner.contexts_for_selection("selfhost-payment")
        observations = {name: row for name, row in synthetic_contexts().items()
                        if name in {item[0] for item in selected}}
        for kind in runner.PACKAGES:
            changed = copy.deepcopy(observations)
            changed["selfhost-payment"]["suites"][kind]["executed"]["failed"] = 1
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                runner.complete_observations(changed, selected)
        for component in ("payment", "reobserve"):
            changed = copy.deepcopy(observations)
            del changed["selfhost-payment"]["coordinator_readback"][component]
            with self.subTest(component=component), self.assertRaises(ValueError):
                runner.complete_observations(changed, selected)
        self.assertIn('complete_observations(result["contexts"], requested)', inspect.getsource(runner.qualify))


class CompleteCurrentRegistries(unittest.TestCase):
    baseline = {"registry": ["old::active", "old::ignored"], "ignored_registry": ["old::ignored"]}
    required = {"verify": ["verify::active"], "dispatch": ["dispatch::active"],
                "payment": ["payment::active", "reobserve::active"], "settlement": ["settlement::active"],
                "common": ["readback::active"]}

    def test_every_selected_declaration_joins_the_retained_default_library(self):
        for mode in runner.MODES:
            names = sorted([*self.baseline["registry"], *(name for role in ((*runner.MODES[mode], "common") if mode != "default" else ()) for name in self.required[role])])
            needed = runner.verify_registry(names, self.baseline["ignored_registry"],
                self.baseline if mode != "default" else None, self.required, mode)
            self.assertEqual(needed, sorted(name for role in ((*runner.MODES[mode], "common") if mode != "default" else ()) for name in self.required[role]))
        actual = runner.required_tests()
        self.assertEqual(set(actual), set(runner.PACKAGES))
        self.assertTrue(all(set(roles) == {*runner.FEATURES, "common"} for roles in actual.values()))
        self.assertTrue(all(all(actual[kind].values()) for kind in runner.CONSUMERS))
        self.assertTrue(actual["boundary"]["common"])
        self.assertTrue(all(actual["boundary"][role] == [] for role in runner.FEATURES))

    def test_missing_selected_or_activated_unselected_tests_are_rejected(self):
        for mode in set(runner.MODES) - {"default"}:
            names = sorted([*self.baseline["registry"], *(name for role in ((*runner.MODES[mode], "common") if mode != "default" else ()) for name in self.required[role])])
            for role in runner.MODES[mode]:
                with self.subTest(mode=mode, role=role), self.assertRaises(ValueError):
                    runner.verify_registry([name for name in names if name != self.required[role][0]],
                        self.baseline["ignored_registry"], self.baseline, self.required, mode)
        with self.assertRaisesRegex(ValueError, "unselected"):
            runner.verify_registry([*self.baseline["registry"], "dispatch::active"],
                self.baseline["ignored_registry"], None, self.required, "default")

    def test_retained_tests_or_original_ignores_cannot_be_removed(self):
        for names, ignored in ((["old::ignored", "verify::active"], ["old::ignored"]),
                               ([*self.baseline["registry"], "verify::active"], []),
                               ([*self.baseline["registry"], "verify::active"], ["old::ignored", "verify::active"])):
            with self.subTest(names=names, ignored=ignored), self.assertRaises(ValueError):
                runner.verify_registry(names, ignored, self.baseline, self.required, "verify")

    def test_all_thirty_one_contexts_must_finish_with_real_scope_and_execution_fields(self):
        runner.complete_contexts(synthetic_contexts())
        for key, value in (("status", "RUNNING"), ("backend", "direct"), ("mode", "verify"),
                           ("fresh_target", False), ("source_interval_unchanged", False)):
            contexts = synthetic_contexts()
            contexts["current-default"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                runner.complete_contexts(contexts)
        for missing in ("current-default", "direct-verify", "selfhost-verify-dispatch"):
            contexts = synthetic_contexts()
            del contexts[missing]
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                runner.complete_contexts(contexts)

    def test_empty_or_partial_selected_elf_readbacks_cannot_complete_a_context(self):
        for records in ([], [{"actual_executed_library_readback": {}}],
                        [{"actual_executed_library_readback": {"m12": {"readback": True}}}],
                        [{"actual_executed_library_readback": {"m12": {}, "node": {"readback": True}}}]):
            contexts = synthetic_contexts()
            contexts["direct-verify-dispatch"]["coordinator_readback"]["verify"] = records
            with self.subTest(records=records), self.assertRaisesRegex(ValueError, "ELF readback"):
                runner.complete_contexts(contexts)

    def test_missing_actual_socket_preflight_cannot_complete_a_context(self):
        for key, value in (("status", "FAIL"), ("bind_connect_accept_roundtrip", False)):
            contexts = synthetic_contexts()
            contexts["current-default"]["temporary_preflight"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "has not passed"):
                runner.complete_contexts(contexts)

    def test_failed_filtered_or_ignored_execution_cannot_complete_a_context(self):
        for key, value in (("failed", 1), ("filtered", 1), ("passed", 0),
                           ("failed", False), ("filtered", False), ("passed", True),
                           ("registered", 0), ("ignored_tests_qualified", True)):
            contexts = synthetic_contexts()
            contexts["direct-dispatch"]["suites"]["m12"]["executed"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "unfiltered"):
                runner.complete_contexts(contexts)

    def test_each_elf_readback_requires_both_literal_machine_comparison_flags(self):
        for flag in ("complete_text_equal_after_exact_relocations", "actual_native_targets_bound_inside_image"):
            for value in (False, None, "true", 1, 1.0):
                contexts = synthetic_contexts()
                contexts["direct-verify-dispatch-payment"]["coordinator_readback"]["payment"][0][
                    "actual_executed_library_readback"]["node"][flag] = value
                with self.subTest(flag=flag, value=value), self.assertRaisesRegex(ValueError, "ELF readback"):
                    runner.complete_contexts(contexts)

    def test_direct_and_selfhost_must_observe_the_same_complete_registry(self):
        contexts = synthetic_contexts()
        contexts["selfhost-verify"]["suites"]["node"]["registry"][0] = "another::active"
        with self.assertRaisesRegex(ValueError, "registries differ"):
            runner.complete_contexts(contexts)

    def test_combined_selection_cannot_drop_an_individually_retained_test(self):
        contexts = synthetic_contexts()
        for backend in ("direct", "selfhost"):
            suite = contexts[backend + "-verify"]["suites"]["node"]
            suite["registry"].append("individual::retained_extra")
            suite["executed"]["registered"] += 1
            suite["executed"]["passed"] += 1
            suite["executed"]["tests"].append("individual::retained_extra")
        with self.assertRaisesRegex(ValueError, "Combined coordinator registry differs"):
            runner.complete_contexts(contexts)


class FreshComponentAdmission(unittest.TestCase):
    def setUp(self):
        identity = {"bytes": 12, "sha256": "a" * 64}
        self.source = {"sources": {"hia/observer.py": identity}}
        self.component = {"schema": "trnm.generation-streaming-dispatch-qualification.v40",
            "status": "ACTUAL_NATIVE_DISPATCH_AND_MACHINE_READBACK_PASS",
            "producer_native_execution_qualified": True, "source_interval_unchanged": True,
            "observer_and_readback_inputs_captured": True,
            "source_sha256": {"hia/observer.py": identity},
            "observation_input_sha256": {"hia/observer.py": identity},
            "backends": {backend: {"cases": 40, "native_calls": 12} for backend in ("direct", "selfhost")}}

    def test_only_the_new_capture_claim_and_exact_component_schema_are_accepted(self):
        runner.check_component("dispatch", self.component, self.source)
        for key, value in (("schema", "old"), ("status", "FAIL"), ("producer_native_execution_qualified", False),
                           ("source_interval_unchanged", False), ("observer_and_readback_inputs_captured", False)):
            component = copy.deepcopy(self.component)
            component[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                runner.check_component("dispatch", component, self.source)

    def test_payment_has_its_own_exact_namespace_and_literal_execution_flags(self):
        payment = copy.deepcopy(self.component)
        payment.update(schema=runner.COORDINATORS["payment"]["qualification_schema"],
                       status=runner.COORDINATORS["payment"]["qualification_status"])
        runner.check_component("payment", payment, self.source)
        with self.assertRaises(ValueError):
            runner.check_component("dispatch", payment, self.source)
        with self.assertRaises(ValueError):
            runner.check_component("payment", self.component, self.source)
        for field in ("producer_native_execution_qualified", "source_interval_unchanged",
                      "observer_and_readback_inputs_captured"):
            for value in (False, None, "true", 1, 1.0):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    runner.check_component("payment", {**payment, field: value}, self.source)
            changed = dict(payment)
            del changed[field]
            with self.assertRaises((ValueError, KeyError)):
                runner.check_component("payment", changed, self.source)

    def test_missing_backend_cases_or_actual_calls_are_rejected(self):
        for key, value in (("cases", 39), ("cases", True), ("native_calls", 0), ("native_calls", True), ("native_calls", 13)):
            component = copy.deepcopy(self.component)
            component["backends"]["direct"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                runner.check_component("dispatch", component, self.source)

    def test_missing_or_changed_observer_input_maps_are_rejected(self):
        for key in ("source_sha256", "observation_input_sha256"):
            component = copy.deepcopy(self.component)
            component[key] = {}
            with self.subTest(key=key), self.assertRaises(ValueError):
                runner.check_component("dispatch", component, self.source)
        component = copy.deepcopy(self.component)
        component["observation_input_sha256"]["hia/not-captured.py"] = {"bytes": 0, "sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "not source captured"):
            runner.check_component("dispatch", component, self.source)
        with self.assertRaisesRegex(ValueError, "triggering source"):
            runner.check_component("dispatch", self.component, {"sources": {}})


    def test_all_component_namespaces_and_exact_case_censuses_are_distinct(self):
        self.assertEqual({role: runner.COORDINATORS[role]["cases"] for role in runner.FRESH_COMPONENTS},
                         {"dispatch": 40, "payment": 40, "reobserve": 64, "settlement": 80, "readback": 60, "checkpoint": 96})
        for role in runner.FRESH_COMPONENTS:
            spec = runner.COORDINATORS[role]
            component = copy.deepcopy(self.component)
            component.update(schema=spec["qualification_schema"], status=spec["qualification_status"])
            for row in component["backends"].values():
                row["cases"] = spec["cases"]
            runner.check_component(role, component, self.source)
            for wrong in (True, None, str(spec["cases"]), spec["cases"] - 1, spec["cases"] + 1):
                changed = copy.deepcopy(component)
                changed["backends"]["direct"]["cases"] = wrong
                with self.subTest(role=role, wrong=wrong), self.assertRaises(ValueError):
                    runner.check_component(role, changed, self.source)
            for other in set(runner.FRESH_COMPONENTS) - {role}:
                with self.subTest(role=role, other=other), self.assertRaises(ValueError):
                    runner.check_component(other, component, self.source)


class ActualNativeReaderInputs(unittest.TestCase):
    def test_every_loaded_native_reader_is_bound_to_the_captured_producer(self):
        for role in runner.FRESH_COMPONENTS:
            runner.module_at(runner.COORDINATORS[role]["profile"].replace("/", ".") + ".qualify")
        runner.module_at("hia.platform.generation_recovery_digests_v47.qualify")
        runner.module_at("hia.platform.generation_recovery_digests_v47.readback")
        runner.module_at("hia.platform.generation_streaming_verify_v39.readback")
        runner.module_at("hia.platform.auth_delta_candidate.run_signed_h1")
        capture = runner.module_at("hia.platform.generation_streaming_payment_v41.qualify")
        sources = {path.relative_to(runner.ROOT).as_posix(): identity
                   for path, identity in capture.imported_sources().items()}
        self.assertEqual(runner.native_reader_inputs({"sources": sources}), sources)
        sources.pop("hia/platform/task_kernel/readback_provider.py")
        with self.assertRaisesRegex(ValueError, "actual native reader"):
            runner.native_reader_inputs({"sources": sources})


class CompletedTargetRetention(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="trnm-current-v40-controls-")
        self.addCleanup(self.temporary.cleanup)
        self.context = Path(self.temporary.name).resolve()
        self.target = self.context / "target"
        deps = self.target / "debug/deps"
        deps.mkdir(parents=True)
        self.suites = {}
        for kind in runner.PACKAGES:
            executable = deps / (kind + "-control")
            executable.write_bytes(b"INERT CONTROL DATA; NEVER EXECUTED: " + kind.encode())
            self.suites[kind] = {"executable": str(executable), "identity": runner.ordinary(executable),
                "executed": {"failed": 0, "filtered": 0, "passed": 1}}
        self.dep_info = deps / "control.d"
        self.dep_info.write_text("inert dep-info control\n")
        build = self.target / "debug/build/trnm-generation-prepare-boundary-control"
        self.native_output = build / "out/verify-v39/libtrnm_generation_verify_v39.a"
        self.native_output.parent.mkdir(parents=True)
        self.native_output.write_bytes(b"inert archive data")
        self.native_output.with_name("verify-raw.o").write_bytes(b"inert raw object data")
        for name in ("output", "stderr", "root-output", "invoked.timestamp"):
            (build / name).write_text("inert build observation: " + name)
        self.raw = self.context / "commands/example/stdout.raw"
        self.raw.parent.mkdir(parents=True)
        self.raw.write_bytes(b"raw command observation remains outside the cache")

    def test_completed_cache_removal_retains_executables_native_outputs_dep_info_and_build_logs(self):
        originals = {path.relative_to(self.target): path.read_bytes() for path in self.target.rglob("*") if path.is_file()}
        report = runner.retain_completed_target(self.context, self.target, self.suites)
        self.assertTrue(report["rebuildable_target_removed"])
        self.assertFalse(self.target.exists())
        self.assertEqual((report["dep_info_files"], report["build_log_files"]), (1, 4))
        self.assertEqual(set(report["executables"]), set(runner.PACKAGES))
        for relative, raw in originals.items():
            self.assertEqual((self.context / "retained-target" / relative).read_bytes(), raw)
        self.assertTrue(self.raw.is_file())
        self.assertEqual(json.loads((self.context / "retained-target.json").read_text()), report)

    def test_failed_or_filtered_suites_keep_the_complete_target(self):
        for key, value in (("failed", 1), ("filtered", 1), ("passed", 0)):
            suites = copy.deepcopy(self.suites)
            suites["node"]["executed"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "incomplete"):
                runner.retain_completed_target(self.context, self.target, suites)
            self.assertTrue(self.target.is_dir())
            self.assertFalse((self.context / "retained-target").exists())

    def test_missing_dep_info_or_changed_executable_prevents_cleanup(self):
        self.dep_info.unlink()
        with self.assertRaisesRegex(ValueError, "dep-info"):
            runner.retain_completed_target(self.context, self.target, self.suites)
        self.dep_info.write_text("inert dep-info control\n")
        Path(self.suites["m12"]["executable"]).write_bytes(b"changed after execution observation")
        with self.assertRaisesRegex(ValueError, "changed before retention"):
            runner.retain_completed_target(self.context, self.target, self.suites)
        self.assertTrue(self.target.is_dir())

    def test_foreign_target_or_preexisting_evidence_directory_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "private target"):
            runner.retain_completed_target(self.context, self.target / "debug", self.suites)
        (self.context / "retained-target").mkdir()
        with self.assertRaisesRegex(ValueError, "fresh directory"):
            runner.retain_completed_target(self.context, self.target, self.suites)
        self.assertTrue(self.target.is_dir())

    def test_partial_copy_failure_keeps_original_target_and_partial_evidence(self):
        retain = runner.shared.retain
        copied = []
        def fail_second(path, destination):
            result = retain(path, destination)
            copied.append(destination)
            if len(copied) == 2:
                raise OSError("control: simulated interrupted retention")
            return result
        with patch.object(runner.shared, "retain", side_effect=fail_second), self.assertRaises(OSError):
            runner.retain_completed_target(self.context, self.target, self.suites)
        self.assertTrue(self.target.is_dir())
        self.assertEqual(len(copied), 2)
        self.assertTrue(all(path.is_file() for path in copied))

    def test_a_changed_retained_copy_prevents_cleanup(self):
        retain = runner.shared.retain
        def alter_copy(path, destination):
            result = retain(path, destination)
            destination.write_bytes(b"control: changed retained copy")
            return result
        with patch.object(runner.shared, "retain", side_effect=alter_copy), self.assertRaisesRegex(ValueError, "before cleanup"):
            runner.retain_completed_target(self.context, self.target, self.suites)
        self.assertTrue(self.target.is_dir())
        self.assertFalse(json.loads((self.context / "retained-target.json").read_text())["rebuildable_target_removed"])


class AdditiveCurrentRoute(unittest.TestCase):
    def test_frozen_v39_workflow_and_runner_keep_their_original_bytes(self):
        frozen = {
            '.github/workflows/generation-dispatch-consumer-v40.yml': '9ca10efe33d4c64393da33949e1e200a69f7bd01073c808bb074eb749b907c46',
            '.github/workflows/generation-current-consumers-v40.yml': 'bd89bfdc66b187ae37d3d7627d5471f57902b66d8f9ebee732d487b62732396d',
            'scripts/ci/hia_current_graph_compat_v40.py': '4fbdb1e457875e9905d4d49f5c85576dd252d22d655a98924ae22cec2b31284e',
            'scripts/ci/hia_exact_ci_inputs_v40.py': '234fbcae1f88234c113eb62fb098c04612977aab4a664be86d9400376f3efd40',
            'scripts/ci/hia_exact_ci_graph_v40.py': '6f15e523f0646250b507e4adc300a7f4363c9e78d6c3bae4eb928d350ec51d3a',
            'scripts/ci/run_generation_current_consumers_v40.py': '5e412849155207b1bcadcb6c5c3ceceb88c0544c2a440ca32756e0f14bc85f85',
            "scripts/ci/run_generation_verify_consumer_v39.py":
                "9f129619f3c576f763697c95a49d9c84752135ea4a74fa37875a4e7d2423d1ef",
            ".github/workflows/generation-verify-consumer-v39.yml":
                "f34d2fc4d6771d43a5b7f345d350f6fcb55f70c0e58a1ab0a4ed2fe5c0c358fe",
        }
        for name, expected in frozen.items():
            path = (".github/workflow-history/exact-source-v1/" + Path(name).name
                    if name.startswith(".github/workflows/") else name)
            self.assertEqual(hashlib.sha256((runner.ROOT / path).read_bytes()).hexdigest(), expected)

    def test_new_workflow_keeps_exact_inputs_and_failure_archive_without_changing_old_admission(self):
        workflow = (runner.ROOT / ".github/workflows/hia-native31-complete-current-v1.yml").read_text()
        for expected in ("scripts/ci/hia_native31_current_inputs_v1.py prepare", "scripts/ci/hia_native31_current_inputs_v1.py archive",
                         "scripts/ci/hia_native31_current_run_v1.py \\", "timeout-minutes: 360",
                         "contents: read", "cancel-in-progress: false"):
            self.assertIn(expected, workflow)
        for forbidden in ("run_generation_verify_consumer_v39.py", "hia_exact_ci_inputs_v32.py",
                          "prepare-reference", "prepare_pq_provider.sh", "continue-on-error"):
            self.assertNotIn(forbidden, workflow)
        self.assertGreaterEqual(workflow.count("if: always()"), 4)

    def test_historical_ignored_all_object_and_whole_chain_scope_flags_stay_false(self):
        source = inspect.getsource(runner.qualify)
        for name in ("historical_v39_qualification_reused", "historical_original_full_libraries_compared",
                     "historical_original_verify59_compared", "historical_pq_profile_qualified",
                     "all_retained_native_objects_requalified", "ignored_tests_qualified",
                     "whole_chain_native", "production_activation"):
            with self.subTest(name=name):
                self.assertIn('"' + name + '": False', source)
                self.assertNotIn(name + "=True", source)
                self.assertNotIn('"' + name + '": True', source)
        self.assertIn("compat.load_reader(ROOT, expected_head)", source)
        self.assertIn("inputs.SCHEMA", source)
        self.assertEqual(runner.inputs.SCHEMA, "trnm.native31-complete-current-exact-inputs.v1")
        self.assertIn("execution_scope.GRAPH_SCHEMA", source)
        self.assertEqual(runner.execution_scope.GRAPH_SCHEMA, "trnm.native31-complete-current-producer-graph.v1")


if __name__ == "__main__":
    with support.interval():
        unittest.main()
