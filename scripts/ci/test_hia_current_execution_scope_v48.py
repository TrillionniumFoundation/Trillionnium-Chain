#!/usr/bin/env python3
"""V48 scope/refusal controls; synthetic records cannot qualify native code."""
from __future__ import annotations

import ast
import copy
import inspect
import hashlib
import json
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import hia_current_execution_scope_v48 as scope
import run_generation_current_consumers_v48 as runner
import join_generation_current_consumers_v48 as join
import test_hia_generation_current_consumers_v48 as contexts
import test_hia_generation_current_join_v48 as groups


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


class CurrentLockSuccessorTests(unittest.TestCase):
    def test_actual_current_lock_recovers_both_exact_committed_predecessors(self):
        raw = scope.ordinary(scope.ROOT, "trillionnium/Cargo.lock")
        observed = scope.admit_current_lock(raw)
        self.assertEqual(observed, {
            "current": {"bytes": 42774, "sha256": "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"},
            "serde149": {"bytes": 42774, "sha256": "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2"},
            "v48_2": {"bytes": 42602, "sha256": "478531ed8f2309b53ca1c2357f7987a43a2ac08d8b32ee0a8e7a976f76cd2119"},
        })
        transition = scope.declared_scope()["current_source_transition"]
        self.assertEqual(transition["schema"], "trnm.generation-current-source-transition.v48.3")
        self.assertEqual(transition["reviewed_predecessor"], "4229fe6c84ea6d956cb37425062fd5313daf7d1c")

    def test_changed_lock_cannot_be_admitted_by_a_coherently_rehashed_current_pin(self):
        raw = scope.ordinary(scope.ROOT, "trillionnium/Cargo.lock")
        bridge = b' "trnm-pq-public-verify-bridge",\n'
        mutants = (
            raw.replace(bridge, b"", 1),
            raw.replace(bridge, bridge * 2, 1),
            raw.replace(b'version = "1.0.157"', b'version = "1.0.158"', 1),
            raw.replace(b'name = "trnm-mempool"', b'name = "trnm-mempool-other"', 1),
            raw.replace(b' "sha2 0.10.9",\n', b' "sha2 0.10.8",\n', 1),
            raw + b"\n# unrelated change\n",
        )
        for index, mutant in enumerate(mutants):
            self.assertNotEqual(mutant, raw)
            with self.subTest(index=index), patch.object(scope, "CURRENT_LOCK_IDENTITY", scope.identity(mutant)):
                with self.assertRaises(ValueError):
                    scope.admit_current_lock(mutant)

    def test_complete_prior_transition_is_immutable_and_cannot_select_current_execution(self):
        historical = scope.document()
        for prior in (scope.PREVIOUS_SOURCE_TRANSITION, scope.PRIOR_SOURCE_TRANSITION):
            with patch.object(scope, "CURRENT_SOURCE_TRANSITION", prior), self.assertRaises(ValueError):
                scope.current_source_authority(historical)
        changed = copy.deepcopy(scope.PRIOR_SOURCE_TRANSITION)
        changed["updates"]["cargo_authority_sha256"]["trillionnium/Cargo.lock"]["current"]["sha256"] = "0" * 64
        with patch.object(scope, "PRIOR_SOURCE_TRANSITION", changed), self.assertRaises(ValueError):
            scope.current_source_authority(historical)

    def test_capture_rechecks_lock_lineage_even_when_the_source_snapshot_matches_a_mutant(self):
        ordinary = scope.ordinary
        name = "trillionnium/Cargo.lock"
        mutant = ordinary(scope.ROOT, name) + b"\n# unreviewed source\n"
        transition = copy.deepcopy(scope.CURRENT_SOURCE_TRANSITION)
        transition["updates"]["cargo_authority_sha256"][name]["current"] = scope.identity(mutant)

        def changed_source(root, relative):
            return mutant if relative == name else ordinary(root, relative)

        with patch.object(scope, "CURRENT_LOCK_IDENTITY", scope.identity(mutant)), \
                patch.object(scope, "CURRENT_SOURCE_TRANSITION", transition), \
                patch.object(scope, "ordinary", side_effect=changed_source):
            source = source_fixture()
            self.assertEqual(source["sources"][name], scope.identity(mutant))
            with self.assertRaisesRegex(ValueError, "Original serde149 lock bytes differ"):
                scope.capture(source)


    def test_workspace_and_node_manifests_recover_complete_original_bytes(self):
        observed = scope.admit_current_manifests()
        self.assertEqual(set(observed), {"trillionnium/Cargo.toml",
                                        "trillionnium/crates/trnm-pon-node/Cargo.toml"})
        for name, row in observed.items():
            self.assertEqual(row["current"], scope.identity(scope.ordinary(scope.ROOT, name)))
            self.assertEqual(row["previous"], scope.PRIOR_MANIFEST_IDENTITIES[name])

    def test_manifest_inverse_rejects_coherent_pin_changes_and_missing_insertions(self):
        ordinary = scope.ordinary
        for name, additions in scope.MANIFEST_INSERTIONS.items():
            raw = ordinary(scope.ROOT, name)
            mutants = (raw + b"\n# unrelated edit\n",
                       raw.replace(additions[0], b"", 1),
                       raw.replace(additions[0], additions[0] * 2, 1))
            for index, mutant in enumerate(mutants):
                pins = copy.deepcopy(scope.CURRENT_MANIFEST_IDENTITIES)
                pins[name] = scope.identity(mutant)
                def changed_source(root, relative):
                    return mutant if relative == name else ordinary(root, relative)
                with self.subTest(path=name, index=index), \
                        patch.object(scope, "CURRENT_MANIFEST_IDENTITIES", pins), \
                        patch.object(scope, "ordinary", side_effect=changed_source), self.assertRaises(ValueError):
                    scope.admit_current_manifests()


