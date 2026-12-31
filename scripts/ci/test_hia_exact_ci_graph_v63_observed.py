#!/usr/bin/env python3
"""V63 refusal controls observed on independent complete Cargo metadata runs.

The hosted positive fixture uses the exact committed V63 authority and executes
all eight locked/offline Cargo metadata commands before any mutation. Local
candidate mode first generates eight real graphs in a separate output and then
runs another eight; neither capture supplies committed or native qualification.
All 16 retained observed control categories and 20 finite Oracle controls run
against the actual graphs. Unit fixtures never replace successful metadata.
"""
from __future__ import annotations

import argparse
import copy
from contextlib import ExitStack, contextmanager
from fnmatch import fnmatchcase
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock

import hia_exact_ci_graph_v63 as g
import test_hia_exact_ci_graph_v63 as finite

ROOT = Path(__file__).resolve().parents[2]


def row(graph, kind, package):
    values = graph["packages"] if kind == "package" else graph["resolve"]["nodes"]
    selected = [value for value in values if value["id"] == package]
    if len(selected) != 1:
        raise AssertionError("control requires exactly one actual graph row")
    return selected[0]


@contextmanager
def changed_read(path, transform):
    path = Path(path)
    modules = {id(module): module for module in tuple(sys.modules.values())
               if getattr(module, "__name__", "").startswith("hia_exact_ci")
               and hasattr(module, "read_regular")}
    modules[id(g)] = g
    with ExitStack() as stack:
        for module in modules.values():
            original = module.read_regular

            def changed(value, limit=4 << 20, original=original):
                raw = original(value, limit)
                return transform(raw) if Path(value) == path else raw

            stack.enter_context(mock.patch.object(module, "read_regular", side_effect=changed))
        yield


