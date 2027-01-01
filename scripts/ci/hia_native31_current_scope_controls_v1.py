#!/usr/bin/env python3
"""V64 source and receipt refusal controls; no native execution is simulated."""
from __future__ import annotations
import ast
import copy
from pathlib import Path
import unittest
import hia_native31_current_scope_v1 as scope
import hia_current_consumers_source_successor_v64 as route
import hia_native31_current_test_support_v1 as support


def source_fixture():
    """Copy the full actual source interval; mutations remain refusal data."""
    return support.source()


class CurrentExecutionScope(unittest.TestCase):
    def test_complete_original_production_and_capture_domains_are_unchanged(self):
        old, current = scope.previous.declared_scope(), scope.declared_scope()
        self.assertEqual((len(current["source_sha256"]), len(current["cargo_authority_sha256"]),
                          current["unique_contexts"], len(current["feature_axes"])), (69, 8, 31, 4))
        for name in ("cargo_authority_sha256", "retained_execution_sources",
                     "reader_sources", "feature_axes", "unique_contexts", "common_components",
                     "components", "test_libraries", "required_common_tests",
                     "current_cargo_capture_extension",
                     "current_cargo_capture_extension_v63"):
            with self.subTest(field=name):
                self.assertEqual(current[name], old[name])
        self.assertEqual(set(current["source_sha256"]), set(old["source_sha256"]))
        self.assertEqual({name for name in current["source_sha256"]
                          if current["source_sha256"][name] != old["source_sha256"][name]}, {scope.COMPONENTS})
        self.assertEqual(current["source_sha256"][scope.COMPONENTS], scope.CURRENT_COMPONENTS)
        self.assertEqual(current["current_source_transition"]["previous_transition"],
                         old["current_source_transition"])
        transition = current["current_cargo_input_transition"]
        self.assertEqual(transition["previous_input_transition"], old["current_cargo_input_transition"])
        self.assertEqual(transition["required_actual_metadata_commands"], 16)
        self.assertIs(transition["historical_execution_qualifies_current"], False)
        self.assertIs(transition["source_controls_are_native_qualification"], False)

    def test_current_source_capture_runs_both_complete_domains(self):
        source = source_fixture()
        with self.assertRaises(ValueError):
            scope.previous.capture(source)
        self.assertEqual(scope.capture(source), scope.declared_scope())
        scope.admit(scope.capture(source))

    def test_each_added_reader_is_required_in_the_ordinary_interval(self):
        for name in sorted(set(scope.SUCCESSOR_READERS) | set(scope.current_graph.NAMESPACE_SOURCES)):
            for operation in ("missing", "altered"):
                source = source_fixture()
                if operation == "missing":
                    source["sources"].pop(name)
                else:
                    source["sources"][name] = {"bytes": 1, "sha256": "0" * 64}
                with self.subTest(path=name, operation=operation), self.assertRaises(ValueError):
                    scope.capture(source)

    def test_both_original_capture_extensions_remain_mandatory(self):
        for reader in (scope.previous.current_inputs.previous_current, scope.previous.current_inputs):
            source = source_fixture()
            source.pop(reader.CURRENT_CAPTURE_KEY)
            with self.subTest(capture=reader.CURRENT_CAPTURE_KEY), self.assertRaises((ValueError, KeyError)):
                scope.capture(source)

    def test_original_receipt_cannot_be_relabelled_as_current(self):
        old = scope.previous.declared_scope()
        for value in (old, {**old, "schema": scope.SCHEMA},
                      {**old, "schema": scope.SCHEMA, "cargo_input_schema": scope.INPUT_SCHEMA,
                       "cargo_graph_schema": scope.GRAPH_SCHEMA}):
            with self.assertRaises(ValueError):
                scope.admit(value)

    def test_changed_execution_domain_metadata_budget_and_flags_are_refused(self):
        original = scope.declared_scope()
        for key, wrong in (("unique_contexts", 30), ("feature_axes", ["verify"]),
                           ("cargo_input_schema", scope.previous.INPUT_SCHEMA)):
            with self.subTest(field=key), self.assertRaises(ValueError):
                scope.admit({**original, key: wrong})
        for key, wrong in (("required_actual_metadata_commands", 15),
                           ("source_controls_are_native_qualification", True),
                           ("historical_execution_qualifies_current", True)):
            changed = copy.deepcopy(original)
            changed["current_cargo_input_transition"][key] = wrong
            with self.subTest(field=key), self.assertRaises(ValueError):
                scope.admit(changed)


