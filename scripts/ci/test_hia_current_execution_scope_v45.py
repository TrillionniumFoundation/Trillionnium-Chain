#!/usr/bin/env python3
"""V45 scope/refusal controls; synthetic records cannot qualify native code."""
from __future__ import annotations

import ast
import copy
import inspect
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import hia_current_execution_scope_v45 as scope
import run_generation_current_consumers_v45 as runner
import join_generation_current_consumers_v45 as join
import test_hia_generation_current_consumers_v45 as contexts
import test_hia_generation_current_join_v45 as groups


def source_fixture():
    value = scope.declared_scope()
    return {"sources": {name: expected for group in (
        "cargo_authority_sha256", "retained_execution_sources", "source_sha256", "reader_sources")
        for name, expected in value[group].items()}}


def component_fixture(role):
    spec = runner.COORDINATORS[role]
    source = {"sources": {"fixture-only-not-native": {"bytes": 1, "sha256": "1" * 64}}}
    value = {"schema": spec["qualification_schema"], "status": spec["qualification_status"],
        "producer_native_execution_qualified": True, "source_interval_unchanged": True,
        "observer_and_readback_inputs_captured": True,
        "source_sha256": copy.deepcopy(source["sources"]),
        "observation_input_sha256": copy.deepcopy(source["sources"]),
        "backends": {backend: {"cases": spec["cases"], "native_calls": 1}
                     for backend in ("direct", "selfhost")}}
    return value, source


