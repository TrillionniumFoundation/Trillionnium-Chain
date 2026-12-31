#!/usr/bin/env python3
"""Finite V63 graph/source rejection controls; never native qualification."""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import hia_exact_ci_graph_v63 as graph

ROOT = Path(__file__).resolve().parents[2]


class FiniteOracleTransition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.retained, previous = graph.retained_authority(ROOT)
        cls.graphs = {key: copy.deepcopy(value) for key, value in graph.core._seed_graphs(previous).items()}
        for family in ("workspace", "fuzz"):
            for mode in ("default", "all"):
                key = family + "_" + mode
                cls.graphs["current_" + key] = graph.expected_current_graph(cls.graphs["old_" + key], family, mode)
        cls.documents, _ = graph.docs(ROOT)
        cls.old_documents = copy.deepcopy(cls.documents)
        for path in sorted(graph.CHANGED):
            cls.old_documents[path] = graph.git(ROOT, "show", graph.OLD + ":" + path, raw=True)
        cls.maps = {"old": copy.deepcopy(cls.retained["source_maps"]["current"]),
                    "current": copy.deepcopy(cls.retained["source_maps"]["current"])}
        for path in sorted(graph.CHANGED):
            cls.maps["current"]["documents"][path] = graph.source_identity(cls.documents[path])
        for path in graph.TARGET_CHANGES | graph.TARGET_ADDITIONS:
            cls.maps["current"]["targets"][path] = graph.source_identity(
                graph.read_regular(ROOT / path, 16 << 20))
        # These are explicit source-control fixtures, not publication evidence.
        # Genuine final sources and outputs are separately bound by generation.
        old_extra, current_extra = {}, {}
        for path, policy in graph.EXTRA_POLICY.items():
            old = (None if policy == "added" else
                   cls.retained["source_maps"]["current"]["extra"].get(path,
                       graph.source_identity(("retained unit fixture:" + path).encode())))
            old_extra[path] = old
            current_extra[path] = (old if policy == "unchanged" else
                                  graph.source_identity(("current unit fixture:" + path).encode()))
        cls.maps["old"]["extra"], cls.maps["current"]["extra"] = old_extra, current_extra

    def package(self, graphs, mode="all"):
        return next(p for p in graphs["current_workspace_" + mode]["packages"]
                    if p["id"] == graph.ORACLE_ID)

    def node(self, graphs, mode="all"):
        return next(n for n in graphs["current_workspace_" + mode]["resolve"]["nodes"]
                    if n["id"] == graph.ORACLE_ID)

    def rejected_graph(self, mutate):
        value = copy.deepcopy(self.graphs)
        mutate(value)
        with self.assertRaises((ValueError, KeyError, TypeError)):
            graph.graph_transition(value)

    def test_complete_finite_eight_graph_transition(self):
        change = graph.graph_transition(self.graphs)
        self.assertEqual(set(change), {"workspace_default", "workspace_all", "fuzz_default", "fuzz_all"})
        self.assertEqual(len(graph.target_paths(self.graphs, "old")), 482)
        self.assertEqual(len(graph.target_paths(self.graphs, "current")), 484)
        self.assertEqual(graph.summary(self.graphs["current_workspace_default"])["local_targets"], 481)
        self.assertEqual(graph.summary(self.graphs["current_fuzz_all"])["local_targets"], 417)
        for family in ("workspace", "fuzz"):
            for mode in ("default", "all"):
                key = family + "_" + mode
                self.assertEqual(self.graphs["current_" + key],
                                 graph.expected_current_graph(self.graphs["old_" + key], family, mode))
        self.assertEqual(self.node(self.graphs, "default"),
                         next(n for n in self.graphs["old_workspace_default"]["resolve"]["nodes"]
                              if n["id"] == graph.ORACLE_ID))

    def test_missing_or_extra_graph_is_rejected(self):
        for key in graph.GRAPH_KEYS:
            with self.subTest(key=key):
                self.rejected_graph(lambda value: value.pop(key))
        self.rejected_graph(lambda value: value.update(extra=value["current_workspace_all"]))

    def test_normal_sha2_semantics_cannot_change(self):
        for field, value in (("optional", True), ("req", "^0.11"),
                             ("uses_default_features", False), ("rename", "other")):
            with self.subTest(field=field):
                def mutate(graphs):
                    dependency = next(d for d in self.package(graphs)["dependencies"]
                                      if d["name"] == "sha2" and d["kind"] is None)
                    dependency[field] = value
                self.rejected_graph(mutate)

        for family in ("workspace", "fuzz"):
            for condition in (None, graph.PROTOCOL_SHA2_TARGET):
                def mutate(value, family=family, condition=condition):
                    owner = next(p for p in value["current_" + family + "_all"]["packages"]
                                 if p["id"] == graph.owner_id("trnm-protocol", family))
                    dependency = next(d for d in owner["dependencies"]
                                      if d["name"] == "sha2" and d["kind"] is None and d["target"] == condition)
                    dependency["uses_default_features"] = False
                with self.subTest(family=family, conditional=condition is not None):
                    self.rejected_graph(mutate)

    def test_build_dependency_requires_exact_optional_same_name(self):
        for field, value in (("optional", False), ("rename", "oracle_build_sha2"),
                             ("target", "cfg(unix)"), ("features", ["asm"]), ("req", "*")):
            with self.subTest(field=field):
                def mutate(graphs):
                    dependency = next(d for d in self.package(graphs)["dependencies"]
                                      if d["kind"] == "build")
                    dependency[field] = value
                self.rejected_graph(mutate)

        for family in ("workspace", "fuzz"):
            for field, replacement in (("optional", False), ("req", "^0.10.9"), ("rename", "query_sha2"),
                                       ("target", "cfg(unix)"), ("features", ["asm"])):
                def mutate(value, family=family, field=field, replacement=replacement):
                    owner = next(p for p in value["current_" + family + "_all"]["packages"]
                                 if p["id"] == graph.owner_id("trnm-protocol", family))
                    next(d for d in owner["dependencies"] if d["kind"] == "build")[field] = replacement
                with self.subTest(family=family, field=field):
                    self.rejected_graph(mutate)

    def test_extra_dependency_and_duplicate_owner_are_rejected(self):
        def extra(graphs):
            dependencies = self.package(graphs)["dependencies"]
            dependencies.append(copy.deepcopy(dependencies[0]))
        self.rejected_graph(extra)
        self.rejected_graph(lambda value: value["current_workspace_all"]["packages"].append(
            copy.deepcopy(self.package(value))))

    def test_feature_default_or_other_edge_is_rejected(self):
        for features in ({"default": [graph.FEATURE], graph.FEATURE: ["dep:sha2"]},
                         {graph.FEATURE: ["sha2"]}, {graph.FEATURE: []}):
            with self.subTest(features=features):
                self.rejected_graph(lambda value: self.package(value).update(features=features))

        for feature in graph.ORACLE_FEATURES:
            for replacement in (None, [], ["sha2"], ["unreviewed"]):
                def mutate(value, feature=feature, replacement=replacement):
                    features = self.package(value)["features"]
                    if replacement is None:
                        del features[feature]
                    else:
                        features[feature] = replacement
                with self.subTest(feature=feature, replacement=replacement):
                    self.rejected_graph(mutate)
        for family in ("workspace", "fuzz"):
            for package, features in (("trnm-protocol", {"default": [graph.QUERY_FEATURE], graph.QUERY_FEATURE: ["dep:sha2"]}),
                                      ("trnm-protocol", {graph.QUERY_FEATURE: ["dep:sha2"]}),
                                      ("trnm-protocol", {"default": [], graph.QUERY_FEATURE: []}),
                                      ("trnm-pon-node", {graph.QUERY_FEATURE: ["trnm-oracle/" + graph.QUERY_FEATURE]})):
                def mutate(value, family=family, package=package, features=features):
                    owner = next(p for p in value["current_" + family + "_all"]["packages"]
                                 if p["id"] == graph.owner_id(package, family))
                    if package == "trnm-protocol":
                        owner["features"] = copy.deepcopy(features)
                    else:
                        owner["features"].update(features)
                with self.subTest(family=family, package=package, features=features):
                    self.rejected_graph(mutate)

    def test_default_resolve_cannot_activate_candidate(self):
        self.rejected_graph(lambda value: self.node(value, "default").update(features=[graph.FEATURE]))

        for feature in graph.ORACLE_FEATURES:
            with self.subTest(feature=feature):
                self.rejected_graph(lambda value, feature=feature: self.node(value, "default").update(features=[feature]))
        for family in ("workspace", "fuzz"):
            for mode in ("default", "all"):
                if family == "workspace" and mode == "all":
                    continue
                for package in ("trnm-protocol", "trnm-pon-node"):
                    def mutate(value, family=family, mode=mode, package=package):
                        node = next(n for n in value["current_" + family + "_" + mode]["resolve"]["nodes"]
                                    if n["id"] == graph.owner_id(package, family))
                        node["features"].append(graph.QUERY_FEATURE)
                    with self.subTest(family=family, mode=mode, package=package):
                        self.rejected_graph(mutate)

    def test_all_resolve_requires_build_edge_without_replacing_normal_edge(self):
        for kinds in ([{"kind": None, "target": None}],
                      [{"kind": "build", "target": None}],
                      [{"kind": "build", "target": "cfg(unix)"}, {"kind": None, "target": None}]):
            with self.subTest(kinds=kinds):
                def mutate(graphs):
                    next(d for d in self.node(graphs)["deps"] if d["name"] == "sha2")["dep_kinds"] = kinds
                self.rejected_graph(mutate)

        for replacement in ([], ["default"], [graph.QUERY_FEATURE]):
            def mutate(value, replacement=replacement):
                node = next(n for n in value["current_workspace_all"]["resolve"]["nodes"]
                            if n["id"] == graph.owner_id("trnm-protocol", "workspace"))
                node["features"] = replacement
            with self.subTest(protocol_features=replacement):
                self.rejected_graph(mutate)
        for remove in ("build", "conditional", "unconditional"):
            def mutate(value, remove=remove):
                node = next(n for n in value["current_workspace_all"]["resolve"]["nodes"]
                            if n["id"] == graph.owner_id("trnm-protocol", "workspace"))
                edge = next(d for d in node["deps"] if d["name"] == "sha2")
                edge["dep_kinds"] = [kind for kind in edge["dep_kinds"] if not
                    ((remove == "build" and kind["kind"] == "build") or
                     (remove == "conditional" and kind["target"] == graph.PROTOCOL_SHA2_TARGET) or
                     (remove == "unconditional" and kind == {"kind": None, "target": None}))]
            with self.subTest(protocol_edge=remove):
                self.rejected_graph(mutate)

    def test_non_oracle_package_node_and_fuzz_changes_are_rejected(self):
        self.rejected_graph(lambda value: value["current_workspace_default"]["packages"][0].update(
            version="99.0.0"))
        self.rejected_graph(lambda value: value["current_workspace_all"]["resolve"]["nodes"][0].update(
            features=["unreviewed"]))
        self.rejected_graph(lambda value: value["current_fuzz_all"]["resolve"]["nodes"][0].update(
            features=["unreviewed"]))

    def test_build_target_path_kind_and_flags_are_exact(self):
        for field, value in (("src_path", "@workspace/crates/trnm-oracle/other.rs"),
                             ("kind", ["bin"]), ("test", True), ("doc", True)):
            with self.subTest(field=field):
                def mutate(graphs):
                    next(t for t in self.package(graphs)["targets"]
                         if t["name"] == "build-script-build")[field] = value
                self.rejected_graph(mutate)

        for family in ("workspace", "fuzz"):
            for field, replacement in (("src_path", "@repository/other/build.rs"), ("kind", ["bin"]),
                                       ("test", True), ("doc", True), ("edition", "2024")):
                def mutate(value, family=family, field=field, replacement=replacement):
                    owner = next(p for p in value["current_" + family + "_all"]["packages"]
                                 if p["id"] == graph.owner_id("trnm-protocol", family))
                    next(t for t in owner["targets"] if t["kind"] == ["custom-build"])[field] = replacement
                with self.subTest(family=family, field=field):
                    self.rejected_graph(mutate)

    def test_exact_manifest_transition_keeps_runtime_dependency(self):
        transition = graph.manifest_transition(self.old_documents, self.documents)
        self.assertEqual(set(transition), set(graph.CHANGED))
        row = transition[graph.ORACLE + "Cargo.toml"]
        self.assertFalse(row["default_route_changed"])
        self.assertFalse(row["normal_dependency_declarations_changed"])

        for path in graph.CHANGED:
            self.assertFalse(transition[path]["default_route_changed"])
            self.assertFalse(transition[path]["normal_dependency_declarations_changed"])
        self.assertTrue(transition[graph.PROTOCOL + "Cargo.toml"]["empty_default_declaration_added"])
        self.assertEqual(transition[graph.NODE_PACKAGE + "Cargo.toml"]["added_features"],
                         {graph.QUERY_FEATURE: ["trnm-protocol/" + graph.QUERY_FEATURE]})

    def test_manifest_extra_default_rename_or_runtime_change_is_rejected(self):
        name = graph.ORACLE + "Cargo.toml"
        for before, after in (
            (b'oracle-id-candidate = ["dep:sha2"]', b'oracle-id-candidate = ["dep:sha2"]\ndefault = ["oracle-id-candidate"]'),
            (b'sha2 = { version = "0.10", optional = true }', b'other = { package = "sha2", version = "0.10", optional = true }'),
            (b'sha2 = "0.10"', b'sha2 = "0.11"'),
            (b'build = "build.rs"', b'build = "other.rs"'),
            (b'optional = true', b'optional = false'),
        ):
            with self.subTest(after=after):
                value = dict(self.documents)
                self.assertEqual(value[name].count(before), 1)
                value[name] = value[name].replace(before, after, 1)
                with self.assertRaises(ValueError):
                    graph.manifest_transition(self.old_documents, value)

        mutations = []
        for feature in graph.ORACLE_FEATURES:
            literal = (feature + ' = ["dep:sha2"]').encode()
            mutations.append((graph.ORACLE + "Cargo.toml", literal, (feature + ' = []').encode()))
        mutations.extend((
            (graph.PROTOCOL + "Cargo.toml", b'default = []', b'default = ["hia-confirmation-query-native"]'),
            (graph.PROTOCOL + "Cargo.toml", b'version = "=0.10.9"', b'version = "0.10.9"'),
            (graph.PROTOCOL + "Cargo.toml", b'hia-confirmation-query-native = ["dep:sha2"]',
             b'hia-confirmation-query-native = ["sha2"]'),
            (graph.NODE_PACKAGE + "Cargo.toml", b'hia-confirmation-query-native = ["trnm-protocol/hia-confirmation-query-native"]',
             b'hia-confirmation-query-native = []'),
        ))
        for path, before, after in mutations:
            current = dict(self.documents)
            self.assertEqual(current[path].count(before), 1)
            current[path] = current[path].replace(before, after, 1)
            with self.subTest(path=path, replacement=after), self.assertRaises(ValueError):
                graph.manifest_transition(self.old_documents, current)

    def test_manifest_roster_lock_and_unrelated_manifest_cannot_change(self):
        values = []
        missing = dict(self.documents); missing.pop(graph.FUZZ_MANIFEST); values.append(missing)
        extra = dict(self.documents); extra["unreviewed/Cargo.toml"] = b""; values.append(extra)
        for name in (graph.LOCK, graph.FUZZ_LOCK, graph.WORKSPACE):
            value = dict(self.documents); value[name] += b"\n"; values.append(value)
        for value in values:
            with self.subTest(paths=list(set(value) ^ set(self.documents))):
                with self.assertRaises(ValueError):
                    graph.manifest_transition(self.old_documents, value)

    def test_old_baseline_cannot_be_relabelled(self):
        binding = graph.baseline_binding(self.graphs, self.maps, self.retained,
                                         graph.retained_authority(ROOT)[1])
        self.assertEqual(binding["commit"], graph.OLD)
        self.assertFalse(binding["historical_v62_qualifies_current"])
        value = copy.deepcopy(self.graphs)
        value["old_workspace_default"]["packages"][0]["version"] = "99.0.0"
        with self.assertRaises(ValueError):
            graph.baseline_binding(value, self.maps, self.retained,
                                   graph.retained_authority(ROOT)[1])

    def test_target_source_transition_is_exact(self):
        self.assertEqual(set(graph.target_transition(self.maps)),
                         graph.TARGET_CHANGES | graph.TARGET_ADDITIONS)
        for mutation in ("missing", "extra", "existing"):
            value = copy.deepcopy(self.maps)
            if mutation == "missing":
                value["current"]["targets"].pop(graph.ORACLE + "build.rs")
            elif mutation == "extra":
                value["current"]["targets"]["trillionnium/unreviewed.rs"] = graph.source_identity(b"extra")
            else:
                path = next(p for p in value["old"]["targets"] if p not in graph.TARGET_CHANGES)
                value["current"]["targets"][path] = graph.source_identity(b"unexpected")
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                graph.target_transition(value)

    def test_complete_oracle_producer_and_outputs_are_explicitly_bound(self):
        self.assertEqual(len(graph.ORACLE_INPUTS), len(set(graph.ORACLE_INPUTS)))
        self.assertEqual(len(graph.ORACLE_INPUTS), 31)
        names = set(graph.EXTRA_POLICY) | graph.ORACLE_DOCUMENT_TARGET_INPUTS
        self.assertTrue(set(graph.ORACLE_INPUTS) | set(graph.ORACLE_OUTPUTS) <= names)
        for path in graph.ORACLE_OUTPUTS:
            self.assertEqual(graph.EXTRA_POLICY[path], "added")
        self.assertEqual(graph.EXTRA_POLICY[".github/workflows/hia-oracle-id-v1.yml"], "added")
        self.assertEqual(graph.EXTRA_POLICY["hia/tests/test_mempool_durable_node_cwd.py"], "added")
        self.assertEqual(graph.EXTRA_POLICY["hia/platform/mempool_durable_node_v1/test_runner.py"], "changed")
        self.assertEqual(graph.EXTRA_POLICY["trillionnium/crates/trnm-mempool/native/mempool_durable_selfhost.manifest"], "changed")

        names = set(self.maps["current"]["documents"]) | set(self.maps["current"]["targets"]) | set(graph.EXTRA_POLICY)
        graph.native_input_binding(names)
        self.assertEqual(graph.NATIVE_INPUT_COUNTS,
                         {"id": 31, "policy": 23, "snapshot_guards": 32, "deviation": 37, "confirmation_query": 21})
        for profile, inputs in graph.NATIVE_INPUTS.items():
            for path in set(inputs) | set(graph.NATIVE_OUTPUTS[profile]):
                with self.subTest(profile=profile, missing=path), self.assertRaises(ValueError):
                    graph.native_input_binding(names - {path})

    def test_supplemental_roster_policy_and_presence_are_required(self):
        self.assertEqual(set(graph.supplemental_transition(self.maps)), set(graph.EXTRA_POLICY))
        for name, policy in graph.EXTRA_POLICY.items():
            if policy != "changed":
                continue
            for mutation in ("unchanged-current", "absent-old", "absent-current"):
                value = copy.deepcopy(self.maps)
                if mutation == "unchanged-current":
                    value["current"]["extra"][name] = value["old"]["extra"][name]
                else:
                    value["old" if mutation == "absent-old" else "current"]["extra"][name] = None
                with self.subTest(changed=name, mutation=mutation), self.assertRaises(ValueError):
                    graph.supplemental_transition(value)
        for name in graph.ORACLE_OUTPUTS + (".github/workflows/hia-oracle-id-v1.yml",):
            for missing in (False, True):
                value = copy.deepcopy(self.maps)
                if missing:
                    value["current"]["extra"].pop(name)
                else:
                    value["current"]["extra"][name] = None
                with self.subTest(name=name, missing=missing), self.assertRaises(ValueError):
                    graph.supplemental_transition(value)
        value = copy.deepcopy(self.maps)
        name = next(p for p, policy in graph.EXTRA_POLICY.items() if policy == "unchanged")
        value["current"]["extra"][name] = graph.source_identity(b"unreviewed")
        with self.assertRaises(ValueError):
            graph.supplemental_transition(value)

    def test_added_sources_cannot_exist_in_retained_baseline(self):
        for name in graph.ORACLE_OUTPUTS + (graph.ORACLE + "src/id_hia.rs",):
            value = copy.deepcopy(self.maps)
            value["old"]["extra"][name] = value["current"]["extra"][name]
            with self.subTest(name=name), self.assertRaises(ValueError):
                graph.supplemental_transition(value)

        for name, policy in graph.EXTRA_POLICY.items():
            if policy != "added":
                continue
            value = copy.deepcopy(self.maps)
            value["old"]["extra"][name] = value["current"]["extra"][name]
            with self.subTest(added_native_input=name), self.assertRaises(ValueError):
                graph.supplemental_transition(value)

    def test_complete_frozen_v62_history_has_real_git_ancestry(self):
        evidence = graph.historical_evidence(ROOT, ROOT)
        self.assertEqual(set(evidence), set(graph.HISTORICAL_AUTHORITIES))
        self.assertEqual(evidence[graph.HISTORICAL_WORKFLOW]["sha256"],
                         "4b55ce200465158a5b1e053111b27ce9dd45d8653e9e5cec59e5e3d1f82d5e9f")
        self.assertEqual(graph.OLD, "47c6cd96499f945985fa022f06e4b20816b1fdb7")
        for name, digest in graph.V62_FROZEN.items():
            self.assertEqual(graph.ident(graph.read_regular(ROOT / name, 8 << 20))["sha256"], digest)

    def test_unconfigured_authority_and_duplicate_json_are_refused(self):
        with patch.object(graph, "AUTHORITY_SHA", None), self.assertRaisesRegex(ValueError, "not configured"):
            graph.authority(ROOT)
        with self.assertRaises(ValueError):
            graph.strict_json(b'{"schema":1,"schema":2}')


class PhysicalGitSourceControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="trnm-v63-git-controls-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.path = self.root / "source.txt"
        self.path.write_bytes(b"real tracked source\n")
        self.path.chmod(0o644)
        for argv in (["git", "init", "-q"], ["git", "add", "source.txt"],
                     ["git", "-c", "user.name=V63 Source Control", "-c", "user.email=v63-controls@example.invalid",
                      "-c", "core.hooksPath=/dev/null", "commit", "-qm", "Record bounded source fixture"]):
            subprocess.run(argv, cwd=self.root, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root).decode().strip()
        self.record = graph.source_identity(self.path.read_bytes())

    def test_actual_git_blob_and_complete_mode_are_bound(self):
        graph._bind_records(self.root, self.head, {"source.txt": self.record})
        for mode in (0o600, 0o640, 0o744, 0o755):
            self.path.chmod(mode)
            with self.subTest(mode=oct(mode)), self.assertRaises(ValueError):
                graph._bind_records(self.root, self.head, {"source.txt": self.record})
        self.path.chmod(0o644)

    def test_modified_byte_and_missing_blob_are_refused(self):
        self.path.write_bytes(b"changed source\n")
        with self.assertRaises(ValueError):
            graph._bind_records(self.root, self.head, {"source.txt": graph.source_identity(self.path.read_bytes())})
        with self.assertRaises((ValueError, FileNotFoundError)):
            graph._bind_records(self.root, self.head, {"missing.txt": self.record})

    def test_symlink_hardlink_and_absent_dangling_alias_are_refused(self):
        link = self.root / "symbolic.txt"
        link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            graph.read_regular(link, 1024)
        hard = self.root / "hard.txt"
        hard.hardlink_to(self.path)
        with self.assertRaises(ValueError):
            graph.read_regular(self.path, 1024)
        hard.unlink()
        dangling = self.root / "absent.txt"
        dangling.symlink_to(self.root / "does-not-exist")
        with self.assertRaises(ValueError):
            graph._bind_records(self.root, self.head, {"absent.txt": None})



