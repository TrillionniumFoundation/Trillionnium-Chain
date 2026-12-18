#!/usr/bin/env python3
"""V44 source and refusal controls. Synthetic records never qualify native code."""
from __future__ import annotations

import copy
import inspect
from pathlib import Path
import tempfile
import unittest

import hia_current_execution_scope_v44 as scope
import run_generation_current_consumers_v42 as runner
import join_generation_current_consumers_v42 as join
import test_hia_generation_current_consumers_v42 as contexts


def source_fixture():
    declared = scope.declared_scope()
    return {"fixture_only_not_execution": True, "sources": {
        name: value for field in ("cargo_authority_sha256", "source_sha256", "reader_sources")
        for name, value in declared[field].items()}}


def component_fixture():
    identity = {"bytes": 12, "sha256": "a" * 64}
    spec = runner.COORDINATORS["readback"]
    source = {"sources": {"hia/fixture-not-actual-native.py": identity}}
    component = {"fixture_only_not_execution": True,
        "schema": spec["qualification_schema"], "status": spec["qualification_status"],
        "producer_native_execution_qualified": True, "source_interval_unchanged": True,
        "observer_and_readback_inputs_captured": True,
        "source_sha256": source["sources"], "observation_input_sha256": source["sources"],
        "backends": {backend: {"cases": 60, "native_calls": 1} for backend in ("direct", "selfhost")}}
    return source, component