class ActualSourceScope(unittest.TestCase):
    def test_actual_source_declares_all_four_common_components_without_qualification(self):
        value = scope.capture(source_fixture())
        scope.admit(value)
        self.assertEqual(value["schema"], "trnm.generation-current-execution-scope.v48")
        self.assertEqual(value["common_components"], list(scope.COMMON_COMPONENTS))
        self.assertEqual(value["components"], scope.COMMON_COORDINATORS)
        for key in ("historical_execution_qualifies_current", "source_controls_are_native_qualification",
                    "whole_chain_native", "production_activation"):
            self.assertIs(value[key], False)

    def test_cargo_authority_feature_axes_and_all_contexts_are_unchanged(self):
        import hia_current_execution_scope_v45 as old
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

    def test_v47_production_authority_and_every_historical_route_remain_exact(self):
        import hia_current_execution_scope_v47 as previous
        old, current = previous.document(), scope.document()
        for key in ("source_sha256", "cargo_authority_sha256", "components",
                    "common_components", "required_common_tests", "test_libraries"):
            self.assertEqual(current[key], old[key])
        self.assertEqual(len(current["source_sha256"]), 69)
        self.assertEqual(len(current["cargo_authority_sha256"]), 8)
        history = scope.historical_routing(current)
        self.assertEqual(len(history["aliases"]), 10)
        self.assertIs(history["historical_execution_qualifies_current"], False)
        for name, expected in old["retained_execution_sources"].items():
            retained = history["aliases"].get(name, name)
            self.assertEqual(current["retained_execution_sources"][retained], expected)
        for name in previous.READER_SOURCES:
            retained = history["aliases"].get(name, name)
            self.assertEqual(scope.identity(scope.ordinary(scope.ROOT, retained)),
                             current["retained_execution_sources"][retained])
        with self.assertRaises(ValueError):
            scope.admit(previous.declared_scope())

    def test_current_node_and_registry_authority_extends_but_does_not_relabel_v48(self):
        historical = scope.document()
        current = scope.declared_scope()
        transition = current["current_source_transition"]
        self.assertIs(transition["historical_execution_qualifies_current"], False)
        self.assertEqual(transition["historical_authority_sha256"], scope.DOCUMENT_SHA256)
        updates = transition["updates"]
        self.assertEqual(set(updates), {"cargo_authority_sha256", "source_sha256"})
        self.assertEqual(set(updates["cargo_authority_sha256"]),
                         {"trillionnium/Cargo.lock", "trillionnium/Cargo.toml",
                          "trillionnium/crates/trnm-pon-node/Cargo.toml"})
        self.assertEqual(set(updates["source_sha256"]), {"hia/components.json"})
        for group, rows in updates.items():
            self.assertEqual(set(current[group]), set(historical[group]))
            self.assertEqual({name for name in historical[group]
                              if historical[group][name] != current[group][name]}, set(rows))
            for name, row in rows.items():
                self.assertEqual(row["previous"], historical[group][name])
                self.assertEqual(row["current"], current[group][name])
                self.assertEqual(row["current"], scope.identity(scope.ordinary(scope.ROOT, name)))
        # An old V48 scope lacking this transition cannot qualify today's source.
        old_scope = copy.deepcopy(current)
        del old_scope["current_source_transition"]
        for group in updates:
            old_scope[group] = historical[group]
        with self.assertRaises(ValueError):
            scope.admit(old_scope)
        for changed in (False, None, {}, {"historical_execution_qualifies_current": True}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                scope.admit({**current, "current_source_transition": changed})

    def test_current_source_transition_refuses_unknown_or_unbound_authority(self):
        historical = scope.document()
        with patch.object(scope, "CURRENT_SOURCE_TRANSITION", scope.PREVIOUS_SOURCE_TRANSITION):
            with self.assertRaises(ValueError):
                scope.current_source_authority(historical)
        original = scope.CURRENT_SOURCE_TRANSITION
        path = "trillionnium/crates/trnm-pon-node/Cargo.toml"
        cases = []
        for key, value in (
                ("historical_execution_qualifies_current", True),
                ("historical_authority_sha256", "0" * 64),
                ("prior_transition_sha256", "0" * 64),
                ("reviewed_predecessor", "0" * 40)):
            changed = copy.deepcopy(original)
            changed[key] = value
            cases.append(changed)
        for key, value in (("previous", {"bytes": 1, "sha256": "0" * 64}),
                           ("current", {"bytes": True, "sha256": "0" * 64}),
                           ("current", original["updates"]["cargo_authority_sha256"][path]["previous"])):
            changed = copy.deepcopy(original)
            changed["updates"]["cargo_authority_sha256"][path][key] = value
            cases.append(changed)
        changed = copy.deepcopy(original)
        changed["updates"]["cargo_authority_sha256"]["trillionnium/Cargo.toml"] = (
            changed["updates"]["cargo_authority_sha256"][path])
        cases.append(changed)
        changed = copy.deepcopy(original)
        del changed["updates"]["source_sha256"]["hia/components.json"]
        cases.append(changed)
        for value in cases:
            with patch.object(scope, "CURRENT_SOURCE_TRANSITION", value), self.assertRaises(ValueError):
                scope.current_source_authority(historical)

    def test_all_current_entrypoints_and_plain_profile_helpers_are_source_bound(self):
        value = scope.declared_scope()
        needed = set(scope.ROUTING_FILES) | {
            "scripts/ci/run_current_profile_v48_generation_checked_bulk_consumer_v37.py",
            "scripts/ci/run_current_profile_v48_generation_verify_consumer_v39.py",
            "scripts/ci/hia_current_profile_common_v48.py",
            "scripts/ci/test_hia_current_profile_common_v48.py",
        }
        self.assertTrue(needed <= set(value["reader_sources"]))
        self.assertEqual(sum(name.startswith(".github/workflows/")
                             for name in scope.ROUTING_FILES), 3)
        self.assertEqual(len(scope.READER_SOURCES), len(set(scope.READER_SOURCES)))
        for name in needed:
            self.assertEqual(value["reader_sources"][name],
                             scope.identity(scope.ordinary(scope.ROOT, name)))

    def test_retained_adapters_resolve_current_scope_api_and_keep_separate_success(self):
        for stem in ("generation_checked_bulk_consumer_v37", "generation_verify_consumer_v39"):
            path = "scripts/ci/run_current_profile_v48_" + stem + ".py"
            tree = ast.parse(scope.ordinary(scope.ROOT, path), filename=path)
            used = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
                    and isinstance(node.value, ast.Name) and node.value.id == "execution_scope"}
            self.assertTrue({"PROFILE_SUCCESS", "linked_recovery", "common_archives",
                             "fresh_components", "verify_original_test_profile"} <= used)
            for name in used:
                with self.subTest(adapter=stem, scope_api=name):
                    self.assertTrue(hasattr(scope, name), "Retained adapter references a missing current scope API")
        self.assertEqual(len({scope.SUCCESS, scope.GROUP_SUCCESS, scope.CONTEXT_SUCCESS,
                              scope.PROFILE_SUCCESS}), 4)
        value = groups.groups()["part-a"]["report"]
        with self.assertRaises(ValueError):
            join.admit_group({**value, "status": scope.PROFILE_SUCCESS}, "part-a", "a" * 40, "gc48-123-1-a")

    def test_incomplete_aliased_or_relabelled_routing_history_is_refused(self):
        original = scope.document()
        cases = []
        for key, value in (("head", "0" * 40),
                           ("historical_execution_qualifies_current", True)):
            changed = copy.deepcopy(original)
            changed["historical_routing"][key] = value
            cases.append(changed)
        name = scope.ROUTING_FILES[0]
        for remove in (False, True):
            changed = copy.deepcopy(original)
            if remove:
                del changed["historical_routing"]["aliases"][name]
            else:
                changed["historical_routing"]["aliases"][name] = name
            cases.append(changed)
        changed = copy.deepcopy(original)
        del changed["retained_execution_sources"][scope.HISTORY_PREFIX + name]
        cases.append(changed)
        changed = copy.deepcopy(original)
        del changed["retained_execution_sources"][scope.HISTORY_MANIFEST]
        cases.append(changed)
        for changed in cases:
            with self.subTest(history=changed["historical_routing"]), self.assertRaises(ValueError):
                scope.historical_routing(changed)
        ordinary = scope.ordinary
        manifest = json.loads(ordinary(scope.ROOT, scope.HISTORY_MANIFEST))
        for mutation in ("git_blob", "archive"):
            changed_manifest = copy.deepcopy(manifest)
            changed_manifest["files"][name][mutation] = "0" * 40
            raw = (json.dumps(changed_manifest, sort_keys=True) + "\n").encode()
            changed = copy.deepcopy(original)
            changed["historical_routing"]["manifest"] = {
                "path": scope.HISTORY_MANIFEST, **scope.identity(raw)}
            changed["retained_execution_sources"][scope.HISTORY_MANIFEST] = scope.identity(raw)

            def read(root, relative):
                return raw if relative == scope.HISTORY_MANIFEST else ordinary(root, relative)

            with patch.object(scope, "ordinary", read), self.subTest(field=mutation), self.assertRaises(ValueError):
                scope.historical_routing(changed)

    def test_retained_v45_authority_still_refuses_the_new_recovery_source(self):
        import hia_current_execution_scope_v45 as old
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
        import hia_current_execution_scope_v45 as old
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

    def test_all_common_recovery_checkpoint_readback_and_boundary_tests_remain_required(self):
        m12, node = scope.common_tests("m12"), scope.common_tests("node")
        self.assertEqual((len(m12), len(node), len(scope.common_tests("boundary"))), (23, 5, 1))
        self.assertEqual(sum("::native_recovery_digests_v47::" in name for name in m12), 5)
        self.assertEqual(set(runner.PACKAGES), {"m12", "node", "boundary"})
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
                                    re.sub(rb"(#\[test\]\s*\n\s*fn )([A-Za-z_]\w*)", rb"\1renamed_\2", raw, count=1)):
                        path.write_bytes(changed)
                        with self.subTest(kind=kind, path=spec["path"]), self.assertRaises(ValueError):
                            scope.common_tests(kind, root)
                    path.write_bytes(raw)


