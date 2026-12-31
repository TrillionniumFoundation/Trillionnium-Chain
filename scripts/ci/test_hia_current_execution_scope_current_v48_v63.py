#!/usr/bin/env python3
"""Current-input routing controls; source checks do not qualify native execution."""
from __future__ import annotations
import copy
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import hia_current_execution_scope_current_v48_v63 as scope
import hia_current_inputs_workflow_v48_v63 as routing

def capture_readers():
    return (scope.current_inputs.previous_current, scope.current_inputs)


def source_fixture():
    value = scope.declared_scope()
    names = {}
    for key in ("source_sha256", "cargo_authority_sha256", "retained_execution_sources",
                "reader_sources", "current_cargo_reader_sources"):
        names.update(value[key])
    result = {"sources": names}
    for reader, field in zip(capture_readers(),
            ("current_cargo_capture_extension", "current_cargo_capture_extension_v63")):
        for name in reader.CURRENT_CAPTURE_INPUTS:
            names.pop(name)
        result[reader.CURRENT_CAPTURE_KEY] = copy.deepcopy(value[field])
    return result


def reader_identities(value, name):
    for reader in capture_readers():
        if name in reader.CURRENT_CAPTURE_INPUTS:
            return value[reader.CURRENT_CAPTURE_KEY]["sources"]
    return value["sources"]

