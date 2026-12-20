#!/usr/bin/env python3
"""Source and refusal controls for explicit current native-profile admission.

These controls execute no Cargo command or native artifact. Full current native
qualification requires every separately recorded current profile workflow job.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

CI = Path(__file__).resolve().parent
ROOT = CI.parents[1]
sys.path.insert(0, str(CI))
sys.path.insert(0, str(ROOT))
import hia_current_profile_v42 as current


def data():
    return {"schema": current.INPUT_SCHEMA, "workspace_members": 29,
        "producer_graph": {"schema": current.GRAPH_SCHEMA, "workspace_members": 29,
                           "registry_packages": 162, "fixture_only_not_actual_metadata": True}}


def definitions(raw):
    return {node.name: node for node in ast.parse(raw).body if isinstance(node, ast.FunctionDef)}


def dump(node):
    return ast.dump(node, include_attributes=False)


class CurrentPairControls(unittest.TestCase):
    def test_exact_new_namespace_data_pair(self):
        value = data()
        self.assertIs(current.admit_pair(value), value)

    def test_all_retained_input_namespaces_refused(self):
        for version in range(1, 9):
            value = data()
            value["schema"] = "trnm.hia-public-exact-ci-inputs.v" + str(version)
            with self.subTest(version=version), self.assertRaises(ValueError):
                current.admit_pair(value)

    def test_retained_graph_cannot_take_new_receipt(self):
        for name in ("prepare.v32", "local-mutation.v33", "checked-bulk-fold.v37",
                     "verify.v39", "dispatch.v40", "payment.v41"):
            value = data()
            value["producer_graph"]["schema"] = "trnm.generation-" + name
            with self.subTest(name=name), self.assertRaises(ValueError):
                current.admit_pair(value)

    def test_wrong_top_level_roster_types_refused(self):
        for value in (28, 30, True, "29", None, 29.0):
            observed = data()
            observed["workspace_members"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                current.admit_pair(observed)

    def test_wrong_nested_roster_types_refused(self):
        for key, values in (("workspace_members", (28, 30, True, "29", None, 29.0)),
                            ("registry_packages", (157, 161, 163, True, "162", None, 162.0))):
            for value in values:
                observed = data()
                observed["producer_graph"][key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    current.admit_pair(observed)

    def test_missing_or_wrong_graph_shape_refused(self):
        for value in (None, [], "current", True):
            observed = data()
            observed["producer_graph"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                current.admit_pair(observed)
        for key in ("schema", "workspace_members", "producer_graph"):
            observed = data()
            del observed[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                current.admit_pair(observed)

    def test_production_loader_calls_actual_reader_before_pair_admission(self):
        node = definitions((CI / "hia_current_profile_v42.py").read_bytes())["load_inputs"]
        calls = [item for item in ast.walk(node) if isinstance(item, ast.Call)]
        read = [item for item in calls if isinstance(item.func, ast.Attribute)
                and isinstance(item.func.value, ast.Name) and item.func.value.id == "reader"
                and item.func.attr == "load_inputs"]
        admit = [item for item in calls if isinstance(item.func, ast.Name)
                 and item.func.id == "admit_pair"]
        self.assertEqual(len(read), 1)
        self.assertEqual(len(admit), 1)
        self.assertLess(read[0].lineno, admit[0].lineno)
        self.assertEqual([ast.unparse(a) for a in read[0].args], ["receipt", "root", "expected_head"])
        self.assertNotIn("monkey", ast.get_docstring(node) or "")
        for statement in ast.walk(node):
            if isinstance(statement, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
                targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
                self.assertFalse(any(isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name)
                                     and t.value.id in ("prepared", "graph") for t in targets))


class CompleteAdapterRelations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((ROOT / current.CATALOG).read_bytes())
        cls.relations = json.loads((ROOT / current.RELATIONS).read_bytes())["profiles"]

    def test_every_native_obligation_has_a_complete_current_adapter(self):
        expected = {name for name, spec in self.catalog["profiles"].items() if "retained_driver" in spec}
        self.assertEqual(set(self.relations), expected)

    def test_every_actual_driver_has_only_reviewed_source_admission_changes(self):
        for name, relation in self.relations.items():
            with self.subTest(profile=name):
                self.assertEqual(current.source_relation(name, ROOT), relation)
                ast.parse((ROOT / relation["current_driver"]).read_bytes())

    def test_all_twenty_five_adapters_keep_the_complete_previous_cargo_source(self):
        migration = current.cargo_v49_migration(ROOT)
        self.assertEqual(set(migration["profiles"]), set(self.relations))
        self.assertEqual(len(migration["profiles"]), 25)
        for name, relation in self.relations.items():
            before = current.prior_cargo_source_relation("profiles", name, relation, ROOT)
            recorded = migration["profiles"][name]
            self.assertEqual(before["current_identity"], recorded["base_current_identity"])
            for field, value in (("base_edit_count", 0), ("base_edit_count", True),
                                 ("base_current_driver", "another/reader.py"),
                                 ("base_current_identity", {"bytes": 1, "sha256": "0" * 64}),
                                 ("migration_scope", "historical.json")):
                changed = copy.deepcopy(relation)
                changed["v49_cargo_extension"][field] = value
                with self.subTest(profile=name, field=field), self.assertRaises(ValueError):
                    current.cargo_v49_base("profiles", name,
                        (ROOT / relation["retained_driver"]).read_bytes(), changed, ROOT)

    def test_native_run_commands_arguments_and_deadlines_are_preserved(self):
        for name, relation in self.relations.items():
            def commands(path):
                tree = ast.parse((ROOT / path).read_bytes())
                for node in ast.walk(tree):
                    if isinstance(node, ast.Constant) and node.value in ("test_hia_original_observer_inputs_current_v42.py", "test_hia_original_observer_inputs_current_v49.py"):
                        node.value = "test_hia_original_observer_inputs_v33.py"
                    if (name == "worker-current-v42" and isinstance(node, ast.Constant)
                            and node.value in ("hia.platform.worker_ingress_current_graph_v12.qualify", "hia.platform.worker_ingress_current_graph_v49.qualify")):
                        node.value = "hia.platform.worker_ingress_graph_v10.qualify"
                    if (name == "worker-current-v12" and isinstance(node, ast.Constant)
                            and node.value in ("hia.platform.worker_ingress_current_graph_v12.qualify", "hia.platform.worker_ingress_current_graph_v49.qualify")):
                        node.value = "hia.platform.worker_ingress_graph_v11.qualify"
                return [dump(node) for node in ast.walk(tree) if isinstance(node, ast.Call)
                        and ((isinstance(node.func, ast.Attribute)
                              and isinstance(node.func.value, ast.Name)
                              and node.func.value.id == "inputs" and node.func.attr == "run")
                             or (isinstance(node.func, ast.Name) and node.func.id == "stage"))]
            with self.subTest(profile=name):
                self.assertEqual(commands(relation["retained_driver"]), commands(relation["current_driver"]))

    def test_worker_uses_the_new_internal_graph_and_requires_its_closed_metadata_interval(self):
        profile = self.catalog["profiles"]["worker-current-v42"]
        source = (ROOT / profile["current_driver"]).read_text()
        self.assertIn('"hia.platform.worker_ingress_current_graph_v49.qualify"', source)
        self.assertNotIn('"hia.platform.worker_ingress_graph_v10.qualify"', source)
        self.assertIn('observed["comparison"]["current_v49_metadata_intervals_verified"] is True', source)
        self.assertIn('phase["current_v49_metadata"]["through_end_verified"] is True', source)
        from hia.platform.worker_ingress_current_graph_v49 import contract as worker
        self.assertTrue(set(worker.OWN_FILES) <= set(profile["extra_source_files"]))
        self.assertTrue(set(worker.RETAINED_CONTEXT_FILES) <= set(profile["extra_source_files"]))
        self.assertIn("scripts/ci/test_hia_worker_current_graph_v42.py", profile["extra_source_files"])
        relation = self.relations["worker-current-v42"]
        self.assertEqual(current.worker_v12_base((ROOT / relation["retained_driver"]).read_bytes(), relation),
                         (ROOT / current.WORKER_V12_BASE_DRIVER).read_bytes())

    def test_native_readers_and_comparison_functions_are_unchanged(self):
        for name, relation in self.relations.items():
            left = definitions((ROOT / relation["retained_driver"]).read_bytes())
            right = definitions((ROOT / relation["current_driver"]).read_bytes())
            self.assertEqual(set(left), set(right), name)
            extensions = {
                "generation-checked-bulk-consumer-v37": {"declared_tests", "linked_consumers", "library_suite"},
                "generation-verify-consumer-v39": {"declared_tests", "linked_consumers", "verify_entry_profile", "library_suite"},
            }
            if name in extensions:
                retained = (ROOT / relation["retained_driver"]).read_bytes()
                base = definitions(current.execution_base(name, retained, relation))
                self.assertEqual(set(base), set(right))
                changed = {function for function in base if dump(base[function]) != dump(right[function])}
                self.assertEqual(changed, extensions[name] | {"qualify", "main"})
                # Recheck every prior native reader against its genuine retained
                # implementation. The added G44/G45 paths have their own exact
                # source relation, required census and machine-readback controls.
                right = base
            for function in left:
                if name == "generation-witness-owned-transport-current-v3" and function == "require_current_profile":
                    admitted = copy.deepcopy(left[function])
                    changed = 0
                    for node in ast.walk(admitted):
                        if (isinstance(node, ast.Constant) and node.value ==
                                "Current Witness V2 requires its exact V7/V41 source authority"):
                            node.value = "Current Witness V3 requires its exact V9/V49 source authority"
                            changed += 1
                    self.assertEqual(changed, 1)
                    self.assertEqual(dump(admitted), dump(right[function]))
                    continue
                if name == "worker-current-v12" and function == "load_inputs":
                    expected = ast.parse("def load_inputs(path, expected_head):\n"
                        "    prepared, env = current_profile.load_inputs('worker-current-v12', path, ROOT, expected_head)\n"
                        "    c.require_current_inputs(prepared)\n"
                        "    return prepared, env\n").body[0]
                    self.assertEqual(dump(expected), dump(right[function]))
                    continue
                if function not in ("qualify", "load_current_inputs", "exact_ci_qualification") and not (
                        name == "release-unsigned-current-v6" and function == "main"):
                    with self.subTest(profile=name, function=function):
                        self.assertEqual(dump(left[function]), dump(right[function]))

    def test_v44_cannot_redefine_or_skip_the_prior_current_adapter(self):
        for name in current.V44_BASE_DRIVERS:
            relation = self.relations[name]
            retained = (ROOT / relation["retained_driver"]).read_bytes()
            current.execution_base(name, retained, relation)
            for key, values in (("base_current_identity", ({"bytes": 1, "sha256": "0" * 64}, None)),
                                ("base_edit_count", (True, 0, "1", 1.0, len(relation["edits"]))),
                                ("source_scope", ("historical", None))):
                for value in values:
                    changed = copy.deepcopy(relation)
                    changed["v44_execution_extension"][key] = value
                    with self.subTest(name=name, key=key, value=value), self.assertRaises(ValueError):
                        current.execution_base(name, retained, changed)

    def test_worker_v12_cannot_redefine_or_skip_the_prior_current_adapter(self):
        relation = self.relations["worker-current-v42"]
        retained = (ROOT / relation["retained_driver"]).read_bytes()
        for key, values in (("base_current_driver", (None, "unreviewed.py")),
                            ("base_current_identity", ({"bytes": 1, "sha256": "0" * 64}, None)),
                            ("base_edit_count", (True, 0, "8", 8.0, len(relation["edits"]))),
                            ("component", (None, "hia/platform/worker_ingress_graph_v11/contract.py"))):
            for value in values:
                changed = copy.deepcopy(relation)
                changed["worker_v12_extension"][key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    current.worker_v12_base(retained, changed)

    def test_current_output_namespace_is_distinct_from_all_retained_reports(self):
        schemas = [row["current_schema"] for row in self.relations.values()]
        self.assertEqual(len(schemas), len(set(schemas)))
        for name, relation in self.relations.items():
            original = (ROOT / relation["retained_driver"]).read_text()
            current_source = (ROOT / relation["current_driver"]).read_text()
            self.assertNotIn(relation["current_schema"], original, name)
            self.assertIn(relation["current_schema"], current_source, name)

    def test_v45_preserves_the_complete_v44_adapter_and_refuses_scope_relabelling(self):
        for name, expected in current.V45_BASE_DRIVERS.items():
            relation = self.relations[name]
            retained = (ROOT / relation["retained_driver"]).read_bytes()
            self.assertEqual(current.execution_v45_base(name, retained, relation),
                             (ROOT / expected["base_current_driver"]).read_bytes())
            self.assertEqual(relation["v45_execution_extension"]["source_scope"],
                             "scripts/ci/hia_current_execution_scope_v45.json")
            for key, value in (("base_current_driver", "another/source.py"),
                               ("base_current_identity", {"bytes": 1, "sha256": "0" * 64}),
                               ("base_edit_count", 0), ("base_edit_count", True),
                               ("base_edit_count", float(expected["base_edit_count"])),
                               ("source_scope", "scripts/ci/hia_current_execution_scope_v44.json")):
                changed = copy.deepcopy(relation)
                changed["v45_execution_extension"][key] = value
                with self.subTest(name=name, key=key, value=value), self.assertRaises(ValueError):
                    current.execution_v45_base(name, retained, changed)
            for value in (None, {}, "true", 1):
                with self.assertRaises(ValueError):
                    current.execution_v45_base(name, retained, {**relation, "v45_execution_extension": value})


    def test_v48_preserves_the_entire_v45_adapter_relation_and_refuses_relabelling(self):
        historical_relations = json.loads((ROOT / current.ROUTING_HISTORY_FILES[
            next(i for i, path in enumerate(current.ROUTING_HISTORY_FILES)
                 if path.endswith("/hia_current_profile_adapters_v42.json"))]).read_bytes())
        for name, expected in current.V48_BASE_DRIVERS.items():
            relation = self.relations[name]
            retained = (ROOT / relation["retained_driver"]).read_bytes()
            self.assertEqual(current.execution_v48_base(name, retained, relation),
                             (ROOT / expected["base_current_driver"]).read_bytes())
            prior = historical_relations["profiles"][name]
            self.assertEqual(relation["edits"][:expected["base_edit_count"]], prior["edits"])
            for key in ("v44_execution_extension", "v45_execution_extension", "retained_identity", "retained_driver"):
                self.assertEqual(relation[key], prior[key])
            self.assertEqual(self.catalog["profiles"][name]["execution_scope"],
                             "scripts/ci/hia_current_execution_scope_v49.json")
            for key, value in (("base_current_driver", "another/source.py"),
                               ("base_current_identity", {"bytes": 1, "sha256": "0" * 64}),
                               ("base_edit_count", 0), ("base_edit_count", True),
                               ("base_edit_count", float(expected["base_edit_count"])),
                               ("source_scope", "scripts/ci/hia_current_execution_scope_v45.json")):
                changed = copy.deepcopy(relation)
                changed["v48_execution_extension"][key] = value
                with self.subTest(name=name, key=key, value=value), self.assertRaises(ValueError):
                    current.execution_v48_base(name, retained, changed)
            for value in (None, {}, "true", 1):
                with self.assertRaises(ValueError):
                    current.execution_v48_base(name, retained, {**relation, "v48_execution_extension": value})

    def test_v48_keeps_every_unextended_profile_and_the_original_control_prefix(self):
        archive = next(path for path in current.ROUTING_HISTORY_FILES
                       if path.endswith("/hia_current_profile_adapters_v42.json"))
        historical = json.loads((ROOT / archive).read_bytes())
        for name, prior in historical["profiles"].items():
            if name not in current.V48_BASE_DRIVERS:
                self.assertEqual(current.prior_cargo_source_relation("profiles", name, self.relations[name]), prior, name)
        controls = json.loads((ROOT / current.RELATIONS).read_bytes())["controls"]
        migrated = current.cargo_v49_migration()["controls"]
        for name, prior in historical["controls"].items():
            selected = next(key for key, record in migrated.items() if record["previous_key"] == name)
            self.assertEqual(controls[selected]["edits"][:len(prior["edits"])], prior["edits"], name)
            self.assertEqual(controls[selected]["retained_identity"], prior["retained_identity"])
            current.cargo_v49_base("controls", selected,
                (ROOT / controls[selected]["retained_driver"]).read_bytes(), controls[selected])

    def test_provider_native_registry_adds_g47_without_changing_default(self):
        import importlib
        for name in current.V48_BASE_DRIVERS:
            module = importlib.import_module(Path(self.relations[name]["current_driver"]).stem)
            observed = module.declared_tests("provider")
            self.assertEqual(set(observed), {"default", "native"})
            self.assertEqual(observed["default"], module.shared.declared_tests("provider"))
            common = module.execution_scope.common_tests("boundary")
            self.assertEqual(observed["native"], sorted(observed["default"] + common))
            self.assertFalse(set(observed["default"]) & set(common))
            self.assertIn("native::recovery_digests_v47::tests::v47_prepared_scratch_survives_later_constructor_refusal",
                          observed["native"])

    def test_v48_verify_symbols_require_both_g47_entries_and_only_provider_allows_gc(self):
        import run_current_profile_v48_generation_verify_consumer_v39 as adapter
        full = {entry: "T" for entry in adapter.ENTRIES.values()}
        digests = {adapter.ENTRIES[role]: "T" for role in adapter.execution_scope.DIGEST_COMPONENTS}
        for kind in ("m12", "node", "provider"):
            adapter.verify_entry_profile(full, "verify", kind)
            adapter.verify_entry_profile({}, None, kind)
            for entry in digests:
                changed = dict(full)
                del changed[entry]
                with self.subTest(kind=kind, entry=entry), self.assertRaises(ValueError):
                    adapter.verify_entry_profile(changed, "verify", kind)
            for wrong in ({**full, "trnm_g99_unselected": "T"}, {**full, next(iter(digests)): "t"}, full):
                with self.assertRaises(ValueError):
                    adapter.verify_entry_profile(wrong, None if wrong is full else "verify", kind)
        adapter.verify_entry_profile(digests, "verify", "provider")
        for kind in ("m12", "node"):
            with self.assertRaises(ValueError):
                adapter.verify_entry_profile(digests, "verify", kind)


    def test_v49_preserves_the_entire_v48_adapter_relation_and_refuses_relabelling(self):
        archive = next(path for path in current.V49_ROUTING_HISTORY_FILES
                       if path.endswith("/hia_current_profile_adapters_v42.json"))
        historical = json.loads((ROOT / archive).read_bytes())
        for name, expected in current.V49_BASE_DRIVERS.items():
            relation = self.relations[name]
            retained = (ROOT / relation["retained_driver"]).read_bytes()
            self.assertEqual(current.execution_v49_base(name, retained, relation),
                             (ROOT / expected["base_current_driver"]).read_bytes())
            prior = historical["profiles"][name]
            self.assertEqual(relation["edits"][:expected["base_edit_count"]], prior["edits"])
            for key in ("v44_execution_extension", "v45_execution_extension",
                        "v48_execution_extension", "retained_identity", "retained_driver"):
                self.assertEqual(relation[key], prior[key])
            self.assertEqual(self.catalog["profiles"][name]["execution_scope"],
                             "scripts/ci/hia_current_execution_scope_v49.json")
            for key, value in (("base_current_driver", "another/source.py"),
                               ("base_current_identity", {"bytes": 1, "sha256": "0" * 64}),
                               ("base_edit_count", 0), ("base_edit_count", True),
                               ("base_edit_count", float(expected["base_edit_count"])),
                               ("source_scope", "scripts/ci/hia_current_execution_scope_v48.json")):
                changed = copy.deepcopy(relation)
                changed["v49_execution_extension"][key] = value
                with self.subTest(name=name, key=key, value=value), self.assertRaises(ValueError):
                    current.execution_v49_base(name, retained, changed)
            for value in (None, {}, "true", 1):
                with self.assertRaises(ValueError):
                    current.execution_v49_base(name, retained, {**relation, "v49_execution_extension": value})

    def test_v49_keeps_every_unextended_profile_and_complete_prior_control_prefix(self):
        archive = next(path for path in current.V49_ROUTING_HISTORY_FILES
                       if path.endswith("/hia_current_profile_adapters_v42.json"))
        historical = json.loads((ROOT / archive).read_bytes())
        for name, prior in historical["profiles"].items():
            if name not in current.V49_BASE_DRIVERS:
                self.assertEqual(current.prior_cargo_source_relation("profiles", name, self.relations[name]), prior, name)
        controls = json.loads((ROOT / current.RELATIONS).read_bytes())["controls"]
        migrated = current.cargo_v49_migration()["controls"]
        for name, prior in historical["controls"].items():
            selected = next(key for key, record in migrated.items() if record["previous_key"] == name)
            self.assertEqual(controls[selected]["edits"][:len(prior["edits"])], prior["edits"], name)
            self.assertEqual(controls[selected]["retained_identity"], prior["retained_identity"])
            current.cargo_v49_base("controls", selected,
                (ROOT / controls[selected]["retained_driver"]).read_bytes(), controls[selected])

    def test_v49_verify_symbols_keep_the_complete_v48_profile(self):
        import run_current_profile_v48_generation_verify_consumer_v39 as previous
        import run_current_profile_v49_generation_verify_consumer_v39 as selected
        self.assertEqual(selected.ENTRIES, previous.ENTRIES)
        for module in (previous, selected):
            full = {entry: "T" for entry in module.ENTRIES.values()}
            digests = {module.ENTRIES[role]: "T" for role in module.execution_scope.DIGEST_COMPONENTS}
            for kind in ("m12", "node", "provider"):
                module.verify_entry_profile(full, "verify", kind)
                module.verify_entry_profile({}, None, kind)
                for entry in digests:
                    changed = dict(full)
                    del changed[entry]
                    with self.subTest(module=module.__name__, kind=kind, entry=entry):
                        with self.assertRaises(ValueError):
                            module.verify_entry_profile(changed, "verify", kind)
            module.verify_entry_profile(digests, "verify", "provider")
            for kind in ("m12", "node"):
                with self.assertRaises(ValueError):
                    module.verify_entry_profile(digests, "verify", kind)

    def test_all_native_commands_changed_or_omitted_are_refused(self):
        for name, relation in self.relations.items():
            raw = (ROOT / relation["retained_driver"]).read_bytes()
            changed = raw + b"\n# undeclared native scope drift\n"
            with self.subTest(profile=name), self.assertRaises(ValueError):
                current.transform(changed, relation)

    def test_missing_duplicate_and_truthy_relation_fields_refused(self):
        relation = copy.deepcopy(next(iter(self.relations.values())))
        raw = (ROOT / relation["retained_driver"]).read_bytes()
        for changes in ([], None, "edits", {}):
            changed = copy.deepcopy(relation)
            changed["edits"] = changes
            with self.subTest(edits=changes), self.assertRaises(ValueError):
                current.transform(raw, changed)
        for count in (True, "1", 0, -1, 1.0):
            changed = copy.deepcopy(relation)
            changed["edits"][0]["occurrences"] = count
            with self.subTest(count=count), self.assertRaises(ValueError):
                current.transform(raw, changed)

    def test_wrong_current_identity_refused(self):
        relation = copy.deepcopy(next(iter(self.relations.values())))
        raw = (ROOT / relation["retained_driver"]).read_bytes()
        relation["current_identity"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            current.transform(raw, relation)


if __name__ == "__main__":
    unittest.main()