class ActualSourceScope(unittest.TestCase):
    def test_actual_current_source_declares_both_common_components_without_qualification(self):
        value = scope.capture(source_fixture())
        scope.admit(value)
        self.assertEqual(value["schema"], "trnm.generation-current-execution-scope.v45")
        self.assertEqual(value["common_components"], ["readback", "checkpoint"])
        self.assertEqual(value["components"], scope.COMMON_COORDINATORS)
        for key in ("historical_execution_qualifies_current", "source_controls_are_native_qualification",
                    "whole_chain_native", "production_activation"):
            self.assertIs(value[key], False)

    def test_cargo_authority_feature_axes_and_all_contexts_are_unchanged(self):
        import hia_current_execution_scope_v44 as old
        current, previous = scope.document(), old.document()
        for key in ("cargo_input_schema", "cargo_graph_schema", "feature_axes", "unique_contexts",
                    "cargo_authority_sha256"):
            self.assertEqual(current[key], previous[key])
        import run_generation_current_consumers_v42 as historical
        for name in ("FEATURES", "MODES", "CONTEXTS", "GROUPS", "GROUP_KEYS", "COMMON_FEATURES", "COMMON_BOUNDARY"):
            self.assertEqual(getattr(runner, name), getattr(historical, name))
        self.assertEqual(len(runner.CONTEXTS), 31)

    def test_every_previous_execution_authority_has_its_unchanged_bytes(self):
        value = scope.document()
        for name in ("scripts/ci/hia_current_execution_scope_v44.json",
                     "scripts/ci/run_generation_current_consumers_v42.py",
                     "scripts/ci/join_generation_current_consumers_v42.py"):
            self.assertIn(name, value["retained_execution_sources"])
        for name, expected in value["retained_execution_sources"].items():
            self.assertEqual(scope.identity(scope.ordinary(scope.ROOT, name)), expected)

    def test_retained_v44_authority_still_refuses_the_actual_new_checkpoint_source(self):
        import hia_current_execution_scope_v44 as old
        previous, current = old.document(), scope.document()
        changed = {name for name, expected in previous["source_sha256"].items()
                   if current["source_sha256"].get(name) != expected}
        self.assertIn("trillionnium/crates/trnm-generation-prepare-boundary/build.rs", changed)
        self.assertTrue(set(previous["source_sha256"]) <= set(current["source_sha256"]))
        with self.assertRaises(ValueError):
            old.capture(source_fixture())

    def test_omitted_or_changed_source_cannot_be_relabelled_as_current(self):
        original = source_fixture()
        for name in original["sources"]:
            for remove in (False, True):
                changed = copy.deepcopy(original)
                if remove:
                    del changed["sources"][name]
                else:
                    changed["sources"][name]["sha256"] = "0" * 64
                with self.subTest(name=name, remove=remove), self.assertRaises(ValueError):
                    scope.capture(changed)

    def test_old_scope_missing_fields_and_boolean_coercions_are_refused(self):
        import hia_current_execution_scope_v44 as old
        with self.assertRaises(ValueError):
            scope.admit(old.declared_scope())
        current = scope.declared_scope()
        for key in current:
            changed = dict(current)
            del changed[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                scope.admit(changed)
        for key, values in (("unique_contexts", (31.0, "31", True)),
                            ("common_components", (["readback"], ["checkpoint"], ["checkpoint", "readback"])),
                            ("historical_execution_qualifies_current", (0, "false", None, True))):
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    scope.admit({**current, key: value})

    def test_unfrozen_authority_and_changed_document_are_refused(self):
        for value in (None, "", "UNFROZEN", 0, "0" * 64):
            with self.subTest(value=value), patch.object(scope, "DOCUMENT_SHA256", value):
                with self.assertRaises(ValueError):
                    scope.document()
        with tempfile.TemporaryDirectory(prefix="v45-scope-source-") as temporary:
            root = Path(temporary)
            path = root / scope.DOCUMENT
            path.parent.mkdir(parents=True)
            path.write_bytes(scope.ordinary(scope.ROOT, scope.DOCUMENT) + b" ")
            with self.assertRaises(ValueError):
                scope.document(root)

    def test_all_nine_checkpoint_nine_readback_and_five_node_cases_remain_required(self):
        m12, node = scope.common_tests("m12"), scope.common_tests("node")
        self.assertEqual((len(m12), len(node)), (18, 5))
        self.assertEqual(sum("::native_checkpoint_v45::" in name for name in m12), 9)
        self.assertEqual(sum("::native_readback_v44::" in name for name in m12), 9)
        self.assertTrue(all("::native_readback_v44::" in name for name in node))
        required = runner.required_tests()
        self.assertEqual(required["m12"]["common"], m12)
        self.assertEqual(required["node"]["common"], node)

    def test_ignored_renamed_and_missing_real_test_declarations_are_refused(self):
        with tempfile.TemporaryDirectory(prefix="v45-scope-tests-") as temporary:
            root = Path(temporary)
            document = root / scope.DOCUMENT
            document.parent.mkdir(parents=True)
            document.write_bytes(scope.ordinary(scope.ROOT, scope.DOCUMENT))
            specifications = scope.document()["required_common_tests"]
            for specs in specifications.values():
                for spec in specs:
                    path = root / spec["path"]
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(scope.ordinary(scope.ROOT, spec["path"]))
            for kind, specs in specifications.items():
                for spec in specs:
                    path = root / spec["path"]
                    raw = path.read_bytes()
                    for changed in (raw.replace(b"#[test]", b"#[test]\n#[ignore]", 1),
                                    raw.replace(b"#[test]", b"", 1),
                                    raw.replace(b"fn native_v", b"fn renamed_v", 1)):
                        path.write_bytes(changed)
                        with self.subTest(kind=kind, path=spec["path"]), self.assertRaises(ValueError):
                            scope.common_tests(kind, root)
                    path.write_bytes(raw)


class RequiredCommonExecution(unittest.TestCase):
    def test_default_has_no_common_entries_and_each_selected_context_has_both(self):
        self.assertEqual(runner.entries("default"), ())
        for mode in runner.MODES:
            roles = runner.selected_components(mode)
            symbols = {name: "T" for name in runner.entries(mode)}
            runner.verify_entries(symbols, mode)
            for role in scope.COMMON_COMPONENTS:
                entry = scope.COMMON_COORDINATORS[role]["entry"]
                self.assertEqual(roles.count(role), int(mode != "default"))
                if mode == "default":
                    with self.assertRaises(ValueError):
                        runner.verify_entries({entry: "T"}, mode)
                else:
                    changed = dict(symbols)
                    del changed[entry]
                    with self.assertRaises(ValueError):
                        runner.verify_entries(changed, mode)
                    with self.assertRaises(ValueError):
                        runner.verify_entries({**symbols, entry: "W"}, mode)

    def test_missing_or_partial_common_elf_readback_cannot_complete_any_native_context(self):
        for name, backend, _ in runner.CONTEXTS:
            if backend is None:
                continue
            for role in scope.COMMON_COMPONENTS:
                value = contexts.synthetic_contexts()
                del value[name]["coordinator_readback"][role]
                with self.assertRaises(ValueError):
                    runner.complete_contexts(value)
                for records in ([], [{"actual_executed_library_readback": {"m12": {}}}],
                                [{"actual_executed_library_readback": {
                                    kind: {"complete_text_equal_after_exact_relocations": 1,
                                           "actual_native_targets_bound_inside_image": True}
                                    for kind in runner.PACKAGES}}]):
                    value = contexts.synthetic_contexts()
                    value[name]["coordinator_readback"][role] = records
                    with self.assertRaises(ValueError):
                        runner.complete_contexts(value)

    def test_component_success_needs_exact_current_schema_cases_and_true_interval_flags(self):
        for role in scope.COMMON_COMPONENTS:
            original, source = component_fixture(role)
            runner.check_component(role, original, source)
            for field in ("producer_native_execution_qualified", "source_interval_unchanged",
                          "observer_and_readback_inputs_captured"):
                for value in (False, 0, 1, "true", None):
                    with self.subTest(role=role, field=field, value=value), self.assertRaises(ValueError):
                        runner.check_component(role, {**original, field: value}, source)
            for value in (0, "96", 96.0, True, runner.COORDINATORS[role]["cases"] - 1):
                changed = copy.deepcopy(original)
                changed["backends"]["direct"]["cases"] = value
                with self.assertRaises(ValueError):
                    runner.check_component(role, changed, source)
            for other in set(runner.FRESH_COMPONENTS) - {role}:
                with self.assertRaises(ValueError):
                    runner.check_component(other, original, source)

    def test_join_rejects_old_v44_report_scope_status_and_overclaimed_flags(self):
        import hia_current_execution_scope_v44 as old
        value = groups.groups()["part-a"]["report"]
        head, stem = "a" * 40, "gc42-123-1-a"
        join.admit_group(value, "part-a", head, stem)
        for key, observed in (("schema", old.REPORT_SCHEMA), ("status", old.GROUP_SUCCESS),
                              ("execution_scope", old.declared_scope()),
                              ("current_v45_common_readback_and_checkpoint_qualified", 0)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                join.admit_group({**value, key: observed}, "part-a", head, stem)

    def test_partial_and_context_observations_never_claim_full_scope(self):
        flag = "current_v45_common_readback_and_checkpoint_qualified"
        for group in runner.GROUP_KEYS:
            self.assertIs(runner.completion_fields(group, None)[flag], False)
        for name, _, _ in runner.CONTEXTS:
            self.assertIs(runner.completion_fields("all", name)[flag], False)
        self.assertIs(runner.completion_fields("all", None)[flag], True)

    def test_original_profiles_unfiltered_commands_and_dep_info_reader_remain_exact(self):
        import run_generation_current_consumers_v42 as previous
        import join_generation_current_consumers_v42 as previous_join
        for name in ("cargo_arguments", "verify_test_profile", "library_suite", "verify_registry",
                     "coordinator_readback", "complete_observations", "complete_context_group"):
            self.assertEqual(ast.dump(ast.parse(inspect.getsource(getattr(runner, name)))),
                             ast.dump(ast.parse(inspect.getsource(getattr(previous, name)))))
        self.assertEqual(ast.dump(ast.parse(inspect.getsource(join.compiled_dependencies))),
                         ast.dump(ast.parse(inspect.getsource(previous_join.compiled_dependencies))))


class RetainedProfileCommonExecution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import run_current_profile_v45_generation_checked_bulk_consumer_v37 as bulk
        import run_current_profile_v45_generation_verify_consumer_v39 as verify
        cls.modules = ((bulk, "checked-bulk", {"m12": 45, "node": 13}),
                       (verify, "verify", {"m12": 56, "node": 18}))

    def test_retained_profiles_require_both_common_objects_and_all_original_tests(self):
        for module, mode, totals in self.modules:
            for role in scope.COMMON_COMPONENTS:
                self.assertEqual(module.ENTRIES[role], scope.COMMON_COORDINATORS[role]["entry"])
            for kind, count in totals.items():
                names = module.declared_tests(kind)[mode]
                self.assertEqual(len(names), count)
                self.assertTrue(set(scope.common_tests(kind)) <= set(names))
                self.assertEqual(module.feature_selection(mode, kind),
                    (["pq-native-openssl"] if kind == "node" else [])
                    + [module.BULK if mode == "checked-bulk" else module.VERIFY])

    def test_original_machine_text_and_corruption_checks_cover_both_common_objects(self):
        for module, _, _ in self.modules:
            body = inspect.getsource(module.linked_consumers)
            for value in ('"readback"', '"checkpoint"', 'common_archives',
                          'for role, object_bytes in objects.items():',
                          'role + "_linked_body_byte"', 'role + "_entry_retargeted"', 'role + "_call_retargeted"'):
                self.assertIn(value, body)
            self.assertIn('"mutated_native_images_executed"] = False', body)

    def test_retained_profile_status_and_components_use_the_v45_scope(self):
        for module, _, _ in self.modules:
            body = inspect.getsource(module.qualify)
            self.assertIn(".v45'", body)
            self.assertIn("execution_scope.fresh_components(output, env, before)", body)
            self.assertIn("execution_scope.common_archives(", body)
            self.assertIn("status=execution_scope.PROFILE_SUCCESS", body)
            self.assertIn("execution_scope.capture(after)", body)
            self.assertIn("execution_scope.PROFILE_SUCCESS", inspect.getsource(module.main))

    def test_both_retained_adapters_admit_actual_original_debug_overflow_and_test_profiles(self):
        for module, _, _ in self.modules:
            tree = ast.parse(inspect.getsource(module.library_suite))
            calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                     and ast.unparse(node.func) == "execution_scope.verify_original_test_profile"]
            self.assertEqual(len(calls), 1)
            self.assertEqual([ast.unparse(arg) for arg in calls[0].args], ["artifact['profile']", "label"])
        for kind in ("m12", "node", "provider"):
            profile = {"test": True, "debug_assertions": True, "overflow_checks": True,
                       "debuginfo": 2, "opt_level": "3" if kind == "node" else "0"}
            scope.verify_original_test_profile(profile, kind)
            for key in profile:
                changed = dict(profile)
                del changed[key]
                with self.subTest(kind=kind, missing=key), self.assertRaises(ValueError):
                    scope.verify_original_test_profile(changed, kind)
            for key, values in (("debuginfo", (0, 1, 2.0, "2", True)),
                                ("test", (1, "true", False)),
                                ("debug_assertions", (1, "true", False)),
                                ("overflow_checks", (1, "true", False)),
                                ("opt_level", (0, 3, "2"))):
                for value in values:
                    with self.subTest(kind=kind, key=key, value=value), self.assertRaises(ValueError):
                        scope.verify_original_test_profile({**profile, key: value}, kind)

    def test_missing_or_different_invocation_common_archive_is_refused(self):
        components = {}
        source = None
        for role in scope.COMMON_COMPONENTS:
            components[role], source = component_fixture(role)
        with tempfile.TemporaryDirectory(prefix="v45-archive-controls-") as temporary:
            output = Path(temporary)
            target = output / "target"
            target.mkdir()
            with self.assertRaisesRegex(ValueError, "omitted the common readback"):
                scope.common_archives(output, target, "direct", source, {}, [], components)
            directory = target / "debug/build/trnm-generation-prepare-boundary-control/out"
            for role in scope.COMMON_COMPONENTS:
                spec = scope.COMMON_COORDINATORS[role]
                path = directory / spec["directory"] / spec["receipt"]
                path.parent.mkdir(parents=True)
                path.write_text("{}")
            with self.assertRaisesRegex(ValueError, "different actual Cargo invocations"):
                scope.common_archives(output, target, "direct", source, {}, [{"cargo_output": "/other/out"}], components)
            (directory / "checkpoint-v45/v45-native-build.json").unlink()
            with self.assertRaisesRegex(ValueError, "omitted the common checkpoint"):
                scope.common_archives(output, target, "direct", source, {}, [{"cargo_output": str(directory)}], components)


if __name__ == "__main__":
    unittest.main()