class PreparedCompilerImportControls(unittest.TestCase):
    """Real temporary Git fixtures exercise boundaries; they do not qualify f33."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="trnm-v63-compiler-import-")
        self.addCleanup(self.temporary.cleanup)
        base = Path(self.temporary.name).resolve()
        self.root, self.compiler = base / "chain", base / "compiler"
        self.root.mkdir()
        (self.compiler / "hepta").mkdir(parents=True)
        self.init = self.compiler / "hepta/__init__.py"
        self.path = self.compiler / "hepta/hia_fixture.py"
        self.init.write_bytes(b"# bounded package fixture\n")
        self.path.write_bytes(b"VALUE = 7\n")
        for path in (self.init, self.path):
            path.chmod(0o644)
        self.head = self.commit(self.compiler)
        self.pin = dict(graph.COMPILER_PIN, revision=self.head)
        lock = self.root / graph.COMPILER_LOCK
        lock.parent.mkdir(parents=True)
        lock.write_text(json.dumps(self.pin, sort_keys=True) + "\n")
        lock.chmod(0o644)
        self.commit(self.root)
        package = importlib.util.module_from_spec(importlib.util.spec_from_file_location(
            "hepta", self.init, submodule_search_locations=[str(self.init.parent)]))
        module = importlib.util.module_from_spec(importlib.util.spec_from_file_location(
            "hepta.hia_fixture", self.path))
        self.modules = {"hepta": package, "hepta.hia_fixture": module}
        self.enterContext(patch.object(graph, "COMPILER_PIN", self.pin))
        self.enterContext(patch.dict(os.environ, {"HIA_TOOLCHAIN_ROOT": str(self.compiler)}))

    @staticmethod
    def commit(root):
        commands = (["git", "init", "-q"], ["git", "add", "."],
                    ["git", "-c", "user.name=V63 Import Control",
                     "-c", "user.email=v63-import-controls@example.invalid",
                     "-c", "core.hooksPath=/dev/null", "commit", "-qm", "Bound source fixture"])
        for argv in commands:
            subprocess.run(argv, cwd=root, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root).decode().strip()

    def capture(self):
        return graph._pinned_compiler_sources(self.root, self.modules)

    def test_genuine_git_bytes_complete_modes_and_package_origin_are_bound(self):
        result = self.capture()
        self.assertEqual(result["root"], str(self.compiler))
        self.assertEqual(result["revision"], self.head)
        self.assertEqual(result["sources"], {
            "hepta/__init__.py": graph.source_identity(self.init.read_bytes()),
            "hepta/hia_fixture.py": graph.source_identity(self.path.read_bytes())})

    def test_missing_prepared_root_is_refused(self):
        with patch.dict(os.environ, {}, clear=True), self.assertRaisesRegex(ValueError, "prepared compiler root"):
            self.capture()

    def test_same_named_module_at_another_identical_git_root_is_refused(self):
        other = self.compiler.parent / "same-commit-other-root"
        shutil.copytree(self.compiler, other)
        self.assertEqual(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=other).decode().strip(),
                         self.head)
        with patch.dict(os.environ, {"HIA_TOOLCHAIN_ROOT": str(other)}), self.assertRaisesRegex(ValueError, "origin"):
            self.capture()

    def test_changed_loaded_source_byte_is_refused(self):
        self.path.write_bytes(b"VALUE = 8\n")
        with self.assertRaises(ValueError):
            self.capture()

    def test_git_invisible_permission_changes_are_refused(self):
        for mode in (0o600, 0o640, 0o664, 0o4644, 0o755):
            with self.subTest(mode=oct(mode)):
                self.path.chmod(mode)
                with self.assertRaises(ValueError):
                    self.capture()
                self.path.chmod(0o644)

    def test_untracked_same_namespace_module_is_refused(self):
        added = self.compiler / "hepta/hia_untracked.py"
        added.write_bytes(b"VALUE = 9\n")
        added.chmod(0o644)
        self.modules["hepta.hia_untracked"] = importlib.util.module_from_spec(
            importlib.util.spec_from_file_location("hepta.hia_untracked", added))
        with self.assertRaisesRegex(ValueError, "committed bytes/mode"):
            self.capture()

    def test_wrong_compiler_revision_is_refused(self):
        added = self.compiler / "tracked-new.txt"
        added.write_bytes(b"new revision\n")
        self.commit(self.compiler)
        with self.assertRaisesRegex(ValueError, "pinned Git source"):
            self.capture()

    def test_lock_revision_and_repository_cannot_be_relabelled(self):
        lock = self.root / graph.COMPILER_LOCK
        original = lock.read_bytes()
        for field, value in (("revision", "0" * 40), ("repository", "other/project")):
            with self.subTest(field=field):
                changed = dict(self.pin)
                changed[field] = value
                lock.write_text(json.dumps(changed) + "\n")
                with self.assertRaisesRegex(ValueError, "source pin"):
                    self.capture()
                lock.write_bytes(original)

    def test_module_name_and_spec_name_are_exact(self):
        module = self.modules["hepta.hia_fixture"]
        for field, target in (("__name__", module), ("name", module.__spec__)):
            with self.subTest(field=field):
                saved = getattr(target, field)
                setattr(target, field, "hepta.hia_different")
                with self.assertRaises(ValueError):
                    self.capture()
                setattr(target, field, saved)

    def test_module_origin_file_and_package_are_exact(self):
        module = self.modules["hepta.hia_fixture"]
        for target, field, value in ((module, "__file__", str(self.init)),
                                     (module, "__package__", "other"),
                                     (module.__spec__, "origin", str(self.init))):
            with self.subTest(field=field):
                saved = getattr(target, field)
                setattr(target, field, value)
                with self.assertRaisesRegex(ValueError, "origin"):
                    self.capture()
                setattr(target, field, saved)

    def test_package_search_path_cannot_add_another_root(self):
        package = self.modules["hepta"]
        for target, field in ((package, "__path__"), (package.__spec__, "submodule_search_locations")):
            with self.subTest(field=field):
                saved = getattr(target, field)
                setattr(target, field, [*saved, str(self.root)])
                with self.assertRaisesRegex(ValueError, "search path"):
                    self.capture()
                setattr(target, field, saved)

    def test_compiler_root_alias_is_refused(self):
        alias = self.compiler.parent / "compiler-alias"
        alias.symlink_to(self.compiler, target_is_directory=True)
        with patch.dict(os.environ, {"HIA_TOOLCHAIN_ROOT": str(alias)}), self.assertRaisesRegex(ValueError, "canonical"):
            self.capture()

    def test_loaded_source_symlink_and_hardlink_are_refused(self):
        copy_path = self.compiler / "same-source-copy"
        copy_path.write_bytes(self.path.read_bytes())
        original = self.path.read_bytes()
        self.path.unlink()
        self.path.symlink_to(copy_path)
        with self.assertRaises(ValueError):
            self.capture()
        self.path.unlink()
        self.path.write_bytes(original)
        self.path.chmod(0o644)
        linked = self.compiler / "same-source-hardlink"
        linked.hardlink_to(self.path)
        with self.assertRaises(ValueError):
            self.capture()

    def test_loaded_package_is_mandatory(self):
        del self.modules["hepta"]
        with self.assertRaisesRegex(ValueError, "package is absent"):
            self.capture()

    def test_non_compiler_foreign_hia_module_is_still_refused(self):
        path = self.root / "hia_foreign_reader.py"
        path.write_bytes(b"VALUE = 1\n")
        module = importlib.util.module_from_spec(importlib.util.spec_from_file_location(
            "foreign_reader", path))
        with patch.dict(sys.modules, {"foreign_reader": module}), self.assertRaisesRegex(
                ValueError, "graph import escapes current source root"):
            graph._runner_sources(ROOT)

    def test_prepared_reader_environment_restores_ambient_values_on_error(self):
        import run_generation_current_consumers_v48 as runner
        before = {key: os.environ.get(key) for key in runner.READER_ENVIRONMENT}
        with self.assertRaisesRegex(RuntimeError, "scope control"):
            with runner.reader_environment({"HIA_TOOLCHAIN_ROOT": str(self.compiler)}):
                self.assertEqual(os.environ["HIA_TOOLCHAIN_ROOT"], str(self.compiler))
                raise RuntimeError("scope control")
        self.assertEqual({key: os.environ.get(key) for key in runner.READER_ENVIRONMENT}, before)


if __name__ == "__main__":
    unittest.main()