class ExecutionScopeSourceControls(unittest.TestCase):
    def test_exact_source_only_scope_binds_every_carrier_authority_and_reader(self):
        observed = scope.capture(source_fixture())
        scope.admit(observed)
        self.assertEqual(observed["schema"], "trnm.generation-current-execution-scope.v44")
        self.assertEqual(len(observed["source_sha256"]), 25)
        self.assertEqual(observed["component"], runner.COORDINATORS["readback"])
        for key in ("historical_execution_qualifies_current", "source_controls_are_native_qualification",
                    "whole_chain_native", "production_activation"):
            self.assertIs(observed[key], False)

    def test_exact_inputs_v8_and_v42_cargo_authority_bytes_remain_unchanged(self):
        value = scope.capture(source_fixture())
        self.assertEqual(value["cargo_input_schema"], "trnm.hia-public-exact-ci-inputs.v8")
        self.assertEqual(value["cargo_graph_schema"], "trnm.generation-settlement-producer-graph.v42")
        self.assertEqual(value["feature_axes"], ["verify", "dispatch", "payment", "settlement"])
        self.assertEqual(value["unique_contexts"], 31)
        self.assertEqual(value["cargo_authority_sha256"]["scripts/ci/hia_exact_ci_inputs_v42.py"],
                         {"bytes": 27909, "sha256": "ac111b8b2dfd282d0abb517af51ff3715f3acf8d19201c68805cb9952eb94415"})

    def test_each_omitted_source_or_reader_is_refused(self):
        source = source_fixture()
        for name in source["sources"]:
            changed = copy.deepcopy(source)
            del changed["sources"][name]
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "omitted"):
                scope.capture(changed)

    def test_changed_or_coerced_source_identities_are_refused(self):
        source = source_fixture()
        name = next(iter(source["sources"]))
        for key, value in (("sha256", "0" * 64), ("bytes", True), ("bytes", "27909"),
                           ("bytes", 27909.0), ("bytes", None)):
            changed = copy.deepcopy(source)
            changed["sources"][name][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                scope.capture(changed)

    def test_missing_scope_fields_old_namespace_and_truthy_flags_are_refused(self):
        original = scope.declared_scope()
        for key in original:
            changed = copy.deepcopy(original)
            del changed[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                scope.admit(changed)
        for key, values in (("schema", ("trnm.generation-current-execution-scope.v42", None)),
                            ("unique_contexts", (31.0, "31", True, 15)),
                            ("whole_chain_native", (0, "false", True)),
                            ("source_controls_are_native_qualification", (0, 1, "false", True))):
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    scope.admit({**original, key: value})

    def test_changed_authority_bytes_cannot_be_implicitly_accepted(self):
        with tempfile.TemporaryDirectory(prefix="scope44-") as temporary:
            root = Path(temporary).resolve()
            path = root / scope.DOCUMENT
            path.parent.mkdir(parents=True)
            path.write_bytes(scope.ordinary(scope.ROOT, scope.DOCUMENT) + b" ")
            with self.assertRaisesRegex(ValueError, "reviewed identity"):
                scope.document(root)

    def test_exact_nine_m12_and_five_node_names_come_from_actual_source(self):
        for kind, count in (("m12", 9), ("node", 5)):
            names = scope.common_tests(kind)
            self.assertEqual(len(names), count)
            self.assertEqual(len(set(names)), count)
            self.assertTrue(all("::native_readback_v44::" in name for name in names))
            self.assertEqual(runner.required_tests()[kind]["common"], names)

    def test_ignored_renamed_or_omitted_common_test_is_refused(self):
        with tempfile.TemporaryDirectory(prefix="scope44-tests-") as temporary:
            root = Path(temporary).resolve()
            document = root / scope.DOCUMENT
            document.parent.mkdir(parents=True)
            document.write_bytes(scope.ordinary(scope.ROOT, scope.DOCUMENT))
            for kind in ("m12", "node"):
                spec = scope.document()["required_common_tests"][kind]
                path = root / spec["path"]
                path.parent.mkdir(parents=True)
                raw = scope.ordinary(scope.ROOT, spec["path"])
                for changed in (raw.replace(b"#[test]", b"#[test]\n#[ignore]", 1),
                                raw.replace(b"#[test]", b"", 1),
                                raw.replace(b"fn native_v44_", b"fn renamed_v44_", 1)):
                    self.assertNotEqual(changed, raw)
                    path.write_bytes(changed)
                    with self.subTest(kind=kind), self.assertRaises(ValueError):
                        scope.common_tests(kind, root)


class CommonContextRefusals(unittest.TestCase):
    def test_same_thirty_one_selections_require_one_common_object_except_default(self):
        self.assertEqual(len(runner.CONTEXTS), 31)
        self.assertEqual(tuple(runner.FEATURES), ("verify", "dispatch", "payment", "settlement"))
        for _, _, mode in runner.CONTEXTS:
            self.assertEqual(runner.selected_components(mode).count("readback"), int(mode != "default"))
            self.assertEqual(runner.entries(mode).count("trnm_g44_readback_step"), int(mode != "default"))
            old = {entry: "T" for entry in runner.entries(mode) if entry != "trnm_g44_readback_step"}
            if mode != "default":
                with self.subTest(mode=mode), self.assertRaises(ValueError):
                    runner.verify_entries(old, mode)
        with self.assertRaises(ValueError):
            runner.verify_entries({"trnm_g44_readback_step": "T"}, "default")

    def test_common_tests_are_required_once_for_each_native_selection(self):
        baseline = {"registry": ["old::active"], "ignored_registry": []}
        for kind, required in runner.required_tests().items():
            for mode in runner.MODES:
                roles = (*runner.selected(mode), "common") if mode != "default" else ()
                names = sorted([*baseline["registry"], *(name for role in roles for name in required[role])])
                needed = runner.verify_registry(names, [], baseline if roles else None, required, mode)
                self.assertEqual(set(required["common"]) <= set(needed), bool(roles))
                self.assertEqual(len(needed), len(set(needed)))

    def test_each_missing_or_ignored_common_case_is_refused(self):
        for kind, required in runner.required_tests().items():
            baseline = {"registry": ["old::active"], "ignored_registry": []}
            names = sorted([*baseline["registry"], *required["verify"], *required["common"]])
            for missing in required["common"]:
                with self.subTest(kind=kind, missing=missing), self.assertRaises(ValueError):
                    runner.verify_registry([name for name in names if name != missing], [], baseline, required, "verify")
                with self.subTest(kind=kind, ignored=missing), self.assertRaises(ValueError):
                    runner.verify_registry(names, [missing], baseline, required, "verify")
            with self.assertRaises(ValueError):
                runner.verify_registry([*baseline["registry"], *required["common"]], [], None, required, "default")

    def test_missing_partial_or_truthy_common_elf_readback_is_refused(self):
        for key in ("direct-verify", "selfhost-payment", "direct-verify-dispatch-payment-settlement"):
            value = contexts.synthetic_contexts()
            del value[key]["coordinator_readback"]["readback"]
            with self.subTest(context=key), self.assertRaises(ValueError):
                runner.complete_contexts(value)
            for changed in ([], [{"actual_executed_library_readback": {"m12": {}}}],
                            [{"actual_executed_library_readback": {
                                kind: {"complete_text_equal_after_exact_relocations": 1,
                                       "actual_native_targets_bound_inside_image": True}
                                for kind in runner.PACKAGES}}]):
                value = contexts.synthetic_contexts()
                value[key]["coordinator_readback"]["readback"] = changed
                with self.subTest(context=key, changed=changed), self.assertRaises(ValueError):
                    runner.complete_contexts(value)

    def test_old_report_or_new_label_without_common_scope_cannot_join(self):
        import test_hia_generation_current_join_v42 as current_join
        original = current_join.groups()["part-a"]["report"]
        join.admit_group(original, "part-a", "a" * 40, "gc42-123-1-a")
        for key, value in (("schema", "trnm.generation-current-consumers-public-ci.v42"),
                           ("status", "CURRENT_V42_REQUESTED_CONTEXT_GROUP_PASS"),
                           ("execution_scope", None), ("execution_scope", {"schema": scope.SCHEMA}),
                           ("current_v44_common_readback_qualified", 0)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                join.admit_group({**original, key: value}, "part-a", "a" * 40, "gc42-123-1-a")
        changed = copy.deepcopy(original)
        del changed["execution_scope"]
        with self.assertRaises(ValueError):
            join.admit_group(changed, "part-a", "a" * 40, "gc42-123-1-a")

    def test_partial_results_do_not_claim_the_full_common_execution_scope(self):
        for group in runner.GROUP_KEYS:
            self.assertIs(runner.completion_fields(group, None)["current_v44_common_readback_qualified"], False)
        for name, _, _ in runner.CONTEXTS:
            self.assertIs(runner.completion_fields("all", name)["current_v44_common_readback_qualified"], False)
        self.assertIs(runner.completion_fields("all", None)["current_v44_common_readback_qualified"], True)

    def test_common_producer_requires_sixty_cases_both_backends_and_literal_flags(self):
        source, component = component_fixture()
        runner.check_component("readback", component, source)
        for field in ("producer_native_execution_qualified", "source_interval_unchanged",
                      "observer_and_readback_inputs_captured"):
            for value in (False, None, 1, "true", 1.0):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    runner.check_component("readback", {**component, field: value}, source)
        for field, values in (("cases", (59, 61, True, "60", 60.0)), ("native_calls", (0, True, "1", 2))):
            for value in values:
                changed = copy.deepcopy(component)
                changed["backends"]["direct"][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    runner.check_component("readback", changed, source)
        for other in set(runner.FRESH_COMPONENTS) - {"readback"}:
            with self.subTest(other=other), self.assertRaises(ValueError):
                runner.check_component(other, component, source)

    def test_join_replays_common_raw_archive_member_and_both_actual_elf_objects(self):
        body = inspect.getsource(join.validate_group)
        self.assertIn('for role in runner.selected_components(mode):', body)
        self.assertIn('raw = evidence.read(prefix + role + "-raw.o")', body)
        self.assertIn('members = archive_reader.archive_members(archive, [(role + ".o", spec["entry"])])', body)
        self.assertIn('images[kept]["objects"].append((obj, spec["entry"]', body)
        self.assertNotIn('if role == "readback"', body)
        replay = inspect.getsource(join.ArchiveEvidence.replay_images)
        self.assertIn('runner.verify_entries(symbols, item["mode"])', replay)
        self.assertIn('linker.check_object(raw, obj, anchor', replay)


class RetainedProfileCommonReadback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import run_current_profile_v42_generation_checked_bulk_consumer_v37 as bulk
        import run_current_profile_v42_generation_verify_consumer_v39 as verify
        cls.modules = ((bulk, "checked-bulk", {"m12": 36, "node": 13}),
                       (verify, "verify", {"m12": 47, "node": 18}))

    def test_old_census_is_retained_and_nine_m12_five_node_cases_are_added(self):
        for module, mode, totals in self.modules:
            for kind, count in totals.items():
                names = module.declared_tests(kind)[mode]
                self.assertEqual(len(names), count)
                self.assertTrue(set(scope.common_tests(kind)) <= set(names))
                self.assertEqual(module.feature_selection(mode, kind),
                    (["pq-native-openssl"] if kind == "node" else [])
                    + [module.BULK if mode == "checked-bulk" else module.VERIFY])

    def test_three_original_corruption_controls_apply_to_the_added_object(self):
        for module, _, _ in self.modules:
            self.assertEqual(module.ENTRIES["readback"], "trnm_g44_readback_step")
            body = inspect.getsource(module.linked_consumers)
            for value in ('"readback"', 'readback_archives', 'for role, object_bytes in objects.items():',
                          'role + "_linked_body_byte"', 'role + "_entry_retargeted"', 'role + "_call_retargeted"'):
                self.assertIn(value, body)
            self.assertIn('"mutated_native_images_executed"] = False', body)

    def test_absent_or_other_invocation_archive_is_refused_before_native_readback(self):
        source, component = component_fixture()
        with tempfile.TemporaryDirectory(prefix="scope44-archive-") as temporary:
            output = Path(temporary).resolve()
            target = output / "target"
            target.mkdir()
            with self.assertRaisesRegex(ValueError, "omitted"):
                scope.common_archives(output, target, "direct", source, {}, [], component)
            path = target / "debug/build/trnm-generation-prepare-boundary-control/out/readback-v44/v44-native-build.json"
            path.parent.mkdir(parents=True)
            path.write_text('{"inert_data_not_a_native_receipt":true}\n')
            with self.assertRaisesRegex(ValueError, "different actual Cargo invocations"):
                scope.common_archives(output, target, "direct", source, {}, [{"cargo_output": "/other/out"}], component)

    def test_profile_namespace_and_final_status_are_explicitly_v44(self):
        for module, _, _ in self.modules:
            body = inspect.getsource(module.qualify)
            self.assertIn('.v44\'', body)
            self.assertIn('execution_scope.fresh_component(output, env, before)', body)
            self.assertIn('execution_scope.common_archives(', body)
            self.assertIn('status=execution_scope.PROFILE_SUCCESS', body)
            self.assertIn('execution_scope.capture(after)', body)
            self.assertIn('execution_scope.PROFILE_SUCCESS', inspect.getsource(module.main))


if __name__ == "__main__":
    unittest.main()
