#!/usr/bin/env python3
"""V62 refusal controls whose positive fixture executes eight real Cargo graphs.

Mocks only inject bad inputs into negative tests. They never provide successful
metadata. The immutable qualified phase3 checkout and the exact committed current checkout
must pass source admission before any negative control runs. An explicit local
candidate mode can check frozen, uncommitted source bytes before publication;
it never supplies committed-head qualification and is not used by hosted CI.
"""
from __future__ import annotations

import argparse
import copy
from contextlib import ExitStack, contextmanager
from fnmatch import fnmatchcase
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock

import hia_exact_ci_graph_v62 as g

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


class GraphV62(unittest.TestCase):
    @classmethod
    def admit(cls, root, old_root, head, doc):
        if not cls.candidate:
            return g.verify_documents(root, old_root, head, doc)
        g.need(re.fullmatch("[0-9a-f]{40}", head) is not None
               and g._source_tree_admission(root, old_root) == head,
               "candidate base head differs")
        old, current, maps = g.source_maps(root, old_root, cls.graphs)
        g.need(maps == doc["source_maps"], "frozen candidate source binding differs")
        g.need(g.manifest_transition(old, current) == doc["manifest_transition"], "candidate manifest delta differs")
        locks = {"workspace": g.core.lock_transition(old[g.LOCK], current[g.LOCK], 162),
                 "fuzz": g.core.lock_transition(old[g.FUZZ_LOCK], current[g.FUZZ_LOCK], 142)}
        g.need(locks == doc["registry_transition"], "candidate registry locks differ")
        g.need(g.historical_evidence(root, old_root) == doc["historical_evidence"], "candidate retained history differs")
        current_modes = {}
        for field in ("documents", "targets", "readmes", "extra"):
            for path in maps["current"][field]:
                current_modes[path] = (root / path).stat().st_mode & 0o7777
                g.need(current_modes[path] in (0o600, 0o644, 0o700, 0o755),
                       "candidate input has an unreviewed file mode: " + path)
        runners = {path: g.source_identity(g.read_regular(root / path, 8 << 20))
                   for path in (*g.RUNNERS, g.AUTHORITY, g.GRAPHS)}
        return old, current, {"input_base_head": head, "input_base_tree": g.git(root, "rev-parse", "HEAD^{tree}"),
                              "historical_commit": g.OLD, "historical_tree": g.OLD_TREE,
                              "maps": maps, "runners": runners, "current_modes": current_modes,
                              "exact_committed_current_qualified": False}

    @classmethod
    def setUpClass(cls):
        mode = "uncommitted-candidate-controls" if cls.candidate else "committed-negative-controls"
        cls.capture = g._new_capture(cls.metadata_output, cls.root, cls.old_root, cls.cargo_home, mode)
        cls.capture["requires_exact_committed_current"] = not cls.candidate
        cls.capture["exact_committed_current_qualified"] = False
        try:
            cls.doc, cls.graphs = g.authority(cls.root, cls.old_root)
            cls.old_docs, cls.current_docs, cls.binding = cls.admit(
                cls.root, cls.old_root, cls.head, cls.doc)
            cls.archives = g.archive_union(cls.old_docs, cls.current_docs, cls.cargo_home)
            cls.capture["source_before"] = cls.binding
            cls.capture["registry_archives_before"] = cls.archives
            cls.capture["runner_sources_before"] = g._runner_sources(cls.root, True)
            cls.capture["tools_before"] = g.core._tool_paths()
            cls.capture["versions"] = g.core._versions(cls.metadata_output, cls.capture, cls.root, cls.cargo_home)
            cls.actual_graphs = g.core._actual_graphs(cls.metadata_output, cls.capture, cls.root, cls.old_root, cls.cargo_home)
            if cls.actual_graphs != cls.graphs:
                raise AssertionError("actual locked Cargo metadata differs from V62 authority")
            g.core._readback_commands(cls.metadata_output, cls.capture)
            cls.raw_metadata = {key: g.strict_json(g.read_regular(
                cls.metadata_output / "raw" / (key + ".stdout"), 32 << 20)) for key in g.GRAPH_KEYS}
        except Exception as error:
            cls.capture.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
            g.core._write_json(cls.metadata_output / "capture.json", cls.capture)
            raise

    @classmethod
    def tearDownClass(cls):
        after = cls.admit(cls.root, cls.old_root, cls.head, cls.doc)
        if after != (cls.old_docs, cls.current_docs, cls.binding):
            raise AssertionError("control execution changed source binding")
        cls.capture["source_after"] = cls.binding
        cls.capture["runner_sources_after"] = g._runner_sources(cls.root, True)
        cls.capture["tools_after"] = g.core._tool_paths()
        if (cls.capture["runner_sources_after"] != cls.capture["runner_sources_before"]
                or cls.capture["tools_after"] != cls.capture["tools_before"]):
            raise AssertionError("control execution changed runner/tool identities")
        cls.capture["registry_archives_after"] = g.archive_union(cls.old_docs, cls.current_docs, cls.cargo_home)
        if cls.capture["registry_archives_after"] != cls.archives:
            raise AssertionError("control execution changed locked registry archives")
        g.core._readback_commands(cls.metadata_output, cls.capture)
        g.core._write_json(cls.metadata_output / "capture.json", cls.capture)

    def test_actual_eight_graphs_complete_sources_and_archives(self):
        self.assertEqual(set(self.actual_graphs), g.GRAPH_KEYS)
        self.assertEqual(self.actual_graphs, self.graphs)
        self.assertEqual((len(self.old_docs), len(self.current_docs)), (34, 34))
        self.assertEqual(g.manifest_transition(self.old_docs, self.current_docs), self.doc["manifest_transition"])
        self.assertEqual(g.graph_transition(self.actual_graphs), self.doc["graph_transition"])
        self.assertEqual(self.archives, self.doc["registry_archives"])
        self.assertEqual(len(self.archives["union"]), 165)
        self.assertEqual(g.target_transition(self.binding["maps"]), self.doc["target_transition"])
        self.assertEqual(set(self.doc["target_transition"]["changed"]), g.TARGET_CHANGES)
        self.assertEqual(set(self.doc["target_transition"]["added"]), g.TARGET_ADDITIONS)
        self.assertEqual(self.doc["target_transition"]["removed"], [])
        self.assertEqual(g.supplemental_transition(self.binding["maps"]), self.doc["supplemental_transition"])
        for period in ("old", "current"):
            self.assertEqual(len(self.binding["maps"][period]["targets"]), 482 if period == "old" else 483)
            self.assertEqual(len(self.binding["maps"][period]["readmes"]), 24)
        self.assertFalse(self.doc["native_execution_qualified"])
        self.assertFalse(self.doc["historical_v61_qualifies_current"])
        self.assertFalse(self.doc["v59_authority_used"])
        self.assertEqual(len(g.EXTRA_POLICY), 89)
        self.assertEqual({policy: list(g.EXTRA_POLICY.values()).count(policy)
                          for policy in ("added", "changed", "unchanged")},
                         {"added": 25, "changed": 11, "unchanged": 53})

    def test_feature_declarations_and_only_workspace_all_activation(self):
        executor = "local:crates/trnm-executor@0.1.0"
        for family in ("workspace", "fuzz"):
            for mode in ("default", "all"):
                old, current = (self.graphs[period + "_" + family + "_" + mode] for period in ("old", "current"))
                changes = g.core._row_changes(old, current)
                ids = {executor} if family == "workspace" else set()
                self.assertEqual(set(changes["packages"]["changed"]), ids)
                self.assertEqual(set(changes["nodes"]["changed"]), ids if mode == "all" else set())
                for kind in ("packages", "nodes"):
                    self.assertEqual(changes[kind]["added"], [])
                    self.assertEqual(changes[kind]["removed"], [])
                if family == "fuzz":
                    self.assertEqual(old, current)
                    self.assertFalse(any(entry["name"] == "trnm-executor" for entry in current["packages"]))
                    continue
                self.assertNotIn(g.FEATURE, row(old, "package", executor)["features"])
                self.assertEqual(row(current, "package", executor)["features"][g.FEATURE], [])
                self.assertEqual(row(current, "node", executor)["features"].count(g.FEATURE), int(mode == "all"))


    def test_real_phase3_baseline_is_exact_v61_current_without_relabelling(self):
        retained_doc, retained = g.predecessor.authority(self.old_root)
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
        path = next(iter(g.CHANGED))
        for mutation in ("default", "empty-default", "delete-feature", "rename-feature", "extra-dependency", "wrong-forwarding", "existing-dependency"):
            current = dict(self.current_docs)
            raw = current[path]
            if mutation in ("default", "empty-default"):
                declared = b'[]' if mutation == "empty-default" else b'["' + g.FEATURE.encode() + b'"]'
                self.assertEqual(raw.count(b'[features]\n'), 1)
                raw = raw.replace(b'[features]\n', b'[features]\ndefault = ' + declared + b'\n', 1)
            elif mutation == "delete-feature":
                raw, count = re.subn(rb'(?m)^hia-schedule-native\s*=.*\n', b'', raw)
                self.assertEqual(count, 1)
            elif mutation == "rename-feature":
                raw = raw.replace(g.FEATURE.encode() + b' =', b'unreviewed-feature =', 1)
            elif mutation == "extra-dependency":
                raw += b'\n[dependencies.unreviewed-package]\nversion = "1"\n'
            elif mutation == "wrong-forwarding":
                raw, count = re.subn(rb'(?m)^hia-schedule-native\s*=.*$',
                                    b'hia-schedule-native = ["unreviewed-forwarding"]', raw)
                self.assertEqual(count, 1)
            else:
                raw = raw.replace(b'path = "../trnm-types"', b'path = "../unreviewed-types"', 1)
            self.assertNotEqual(raw, current[path])
            current[path] = raw
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                g.manifest_transition(self.old_docs, current)


    def test_graph_refuses_extra_declarations_activations_edges_and_targets(self):
        for key in sorted(g.GRAPH_KEYS):
            package = ("local:crates/trnm-executor@0.1.0" if "_workspace_" in key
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
        # Even matching edits to both fuzz periods cannot admit an Executor package.
        for mode in ("default", "all"):
            changed = copy.deepcopy(self.graphs)
            for period in ("old", "current"):
                row(changed[period + "_fuzz_" + mode], "package",
                    "local:trillionnium/crates/trnm-mempool@0.1.0")["name"] = "trnm-executor"
            with self.subTest(fuzz_executor=mode), self.assertRaises(ValueError):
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
        for mode, expected in ((0o600, "100644"), (0o644, "100644"), (0o700, "100755"), (0o755, "100755")):
            with self.subTest(accepted_mode=oct(mode)):
                self.assertEqual(g.git_mode_for_source(mode), expected)
        for mode in (False, True, "600", 0, 0o400, 0o640, 0o664, 0o666, 0o777, 0o4755, 0o6755):
            with self.subTest(unsafe_mode=repr(mode)), self.assertRaisesRegex(ValueError, "bytes/mode"):
                g.git_mode_for_source(mode)
        path = g.EXECUTOR_MANIFEST
        root, commit, period = (self.old_root, g.OLD, "old") if self.candidate else (self.root, self.head, "current")
        records = {path: self.doc["source_maps"][period]["documents"][path]}
        g._bind_records(root, commit, records)
        actual = Path.stat
        def altered_mode(mode):
            def changed(value, *args, **kwargs):
                result = actual(value, *args, **kwargs)
                if Path(value) == root / path:
                    fields = list(result)
                    fields[0] = (fields[0] & ~0o7777) | mode
                    return os.stat_result(fields)
                return result
            return changed
        for mode in (0o600, 0o644):
            with self.subTest(committed_nonexecutable=oct(mode)), mock.patch.object(Path, "stat", altered_mode(mode)):
                g._bind_records(root, commit, records)
        for mode in (0o700, 0o755, 0o400, 0o640, 0o664, 0o666, 0o777, 0o4755):
            with self.subTest(refused_mode=oct(mode)), mock.patch.object(Path, "stat", altered_mode(mode)), self.assertRaisesRegex(ValueError, "bytes/mode"):
                g._bind_records(root, commit, records)

    def test_authority_graph_and_both_retained_history_bytes_refuse_mutation(self):
        paths = [g.AUTHORITY, g.GRAPHS, g.predecessor.AUTHORITY, g.predecessor.GRAPHS,
                 g.core.AUTHORITY, g.core.GRAPHS, g.HISTORICAL_WORKFLOW,
                 "scripts/ci/hia_exact_ci_graph_v61.py", "scripts/ci/test_hia_exact_ci_graph_v61.py",
                 ".github/workflows/hia-current-cargo-graph-v61.yml",
                 "hia/qualification/current-cargo-graph-v61/README.md",
                 "scripts/ci/hia_exact_ci_graph_v58.py", "scripts/ci/test_hia_exact_ci_graph_v58.py",
                 ".github/workflows/hia-current-cargo-graph-v58.yml"]
        for path in paths:
            with self.subTest(path=path), changed_read(self.root / path, lambda raw: raw[:-1] + bytes([raw[-1] ^ 1])), self.assertRaises(ValueError):
                g.authority(self.root, self.old_root)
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

        with mock.patch.object(g, "git", side_effect=wrong_blob), self.assertRaisesRegex(ValueError, "original qualified phase3 Git blob"):
            g.historical_evidence(self.root, self.old_root)
        self.assertEqual(reached, [True])

    def test_tool_aliases_unbound_overrides_and_false_hosted_claim_refuse(self):
        with tempfile.TemporaryDirectory(prefix="hia-v62-path-controls-") as temporary:
            folder = Path(temporary)
            actual = folder / "actual"
            actual.write_bytes(b"owned negative fixture")
            linked = folder / "linked"
            linked.symlink_to(actual)
            with self.assertRaises(ValueError):
                g.read_regular(linked)
            alias = folder / "alias"
            alias.symlink_to(folder, target_is_directory=True)
            for output in (self.root / "forbidden-v62-output", self.old_root / "forbidden-v62-output",
                           folder, folder / ".." / "noncanonical-v62-output", alias / "linked-v62-output"):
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
            ".github/workflows/hia-current-cargo-graph-v62.yml",
            "scripts/ci/hia_exact_ci_graph_v62.py",
            "scripts/ci/test_hia_exact_ci_graph_v62.py",
            "config/pon/hia-current-cargo-graph-v62.json",
            "hia/qualification/current-cargo-graph-v62/**",
            ".github/workflows/hia-executor-schedule-native-v1.yml",
            ".github/workflows/hia-mempool-durable-node-v1.yml",
            "config/hia-migration-additions-v2.json",
            "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
            "hia/platform/executor_schedule_native_v1/**",
            "hia/platform/executor_schedule_source_v1/**",
            "hia/platform/executor_schedule_arm_source_v1/**",
            "hia/platform/node_integrated_source_v4/**",
            "hia/src/executor/**",
            "hia/src/math/binary64.hepta",
            "hia/tests/**",
            "hia/tools/check_migration.py",
            "hia/tools/qualify_executor_original.py",
            "scripts/ci/test_hia_current_execution_scope_v48.py",
            "scripts/ci/README-hia-current-execution-v48.md",
            "trillionnium/crates/trnm-executor/build_schedule_native.rs",
            "trillionnium/crates/trnm-executor/native/**",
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
        for path in ("hia/qualification/current-cargo-graph-v62", "hia/qualification/current-cargo-graph-v61",
                     "hia/qualification/current-cargo-graph-v58", "hia/platform/mempool_durable_batch_v1",
                     "hia/platform/mempool_terminal_gc_v1", "hia/platform/mempool_durable_node_v1",
                     "hia/platform/worker_proc_identity_callable_v1", "hia/platform/worker_proc_identity_consumer_v1",
                     "hia/src/codec", "hia/src/worker_agent", "hia/tests", "hia/tools", "config/systemd"):
            self.assertIn("            " + path + "\n", reusable)
        self.assertIn("trillionnium tests/fuzz scripts/ci config/systemd hia/platform/mempool_durable_batch_v1", reusable)
        self.assertIn("scripts/ci/test_hia_exact_ci_graph_v62.py", reusable)
        self.assertIn("scripts/ci/hia_exact_ci_graph_v62.py --mode hosted", reusable)
        self.assertNotIn("python3 -B scripts/ci/hia_exact_ci_graph_v58.py", reusable)
        self.assertNotIn("python3 -B scripts/ci/hia_exact_ci_graph_v61.py", reusable)
        self.assertNotIn("--candidate", reusable)
        self.assertIn("      - uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n        if: always()\n", reusable)
        self.assertEqual(re.findall(r"uses: (actions/[^\s]+)", reusable),
                         re.findall(r"uses: (actions/[^\s]+)", g.read_regular(self.root / ".github/workflows/hia-current-cargo-graph-v61.yml").decode()))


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
        for name in set(g.EXTRA_POLICY) | g.CHANGED | g.TARGET_CHANGES:
            with self.subTest(trigger=name):
                self.assertTrue(any(fnmatchcase(name, pattern) for pattern in patterns))


    def test_custom_build_target_fields_and_extent_are_exact(self):
        for mode in ("default", "all"):
            key = "current_workspace_" + mode
            owner = row(self.graphs[key], "package", g.EXECUTOR)
            self.assertEqual([target for target in owner["targets"] if target["kind"] == ["custom-build"]], [g.BUILD_TARGET])
            for field, value in (("kind", ["lib"]), ("crate_types", ["lib"]), ("name", "unreviewed-build"),
                                 ("src_path", "@workspace/unreviewed.rs"), ("edition", "2018"),
                                 ("doc", True), ("doctest", True), ("test", True)):
                graphs = copy.deepcopy(self.graphs)
                target = next(target for target in row(graphs[key], "package", g.EXECUTOR)["targets"]
                              if target["kind"] == ["custom-build"])
                target[field] = value
                with self.subTest(mode=mode, field=field), self.assertRaises(ValueError):
                    g.graph_transition(graphs)
            for mutation in ("missing", "duplicate"):
                graphs = copy.deepcopy(self.graphs)
                targets = row(graphs[key], "package", g.EXECUTOR)["targets"]
                target = next(target for target in targets if target["kind"] == ["custom-build"])
                if mutation == "missing":
                    targets.remove(target)
                else:
                    targets.append(copy.deepcopy(target))
                with self.subTest(mode=mode, extent=mutation), self.assertRaises(ValueError):
                    g.graph_transition(graphs)

    def test_new_target_and_v48_history_keep_distinct_source_domains(self):
        maps = self.doc["source_maps"]
        self.assertNotIn(g.EXECUTOR_BUILD, maps["old"]["targets"])
        self.assertIsNotNone(maps["current"]["targets"][g.EXECUTOR_BUILD])
        for mutation in ("missing", "historical-added", "unreviewed-added"):
            changed = copy.deepcopy(maps)
            if mutation == "missing":
                changed["current"]["targets"].pop(g.EXECUTOR_BUILD)
            elif mutation == "historical-added":
                changed["old"]["targets"][g.EXECUTOR_BUILD] = changed["current"]["targets"][g.EXECUTOR_BUILD]
            else:
                changed["current"]["targets"]["trillionnium/crates/trnm-executor/unreviewed.rs"] = changed["current"]["targets"][g.EXECUTOR_BUILD]
            with self.subTest(target=mutation), self.assertRaises(ValueError):
                g.target_transition(changed)
        self.assertEqual(g.HISTORICAL_ONLY, {"scripts/ci/hia_current_execution_scope_v48.py"})
        name = next(iter(g.HISTORICAL_ONLY))
        self.assertNotEqual(g.source_identity(g.read_regular(self.root / name)),
                            g.source_identity(g.read_regular(self.old_root / name)))
        evidence = g.historical_evidence(self.root, self.old_root)
        self.assertEqual(evidence[name]["source_domain"], "genuine-v61-baseline")
        with changed_read(self.old_root / name, lambda raw: raw + b"\n"), self.assertRaises(ValueError):
            g.historical_evidence(self.root, self.old_root)
        with changed_read(self.root / name, lambda raw: raw + b"\n"), self.assertRaises(ValueError):
            self.admit(self.root, self.old_root, self.head, self.doc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--candidate", action="store_true", help="local frozen-source controls only; never committed-head qualification")
    parser.add_argument("--metadata-output", type=Path, required=True)
    args = parser.parse_args()
    GraphV62.root = args.root.resolve(strict=True)
    GraphV62.old_root = args.historical_root.resolve(strict=True)
    GraphV62.cargo_home = args.cargo_home.resolve(strict=True)
    GraphV62.head = args.head
    GraphV62.candidate = args.candidate
    g.need(not args.candidate or os.environ.get("GITHUB_ACTIONS") != "true",
           "candidate controls cannot supply hosted qualification")
    GraphV62.metadata_output = args.metadata_output.absolute()
    g.core._fresh_output(GraphV62.metadata_output, GraphV62.root, GraphV62.old_root)
    print(json.dumps({"actual_metadata_observations": str(GraphV62.metadata_output), "expected_graph_commands": 8}), flush=True)
    outcome = unittest.TextTestRunner(verbosity=2, resultclass=ObservedResult).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(GraphV62))
    complete = outcome.wasSuccessful() and not outcome.skipped and outcome.testsRun == 18
    capture_path = GraphV62.metadata_output / "capture.json"
    if capture_path.exists():
        capture = g.strict_json(capture_path.read_bytes())
        success = ("PASS_V62_CANDIDATE_METADATA_AND_NEGATIVE_CONTROLS_NOT_COMMITTED_QUALIFICATION" if args.candidate
                   else "PASS_V62_ACTUAL_METADATA_AND_NEGATIVE_CONTROLS")
        capture.update(status=success if complete else "FAILED",
                       exact_committed_current_qualified=bool(complete and not args.candidate),
                       tests_run=outcome.testsRun, failures=len(outcome.failures), errors=len(outcome.errors),
                       skipped=len(outcome.skipped), expected_test_methods=18,
                       test_observations=outcome.observations)
        g.core._write_json(capture_path, capture)
    sys.exit(0 if complete else 1)


if __name__ == "__main__":
    main()
