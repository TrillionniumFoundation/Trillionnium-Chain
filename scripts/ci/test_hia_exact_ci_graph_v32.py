#!/usr/bin/env python3
"""Negative source/graph/receipt controls for the separate V32 producer domain."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


graph = module("hia_exact_ci_graph_v32")
inputs = module("hia_exact_ci_inputs_v32")


def baseline_documents():
    # A cache is only a unit-test fixture, never a producer admission override.
    # The public admission always reads BASE_COMMIT through actual Git objects.
    cache = os.environ.get("TRNM_V32_GRAPH_TEST_BASELINE")
    if cache:
        value = json.loads(Path(cache).read_text())
        if value["base_commit"] != graph.BASE_COMMIT:
            raise ValueError("Wrong unit-test baseline")
        return {key: raw.encode() for key, raw in value["documents"].items()}
    def original(name):
        return subprocess.check_output(["git", "--no-replace-objects", "show", graph.BASE_COMMIT + ":" + name],
                                       cwd=ROOT, stderr=subprocess.PIPE, timeout=30)
    result = {graph.WORKSPACE: original(graph.WORKSPACE), graph.LOCK: original(graph.LOCK)}
    for member in graph.parsed(result[graph.WORKSPACE])["workspace"]["members"]:
        name = "trillionnium/" + member + "/Cargo.toml"
        result[name] = original(name)
    return result


class ExactV32Graph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline = baseline_documents()
        # Local development may retain only changed candidate files. Complete
        # CI sources read every real file; unchanged fixtures come from genuine
        # a78 objects, not an inverted/projected current implementation.
        cls.current = {name: (ROOT / name).read_bytes() if (ROOT / name).is_file() else raw
                       for name, raw in cls.baseline.items()}
        cls.current[graph.BOUNDARY] = (ROOT / graph.BOUNDARY).read_bytes()
        cls.observation = graph.validate_documents(cls.baseline, cls.current)
        fixture = os.environ.get("TRNM_V32_GRAPH_TEST_METADATA")
        if fixture:
            raw = Path(fixture).read_bytes()
            if hashlib.sha256(raw).hexdigest() != "ab540b751702c541fff0071286285d79d0092bdabb361e47e97b0055b371b9de":
                raise ValueError("Wrong real Cargo metadata fixture")
            metadata = json.loads(raw)
            # This is the retained actual Cargo 1.95 result. Rebase only its
            # machine-specific workspace paths; keep the complete dependency,
            # target, feature and resolve graph from the actual producer.
            old_root = str(Path(metadata["workspace_root"]).parent)
            cls.actual_metadata = json.loads(json.dumps(metadata).replace(old_root, str(ROOT)))
            cls.cargo_home = "/home/qq/trnm-hia-d38b74a091db/cargo-home"
        else:
            cls.actual_metadata = json.loads(subprocess.check_output([
                "cargo", "metadata", "--locked", "--offline", "--format-version=1",
                "--manifest-path", str(ROOT / "trillionnium/Cargo.toml")],
                cwd=ROOT / "trillionnium", stderr=subprocess.PIPE, timeout=60))
            cls.cargo_home = os.environ.get("CARGO_HOME", str(Path.home() / ".cargo"))

    def changed(self, name, before, after):
        value = dict(self.current)
        self.assertIn(before, value[name])
        value[name] = value[name].replace(before, after, 1)
        self.assertNotEqual(value[name], self.current[name])
        return value

    def refused(self, current):
        with self.assertRaises(ValueError):
            graph.validate_documents(self.baseline, current)

    def test_real_candidate_keeps_the_entire_original_registry_graph(self):
        seen = self.observation
        self.assertEqual(seen["baseline_lock"]["sha256"], graph.BASE_LOCK)
        self.assertEqual((seen["baseline_workspace_members"], seen["workspace_members"]), (28, 29))
        self.assertEqual(seen["registry_packages"], 162)
        self.assertTrue(seen["original_registry_graph_unchanged"])
        self.assertFalse(seen["native_feature_default_enabled"])
        self.assertFalse(seen["old_v1_receipt_relabelled"])
        self.assertFalse(seen["runtime_equivalence_claimed"])

    def test_removed_original_member_and_arbitrary_extra_member_are_refused(self):
        self.refused(self.changed(graph.WORKSPACE, b'  "crates/trnm-oracle",\n', b""))
        self.refused(self.changed(graph.WORKSPACE, b"members = [", b'members = ["crates/injected",'))
        self.refused(self.changed(graph.WORKSPACE, b"resolver = \"2\"", b"resolver = \"3\""))

    def test_default_native_activation_is_refused_at_all_three_manifests(self):
        for name in (graph.M12, graph.NODE, graph.BOUNDARY):
            with self.subTest(name=name):
                self.refused(self.changed(name, b"default = []", b'default = ["native"]'))

    def test_unreviewed_dependency_and_cross_feature_changes_are_refused(self):
        self.refused(self.changed(graph.M12, b"optional = true", b"optional = false"))
        self.refused(self.changed(graph.M12, b'features = ["native"]', b'features = []'))
        self.refused(self.changed(graph.NODE, b'trnm-service-settlement/hia-generation-prepare-native', b'trnm-service-settlement/injected'))
        self.refused(self.changed(graph.BOUNDARY, b'version = "=0.41.1"', b'version = "=0.42.0"'))
        self.refused(self.changed(graph.M12, b'features = ["hooks"]', b'features = ["load_extension"]'))

    def test_unrelated_manifest_bytes_are_bound(self):
        name = "trillionnium/crates/trnm-oracle/Cargo.toml"
        value = dict(self.current)
        value[name] += b"\n# unrelated modification\n"
        self.refused(value)

    def test_original_registry_checksum_version_and_edges_cannot_drift(self):
        lock = graph.parsed(self.current[graph.LOCK])
        original = next(row for row in lock["package"] if "source" in row)
        checksum = original["checksum"].encode()
        self.refused(self.changed(graph.LOCK, checksum, b"0" * 64))
        target = ('name = "' + original["name"] + '"\nversion = "' + original["version"] + '"').encode()
        self.refused(self.changed(graph.LOCK, target, target.replace(original["version"].encode(), b"999.0.0")))
        self.refused(self.changed(graph.LOCK, b' "fallible-streaming-iterator",', b' "injected-registry-edge",'))

    def test_duplicate_and_extra_locked_packages_are_refused(self):
        extra = b'\n[[package]]\nname = "injected"\nversion = "0.1.0"\n'
        value = dict(self.current)
        value[graph.LOCK] += extra
        self.refused(value)
        value[graph.LOCK] = self.current[graph.LOCK] + (
            '\n[[package]]\nname = "' + graph.PACKAGE + '"\nversion = "0.1.0"\n').encode()
        self.refused(value)

    def test_original_lock_cannot_be_relabelled_as_the_v32_extension(self):
        value = dict(self.current)
        value[graph.LOCK] = self.baseline[graph.LOCK]
        self.refused(value)

    def metadata(self):
        return copy.deepcopy(self.actual_metadata)

    def validate_metadata(self, value, cargo_home=None):
        return graph.validate_metadata(ROOT, self.observation, value, cargo_home or self.cargo_home)

    def test_metadata_binds_actual_package_paths_and_default_selection(self):
        original = self.metadata()
        seen = self.validate_metadata(original)
        self.assertEqual((seen["packages"], seen["workspace_members"], seen["active_registry_packages"]),
                         (186, 29, 157))
        for mode in ("root", "path", "count", "source", "default", "default_member"):
            value = copy.deepcopy(original)
            local = next(x for x in value["packages"] if x["source"] is None)
            if mode == "root":
                value["workspace_root"] += "-foreign"
            elif mode == "path":
                local["manifest_path"] += "-foreign"
            elif mode == "count":
                value["workspace_members"].append(value["workspace_members"][0])
            elif mode == "source":
                local["source"] = "registry+foreign"
            elif mode == "default":
                row = next(x for x in value["packages"] if x["name"] == graph.PACKAGE)
                row["features"]["default"] = ["native"]
            else:
                value["workspace_default_members"].pop()
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.validate_metadata(value)

    def test_registry_source_features_targets_and_resolve_are_bound(self):
        for mode in ("manifest", "feature", "edition", "target_escape", "target_replace", "resolved_feature", "resolved_edge"):
            value = self.metadata()
            package = next(x for x in value["packages"] if x["source"] is not None)
            node = next(x for x in value["resolve"]["nodes"] if x["id"] == package["id"])
            if mode == "manifest":
                package["manifest_path"] += "-foreign"
            elif mode == "feature":
                package["features"]["unreviewed"] = []
            elif mode == "edition":
                package["edition"] = "2099"
            elif mode == "target_escape":
                package["targets"][0]["src_path"] = "/outside/registry/source.rs"
            elif mode == "target_replace":
                package["targets"][0]["src_path"] = str(Path(package["manifest_path"]).parent / "unreviewed.rs")
            elif mode == "resolved_feature":
                node["features"].append("unreviewed")
            else:
                node = next(x for x in value["resolve"]["nodes"] if x["id"].startswith("registry+") and x["dependencies"])
                removed = node["dependencies"].pop()
                node["deps"] = [row for row in node["deps"] if row["pkg"] != removed]
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.validate_metadata(value)

    def test_metadata_duplicates_consumer_delta_and_real_cargo_home_are_bound(self):
        for mode in ("package_duplicate", "node_duplicate", "consumer_feature", "boundary_target", "cargo_home"):
            value = self.metadata()
            if mode == "package_duplicate":
                value["packages"].append(copy.deepcopy(value["packages"][0]))
            elif mode == "node_duplicate":
                value["resolve"]["nodes"].append(copy.deepcopy(value["resolve"]["nodes"][0]))
            elif mode == "consumer_feature":
                row = next(x for x in value["packages"] if x["name"] == "trnm-pon-node")
                row["features"][graph.FEATURE].append("unreviewed")
            elif mode == "boundary_target":
                row = next(x for x in value["packages"] if x["name"] == graph.PACKAGE)
                row["targets"][0]["src_path"] += ".unreviewed"
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.validate_metadata(value, "/foreign/cargo-home" if mode == "cargo_home" else None)

    def test_input_receipts_cannot_cross_the_v1_and_v2_domains(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inputs.json"
            for actual, schema, members, receipt_graph in (
                (self.observation, inputs.SCHEMA, 28, None),
                (None, inputs.SCHEMA_V32, 29, self.observation),
                (self.observation, inputs.SCHEMA_V32, 29, None),
                (self.observation, inputs.SCHEMA_V32, 28, self.observation),
            ):
                path.write_text(json.dumps({"schema": schema, "status": "PASS", "producer_graph": receipt_graph,
                    "workspace_members": members, "expected_head": "a" * 40, "root": str(ROOT),
                    "source_unchanged": True, "rust_commit": inputs.RUST}))
                with self.subTest(schema=schema, members=members), patch.object(inputs, "producer_graph", return_value=(actual, None)), \
                        self.assertRaises(ValueError):
                    inputs.load_inputs(path, ROOT, "a" * 40)


if __name__ == "__main__":
    unittest.main()