class RequiredCommonExecution(unittest.TestCase):
    def test_default_has_no_common_entries_and_each_selected_context_has_all_four(self):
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
        for role in scope.STREAM_COMPONENTS:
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

    def test_join_rejects_old_v45_report_scope_status_and_overclaimed_flags(self):
        import hia_current_execution_scope_v45 as old
        value = groups.groups()["part-a"]["report"]
        head, stem = "a" * 40, "gc48-123-1-a"
        join.admit_group(value, "part-a", head, stem)
        for key, observed in (("schema", old.REPORT_SCHEMA), ("status", old.GROUP_SUCCESS),
                              ("execution_scope", old.declared_scope()),
                              ("current_v48_common_readback_checkpoint_and_recovery_digests_qualified", 0)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                join.admit_group({**value, key: observed}, "part-a", head, stem)

    def test_partial_and_context_observations_never_claim_full_scope(self):
        flag = "current_v48_common_readback_checkpoint_and_recovery_digests_qualified"
        for group in runner.GROUP_KEYS:
            self.assertIs(runner.completion_fields(group, None)[flag], False)
        for name, _, _ in runner.CONTEXTS:
            self.assertIs(runner.completion_fields("all", name)[flag], False)
        self.assertIs(runner.completion_fields("all", None)[flag], True)

    def test_original_profiles_unfiltered_commands_and_dep_info_reader_remain_exact(self):
        import run_generation_current_consumers_v45 as previous
        import join_generation_current_consumers_v42 as previous_join
        for name in ("verify_test_profile", "verify_registry", "complete_context_group"):
            self.assertEqual(ast.dump(ast.parse(inspect.getsource(getattr(runner, name)))),
                             ast.dump(ast.parse(inspect.getsource(getattr(previous, name)))))
        self.assertEqual(ast.dump(ast.parse(inspect.getsource(join.compiled_dependencies))),
                         ast.dump(ast.parse(inspect.getsource(previous_join.compiled_dependencies))))


def digest_component_fixture():
    """Synthetic admission metadata only; it makes no native execution claim."""
    producer = runner.digest_build_sources()
    names = {*producer, "hia/platform/generation_recovery_digests_v47/qualify.py",
             "hia/platform/generation_streaming_bulk_fold_v34/qualify_static.py",
             "hia/platform/generation_witness_constructor_v17/link_readback.py",
             "hia/platform/generation_optimized_native_mutation_v31/elf_exports.py",
             "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs"}
    source = {"sources": {name: scope.identity(scope.ordinary(scope.ROOT, name)) for name in names}}
    value = {"schema": "trnm.hia.recovery-digests-qualification.v47",
        "status": "ACTUAL_NATIVE_DIGESTS_REFERENCE_AND_MACHINE_READBACK_PASS",
        "native_execution_qualified": True, "independent_hashlib_reference": True,
        "source_interval_unchanged": True, "original_rust_executed": False,
        "native_consumer_integrated": False, "all_current_contexts_qualified": False,
        "whole_chain_native": False, "production_activation": False,
        "native_calls_per_backend": 1961, "source_inputs": copy.deepcopy(source["sources"]), "backends": {}}
    for backend in ("direct", "selfhost"):
        rows = value["backends"][backend] = {}
        for role in ("context", "checkpoint"):
            rows[role] = {"native_calls": 1072 if role == "context" else 889,
                "successes": 1064 if role == "context" else 877,
                "typed_sequence_overflows": 0 if role == "context" else 4, "abi_refusals": 8,
                "build": {"schema": "trnm.hia.recovery-digest-static.v47",
                    "status": "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED", "backend": backend, "role": role,
                    "public": "trnm_g47_recovery_" + role, "native_calls_executed": 0,
                    "rust_hash_implementation_in_archive": False, "native_consumer_integrated": False,
                    "original_rust_compared": False, "whole_chain_native": False, "production_activation": False,
                    "source_sha256": copy.deepcopy(producer)},
                "linked": {"complete_relocated_object_readback": {
                    "complete_text_equal_after_exact_relocations": True,
                    "actual_native_targets_bound_inside_image": True}}}
    return value, source


class RecoveryDigestAdmission(unittest.TestCase):
    def test_partial_historical_and_overclaimed_component_metadata_is_refused(self):
        original, source = digest_component_fixture()
        runner.check_digest_component(original, source)
        for flag in ("native_execution_qualified", "independent_hashlib_reference", "source_interval_unchanged",
                     "original_rust_executed", "native_consumer_integrated", "all_current_contexts_qualified",
                     "whole_chain_native", "production_activation"):
            for invalid in (None, 0, 1, "true", not original[flag]):
                with self.subTest(flag=flag, value=invalid), self.assertRaises(ValueError):
                    runner.check_digest_component({**original, flag: invalid}, source)
        for changes in ({"schema": "trnm.generation-streaming-checkpoint-qualification.v45"},
                        {"status": "RUNNING"}, {"native_calls_per_backend": 1961.0},
                        {"native_calls_per_backend": True}, {"backends": {"direct": original["backends"]["direct"]}}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                runner.check_digest_component({**original, **changes}, source)

    def test_exact_role_case_counts_and_complete_source_maps_are_mandatory(self):
        original, source = digest_component_fixture()
        for backend in original["backends"]:
            for role in original["backends"][backend]:
                for key in ("native_calls", "successes", "typed_sequence_overflows", "abi_refusals"):
                    for invalid in (True, str(original["backends"][backend][role][key]), -1):
                        changed = copy.deepcopy(original)
                        changed["backends"][backend][role][key] = invalid
                        with self.subTest(backend=backend, role=role, key=key), self.assertRaises(ValueError):
                            runner.check_digest_component(changed, source)
                for name in original["backends"][backend][role]["build"]["source_sha256"]:
                    changed = copy.deepcopy(original)
                    del changed["backends"][backend][role]["build"]["source_sha256"][name]
                    with self.subTest(backend=backend, role=role, name=name), self.assertRaises(ValueError):
                        runner.check_digest_component(changed, source)
        for name in original["source_inputs"]:
            changed = copy.deepcopy(original)
            del changed["source_inputs"][name]
            with self.subTest(name=name), self.assertRaises(ValueError):
                runner.check_digest_component(changed, source)

    def test_build_and_machine_readback_cannot_be_relabelled_or_omitted(self):
        original, source = digest_component_fixture()
        changes = {"role": "checkpoint", "backend": "selfhost", "public": "trnm_g45_checkpoint_step",
                   "native_calls_executed": 1, "original_rust_compared": True,
                   "source_sha256": {next(iter(source["sources"])): next(iter(source["sources"].values()))}}
        for key, value in changes.items():
            changed = copy.deepcopy(original)
            changed["backends"]["direct"]["context"]["build"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                runner.check_digest_component(changed, source)
        for key in ("complete_text_equal_after_exact_relocations", "actual_native_targets_bound_inside_image"):
            for invalid in (False, 1, "true", None):
                changed = copy.deepcopy(original)
                changed["backends"]["selfhost"]["checkpoint"]["linked"]["complete_relocated_object_readback"][key] = invalid
                with self.subTest(key=key, invalid=invalid), self.assertRaises(ValueError):
                    runner.check_digest_component(changed, source)

    def test_actual_boundary_execution_and_both_recovery_entries_are_mandatory(self):
        for mode in runner.MODES:
            required = {runner.COORDINATORS[role]["entry"]: "T" for role in runner.DIGEST_COMPONENTS}
            symbols = required if mode != "default" else {}
            runner.verify_entries(symbols, mode, "boundary")
            if mode != "default":
                for missing in required:
                    with self.subTest(mode=mode, missing=missing), self.assertRaises(ValueError):
                        runner.verify_entries({name: value for name, value in symbols.items() if name != missing},
                                              mode, "boundary")
            for extra in ("trnm_g47_unknown", "trnm_g99_unexpected", "trnm_g32_fold_step"):
                with self.subTest(mode=mode, extra=extra), self.assertRaises(ValueError):
                    runner.verify_entries({**symbols, extra: "T"}, mode, "boundary")
        observed = contexts.synthetic_contexts()
        for name, backend, _ in runner.CONTEXTS:
            changed = copy.deepcopy(observed)
            del changed[name]["suites"]["boundary"]
            with self.subTest(context=name), self.assertRaises(ValueError):
                runner.complete_contexts(changed)
            if backend:
                for role in runner.DIGEST_COMPONENTS:
                    changed = copy.deepcopy(observed)
                    del changed[name]["coordinator_readback"][role][0]["actual_executed_library_readback"]["boundary"]
                    with self.subTest(context=name, role=role), self.assertRaises(ValueError):
                        runner.complete_contexts(changed)

    def test_archive_cannot_omit_import_sources_or_repeat_refusal_controls(self):
        producer = runner.digest_build_sources()
        names = {*producer, "hia/platform/generation_recovery_digests_v47/readback.py",
                 "hia/platform/generation_bulk_consumer_v37/build_static.py",
                 "hia/platform/generation_witness_constructor_v17/link_readback.py"}
        source = {"sources": {name: scope.identity(scope.ordinary(scope.ROOT, name)) for name in names}}
        for backend in ("direct", "selfhost"):
            for role in runner.DIGEST_COMPONENTS:
                stem = runner.object_stem(role)
                observed = {"schema": "trnm.hia.recovery-digests-consumer-readback.v47.archive",
                    "status": "PASS", "backend": backend, "role": stem,
                    "public": runner.COORDINATORS[role]["entry"],
                    "source_core_and_fresh_raw_objects_replayed": True,
                    "normalization_independently_replayed": True,
                    "source_tool_and_artifact_intervals_unchanged": True,
                    "altered_objects_executed": False, "rust_rebuilt": False,
                    "rust_consumer_execution_claimed": False, "source_inputs": copy.deepcopy(source["sources"]),
                    "rejected_data_controls": [{"name": stem + "_" + suffix, "rejected": True,
                        "reason": "synthetic refusal record; no native execution"} for suffix in (
                        "omitted_source_input", "changed_core_receipt", "changed_boolean_type",
                        "raw_text_and_receipt_hash_rewritten", "normalized_text_changed",
                        "archive_member_changed", "archive_extra_members", "archive_truncated")]}
                runner.check_digest_archive_readback(observed, source, backend, role, source["sources"])
                for name in names:
                    changed = copy.deepcopy(observed)
                    del changed["source_inputs"][name]
                    with self.subTest(backend=backend, role=role, missing=name), self.assertRaises(ValueError):
                        runner.check_digest_archive_readback(changed, source, backend, role, source["sources"])
                for invalid in ([observed["rejected_data_controls"][0]] * 8,
                                list(reversed(observed["rejected_data_controls"])),
                                [{**row, "rejected": 1} for row in observed["rejected_data_controls"]],
                                [{**row, "reason": ""} for row in observed["rejected_data_controls"]]):
                    with self.subTest(backend=backend, role=role), self.assertRaises(ValueError):
                        runner.check_digest_archive_readback({**observed, "rejected_data_controls": invalid},
                                                             source, backend, role)

    def test_all_four_archive_artifacts_include_the_unmodified_receipt_bytes(self):
        for role in runner.DIGEST_COMPONENTS:
            spec, stem = runner.COORDINATORS[role], runner.object_stem(role)
            payloads = {name: ("inert-control-only/" + name).encode() for name in (
                spec["receipt"], stem + "-raw.o", stem + ".o", spec["archive"])}
            original = {"artifacts": {name: scope.identity(raw) for name, raw in payloads.items()}}
            runner.check_digest_readback_artifacts(original, role, payloads)
            for name in payloads:
                for remove in (False, True):
                    changed = copy.deepcopy(original)
                    if remove:
                        del changed["artifacts"][name]
                    else:
                        changed["artifacts"][name]["sha256"] = "0" * 64
                    with self.subTest(role=role, name=name, remove=remove), self.assertRaises(ValueError):
                        runner.check_digest_readback_artifacts(changed, role, payloads)
            with self.assertRaises(ValueError):
                runner.check_digest_readback_artifacts({"artifacts": {**original["artifacts"],
                    "unadmitted.json": scope.identity(b"inert")}}, role, payloads)
        for body in (inspect.getsource(runner.coordinator_readback), inspect.getsource(join.validate_group)):
            self.assertIn("check_digest_readback_artifacts", body)


class RecoveryCaseStreamReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Build inert oracle records; no compiled HIA or Rust is executed here."""
        qualifier = runner.module_at("hia.platform.generation_recovery_digests_v47.qualify")
        cls.streams, cls.component = {}, {"backends": {backend: {} for backend in ("direct", "selfhost")}}
        for role in ("context", "checkpoint"):
            width = 64 if role == "context" else 72
            frames = [(name, payload, width, qualifier.WORK_BYTES, *qualifier.reference(role, payload))
                      for name, payload in qualifier.vectors(role)]
            seed = qualifier.vectors(role)[0][1]
            frames.extend(("input_extent_" + str(size), (seed + b"\0")[:size], width, qualifier.WORK_BYTES, 101, None)
                          for size in (0, len(seed) - 1, len(seed) + 1))
            frames.extend(("output_extent_" + str(size), seed, size, qualifier.WORK_BYTES, 102, None)
                          for size in (0, width - 1))
            frames.extend(("work_extent_" + str(size), seed, width, size, 102, None)
                          for size in (0, qualifier.WORK_BYTES - 1))
            frames.extend((("shape_precedes_short_capacity", seed[:-1], 0, 0, 101, None),
                           ("larger_private_buffers", seed, width + 16, qualifier.WORK_BYTES + 16,
                            *qualifier.reference(role, seed))))
            rows = [{"name": name, "input": payload.hex(), "output_bytes": output_bytes,
                "work_bytes": work_bytes, "status": code, "expected_status": code,
                "output": ((expected or b"") + bytes([0xA7]) * (output_bytes - len(expected or b""))).hex(),
                "expected_output": None if expected is None else expected.hex()}
                for name, payload, output_bytes, work_bytes, code, expected in frames]
            raw = ("\n".join(json.dumps(row, sort_keys=True) for row in rows) + "\n").encode()
            for backend in ("direct", "selfhost"):
                cls.streams[backend + "/" + role + "/cases.jsonl"] = raw
                cls.component["backends"][backend][role] = {"case_stream": scope.identity(raw)}

    def test_all_3922_oracle_rows_are_replayed_without_claiming_execution(self):
        runner.check_digest_case_streams(self.component, self.streams.__getitem__)
        self.assertEqual(sum(len(raw.splitlines()) for raw in self.streams.values()), 3922)

    def test_coherently_rehashed_wrong_digest_case_count_order_and_extent_are_refused(self):
        for role in ("context", "checkpoint"):
            path = "direct/" + role + "/cases.jsonl"
            rows = [json.loads(line) for line in self.streams[path].splitlines()]
            changes = [rows[:-1], [rows[1], rows[0], *rows[2:]],
                       [{**rows[0], "output": "00" * (64 if role == "context" else 72)}, *rows[1:]],
                       [{**rows[0], "work_bytes": True}, *rows[1:]],
                       [{**rows[0], "expected_status": 1}, *rows[1:]],
                       [{**rows[0], "name": "unexecuted_case"}, *rows[1:]]]
            for index, changed in enumerate(changes):
                raw = ("\n".join(json.dumps(row) for row in changed) + "\n").encode()
                component, streams = copy.deepcopy(self.component), dict(self.streams)
                streams[path] = raw
                component["backends"]["direct"][role]["case_stream"] = scope.identity(raw)
                with self.subTest(role=role, change=index), self.assertRaises(ValueError):
                    runner.check_digest_case_streams(component, streams.__getitem__)

    def test_duplicate_fields_nonfinite_values_and_stale_raw_identities_are_refused(self):
        path = "direct/context/cases.jsonl"
        first, rest = self.streams[path].split(b"\n", 1)
        for replacement in (first[:-1] + b', "status": 0}',
                            first.replace(b'"status": 0', b'"status": NaN')):
            raw = replacement + b"\n" + rest
            streams, component = dict(self.streams), copy.deepcopy(self.component)
            streams[path] = raw
            component["backends"]["direct"]["context"]["case_stream"] = scope.identity(raw)
            with self.assertRaises(ValueError):
                runner.check_digest_case_streams(component, streams.__getitem__)
        with self.assertRaises(ValueError):
            runner.check_digest_case_streams(self.component, {**self.streams, path: self.streams[path] + b"\n"}.__getitem__)


if __name__ == "__main__":
    unittest.main()