class CurrentInputScope(unittest.TestCase):
    def test_original_69_8_31_4_execution_scope_is_preserved(self):
        before, current = scope.previous.declared_scope(), scope.declared_scope()
        self.assertEqual((len(current["source_sha256"]), len(current["cargo_authority_sha256"]),
                          current["unique_contexts"], len(current["feature_axes"])), (69, 8, 31, 4))
        for key in ("retained_execution_sources",
                    "reader_sources", "feature_axes", "unique_contexts", "common_components",
                    "components", "test_libraries", "required_common_tests"):
            with self.subTest(field=key):
                self.assertEqual(current[key], before[key])
        self.assertEqual(set(current["cargo_authority_sha256"]), set(before["cargo_authority_sha256"]))
        self.assertEqual({name for name in current["cargo_authority_sha256"]
                          if current["cargo_authority_sha256"][name] != before["cargo_authority_sha256"][name]},
                         {scope.NODE_MANIFEST})
        self.assertEqual(current["cargo_authority_sha256"][scope.NODE_MANIFEST], scope.CURRENT_NODE_MANIFEST)
        self.assertEqual(set(current["source_sha256"]), set(before["source_sha256"]))
        self.assertEqual({name for name in current["source_sha256"]
                          if current["source_sha256"][name] != before["source_sha256"][name]},
                         {scope.COMPONENTS})
        self.assertEqual(current["source_sha256"][scope.COMPONENTS], scope.CURRENT_COMPONENTS)
        self.assertEqual(current["current_source_transition"]["previous_transition"],
                         before["current_source_transition"])
        self.assertEqual(current["current_cargo_capture_extension"],
                         before["current_cargo_capture_extension"])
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
            reader_identities(value, name).pop(name)
            with self.subTest(missing=name), self.assertRaises(ValueError):
                scope.capture(value)

    def test_changed_reader_or_authority_identity_is_refused(self):
        for name in scope.CURRENT_READERS:
            value = source_fixture()
            reader_identities(value, name)[name] = {"bytes": 1, "sha256": "0" * 64}
            with self.subTest(changed=name), self.assertRaises(ValueError):
                scope.capture(value)

    def test_capture_extension_schema_roster_bindings_and_modes_are_required(self):
        original = source_fixture()
        key = scope.current_inputs.CURRENT_CAPTURE_KEY
        name = next(iter(scope.current_inputs.CURRENT_CAPTURE_INPUTS))
        for field, wrong in (
            ("schema", "foreign"),
            ("input_paths", []), ("input_paths", [name, name]),
            ("sources", {}), ("git_bindings", {}),
            ("physical_modes", {name: "0600"}),
            ("all_sources_match_triggering_git_blobs", False),
            ("retained_snapshot_fields_changed", True),
        ):
            changed = copy.deepcopy(original)
            changed[key][field] = wrong
            with self.subTest(field=field, wrong=wrong), self.assertRaises(ValueError):
                scope.capture(changed)
        changed = copy.deepcopy(original)
        changed.pop(key)
        with self.assertRaises(ValueError):
            scope.capture(changed)

    def test_capture_cannot_gain_an_additional_path_or_alias_the_retained_map(self):
        key = scope.current_inputs.CURRENT_CAPTURE_KEY
        name = next(iter(scope.current_inputs.CURRENT_CAPTURE_INPUTS))
        changed = source_fixture()
        changed[key]["sources"]["foreign"] = changed[key]["sources"][name]
        with self.assertRaises(ValueError):
            scope.capture(changed)
        changed = source_fixture()
        changed["sources"][name] = changed[key]["sources"][name]
        with self.assertRaisesRegex(ValueError, "aliases"):
            scope.capture(changed)

    def test_foreign_current_capture_reader_is_refused(self):
        with patch.object(scope.current_inputs, "__file__", str(scope.ROOT / scope.PREVIOUS)):
            with self.assertRaises(ValueError):
                scope.declared_scope()

    def test_old_v48_scope_and_cross_domain_labels_cannot_be_reused(self):
        with self.assertRaises(ValueError):
            scope.admit(scope.previous.declared_scope())
        original = scope.declared_scope()
        for name, wrong in (("schema", scope.previous.SCHEMA),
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
        self.assertEqual(scope.identity(scope.ordinary(scope.ROOT, scope.PREVIOUS)), scope.PREVIOUS_IDENTITY)
        self.assertEqual(scope.identity(scope.ordinary(scope.ROOT, scope.previous.RETAINED)),
                         scope.previous.RETAINED_IDENTITY)
        self.assertEqual(scope.declared_scope()["schema"], scope.SCHEMA)
        for owner, field, message in (
            (scope, "PREVIOUS_IDENTITY", "The complete previous V48/V62 execution reader changed"),
            (scope.previous, "RETAINED_IDENTITY", "The original complete V48.3 execution authority changed"),
        ):
            with self.subTest(reader=owner.SELF, identity=field):
                with patch.object(owner, field, {"bytes": 1, "sha256": "0" * 64}):
                    with self.assertRaises(ValueError) as refusal:
                        scope.declared_scope()
                self.assertIn(message, str(refusal.exception))

    def test_runtime_helpers_are_the_unchanged_original_functions(self):
        for name in ("common_tests", "verify_original_test_profile", "fresh_components",
                     "common_archives", "linked_recovery"):
            with self.subTest(function=name):
                self.assertIs(getattr(scope, name), getattr(scope.previous, name))

    def test_m14_manifest_preserves_both_complete_preceding_owners(self):
        raw = scope.ordinary(scope.ROOT, scope.NODE_MANIFEST)
        prior = scope.previous_node_manifest(raw)
        self.assertEqual(scope.identity(prior), scope.PREVIOUS_NODE_MANIFEST)
        records = scope.admit_current_manifests()
        self.assertEqual(set(records), {"trillionnium/Cargo.toml", scope.NODE_MANIFEST})
        for name, record in records.items():
            self.assertEqual(record["retained"], scope.previous.retained.CURRENT_MANIFEST_IDENTITIES[name])
            self.assertEqual(record["previous"], scope.previous.retained.PRIOR_MANIFEST_IDENTITIES[name])
        self.assertEqual(records[scope.NODE_MANIFEST]["current"], scope.CURRENT_NODE_MANIFEST)

    def test_m14_inverse_refuses_missing_duplicate_reordered_and_coherently_rehashed_changes(self):
        raw = scope.ordinary(scope.ROOT, scope.NODE_MANIFEST)
        addition = scope.NODE_MANIFEST_ADDITION
        mutants = (raw + b"\n", raw.replace(addition, b"", 1),
                   raw.replace(addition, addition * 2, 1),
                   raw.replace(b"default = []", b'default = ["hia-confirmation-query-native"]', 1),
                   addition + raw.replace(addition, b"", 1))
        for index, mutant in enumerate(mutants):
            self.assertNotEqual(mutant, raw)
            with self.subTest(index=index), self.assertRaises(ValueError):
                scope.previous_node_manifest(mutant)
            with self.subTest(coherent_pin=index), patch.object(
                    scope, "CURRENT_NODE_MANIFEST", scope.identity(mutant)), self.assertRaises(ValueError):
                scope.previous_node_manifest(mutant)

    def test_current_capture_refuses_a_missing_or_historical_m14_manifest_binding(self):
        for wrong in (None, scope.PREVIOUS_NODE_MANIFEST, {"bytes": 1, "sha256": "0" * 64}):
            value = source_fixture()
            if wrong is None:
                value["sources"].pop(scope.NODE_MANIFEST)
            else:
                value["sources"][scope.NODE_MANIFEST] = wrong
            with self.subTest(binding=wrong), self.assertRaises(ValueError):
                scope.capture(value)

class BothCaptureDomains(unittest.TestCase):
    def test_each_entire_old_and_new_capture_is_required(self):
        for reader in capture_readers():
            original = source_fixture()
            key = reader.CURRENT_CAPTURE_KEY
            missing = copy.deepcopy(original)
            missing.pop(key)
            with self.subTest(key=key, field="entire"), self.assertRaises(ValueError):
                scope.capture(missing)
            for field in original[key]:
                changed = copy.deepcopy(original)
                changed[key].pop(field)
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    scope.capture(changed)

    def test_join_projects_both_captures_without_deleting_any_binding(self):
        import join_generation_current_consumers_v48 as joined
        before = CurrentCaptureJoin().domain_fixture()
        projected = joined.source_domain(before, "1" * 40, "/synthetic-source")
        for reader in capture_readers():
            key = reader.CURRENT_CAPTURE_KEY
            self.assertEqual(projected[key], before[key])
            for field in before[key]:
                changed = copy.deepcopy(before)
                changed[key].pop(field)
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    joined.exact(joined.source_domain(changed, "1" * 40, "/synthetic-source"),
                                 projected, "A complete capture field was removed")

    def test_old_or_current_artifact_cannot_alias_ordinary_sources(self):
        for reader in capture_readers():
            value = source_fixture()
            for name in reader.CURRENT_CAPTURE_INPUTS:
                value["sources"][name] = value[reader.CURRENT_CAPTURE_KEY]["sources"][name]
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "aliases"):
                    scope.capture(value)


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

    def test_all_runtime_and_control_bodies_have_exact_reversible_namespaces(self):
        for name in routing.PROGRAM_IDENTITIES:
            original = routing.original_program(scope.ROOT, name)
            destination = name.replace("_v48.py", "_v48_v63.py") if "/test_hia_generation_" in name else name
            raw = (scope.ROOT / destination).read_bytes()
            with self.subTest(source=name):
                self.assertEqual(routing.current_program(original, name), raw)
                self.assertEqual(routing.previous_program(raw, name), original)
                with self.assertRaises(ValueError):
                    routing.previous_program(raw + b"\n", name)

    def test_runtime_source_cannot_reduce_any_original_timeout_or_assertion(self):
        for name in routing.PROGRAM_IDENTITIES:
            if "/test_" in name or not name.endswith(".py"):
                continue
            raw = (scope.ROOT / name).read_bytes()
            if b"timeout=180" not in raw:
                continue
            with self.subTest(source=name), self.assertRaises(ValueError):
                routing.previous_program(raw.replace(b"timeout=180", b"timeout=179", 1), name)