class ObservedResult(unittest.TextTestResult):
    """Keep the executed method/subtest outcomes alongside the raw stderr log."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.observations = []

    def record(self, test, outcome, error=None):
        row = {"id": test.id(), "outcome": outcome}
        if error is not None:
            row["error_type"] = error[0].__name__
            row["error_message"] = str(error[1])
        self.observations.append(row)

    def addSuccess(self, test):
        super().addSuccess(test)
        self.record(test, "PASS")

    def addError(self, test, error):
        super().addError(test, error)
        self.record(test, "ERROR", error)

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.record(test, "FAIL", error)

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.record(test, "SKIP")

    def addSubTest(self, test, subtest, error):
        super().addSubTest(test, subtest, error)
        self.record(subtest, "PASS" if error is None else "FAIL", error)



def read_commands(output, capture, root, old_root, home):
    """Bind the original executable arguments, cwd, deadlines and raw bytes."""
    g.core._readback_commands(output, capture)
    expected = {
        "cargo-version": (["cargo", "--version"], root, 15),
        "rustc-version": (["rustc", "-Vv"], root, 15),
    }
    for period, base in (("old", old_root), ("current", root)):
        for family, manifest in (("workspace", g.WORKSPACE), ("fuzz", g.FUZZ_MANIFEST)):
            for mode in ("default", "all"):
                argv = ["cargo", "metadata", "--locked", "--offline", "--manifest-path",
                        str(base / manifest), "--format-version", "1"]
                if mode == "all":
                    argv.append("--all-features")
                expected[period + "_" + family + "_" + mode] = (argv, base, 120)
    for command in capture["commands"]:
        argv, cwd, timeout = expected[command["key"]]
        g.need(command["argv"] == argv and command["cwd"] == str(cwd)
               and command["timeout_seconds"] == timeout
               and type(command["elapsed_seconds"]) in (int, float)
               and 0 <= command["elapsed_seconds"] and math.isfinite(command["elapsed_seconds"]),
               "observed metadata command arguments/cwd/deadline differ")
    g.need(capture["root"] == str(root) and capture["historical_root"] == str(old_root)
           and capture["cargo_home"] == str(home), "observed command roots differ")


class GraphV63Observed(finite.FiniteOracleTransition):
    @classmethod
    def read_authority(cls):
        if not cls.candidate:
            return g.authority(cls.root)
        folder = cls.generation_output
        raw = g.read_regular(folder / "capture.json", 8 << 20)
        g.need(g.ident(raw) == cls.generation_capture_identity, "candidate generation capture changed")
        capture = g.strict_json(raw)
        g.need(capture["schema"] == "trnm.current-cargo-graph-capture.v63"
               and capture["status"] == "GENERATED_V63_EIGHT_ACTUAL_METADATA_GRAPHS_NOT_COMMITTED_QUALIFICATION"
               and capture["metadata_command_count"] == 8
               and capture["exact_committed_current_qualified"] is False
               and capture["native_execution_qualified"] is False
               and capture["input_base_head"] == cls.head,
               "candidate generation does not contain actual bounded metadata")
        for field in ("source", "runner_sources", "tools", "registry_archives"):
            g.need(capture[field + "_before"] == capture[field + "_after"],
                   "candidate generation interval changed: " + field)
        read_commands(folder, capture, cls.root, cls.old_root, cls.cargo_home)
        raw = g.read_regular(folder / "authority.json", 8 << 20)
        g.need(capture["authority"] == {"path": "authority.json", **g.ident(raw)},
               "candidate authority bytes differ")
        doc = g.strict_json(raw)
        compressed = g.read_regular(folder / "normalized-graphs.json.gz", 8 << 20)
        g.need(capture["normalized_graph_archive"] ==
               {"path": "normalized-graphs.json.gz", **g.ident(compressed)}
               and g.ident(compressed) == doc["normalized_graph_archive"],
               "candidate graph archive differs")
        with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
            payload = stream.read((32 << 20) + 1)
        g.need(len(payload) <= 32 << 20 and g.ident(payload) == doc["normalized_graph_payload"],
               "candidate graph payload differs")
        graphs = g.strict_json(payload)
        retained_doc, retained_graphs = g.retained_authority(cls.root)
        g.need(doc["schema"] == "trnm.current-cargo-graph-authority.v63"
               and doc["historical_commit"] == g.OLD and doc["historical_tree"] == g.OLD_TREE
               and doc["historical_v62_qualifies_current"] is False
               and doc["v59_authority_used"] is False and doc["native_execution_qualified"] is False,
               "candidate authority scope differs")
        g.need(doc["source_maps"] == capture["source_before"]
               and doc["registry_archives"] == capture["registry_archives_before"]
               and g.baseline_binding(graphs, doc["source_maps"], retained_doc, retained_graphs) == doc["baseline_binding"]
               and g.graph_transition(graphs) == doc["graph_transition"]
               and g.target_transition(doc["source_maps"]) == doc["target_transition"]
               and g.supplemental_transition(doc["source_maps"]) == doc["supplemental_transition"]
               and {key: g.summary(value) for key, value in graphs.items()} == doc["graph_summaries"]
               and g.historical_evidence(cls.root, cls.old_root) == doc["historical_evidence"],
               "candidate complete authority differs")
        for period in ("old", "current"):
            g.need(set(doc["source_maps"][period]["targets"]) == set(g.target_paths(graphs, period))
                   and set(doc["source_maps"][period]["readmes"]) == set(g.README_PATHS),
                   "candidate source roster differs")
        return doc, graphs

    @classmethod
    def admit(cls, root, old_root, head, doc):
        if not cls.candidate:
            return g.verify_documents(root, old_root, head, doc)
        g.need(re.fullmatch("[0-9a-f]{40}", head) is not None
               and g._source_tree_admission(root, old_root) == head, "candidate base head differs")
        old, current, maps = g.source_maps(root, old_root, cls.graphs)
        g.need(maps == doc["source_maps"], "frozen candidate source binding differs")
        g.need(g.manifest_transition(old, current) == doc["manifest_transition"], "candidate manifest delta differs")
        locks = {"workspace": g.core.lock_transition(old[g.LOCK], current[g.LOCK], 162),
                 "fuzz": g.core.lock_transition(old[g.FUZZ_LOCK], current[g.FUZZ_LOCK], 142)}
        g.need(locks == doc["registry_transition"], "candidate registry locks differ")
        g.need(g.historical_evidence(root, old_root) == doc["historical_evidence"], "candidate retained history differs")
        runners = g._runner_sources(root, require_runners=True)
        names = set(runners)
        for field in ("documents", "targets", "readmes", "extra"):
            names.update(maps["current"][field])
        modes = {path: (root / path).stat().st_mode & 0o7777 for path in sorted(names)}
        g.need(all(mode in (0o644, 0o755) for mode in modes.values()),
               "candidate source mode is outside the reviewed ordinary Git modes")
        return old, current, {
            "input_base_head": head, "input_base_tree": g.git(root, "rev-parse", "HEAD^{tree}"),
            "historical_commit": g.OLD, "historical_tree": g.OLD_TREE,
            "maps": maps, "runners": runners, "current_modes": modes,
            "exact_committed_current_qualified": False}

    @classmethod
    def setUpClass(cls):
        mode = "uncommitted-candidate-controls" if cls.candidate else "committed-negative-controls"
        cls.capture = g._new_capture(cls.metadata_output, cls.root, cls.old_root, cls.cargo_home, mode)
        cls.capture["requires_exact_committed_current"] = not cls.candidate
        cls.capture["exact_committed_current_qualified"] = False
        g.core._write_json(cls.metadata_output / "capture.json", cls.capture)
        try:
            if cls.candidate:
                cls.generation_output = cls.metadata_output.with_name(cls.metadata_output.name + ".generation")
                g.generate(cls.root, cls.old_root, cls.cargo_home, cls.generation_output)
                cls.generation_capture_identity = g.ident(
                    g.read_regular(cls.generation_output / "capture.json", 8 << 20))
                cls.capture["candidate_generation"] = {
                    "path": str(cls.generation_output / "capture.json"),
                    **cls.generation_capture_identity,
                    "exact_committed_current_qualified": False}
            cls.doc, cls.graphs = cls.read_authority()
            cls.old_docs, cls.current_docs, cls.binding = cls.admit(cls.root, cls.old_root, cls.head, cls.doc)
            cls.archives = g.archive_union(cls.old_docs, cls.current_docs, cls.cargo_home)
            g.need(cls.archives == cls.doc["registry_archives"], "actual archive union differs from authority")
            cls.capture["source_before"] = cls.binding
            cls.capture["registry_archives_before"] = cls.archives
            cls.capture["runner_sources_before"] = g._runner_sources(cls.root, require_runners=True)
            cls.capture["tools_before"] = g.core._tool_paths()
            cls.capture["versions"] = g.core._versions(cls.metadata_output, cls.capture, cls.root, cls.cargo_home)
            cls.actual_graphs = g.core._actual_graphs(cls.metadata_output, cls.capture, cls.root, cls.old_root, cls.cargo_home)
            g.need(cls.actual_graphs == cls.graphs, "actual locked Cargo metadata differs from V63 authority")
            read_commands(cls.metadata_output, cls.capture, cls.root, cls.old_root, cls.cargo_home)
            cls.raw_metadata = {key: g.strict_json(g.read_regular(
                cls.metadata_output / "raw" / (key + ".stdout"), 32 << 20)) for key in g.GRAPH_KEYS}
            # Every inherited Oracle assertion now consumes observed metadata and
            # real complete source maps. Its synthetic setUpClass is never used.
            cls.graphs = cls.actual_graphs
            cls.retained, _ = g.retained_authority(cls.root)
            cls.documents, cls.old_documents = cls.current_docs, cls.old_docs
            cls.maps = cls.binding["maps"]
            g.core._write_json(cls.metadata_output / "capture.json", cls.capture)
        except Exception as error:
            cls.capture.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
            g.core._write_json(cls.metadata_output / "capture.json", cls.capture)
            raise

    @classmethod
    def tearDownClass(cls):
        try:
            after = cls.admit(cls.root, cls.old_root, cls.head, cls.doc)
            g.need(after == (cls.old_docs, cls.current_docs, cls.binding), "control execution changed source binding")
            cls.capture["source_after"] = cls.binding
            cls.capture["runner_sources_after"] = g._runner_sources(cls.root, require_runners=True)
            cls.capture["tools_after"] = g.core._tool_paths()
            g.need(cls.capture["runner_sources_after"] == cls.capture["runner_sources_before"]
                   and cls.capture["tools_after"] == cls.capture["tools_before"],
                   "control execution changed runner/tool identities")
            cls.capture["registry_archives_after"] = g.archive_union(cls.old_docs, cls.current_docs, cls.cargo_home)
            g.need(cls.capture["registry_archives_after"] == cls.archives,
                   "control execution changed locked registry archives")
            g.need(cls.read_authority() == (cls.doc, cls.graphs), "control execution changed complete authority")
            read_commands(cls.metadata_output, cls.capture, cls.root, cls.old_root, cls.cargo_home)
            cls.capture["authority_rechecked"] = True
            cls.capture["metadata_command_count"] = 8
            g.core._write_json(cls.metadata_output / "capture.json", cls.capture)
        except Exception as error:
            cls.capture.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
            g.core._write_json(cls.metadata_output / "capture.json", cls.capture)
            raise

    def test_actual_eight_graphs_complete_sources_and_archives(self):
        self.assertEqual(set(self.actual_graphs), g.GRAPH_KEYS)
        self.assertEqual(self.actual_graphs, self.graphs)
        self.assertEqual((len(self.old_docs), len(self.current_docs)), (34, 34))
        self.assertEqual(g.manifest_transition(self.old_docs, self.current_docs), self.doc["manifest_transition"])
        self.assertEqual(g.graph_transition(self.actual_graphs), self.doc["graph_transition"])
        self.assertEqual(self.archives, self.doc["registry_archives"])
        self.assertEqual(len(self.archives["union"]), 165)
        self.assertEqual(g.target_transition(self.maps), self.doc["target_transition"])
        self.assertEqual(set(self.doc["target_transition"]), g.TARGET_CHANGES | g.TARGET_ADDITIONS)
        self.assertEqual(g.supplemental_transition(self.maps), self.doc["supplemental_transition"])
        self.assertEqual(len(self.maps["old"]["targets"]), 482)
        self.assertEqual(len(self.maps["current"]["targets"]), 484)
        for period in ("old", "current"):
            self.assertEqual(len(self.maps[period]["readmes"]), 24)
        self.assertFalse(self.doc["native_execution_qualified"])
        self.assertFalse(self.doc["historical_v62_qualifies_current"])
        self.assertFalse(self.doc["v59_authority_used"])
        self.assertEqual(len(g.EXTRA_POLICY), 146)
        self.assertEqual({policy: list(g.EXTRA_POLICY.values()).count(policy)
                          for policy in ("added", "changed", "unchanged")},
                         {"added": 69, "changed": 9, "unchanged": 68})


    def test_feature_declarations_and_only_workspace_all_activation(self):
        for family in ("workspace", "fuzz"):
            for mode in ("default", "all"):
                old, current = (self.graphs[period + "_" + family + "_" + mode] for period in ("old", "current"))
                changes = g.core._row_changes(old, current)
                protocol_id, node_id = g.owner_id("trnm-protocol", family), g.owner_id("trnm-pon-node", family)
                ids = {protocol_id, node_id} | ({g.ORACLE_ID} if family == "workspace" else set())
                active = family == "workspace" and mode == "all"
                changed_nodes = {protocol_id} | ({node_id, g.ORACLE_ID} if active else set())
                self.assertEqual(set(changes["packages"]["changed"]), ids)
                self.assertEqual(set(changes["nodes"]["changed"]), changed_nodes)
                for kind in ("packages", "nodes"):
                    self.assertEqual(changes[kind]["added"], [])
                    self.assertEqual(changes[kind]["removed"], [])
                self.assertEqual(row(current, "package", protocol_id),
                                 g.expected_protocol_package(row(old, "package", protocol_id), family))
                self.assertEqual(row(current, "node", protocol_id),
                                 g.expected_protocol_node(row(old, "node", protocol_id), family, mode))
                self.assertEqual(row(current, "package", node_id),
                                 g.expected_node_package(row(old, "package", node_id), family))
                self.assertEqual(row(current, "node", node_id),
                                 g.expected_node_resolution(row(old, "node", node_id), family, mode))
                self.assertEqual(row(current, "package", protocol_id)["features"]["default"], [])
                for identity in (protocol_id, node_id):
                    self.assertEqual(row(current, "node", identity)["features"].count(g.QUERY_FEATURE), int(active))
                if family == "fuzz":
                    self.assertFalse(any(entry["name"] == "trnm-oracle" for entry in current["packages"]))
                    continue
                for feature in g.ORACLE_FEATURES:
                    self.assertNotIn(feature, row(old, "package", g.ORACLE_ID)["features"])
                    self.assertEqual(row(current, "package", g.ORACLE_ID)["features"][feature], ["dep:sha2"])
                    self.assertEqual(row(current, "node", g.ORACLE_ID)["features"].count(feature), int(active))
                self.assertEqual(row(current, "package", g.ORACLE_ID),
                                 g.expected_oracle_package(row(old, "package", g.ORACLE_ID)))
                self.assertEqual(row(current, "node", g.ORACLE_ID),
                                 g.expected_oracle_node(row(old, "node", g.ORACLE_ID), mode))

    def test_real_v62_baseline_is_exact_without_relabelling(self):
        retained_doc, retained = g.retained_authority(self.root)
        self.assertEqual(g.baseline_binding(self.graphs, self.binding["maps"], retained_doc, retained), self.doc["baseline_binding"])
        self.assertEqual(g.git(self.old_root, "rev-parse", "HEAD"), g.OLD)
        self.assertEqual(g.git(self.old_root, "rev-parse", "HEAD^{tree}"), g.OLD_TREE)
        self.assertNotEqual(g.OLD, g.predecessor.OLD)
        for key in sorted(g.GRAPH_KEYS):
            if not key.startswith("old_"):
                continue
            changed = copy.deepcopy(self.graphs)
            changed[key]["packages"][0]["description"] = "unreviewed-baseline"
            with self.subTest(graph=key), self.assertRaises(ValueError):
                g.baseline_binding(changed, self.binding["maps"], retained_doc, retained)
        for field in ("documents", "targets", "readmes"):
            maps = copy.deepcopy(self.binding["maps"])
            name = next(iter(maps["old"][field]))
            maps["old"][field][name]["sha256"] = "0" * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                g.baseline_binding(self.graphs, maps, retained_doc, retained)

        for name in sorted(g.predecessor.EXTRA_POLICY):
            maps = copy.deepcopy(self.binding["maps"])
            maps["old"]["extra"][name]["sha256"] = "0" * 64
            with self.subTest(retained_import=name), self.assertRaises(ValueError):
                g.baseline_binding(self.graphs, maps, retained_doc, retained)

    def test_manifest_refuses_default_activation_dependency_and_forwarding_changes(self):
        path = g.ORACLE + "Cargo.toml"
        for mutation in ("default", "empty-default", "delete-feature", "rename-feature", "extra-dependency", "wrong-forwarding", "existing-dependency"):
            current = dict(self.current_docs)
            raw = current[path]
            if mutation in ("default", "empty-default"):
                declared = b'[]' if mutation == "empty-default" else b'["' + g.FEATURE.encode() + b'"]'
                self.assertEqual(raw.count(b'[features]\n'), 1)
                raw = raw.replace(b'[features]\n', b'[features]\ndefault = ' + declared + b'\n', 1)
            elif mutation == "delete-feature":
                raw, count = re.subn(rb'(?m)^oracle-id-candidate\s*=.*\n', b'', raw)
                self.assertEqual(count, 1)
            elif mutation == "rename-feature":
                raw = raw.replace(g.FEATURE.encode() + b' =', b'unreviewed-feature =', 1)
            elif mutation == "extra-dependency":
                raw += b'\n[dependencies.unreviewed-package]\nversion = "1"\n'
            elif mutation == "wrong-forwarding":
                raw, count = re.subn(rb'(?m)^oracle-id-candidate\s*=.*$',
                                    b'oracle-id-candidate = ["unreviewed-forwarding"]', raw)
                self.assertEqual(count, 1)
            else:
                raw = raw.replace(b'sha2 = "0.10"', b'sha2 = "0.9"', 1)
            self.assertNotEqual(raw, current[path])
            current[path] = raw
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                g.manifest_transition(self.old_docs, current)

    def test_graph_refuses_extra_declarations_activations_edges_and_targets(self):
        for key in sorted(g.GRAPH_KEYS):
            package = ("local:crates/trnm-oracle@0.1.0" if "_workspace_" in key
                       else "local:trillionnium/crates/trnm-mempool@0.1.0")
            for mutation in ("feature", "activation", "dependency", "target", "metadata"):
                changed = copy.deepcopy(self.graphs)
                graph = changed[key]
                entry = row(graph, "package", package)
                if mutation == "feature":
                    entry["features"][g.FEATURE] = ["unreviewed"]
                elif mutation == "activation":
                    active = row(graph, "node", package)["features"]
                    if g.FEATURE in active:
                        active.remove(g.FEATURE)
                    else:
                        active.append(g.FEATURE)
                elif mutation == "dependency":
                    entry["dependencies"].append(copy.deepcopy(entry["dependencies"][0]))
                elif mutation == "target":
                    entry["targets"].pop()
                else:
                    entry["description"] = "unreviewed"
                with self.subTest(key=key, mutation=mutation), self.assertRaises(ValueError):
                    g.graph_transition(changed)
        # Even matching edits to both fuzz periods cannot admit a Oracle package.
        for mode in ("default", "all"):
            changed = copy.deepcopy(self.graphs)
            for period in ("old", "current"):
                row(changed[period + "_fuzz_" + mode], "package",
                    "local:trillionnium/crates/trnm-mempool@0.1.0")["name"] = "trnm-oracle"
            with self.subTest(fuzz_oracle=mode), self.assertRaises(ValueError):
                g.graph_transition(changed)

    def test_graph_rosters_and_duplicate_identity_refuse(self):
        for missing in g.GRAPH_KEYS:
            changed = copy.deepcopy(self.graphs)
            del changed[missing]
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                g.graph_transition(changed)
        for key in g.GRAPH_KEYS:
            for mutation in ("package", "node", "member", "root"):
                changed = copy.deepcopy(self.graphs)
                graph = changed[key]
                if mutation == "package":
                    graph["packages"].append(copy.deepcopy(graph["packages"][0]))
                elif mutation == "node":
                    graph["resolve"]["nodes"].append(copy.deepcopy(graph["resolve"]["nodes"][0]))
                elif mutation == "member":
                    graph["workspace_members"].clear()
                else:
                    graph["workspace_root"] = "@repository/unreviewed"
                with self.subTest(key=key, mutation=mutation), self.assertRaises(ValueError):
                    g.graph_transition(changed)

    def test_actual_metadata_normalizers_reject_path_and_identity_corruption(self):
        for key, actual in self.raw_metadata.items():
            base = self.old_root if key.startswith("old_") else self.root
            for mutation in ("package", "node", "outside-target", "members", "target-directory"):
                changed = copy.deepcopy(actual)
                if mutation == "package":
                    changed["packages"].append(copy.deepcopy(changed["packages"][0]))
                elif mutation == "node":
                    changed["resolve"]["nodes"].append(copy.deepcopy(changed["resolve"]["nodes"][0]))
                elif mutation == "outside-target":
                    next(value for value in changed["packages"] if value["source"] is None)["targets"][0]["src_path"] = "/unrelated/source.rs"
                elif mutation == "members":
                    changed["workspace_members"].clear()
                else:
                    changed["target_directory"] = "/unrelated/target"
                with self.subTest(key=key, mutation=mutation), self.assertRaises(ValueError):
                    if "_workspace_" in key:
                        g.core.v49.normalize(changed, base / "trillionnium", self.cargo_home)
                    else:
                        g.core.normalize_fuzz(changed, base, self.cargo_home)

    def test_lock_and_actual_registry_archive_byte_changes_refuse(self):
        for path, count in ((g.LOCK, 162), (g.FUZZ_LOCK, 142)):
            with self.subTest(path=path), self.assertRaises(ValueError):
                g.core.lock_transition(self.old_docs[path], self.current_docs[path] + b"\n", count)
        # Corrupt genuine observed .crate reads; never replace a positive archive.
        original = g.core.previous.read_regular
        touched = []

        def changed(path, limit=4 << 20):
            raw = original(path, limit)
            if Path(path).suffix == ".crate":
                touched.append(str(path))
                return raw[:-1] + bytes([raw[-1] ^ 1])
            return raw

        with mock.patch.object(g.core.previous, "read_regular", side_effect=changed), self.assertRaises(ValueError):
            g.archive_union(self.old_docs, self.current_docs, self.cargo_home)
        self.assertTrue(touched)

    def test_exact_source_binding_rejects_manifest_target_and_imported_changes(self):
        paths = sorted(g.CHANGED | g.TARGET_CHANGES | g.TARGET_ADDITIONS | {name for name, value in g.EXTRA_POLICY.items() if value != "unchanged"})
        paths += [g.LOCK, g.FUZZ_LOCK, "trillionnium/crates/trnm-bench/src/main.rs", "tests/fuzz/README.md"]
        for name in paths:
            with self.subTest(path=name), changed_read(self.root / name, lambda raw: raw + b"\n"), self.assertRaises(ValueError):
                self.admit(self.root, self.old_root, self.head, self.doc)
        for name in (g.LOCK, "trillionnium/crates/trnm-mempool/build.rs", "trillionnium/crates/trnm-pon-node/src/store/mempool.rs"):
            with self.subTest(historical=name), changed_read(self.old_root / name, lambda raw: raw + b"\n"), self.assertRaises(ValueError):
                self.admit(self.root, self.old_root, self.head, self.doc)
        with self.assertRaises(ValueError):
            self.admit(self.root, self.old_root, "0" * 40, self.doc)

    def test_retained_callable_inputs_and_supplemental_roster_are_not_relaxed(self):
        for name, policy in g.EXTRA_POLICY.items():
            if policy == "unchanged":
                with self.subTest(path=name), changed_read(self.root / name, lambda raw: raw + b"\n"), self.assertRaises(ValueError):
                    g.source_maps(self.root, self.old_root, self.graphs)
            if policy == "changed":
                for mutation in ("unchanged-current", "absent-old", "absent-current"):
                    maps = copy.deepcopy(self.doc["source_maps"])
                    if mutation == "unchanged-current":
                        maps["current"]["extra"][name] = maps["old"]["extra"][name]
                    else:
                        maps["old" if mutation == "absent-old" else "current"]["extra"][name] = None
                    with self.subTest(changed=name, mutation=mutation), self.assertRaises(ValueError):
                        g.supplemental_transition(maps)
            maps = copy.deepcopy(self.doc["source_maps"])
            maps["current"]["extra"].pop(name)
            with self.subTest(missing=name), self.assertRaises(ValueError):
                g.supplemental_transition(maps)
        maps = copy.deepcopy(self.doc["source_maps"])
        path = next(iter(g.TARGET_CHANGES))
        maps["current"]["targets"][path] = maps["old"]["targets"][path]
        with self.assertRaises(ValueError):
            g.target_transition(maps)

    def test_file_modes_stay_bound_to_the_committed_tree(self):
        path = "trillionnium/crates/trnm-oracle/Cargo.toml"
        root, commit, period = (self.old_root, g.OLD, "old") if self.candidate else (self.root, self.head, "current")
        records = {path: self.doc["source_maps"][period]["documents"][path]}
        g._bind_records(root, commit, records)
        actual = Path.stat

        def private_mode(value, *args, **kwargs):
            result = actual(value, *args, **kwargs)
            if Path(value) == root / path:
                fields = list(result)
                fields[0] = (fields[0] & ~0o7777) | 0o600
                return os.stat_result(fields)
            return result

        with mock.patch.object(Path, "stat", private_mode), self.assertRaisesRegex(ValueError, "bytes/mode"):
            g._bind_records(root, commit, records)


    def test_authority_graph_and_both_retained_history_bytes_refuse_mutation(self):
        authority_paths = ([self.generation_output / name for name in
                            ("authority.json", "normalized-graphs.json.gz", "capture.json")]
                           if self.candidate else [self.root / g.AUTHORITY, self.root / g.GRAPHS])
        paths = [self.root / name for name in (
            g.predecessor.AUTHORITY, g.predecessor.GRAPHS, g.core.AUTHORITY, g.core.GRAPHS,
            g.HISTORICAL_WORKFLOW, "scripts/ci/hia_exact_ci_graph_v62.py",
            "scripts/ci/test_hia_exact_ci_graph_v62.py", ".github/workflows/hia-current-cargo-graph-v62.yml",
            "scripts/ci/hia_exact_ci_graph_v60.py", "scripts/ci/test_hia_exact_ci_graph_v60.py",
            ".github/workflows/hia-current-cargo-graph-v60.yml",
            "hia/qualification/current-cargo-graph-v60/README.md",
            "scripts/ci/hia_exact_ci_graph_v58.py", "scripts/ci/test_hia_exact_ci_graph_v58.py",
            ".github/workflows/hia-current-cargo-graph-v58.yml")]
        for path in authority_paths + paths:
            with self.subTest(path=str(path)), changed_read(path, lambda raw: raw[:-1] + bytes([raw[-1] ^ 1])), self.assertRaises(ValueError):
                self.read_authority()
        with self.assertRaises(ValueError):
            g.strict_json(b'{"schema":1,"schema":2}')

    def test_wrong_or_dirty_baseline_and_historical_git_blob_refuse(self):
        original = g.git
        for command, replacement in ((("rev-parse", "HEAD"), "0" * 40),
                                     (("rev-parse", "HEAD^{tree}"), "0" * 40),
                                     (("status", "--porcelain=v1", "--untracked-files=no"), " M Cargo.toml")):
            def changed(root, *args, raw=False):
                if Path(root) == self.old_root and args == command:
                    return replacement
                return original(root, *args, raw=raw)
            with self.subTest(command=command), mock.patch.object(g, "git", side_effect=changed), self.assertRaises(ValueError):
                g._source_tree_admission(self.root, self.old_root)
        reached = []

        def wrong_blob(root, *args, raw=False):
            result = original(root, *args, raw=raw)
            if Path(root) == self.old_root and args[:4] == ("ls-tree", "-rz", g.OLD, "--") and raw and g.DISPATCHER in args:
                rows = result.split(b"\0")
                for index, value in enumerate(rows):
                    if value.endswith(b"\t" + g.DISPATCHER.encode()):
                        meta, name = value.split(b"\t", 1)
                        mode, kind, _ = meta.split()
                        rows[index] = b" ".join((mode, kind, b"0" * 40)) + b"\t" + name
                        reached.append(True)
                result = b"\0".join(rows)
            return result

        with mock.patch.object(g, "git", side_effect=wrong_blob), self.assertRaisesRegex(ValueError, "genuine V62 baseline Git blob"):
            g.historical_evidence(self.root, self.old_root)
        self.assertEqual(reached, [True])

    def test_tool_aliases_unbound_overrides_and_false_hosted_claim_refuse(self):
        with tempfile.TemporaryDirectory(prefix="hia-v63-path-controls-") as temporary:
            folder = Path(temporary)
            actual = folder / "actual"
            actual.write_bytes(b"owned negative fixture")
            linked = folder / "linked"
            linked.symlink_to(actual)
            with self.assertRaises(ValueError):
                g.read_regular(linked)
            alias = folder / "alias"
            alias.symlink_to(folder, target_is_directory=True)
            for output in (self.root / "forbidden-v63-output", self.old_root / "forbidden-v63-output",
                           folder, folder / ".." / "noncanonical-v63-output", alias / "linked-v63-output"):
                with self.subTest(output=str(output)), self.assertRaises(ValueError):
                    g.core._fresh_output(output, self.root, self.old_root)
            with self.assertRaises(ValueError):
                g.read_regular(actual, 1)
            hard = folder / "hard"
            os.link(actual, hard)
            with self.assertRaises(ValueError):
                g.read_regular(hard)
            proxy = folder / "rustup"
            proxy.write_bytes(b"owned negative proxy fixture")
            proxy.chmod(0o755)
            for name in ("cargo", "rustc"):
                (folder / name).symlink_to(proxy)
            with mock.patch.dict(os.environ, {"PATH": str(folder)}), self.assertRaises(ValueError):
                g.core._tool_paths()
        for name in ("RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER"):
            with self.subTest(override=name), mock.patch.dict(os.environ, {name: "/unbound/compiler"}), self.assertRaises(ValueError):
                g.core._metadata_env(self.cargo_home)
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}), self.assertRaises(ValueError):
            g.core.prior.hosted_binding(self.root, self.head, "hosted")

    def test_workflow_preserves_history_guards_complete_sources_and_native_hosts(self):
        historical = g.read_regular(self.root / g.HISTORICAL_WORKFLOW)
        self.assertEqual(hashlib.sha256(historical).hexdigest(), g.HISTORICAL_AUTHORITIES[g.HISTORICAL_WORKFLOW])
        old, dispatch = historical.decode(), g.read_regular(self.root / g.DISPATCHER).decode()
        reusable = g.read_regular(self.root / g.RUNNERS[-1]).decode()
        paths = lambda text: set(re.findall(r"(?m)^      - (.+)$", text.split("permissions:", 1)[0]))
        additions = {
            'config/hia-migration-additions-v2.json',
            'hia/platform/confirmation_query_v1/**',
            'hia/platform/oracle_deviation_callable_v1/**',
            'hia/platform/oracle_deviation_consumer_v1/**',
            'hia/platform/oracle_policy_callable_v1/**',
            'hia/platform/oracle_policy_consumer_v1/**',
            'hia/platform/oracle_snapshot_guards_callable_v1/**',
            'hia/platform/oracle_snapshot_guards_consumer_v1/**',
            'hia/tests/rust_oracle_deviation_callable.rs',
            'hia/tests/rust_oracle_policy_callable.rs',
            'hia/tests/rust_oracle_snapshot_guards_callable.rs',
            'hia/tests/test_migration_external_oracle_deviation_witness_paths.py',
            'hia/tests/test_migration_external_oracle_snapshot_witness_paths.py',
            'hia/tests/test_oracle_deviation_callable.py',
            'hia/tests/test_oracle_deviation_consumer.py',
            'hia/tests/test_oracle_policy_callable.py',
            'hia/tests/test_oracle_policy_consumer.py',
            'hia/tests/test_oracle_snapshot_guards_callable.py',
            'hia/tests/test_oracle_snapshot_guards_consumer.py',
            'hia/tools/check_migration.py',
            'trillionnium/crates/trnm-oracle/deviation_build.rs',
            'trillionnium/crates/trnm-oracle/native/oracle_deviation_selfhost.hex',
            'trillionnium/crates/trnm-oracle/native/oracle_deviation_selfhost.manifest',
            'trillionnium/crates/trnm-oracle/native/oracle_policy_selfhost.hex',
            'trillionnium/crates/trnm-oracle/native/oracle_policy_selfhost.manifest',
            'trillionnium/crates/trnm-oracle/native/oracle_snapshot_guards_selfhost.hex',
            'trillionnium/crates/trnm-oracle/native/oracle_snapshot_guards_selfhost.manifest',
            'trillionnium/crates/trnm-oracle/policy_build.rs',
            'trillionnium/crates/trnm-oracle/snapshot_build.rs',
            'trillionnium/crates/trnm-protocol/native/confirmation_query_selfhost.hex',
            'trillionnium/crates/trnm-protocol/native/confirmation_query_selfhost.manifest',
            ".github/workflows/hia-current-cargo-graph-v63.yml",
            ".github/workflows/hia-oracle-id-v1.yml",
            "config/pon/hia-current-cargo-graph-v63.json",
            "hia/qualification/current-cargo-graph-v63/**",
            "hia/platform/oracle_id_callable_v1/**",
            "hia/platform/oracle_id_consumer_v1/**",
            "hia/src/control_plane/core.hepta",
            "hia/src/crypto/sha256_stream.hepta",
            "hia/src/oracle/values.hepta",
            "hia/tests/c_oracle_id_callable.c",
            "hia/tests/oracle_cases.py",
            "hia/tests/oracle_native.py",
            "hia/tests/oracle_original.rs",
            "hia/tests/rust_oracle_id_callable.rs",
            "hia/tests/test_oracle.py",
            "hia/tests/test_oracle_id_callable.py",
            "hia/tests/test_oracle_id_consumer.py",
            "hia/tests/test_mempool_durable_node_cwd.py",
            "scripts/ci/hia_exact_ci_graph_v63.py",
            "scripts/ci/test_hia_exact_ci_graph_v63.py",
            "scripts/ci/test_hia_exact_ci_graph_v63_observed.py",
            "trillionnium/crates/trnm-oracle/native/oracle_id_selfhost.*",
            "scripts/ci/hia_current_cargo_graph_v48_v63.py",
            "scripts/ci/hia_exact_ci_inputs_current_v48_v63.py",
            "scripts/ci/hia_current_graph_compat_current_v48_v63.py",
            "scripts/ci/hia_current_execution_scope_current_v48_v63.py",
            "scripts/ci/hia_registry_source_snapshot_current_v48_v63.py",
            "scripts/ci/hia_current_inputs_workflow_v48_v63.py",
            "scripts/ci/test_hia_current_cargo_graph_v48_v63.py",
            "scripts/ci/run_generation_current_consumers_v48.py",
            ".github/workflows/generation-current-consumers-v42.yml",
            ".github/workflows/generation-recovery-digests-v47.yml",
            ".github/workflows/hia-current-profiles-v42.yml",
            "scripts/ci/hia_current_workflow_v42.py",
            "scripts/ci/test_hia_current_execution_scope_current_v48_v63.py",
            "scripts/ci/test_hia_exact_ci_inputs_current_v48_v63.py",
            "scripts/ci/test_hia_generation_current_consumers_v48_v63.py",
            "scripts/ci/test_hia_generation_current_join_v48_v63.py",
            "scripts/ci/test_hia_registry_source_snapshot_current_v48_v63.py",
        }
        self.assertEqual(paths(dispatch), paths(old) | additions)
        condition = ("github.repository == 'TrillionniumFoundation/Trillionnium-Chain' && "
                     "github.event.pull_request.number == 949 && github.event.pull_request.draft == true && "
                     "github.event.pull_request.head.repo.full_name == github.repository && "
                     "github.event.pull_request.head.ref == 'feature/chain-hia-native'")
        self.assertEqual(re.findall(r"(?m)^    if: (.+)$", dispatch), [condition])
        self.assertEqual(re.findall(r"(?m)^    if: (.+)$", reusable),
                         [condition + " && inputs.head_sha == github.event.pull_request.head.sha"])
        self.assertEqual(re.findall(r"(?m)^    uses: (.+)$", dispatch), ["./" + g.RUNNERS[-1]])
        self.assertIn("      head_sha: ${{ github.event.pull_request.head.sha }}\n", dispatch)
        self.assertIn("    types: [opened, reopened, synchronize]\n    branches: [main]\n", dispatch)
        self.assertIn("on:\n  workflow_call:\n    inputs:\n      head_sha:\n", reusable)
        for text in (dispatch, reusable):
            self.assertEqual(text.count("permissions:\n  contents: read\n"), 1)
            self.assertNotIn("continue-on-error:", text)
            self.assertNotIn("secrets:", text)
        self.assertEqual(re.findall(r"(?m)^          - runner: (.+)$", reusable), ["ubuntu-24.04", "ubuntu-24.04-arm"])
        self.assertEqual(re.findall(r"(?m)^            arch: (.+)$", reusable), ["X64", "ARM64"])
        self.assertIn("          pin=" + g.OLD + "\n", reusable)
        self.assertIn(g.OLD_TREE, reusable)
        self.assertIn("      RUSTUP_TOOLCHAIN: \"1.95.0\"\n", reusable)
        self.assertIn('          hia_metadata_bin="$(dirname "$(rustup which --toolchain 1.95.0 cargo)")"\n', reusable)
        self.assertIn('          printf \'%s\\n\' "$hia_metadata_bin" >> "$GITHUB_PATH"\n', reusable)
        self.assertIn('            --head "$HIA_DIAGNOSTIC_HEAD" --metadata-output "$results/controls"\n', reusable)
        self.assertIn("          persist-credentials: false\n", reusable)
        for path in ("hia/qualification/current-cargo-graph-v62", "hia/qualification/current-cargo-graph-v60",
                     "hia/qualification/current-cargo-graph-v58", "hia/platform/mempool_durable_batch_v1",
                     "hia/platform/mempool_terminal_gc_v1", "hia/platform/mempool_durable_node_v1",
                     "hia/platform/worker_proc_identity_callable_v1", "hia/platform/worker_proc_identity_consumer_v1",
                     "hia/platform/worker_proc_children_callable_v1", "hia/platform/worker_proc_children_consumer_v1",
                     "hia/qualification/current-cargo-graph-v61", ".github/workflow-history/current-cargo-v62",
                     "hia/src/codec", "hia/src/worker_agent", "hia/tests", "hia/tools", "config/systemd"):
            self.assertIn("            " + path + "\n", reusable)
        self.assertIn("trillionnium tests/fuzz scripts/ci config/systemd hia/platform/mempool_durable_batch_v1", reusable)
        self.assertIn("scripts/ci/test_hia_exact_ci_graph_v63_observed.py", reusable)
        self.assertIn("scripts/ci/hia_exact_ci_graph_v63.py --mode hosted", reusable)
        self.assertNotIn("python3 -B scripts/ci/hia_exact_ci_graph_v58.py", reusable)
        self.assertNotIn("python3 -B scripts/ci/hia_exact_ci_graph_v60.py", reusable)
        self.assertIn("run finite python3 -B -m unittest test_hia_exact_ci_graph_v63 -v", reusable)
        self.assertIn("run node-cwd python3 -B -m unittest -v hia.tests.test_mempool_durable_node_cwd", reusable)
        self.assertIn("            hia/qualification/current-cargo-graph-v63\n", reusable)
        for path in ("hia/platform/oracle_id_callable_v1", "hia/platform/oracle_id_consumer_v1",
                     "hia/src/control_plane", "hia/src/crypto", "hia/src/oracle"):
            self.assertIn("            " + path + "\n", reusable)
        self.assertEqual(g.ident(g.read_regular(self.root / ".github/workflows/hia-current-cargo-graph-v62.yml"))["sha256"],
                         g.V62_FROZEN[".github/workflows/hia-current-cargo-graph-v62.yml"])
        self.assertNotIn("--candidate", reusable)
        self.assertIn("      - uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n        if: always()\n", reusable)
        self.assertEqual(re.findall(r"uses: (actions/[^\s]+)", reusable),
                         re.findall(r"uses: (actions/[^\s]+)", g.read_regular(self.root / ".github/workflows/hia-current-cargo-graph-v60.yml").decode()))

    def test_clean_checkout_patterns_cover_every_bound_physical_input(self):
        reusable = g.read_regular(self.root / g.RUNNERS[-1]).decode()
        dispatch = g.read_regular(self.root / g.DISPATCHER).decode()
        block = re.findall(r"(?s)          sparse-checkout: \|\n(.*?)          persist-credentials: false", reusable)
        self.assertEqual(len(block), 1)
        current_cones = [line.strip() for line in block[0].splitlines() if line.strip()]
        historical = re.findall(r'(?m)^          git -C "\$old" sparse-checkout set --cone (.+)$', reusable)
        self.assertEqual(len(historical), 1)
        cones = {"old": historical[0].split(), "current": current_cones}
        def covered(path, selected):
            parent = Path(path).parent.as_posix()
            if parent == ".":
                return True
            for directory in selected:
                if path.startswith(directory + "/"):
                    return True
                if parent in {ancestor.as_posix() for ancestor in Path(directory).parents}:
                    return True
            return False
        for period in ("old", "current"):
            names = {name for records in self.binding["maps"][period].values()
                     for name, value in records.items() if value is not None}
            if period == "current":
                names |= set(g.HISTORICAL_AUTHORITIES) | set(g.RUNNERS) | {g.AUTHORITY, g.GRAPHS, g.predecessor.GRAPHS}
                names.add("scripts/project-preflight.sh")
            missing = sorted(path for path in names if not covered(path, cones[period]))
            self.assertEqual(missing, [], period)
        patterns = set(re.findall(r"(?m)^      - (.+)$", dispatch.split("permissions:", 1)[0]))
        for name in set(g.EXTRA_POLICY) | g.CHANGED | g.TARGET_CHANGES | g.TARGET_ADDITIONS:
            with self.subTest(trigger=name):
                self.assertTrue(any(fnmatchcase(name, pattern) for pattern in patterns))


    def test_actual_commands_and_raw_streams_cannot_be_relabelled(self):
        read_commands(self.metadata_output, self.capture, self.root, self.old_root, self.cargo_home)
        for mutation in ("argv", "cwd", "timeout_seconds", "elapsed_seconds", "returncode", "timed_out",
                         "key", "missing", "duplicate"):
            changed = copy.deepcopy(self.capture)
            if mutation == "missing":
                changed["commands"].pop()
            elif mutation == "duplicate":
                changed["commands"].append(copy.deepcopy(changed["commands"][0]))
            else:
                command = next(value for value in changed["commands"] if value["key"] == "current_workspace_all")
                values = {"argv": ["cargo", "metadata"], "cwd": str(self.old_root),
                          "timeout_seconds": 1, "elapsed_seconds": -1, "returncode": 1,
                          "timed_out": True, "key": "unobserved_graph"}
                command[mutation] = values[mutation]
            with self.subTest(mutation=mutation), self.assertRaises((ValueError, KeyError)):
                read_commands(self.metadata_output, changed, self.root, self.old_root, self.cargo_home)
        for field in ("stdout", "stderr"):
            command = next(value for value in self.capture["commands"] if value["key"] == "current_workspace_all")
            path = self.metadata_output / command[field]["path"]
            with self.subTest(stream=field), changed_read(path, lambda raw: raw + b"changed"), self.assertRaises(ValueError):
                read_commands(self.metadata_output, self.capture, self.root, self.old_root, self.cargo_home)

EXPECTED_TEST_METHODS = frozenset((
    "test_actual_commands_and_raw_streams_cannot_be_relabelled",
    "test_actual_eight_graphs_complete_sources_and_archives",
    "test_actual_metadata_normalizers_reject_path_and_identity_corruption",
    "test_added_sources_cannot_exist_in_retained_baseline",
    "test_all_resolve_requires_build_edge_without_replacing_normal_edge",
    "test_authority_graph_and_both_retained_history_bytes_refuse_mutation",
    "test_build_dependency_requires_exact_optional_same_name",
    "test_build_target_path_kind_and_flags_are_exact",
    "test_clean_checkout_patterns_cover_every_bound_physical_input",
    "test_complete_finite_eight_graph_transition",
    "test_complete_frozen_v62_history_has_real_git_ancestry",
    "test_complete_oracle_producer_and_outputs_are_explicitly_bound",
    "test_default_resolve_cannot_activate_candidate",
    "test_exact_manifest_transition_keeps_runtime_dependency",
    "test_exact_source_binding_rejects_manifest_target_and_imported_changes",
    "test_extra_dependency_and_duplicate_owner_are_rejected",
    "test_feature_declarations_and_only_workspace_all_activation",
    "test_feature_default_or_other_edge_is_rejected",
    "test_file_modes_stay_bound_to_the_committed_tree",
    "test_graph_refuses_extra_declarations_activations_edges_and_targets",
    "test_graph_rosters_and_duplicate_identity_refuse",
    "test_lock_and_actual_registry_archive_byte_changes_refuse",
    "test_manifest_extra_default_rename_or_runtime_change_is_rejected",
    "test_manifest_refuses_default_activation_dependency_and_forwarding_changes",
    "test_manifest_roster_lock_and_unrelated_manifest_cannot_change",
    "test_missing_or_extra_graph_is_rejected",
    "test_non_oracle_package_node_and_fuzz_changes_are_rejected",
    "test_normal_sha2_semantics_cannot_change",
    "test_old_baseline_cannot_be_relabelled",
    "test_real_v62_baseline_is_exact_without_relabelling",
    "test_retained_callable_inputs_and_supplemental_roster_are_not_relaxed",
    "test_supplemental_roster_policy_and_presence_are_required",
    "test_target_source_transition_is_exact",
    "test_tool_aliases_unbound_overrides_and_false_hosted_claim_refuse",
    "test_unconfigured_authority_and_duplicate_json_are_refused",
    "test_workflow_preserves_history_guards_complete_sources_and_native_hosts",
    "test_wrong_or_dirty_baseline_and_historical_git_blob_refuse",
))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--candidate", action="store_true",
                        help="local actual generation plus observed controls; never committed qualification")
    parser.add_argument("--metadata-output", type=Path, required=True)
    args = parser.parse_args()
    suite = GraphV63Observed
    suite.root = args.root.resolve(strict=True)
    suite.old_root = args.historical_root.resolve(strict=True)
    suite.cargo_home = args.cargo_home.resolve(strict=True)
    suite.head, suite.candidate = args.head, args.candidate
    g.need(suite.root == ROOT, "observed control source belongs to another checkout")
    g.need(not args.candidate or os.environ.get("GITHUB_ACTIONS") != "true",
           "candidate controls cannot supply hosted qualification")
    g.need(set(unittest.defaultTestLoader.getTestCaseNames(suite)) == EXPECTED_TEST_METHODS,
           "complete observed test method roster differs")
    suite.metadata_output = args.metadata_output.absolute()
    g.core._fresh_output(suite.metadata_output, suite.root, suite.old_root)
    print(json.dumps({"actual_metadata_observations": str(suite.metadata_output),
                      "expected_graph_commands": 8, "expected_test_methods": len(EXPECTED_TEST_METHODS),
                      "candidate_generation_additional_graph_commands": 8 if args.candidate else 0}), flush=True)
    outcome = unittest.TextTestRunner(verbosity=2, resultclass=ObservedResult).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(suite))
    complete = (outcome.wasSuccessful() and not outcome.skipped
                and outcome.testsRun == len(EXPECTED_TEST_METHODS))
    capture_path = suite.metadata_output / "capture.json"
    if capture_path.exists():
        capture = g.strict_json(g.read_regular(capture_path, 8 << 20))
        complete = bool(complete and capture.get("authority_rechecked") is True
                        and capture.get("metadata_command_count") == 8)
        success = ("PASS_V63_CANDIDATE_METADATA_AND_NEGATIVE_CONTROLS_NOT_COMMITTED_QUALIFICATION" if args.candidate
                   else "PASS_V63_ACTUAL_METADATA_AND_NEGATIVE_CONTROLS")
        capture.update(status=success if complete else "FAILED",
                       exact_committed_current_qualified=bool(complete and not args.candidate),
                       tests_run=outcome.testsRun, failures=len(outcome.failures), errors=len(outcome.errors),
                       skipped=len(outcome.skipped), expected_test_methods=len(EXPECTED_TEST_METHODS),
                       expected_test_method_names=sorted(EXPECTED_TEST_METHODS),
                       test_observations=outcome.observations)
        g.core._write_json(capture_path, capture)
    else:
        complete = False
    sys.exit(0 if complete else 1)


if __name__ == "__main__":
    main()
