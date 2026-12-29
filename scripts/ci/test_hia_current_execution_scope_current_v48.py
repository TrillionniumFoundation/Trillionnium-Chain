#!/usr/bin/env python3
"""Current-input routing controls; source checks do not qualify native execution."""
from __future__ import annotations
import copy
import hashlib
from pathlib import Path
import unittest
from unittest.mock import patch
import hia_current_execution_scope_current_v48 as scope
import hia_current_inputs_workflow_v48 as routing

def source_fixture():
    value = scope.declared_scope()
    names = {}
    for key in ("source_sha256", "cargo_authority_sha256", "retained_execution_sources",
                "reader_sources", "current_cargo_reader_sources"):
        names.update(value[key])
    return {"sources": names}

class CurrentInputScope(unittest.TestCase):
    def test_original_69_8_31_4_execution_scope_is_preserved(self):
        before, current = scope.retained.declared_scope(), scope.declared_scope()
        self.assertEqual((len(current["source_sha256"]), len(current["cargo_authority_sha256"]),
                          current["unique_contexts"], len(current["feature_axes"])), (69, 8, 31, 4))
        for key in ("source_sha256", "cargo_authority_sha256", "retained_execution_sources",
                    "reader_sources", "feature_axes", "unique_contexts", "common_components",
                    "components", "test_libraries", "required_common_tests", "current_source_transition"):
            with self.subTest(field=key):
                self.assertEqual(current[key], before[key])
        self.assertEqual(len(current["reader_sources"]), 23)
        self.assertEqual(current["current_cargo_input_transition"]["required_actual_metadata_commands"], 16)
        self.assertFalse(current["source_controls_are_native_qualification"])

    def test_complete_current_source_data_reaches_only_source_admission(self):
        value = scope.capture(source_fixture())
        scope.admit(value)
        self.assertEqual(value["schema"], scope.SCHEMA)
        self.assertEqual(value["cargo_input_schema"], scope.INPUT_SCHEMA)
        self.assertEqual(value["cargo_graph_schema"], scope.GRAPH_SCHEMA)
        for flag in ("historical_execution_qualifies_current", "source_controls_are_native_qualification",
                     "whole_chain_native", "production_activation"):
            self.assertIs(value[flag], False)

    def test_every_new_reader_is_required_in_the_source_interval(self):
        for name in scope.CURRENT_READERS:
            value = source_fixture()
            value["sources"].pop(name)
            with self.subTest(missing=name), self.assertRaises(ValueError):
                scope.capture(value)

    def test_changed_reader_or_authority_identity_is_refused(self):
        for name in scope.CURRENT_READERS:
            value = source_fixture()
            value["sources"][name] = {"bytes": 1, "sha256": "0" * 64}
            with self.subTest(changed=name), self.assertRaises(ValueError):
                scope.capture(value)

    def test_old_v48_scope_and_cross_domain_labels_cannot_be_reused(self):
        with self.assertRaises(ValueError):
            scope.admit(scope.retained.declared_scope())
        original = scope.declared_scope()
        for name, wrong in (("schema", scope.retained.SCHEMA),
                            ("cargo_input_schema", "trnm.hia-public-exact-ci-inputs.v8"),
                            ("cargo_graph_schema", "trnm.generation-settlement-producer-graph.v42")):
            with self.subTest(field=name), self.assertRaises(ValueError):
                scope.admit({**original, name: wrong})

    def test_altered_transition_or_native_claim_is_refused(self):
        original = scope.declared_scope()
        for field, wrong in (("required_actual_metadata_commands", 15),
                             ("historical_execution_qualifies_current", True),
                             ("source_controls_are_native_qualification", True)):
            changed = copy.deepcopy(original)
            changed["current_cargo_input_transition"][field] = wrong
            with self.subTest(field=field), self.assertRaises(ValueError):
                scope.admit(changed)

    def test_original_scope_reader_is_frozen(self):
        self.assertEqual(scope.identity(scope.ordinary(scope.ROOT, scope.RETAINED)), scope.RETAINED_IDENTITY)
        with patch.object(scope, "RETAINED_IDENTITY", {"bytes": 1, "sha256": "0" * 64}):
            with self.assertRaises(ValueError):
                scope.declared_scope()

    def test_runtime_helpers_are_the_unchanged_original_functions(self):
        for name in ("common_tests", "verify_original_test_profile", "fresh_components",
                     "common_archives", "linked_recovery"):
            with self.subTest(function=name):
                self.assertIs(getattr(scope, name), getattr(scope.retained, name))

class CurrentWorkflowRoute(unittest.TestCase):
    def test_both_actual_workflows_have_exact_reversible_input_transitions(self):
        for workflow in routing.ORIGINAL_WORKFLOWS:
            original = routing.original_workflow(scope.ROOT, workflow)
            current = (scope.ROOT / workflow).read_bytes()
            with self.subTest(workflow=workflow):
                self.assertEqual(routing.current_consumers(original, workflow), current)
                self.assertEqual(routing.original_consumers(current, workflow), original)

    def test_original_full_context_arguments_and_deadlines_cannot_change(self):
        for workflow in routing.ORIGINAL_WORKFLOWS:
            current = (scope.ROOT / workflow).read_bytes()
            for before, after in ((b"timeout-minutes: 360", b"timeout-minutes: 359"),
                                  (b'--group "$CONTEXT_GROUP"', b'--group part-a'),
                                  (b'--expected-head "$EXPECTED_HEAD"', b'--expected-head foreign'),
                                  (b"fail-fast: false", b"fail-fast: true")):
                self.assertIn(before, current)
                with self.subTest(workflow=workflow, field=before), self.assertRaises(ValueError):
                    routing.original_consumers(current.replace(before, after, 1), workflow)

    def test_old_reader_cannot_be_the_current_preparation_route(self):
        for workflow in routing.ORIGINAL_WORKFLOWS:
            current = (scope.ROOT / workflow).read_bytes()
            with self.subTest(workflow=workflow), self.assertRaises(ValueError):
                routing.original_consumers(current.replace(routing.CURRENT_READER.encode(),
                    routing.PREVIOUS_READER.encode(), 1), workflow)

    def test_each_graph_input_is_required_in_both_checkout_scopes(self):
        for workflow in routing.ORIGINAL_WORKFLOWS:
            current = (scope.ROOT / workflow).read_bytes()
            for name in routing.RETAINED_GRAPH_INPUTS:
                line = ("            /" + name + "\n").encode()
                self.assertEqual(current.count(line), 2, (workflow, name))
                with self.subTest(workflow=workflow, missing=name), self.assertRaises(ValueError):
                    routing.original_consumers(current.replace(line, b"", 1), workflow)

    def test_foreign_original_workflows_cannot_be_extended(self):
        for workflow in routing.ORIGINAL_WORKFLOWS:
            original = routing.original_workflow(scope.ROOT, workflow)
            with self.subTest(workflow=workflow), self.assertRaises(ValueError):
                routing.current_consumers(original + b"\n", workflow)

if __name__ == "__main__":
    unittest.main()