class CurrentCaptureJoin(unittest.TestCase):
    """Data-only join projection and negative interval controls."""

    def domain_fixture(self):
        value = source_fixture()
        value["context"] = {"root": "/synthetic-source", "head": "1" * 40,
                            "clean_worktree": True}
        value["all_active_sources_match_genuine_git_blobs"] = True
        return value

    def test_join_source_domain_keeps_the_entire_capture_extension(self):
        import join_generation_current_consumers_v48 as joined
        source = self.domain_fixture()
        key = scope.current_inputs.CURRENT_CAPTURE_KEY
        expected = joined.source_domain(source, "1" * 40, "/synthetic-source")
        self.assertEqual(expected[key], source[key])
        changed_values = []
        missing = copy.deepcopy(source)
        missing.pop(key)
        changed_values.append(missing)
        for field in ("input_paths", "sources", "git_bindings", "physical_modes"):
            changed = copy.deepcopy(source)
            changed[key][field] = [] if field == "input_paths" else {}
            changed_values.append(changed)
        for changed in changed_values:
            with self.subTest(value=changed.get(key)), self.assertRaises(ValueError):
                joined.exact(joined.source_domain(changed, "1" * 40, "/synthetic-source"),
                             expected, "Group source capture extension differs")

    def test_archive_join_uses_the_current_capture_scope(self):
        import join_generation_current_consumers_v48 as joined
        source = source_fixture()
        self.assertEqual(joined.runner.execution_scope.capture(source), scope.declared_scope())
        source.pop(scope.current_inputs.CURRENT_CAPTURE_KEY)
        with self.assertRaises(ValueError):
            joined.runner.execution_scope.capture(source)

    def test_final_join_capture_change_invalidates_prior_claims(self):
        import join_generation_current_consumers_v48 as joined
        before = self.domain_fixture()
        after = copy.deepcopy(before)
        after[scope.current_inputs.CURRENT_CAPTURE_KEY]["physical_modes"] = {}
        result = {
            "status": joined.runner.SUCCESS,
            "source_and_registry_intervals_unchanged": True,
            "current_complete_active_libraries_qualified": True,
            "current_verify_dispatch_payment_settlement_composition_qualified": True,
            "current_v48_common_readback_checkpoint_and_recovery_digests_qualified": True,
        }
        with tempfile.TemporaryDirectory(prefix="current-v48-join-capture-control-") as directory, \
             patch.object(joined.inputs, "source_snapshot", return_value=after):
            joined.finish_intervals(result, "1" * 40, Path(directory), before, {}, None)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("Join reader or triggering source changed during replay",
                      result["interval_failure"])
        for name in (
            "source_and_registry_intervals_unchanged",
            "current_complete_active_libraries_qualified",
            "current_verify_dispatch_payment_settlement_composition_qualified",
            "current_v48_common_readback_checkpoint_and_recovery_digests_qualified",
        ):
            self.assertIs(result[name], False)