class CompleteProgramTransition(unittest.TestCase):
    def test_every_original_program_and_full_additive_program_round_trips(self):
        result = route.validate()
        self.assertEqual((result["execution_groups"], result["group_context_executions"],
                          result["unique_contexts"]), (5, 35, 31))
        self.assertEqual(result["actual_metadata_commands_per_group"], 16)
        for name, spec in route.PROGRAMS.items():
            old = (route.ROOT / name).read_bytes()
            new = (route.ROOT / spec["target"]).read_bytes()
            with self.subTest(path=name):
                self.assertEqual(route.current_program(name, old), new)
                self.assertEqual(route.previous_program(name, new), old)

    def test_no_unreviewed_predecessor_or_extra_successor_byte_is_admitted(self):
        for name, spec in route.PROGRAMS.items():
            old = (route.ROOT / name).read_bytes()
            new = (route.ROOT / spec["target"]).read_bytes()
            with self.subTest(path=name), self.assertRaises(ValueError):
                route.current_program(name, old + b"\n")
            with self.subTest(path=name), self.assertRaises(ValueError):
                route.previous_program(name, new + b"\n")

    def test_native_assertions_and_all_original_deadlines_cannot_be_reduced(self):
        changes = ((b"timeout=2400", b"timeout=2399"),
                   (b"timeout=1800", b"timeout=1799"),
                   (b"timeout=300", b"timeout=299"),
                   (b"timeout-minutes: 360", b"timeout-minutes: 359"),
                   (b"timeout-minutes: 90", b"timeout-minutes: 89"),
                   (b"fail-fast: false", b"fail-fast: true"),
                   (b'--group "$CONTEXT_GROUP"', b"--group part-a"))
        checked = set()
        for name, spec in route.PROGRAMS.items():
            raw = (route.ROOT / spec["target"]).read_bytes()
            for before, after in changes:
                if before in raw:
                    checked.add(before)
                    with self.subTest(path=name, field=before), self.assertRaises(ValueError):
                        route.previous_program(name, raw.replace(before, after, 1))
        self.assertEqual(checked, {before for before, _ in changes})

    def test_native_and_join_functions_retain_exact_finite_source_transform(self):
        for name, spec in route.PROGRAMS.items():
            if name.endswith(".py"):
                old = (route.ROOT / name).read_bytes()
                expected = ast.dump(ast.parse(route.current_program(name, old)), include_attributes=False)
                actual = ast.dump(ast.parse((route.ROOT / spec["target"]).read_bytes()),
                                  include_attributes=False)
                with self.subTest(path=name):
                    self.assertEqual(actual, expected)

    def test_source_interval_cannot_promote_native_or_historical_qualification(self):
        source = {"unchanged_explicit_source_control": True}
        before = {"schema": route.SCHEMA, "status": "PASS", "phase": "before", "source": source,
                  **{name: False for name in route.FALSE_FLAGS}}
        route.previous_scope(before, source)
        for name in route.FALSE_FLAGS:
            with self.subTest(flag=name), self.assertRaises(ValueError):
                route.previous_scope({**before, name: True}, source)
        with self.assertRaises(ValueError):
            route.previous_scope(before, {"unchanged_explicit_source_control": False})

    def test_current_runner_keeps_original_physical_registry_authority(self):
        import run_generation_current_consumers_v48_v64 as runner
        self.assertEqual(Path(runner.registry.__file__).resolve(),
                         route.ROOT / "scripts/ci/hia_registry_source_snapshot_current_v48_v63.py")
        self.assertEqual(len(runner.CONTEXTS), 31)
        self.assertEqual(sum(len(runner.contexts_for_group(group))
                             for group in runner.GROUP_KEYS), 35)
        self.assertEqual(set(runner.GROUP_KEYS), {"part-a", "part-b", "part-c", "part-d", "part-e"})


if __name__ == "__main__":
    with support.interval():
        unittest.main()
