#!/usr/bin/env python3
"""Negative controls for the three-declaration V33 graph and actual metadata."""
from __future__ import annotations
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


graph = load("hia_exact_ci_graph_v33")
inputs = load("hia_exact_ci_inputs_v32")


def documents():
    fixture = os.environ.get("TRNM_V33_GRAPH_TEST_BASELINE")
    if fixture:
        data = json.loads(Path(fixture).read_bytes())
        if data["base_commit"] != graph.BASE_COMMIT:
            raise ValueError("Wrong V33 unit-test reference commit")
        baseline = {name: raw.encode() for name, raw in data["documents"].items()}
    else:
        def original(name):
            return subprocess.check_output(["git", "--no-replace-objects", "show",
                graph.BASE_COMMIT + ":" + name], cwd=ROOT, stderr=subprocess.PIPE, timeout=30)
        baseline = {name: original(name) for name in (graph.WORKSPACE, graph.LOCK)}
        for member in graph.parsed(baseline[graph.WORKSPACE])["workspace"]["members"]:
            name = "trillionnium/" + member + "/Cargo.toml"
            baseline[name] = original(name)
    current = {}
    for name, raw in baseline.items():
        if fixture and not (ROOT / name).exists():
            # Only the explicit local unit fixture may omit unchanged files.
            current[name] = raw
        else:
            current[name] = graph.read_regular(ROOT, name)
    return baseline, current


class V33Documents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline, cls.current = documents()
        cls.observation = graph.validate_documents(cls.baseline, cls.current)

    def altered(self, name, before, after):
        result = dict(self.current)
        self.assertEqual(result[name].count(before), 1)
        result[name] = result[name].replace(before, after, 1)
        return result

    def refused(self, value, baseline=None):
        with self.assertRaises(ValueError):
            graph.validate_documents(self.baseline if baseline is None else baseline, value)

    def test_real_candidate_adds_only_the_three_inactive_features(self):
        self.assertEqual(self.observation["workspace_members"], 29)
        self.assertEqual(self.observation["registry_packages"], 162)
        self.assertEqual(self.observation["producer_lock"], self.observation["baseline_lock"])
        self.assertFalse(self.observation["native_feature_default_enabled"])
        self.assertFalse(self.observation["runtime_equivalence_claimed"])
        self.assertFalse(self.observation["old_input_receipt_relabelled"])

    def test_v32_documents_cannot_be_relabelled_as_v33(self):
        self.refused(self.baseline)

    def test_original_baseline_bytes_cannot_be_substituted(self):
        original = dict(self.baseline)
        original[graph.WORKSPACE] += b"\n"
        self.refused(self.current, original)

    def test_lock_byte_drift_is_refused(self):
        changed = dict(self.current)
        changed[graph.LOCK] += b"\n"
        self.refused(changed)

    def test_added_and_missing_manifest_are_refused(self):
        for name in (graph.LOCK, graph.NODE, graph.BOUNDARY):
            changed = dict(self.current)
            del changed[name]
            self.refused(changed)
        changed = dict(self.current)
        changed["trillionnium/crates/foreign/Cargo.toml"] = b"[package]\nname='foreign'\n"
        self.refused(changed)

    def test_workspace_and_unrelated_source_drift_are_refused(self):
        for name in (graph.WORKSPACE, "trillionnium/crates/trnm-oracle/Cargo.toml"):
            changed = dict(self.current)
            changed[name] += b"\n# foreign change\n"
            self.refused(changed)

    def test_all_three_default_activations_are_refused(self):
        for name in graph.FEATURE_DELTAS:
            with self.subTest(name=name):
                self.refused(self.altered(name, b"default = []", b'default = ["native"]'))

    def test_added_feature_targets_cannot_be_weakened_or_redirected(self):
        for name, (feature, _) in graph.FEATURE_DELTAS.items():
            changed = dict(self.current)
            text = changed[name].decode()
            line = next(row for row in text.splitlines() if row.startswith(feature + " = "))
            changed[name] = text.replace(line, feature + ' = ["foreign"]', 1).encode()
            self.refused(changed)

    def test_original_prepare_features_are_preserved(self):
        self.refused(self.altered(graph.M12,
            b'hia-generation-prepare-native = ["dep:trnm-generation-prepare-boundary"]',
            b'hia-generation-prepare-native = ["trnm-generation-prepare-boundary/local-mutation"]'))
        self.refused(self.altered(graph.NODE,
            b'hia-generation-prepare-native = ["trnm-service-settlement/hia-generation-prepare-native"]',
            b'hia-generation-prepare-native = ["trnm-service-settlement/hia-generation-local-mutation-native"]'))

    def test_dependencies_and_original_package_metadata_are_preserved(self):
        self.refused(self.altered(graph.M12, b"optional = true", b"optional = false"))
        self.refused(self.altered(graph.BOUNDARY, b'version = "=0.41.1"', b'version = "=0.42.0"'))
        self.refused(self.altered(graph.BOUNDARY, b"production_activation = false", b"production_activation = true"))

    def test_input_receipt_schemas_remain_separate(self):
        self.assertEqual(inputs.producer_schema(None), inputs.SCHEMA)
        self.assertEqual(inputs.producer_schema({"schema": graph.parent_admission().SCHEMA}), inputs.SCHEMA_V32)
        self.assertEqual(inputs.producer_schema(self.observation), inputs.SCHEMA_V33)
        with self.assertRaises(ValueError):
            inputs.producer_schema({"schema": "unreviewed-producer"})


class V33Metadata(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("TRNM_V33_GRAPH_TEST_BASELINE"):
            raise ValueError("Actual metadata checks require a complete real producer checkout")
        baseline, current = documents()
        cls.graph = graph.validate_documents(baseline, current)
        cls.metadata = json.loads(subprocess.check_output([
            "cargo", "metadata", "--locked", "--offline", "--format-version=1",
            "--manifest-path", str(ROOT / "trillionnium/Cargo.toml")],
            cwd=ROOT / "trillionnium", stderr=subprocess.PIPE, timeout=60))
        cls.cargo_home = os.environ.get("CARGO_HOME", str(Path.home() / ".cargo"))

    def refused(self, metadata):
        with self.assertRaises(ValueError):
            graph.validate_metadata(ROOT, self.graph, metadata, self.cargo_home)

    def test_actual_full_cargo_default_graph(self):
        result = graph.validate_metadata(ROOT, self.graph, self.metadata, self.cargo_home)
        self.assertEqual((result["workspace_members"], result["active_registry_packages"]), (29, 157))
        self.assertEqual(len(result["actual_feature_declarations"]), 3)
        self.assertFalse(result["native_feature_default_enabled"])

    def test_an_extra_resolved_native_feature_is_refused(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        node = next(row for row in changed["resolve"]["nodes"] if row["id"] == package["id"])
        node["features"].append("local-mutation")
        self.refused(changed)

    def test_missing_or_redirected_actual_declaration_is_refused(self):
        for wrong in (None, [], ["native", "foreign"]):
            changed = copy.deepcopy(self.metadata)
            package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
            if wrong is None:
                del package["features"]["local-mutation"]
            else:
                package["features"]["local-mutation"] = wrong
            self.refused(changed)

    def test_unchanged_registry_and_target_fields_remain_bound(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["source"] is not None)
        package["features"]["foreign"] = []
        self.refused(changed)
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        package["targets"][0]["src_path"] += ".foreign"
        self.refused(changed)


if __name__ == "__main__":
    unittest.main()