class BothCaptureProjection(unittest.TestCase):
    """Explicit capture data exercises join preservation, never source admission."""
    def fixture(self):
        from unittest.mock import patch
        current = scope.current_inputs
        raw = b"Explicit V63 join-projection data fixture.\n"
        name = current.CURRENT_CAPTURE_PATH
        row = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
               "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                                       usedforsecurity=False).hexdigest(),
               "git_mode": "100644", "physical_mode": "0644"}
        with patch.object(current, "CURRENT_CAPTURE_INPUTS", {name: row}):
            capture = current.capture_extension_declaration()
        old = current.previous_current
        return {"context": {"root": "/explicit-data-fixture", "head": "1" * 40,
                            "clean_worktree": True},
                "sources": {}, "all_active_sources_match_genuine_git_blobs": True,
                old.CURRENT_CAPTURE_KEY: old.capture_extension_declaration(),
                current.CURRENT_CAPTURE_KEY: capture}

    def test_join_preserves_all_fields_of_both_capture_namespaces(self):
        import join_generation_current_consumers_v48 as joined
        before = self.fixture()
        projected = joined.source_domain(before, "1" * 40, "/explicit-data-fixture")
        for reader in capture_readers():
            key = reader.CURRENT_CAPTURE_KEY
            self.assertEqual(projected[key], before[key])
            for field in before[key]:
                changed = copy.deepcopy(before)
                changed[key].pop(field)
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    joined.exact(joined.source_domain(changed, "1" * 40, "/explicit-data-fixture"),
                                 projected, "A complete source capture field changed")

    def test_either_final_capture_change_revokes_every_prior_join_claim(self):
        import join_generation_current_consumers_v48 as joined
        for reader in capture_readers():
            before, after = self.fixture(), self.fixture()
            after[reader.CURRENT_CAPTURE_KEY]["physical_modes"] = {}
            flags = ("source_and_registry_intervals_unchanged",
                     "current_complete_active_libraries_qualified",
                     "current_verify_dispatch_payment_settlement_composition_qualified",
                     "current_v48_common_readback_checkpoint_and_recovery_digests_qualified")
            result = {"status": joined.runner.SUCCESS, **{flag: True for flag in flags}}
            with tempfile.TemporaryDirectory(prefix="v63-both-capture-projection-") as directory, \
                 patch.object(joined.inputs, "source_snapshot", return_value=after):
                joined.finish_intervals(result, "1" * 40, Path(directory), before, {}, None)
            with self.subTest(key=reader.CURRENT_CAPTURE_KEY):
                self.assertEqual(result["status"], "FAIL")
                self.assertIn("Join reader or triggering source changed during replay",
                              result["interval_failure"])
                for flag in flags:
                    self.assertIs(result[flag], False)



if __name__ == "__main__":
    unittest.main()
