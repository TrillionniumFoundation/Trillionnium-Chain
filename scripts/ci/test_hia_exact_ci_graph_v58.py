#!/usr/bin/env python3
"""V58 controls with eight actual Cargo graphs and scoped refusal injections.

Positive admission executes the real locked, offline Cargo command for every
old/current workspace/fuzz default/all combination. Mocks are confined to
negative source or environment controls and never supply a successful graph.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import ExitStack, contextmanager
from unittest import mock

import hia_exact_ci_graph_v58 as g

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_KEYS = {
    period + "_" + family + "_" + mode
    for period in ("old", "current")
    for family in ("workspace", "fuzz")
    for mode in ("default", "all")
}
HISTORICAL_WORKFLOW = "hia/qualification/current-cargo-graph-v56/historical-workflow.yml"
DISPATCHER = ".github/workflows/hia-current-cargo-graph-v56.yml"
REUSABLE = ".github/workflows/hia-current-cargo-graph-v58.yml"
WORKER_BUILD = "trillionnium/crates/trnm-worker-agent/build.rs"


def row(graph, kind, package):
    rows = graph["packages"] if kind == "package" else graph["resolve"]["nodes"]
    found = [value for value in rows if value["id"] == package]
    if len(found) != 1:
        raise AssertionError("test input must have one actual package identity")
    return found[0]


@contextmanager
def changed_read(path, transform):
    """Inject one bad read into a rejection test; keep all other real reads."""
    path = Path(path)
    with ExitStack() as stack:
        for module in (g, g.previous, g.prior, g.v49):
            original = module.read_regular

            def changed(value, limit=4 << 20, original=original):
                raw = original(value, limit)
                return transform(raw) if Path(value) == path else raw

            stack.enter_context(mock.patch.object(module, "read_regular", side_effect=changed))
        yield


class GraphV58(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc, cls.graphs = g.authority(cls.root)
        if set(cls.graphs) != EXPECTED_KEYS:
            raise AssertionError("authority must contain the complete eight actual graphs")
        # Every negative test starts from successful real source admission.
        cls.old_docs, cls.current_docs, cls.binding = g.verify_documents(
            cls.root, cls.old_root, cls.head, cls.doc)
        cls.targets = g.verify_target_transition(cls.root, cls.old_root, cls.head, cls.graphs)
        cls.archives = g.archive_union(cls.old_docs, cls.current_docs, cls.cargo_home)
        cls.raw_metadata = {}
        cls.actual_graphs = {}
        cls.command_records = {}
        cls._command("cargo-version", ["cargo", "--version"], cls.root, 15)
        if cls.command_records["cargo-version"]["stdout_text"].split()[:2] != ["cargo", "1.95.0"]:
            raise AssertionError("actual Cargo must be the pinned 1.95.0 toolchain")
        cls._command("rust-version", ["rustc", "-Vv"], cls.root, 15)
        if "commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860" not in cls.command_records["rust-version"]["stdout_text"]:
            raise AssertionError("actual Rust compiler revision differs")
        for period, root in (("old", cls.old_root), ("current", cls.root)):
            for family, manifest in (("workspace", g.WORKSPACE), ("fuzz", g.FUZZ_MANIFEST)):
                for mode in ("default", "all"):
                    key = period + "_" + family + "_" + mode
                    argv = ["cargo", "metadata", "--locked", "--offline", "--manifest-path",
                            str(root / manifest), "--format-version", "1"]
                    if mode == "all":
                        argv.append("--all-features")
                    raw = cls._command(key, argv, root, 120)
                    metadata = g.strict_json(raw)
                    normalized = (g.v49.normalize(metadata, root / "trillionnium", cls.cargo_home)
                                  if family == "workspace" else
                                  g.normalize_fuzz(metadata, root, cls.cargo_home))
                    if normalized != cls.graphs[key]:
                        raise AssertionError("actual locked Cargo graph differs: " + key)
                    cls.raw_metadata[key] = metadata
                    cls.actual_graphs[key] = normalized

    @classmethod
    def _command(cls, label, argv, root, timeout):
        env = {**os.environ, "CARGO_HOME": str(cls.cargo_home), "CARGO_NET_OFFLINE": "true",
               "LC_ALL": "C", "RUSTUP_TOOLCHAIN": "1.95.0"}
        for name in ("CARGO_TARGET_DIR", "CARGO_BUILD_BUILD_DIR", "CARGO_BUILD_TARGET",
                     "CARGO_ENCODED_RUSTFLAGS", "RUSTFLAGS"):
            env.pop(name, None)
        if any(env.get(name) for name in ("RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER")):
            raise AssertionError("unbound Rust compiler override")
        started = time.time()
        record = {"argv": argv, "cwd": str(root), "timeout_seconds": timeout,
                  "start_unix": started, "attempted_subprocess": True}
        stdout, stderr = b"", b""
        try:
            completed = subprocess.run(argv, cwd=root, env=env, capture_output=True, timeout=timeout)
            stdout, stderr = completed.stdout, completed.stderr
            record["returncode"] = completed.returncode
            record["actual_subprocess"] = True
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b"", error.stderr or b""
            record["timed_out"] = True
            record["actual_subprocess"] = True
            raise
        except OSError as error:
            record["launch_failure"] = {"type": type(error).__name__, "message": str(error)}
            record["actual_subprocess"] = False
            stderr = (type(error).__name__ + ": " + str(error) + "\n").encode()
            raise
        finally:
            record.update(seconds=time.time() - started, stdout=g.ident(stdout), stderr=g.ident(stderr))
            (cls.metadata_output / (label + ".stdout.raw")).write_bytes(stdout)
            (cls.metadata_output / (label + ".stderr.raw")).write_bytes(stderr)
            (cls.metadata_output / (label + ".command.json")).write_text(
                json.dumps(record, sort_keys=True, indent=2) + "\n")
            cls.command_records[label] = {**record, "stdout_text": stdout.decode("utf-8", errors="replace")}
        if completed.returncode:
            raise AssertionError("actual Cargo/Rust command failed: " + label)
        return stdout

    def test_actual_eight_graphs_and_source_archive_bindings(self):
        self.assertEqual(set(self.actual_graphs), EXPECTED_KEYS)
        self.assertEqual(self.actual_graphs, self.graphs)
        self.assertEqual((len(self.old_docs), len(self.current_docs)), (34, 34))
        self.assertEqual({name for name in self.old_docs
                          if self.old_docs[name] != self.current_docs[name]}, {g.WORKER_MANIFEST})
        self.assertEqual(g.manifest_transition(self.old_docs[g.WORKER_MANIFEST],
                                              self.current_docs[g.WORKER_MANIFEST]),
                         self.doc["manifest_transition"])
        self.assertEqual(g.graph_transition(self.actual_graphs), self.doc["graph_transition"])
        self.assertEqual(self.archives, self.doc["registry_archives"])
        self.assertEqual(len(self.archives["union"]), 165)
        self.assertEqual(self.targets, self.doc["target_transition"])
        self.assertEqual(set(self.targets), {WORKER_BUILD})
        for key in ("historical_target_sources", "current_target_sources"):
            self.assertEqual(len(self.doc[key]), 482)
        for period, key in (("historical", "historical_readme_sources"),
                            ("current", "current_readme_sources")):
            self.assertEqual(set(self.doc[key]), set(g.BASE_README_PATHS))
            self.assertEqual(len(self.doc[key]), 24)
            self.assertEqual(self.binding[period + "_readmes"], self.doc[key])
        self.assertEqual(self.doc["historical_readme_sources"], self.doc["current_readme_sources"])
        for family, path, count in (("workspace", g.LOCK, 162), ("fuzz", g.FUZZ_LOCK, 142)):
            self.assertEqual(g.lock_transition(self.old_docs[path], self.current_docs[path], count),
                             self.doc["registry_transition"][family])
        for period in ("old", "current"):
            for mode in ("default", "all"):
                self.assertEqual(len(self.graphs[period + "_workspace_" + mode]["workspace_members"]), 30)
                self.assertEqual(len(self.graphs[period + "_fuzz_" + mode]["workspace_members"]), 1)

    def test_candidate_is_declared_but_not_enabled_by_default(self):
        for mode in ("default", "all"):
            old = self.graphs["old_workspace_" + mode]
            current = self.graphs["current_workspace_" + mode]
            self.assertNotIn(g.FEATURE, row(old, "package", g.WORKER)["features"])
            self.assertEqual(row(current, "package", g.WORKER)["features"][g.FEATURE], [])
            active = row(current, "node", g.WORKER)["features"]
            self.assertEqual(active.count(g.FEATURE), int(mode == "all"))
            changed_packages = {a["id"] for a, b in zip(old["packages"], current["packages"])
                                if a != b}
            changed_nodes = {a["id"] for a, b in zip(old["resolve"]["nodes"], current["resolve"]["nodes"])
                            if a != b}
            self.assertEqual(changed_packages, {g.WORKER})
            self.assertEqual(changed_nodes, {g.WORKER} if mode == "all" else set())
            self.assertEqual(self.graphs["old_fuzz_" + mode], self.graphs["current_fuzz_" + mode])

    def test_inherited_e4ac_graph_remains_separate_from_this_successor(self):
        self.assertFalse(self.doc["historical_v42_v48_v49_v50_v51_v52_v53_v54_v55_v56_qualify_current"])
        self.assertFalse(self.doc["v57_bpro_inert_promoted"])
        self.assertEqual(set(g.BASE_FEATURES), {
            "trnm-worker-agent", "trnm-worker-task-state-boundary",
            "trnm-pon-node", "trnm-sqlite-io-boundary"})
        self.assertNotIn(g.FEATURE, g.BASE_FEATURES["trnm-worker-agent"])
        _, retained = g.predecessor.authority(self.root)
        self.assertEqual(g.baseline_graph_transition(self.graphs, retained),
                         self.doc["baseline_v56_graph_transition"])
        for key in ("old_workspace_default", "old_workspace_all"):
            for feature in (g.FEATURE, "worker-clock-candidate"):
                changed = copy.deepcopy(self.graphs)
                row(changed[key], "package", g.WORKER)["features"][feature] = ["unreviewed"]
                with self.subTest(graph=key, feature=feature), self.assertRaises(ValueError):
                    g.baseline_graph_transition(changed, retained)

    def test_inherited_sha2_build_and_readme_discovery_are_exact(self):
        _, retained = g.predecessor.authority(self.root)
        self.assertEqual({family: len(ids) for family, ids in g.BASE_README_IDS.items()},
                         {"workspace": 23, "fuzz": 12})
        for family in ("workspace", "fuzz"):
            for mode in ("default", "all"):
                key = "old_" + family + "_" + mode
                before = retained["current_" + family + "_" + mode]
                actual = self.graphs[key]
                changed_readmes = {item["id"] for item in actual["packages"]
                                   if item["readme"] != row(before, "package", item["id"])["readme"]}
                self.assertEqual(changed_readmes, g.BASE_README_IDS[family])
                for package in changed_readmes:
                    self.assertIsNone(row(before, "package", package)["readme"])
                    self.assertEqual(row(actual, "package", package)["readme"], "README.md")
                package = sorted(changed_readmes)[0]
                outside = next(item["id"] for item in actual["packages"]
                               if item["source"] is None and item["id"] not in changed_readmes)
                for case, selected, value in (("missing", package, None),
                                              ("wrong-path", package, "../README.md"),
                                              ("outside-roster", outside, "unreviewed.md")):
                    changed = copy.deepcopy(self.graphs)
                    target = row(changed[key], "package", selected)
                    self.assertNotEqual(target["readme"], value)
                    target["readme"] = value
                    with self.subTest(graph=key, readme=case), self.assertRaises(ValueError):
                        g.baseline_graph_transition(changed, retained)
        for mode in ("default", "all"):
            key = "old_workspace_" + mode
            package = row(self.graphs[key], "package", g.WORKER)
            declarations = [value for value in package["dependencies"] if value["name"] == "sha2"]
            self.assertEqual(len(declarations), 2)
            self.assertEqual({value["kind"] for value in declarations}, {None, "build"})
            normal = next(value for value in declarations if value["kind"] is None)
            build = next(value for value in declarations if value["kind"] == "build")
            self.assertEqual(build, {**normal, "kind": "build"})
            self.assertEqual(normal["req"], "^0.10")
            self.assertEqual(normal["features"], [])
            edges = [value for value in row(self.graphs[key], "node", g.WORKER)["deps"]
                     if value["name"] == "sha2"]
            self.assertEqual(len(edges), 1)
            self.assertEqual(edges[0], {"name": "sha2", "pkg": g.SOURCE + "#sha2@0.10.9",
                                       "dep_kinds": sorted([{"kind": None, "target": None},
                                                            {"kind": "build", "target": None}],
                                                           key=g.canonical)})
            for case in ("missing-declaration", "wrong-version", "extra-dependency",
                         "missing-build-kind", "wrong-resolved-version", "extra-dev-kind",
                         "targeted-build-kind"):
                changed = copy.deepcopy(self.graphs)
                dependencies = row(changed[key], "package", g.WORKER)["dependencies"]
                build = next(value for value in dependencies
                             if value["name"] == "sha2" and value["kind"] == "build")
                edge = next(value for value in row(changed[key], "node", g.WORKER)["deps"]
                            if value["name"] == "sha2")
                if case == "missing-declaration":
                    dependencies.remove(build)
                elif case == "wrong-version":
                    build["req"] = "^0.11"
                elif case == "extra-dependency":
                    dependencies.append({**build, "name": "unreviewed-dependency"})
                elif case == "missing-build-kind":
                    edge["dep_kinds"] = [value for value in edge["dep_kinds"] if value["kind"] is None]
                elif case == "wrong-resolved-version":
                    edge["pkg"] = g.SOURCE + "#sha2@0.10.8"
                elif case == "extra-dev-kind":
                    edge["dep_kinds"].append({"kind": "dev", "target": None})
                else:
                    next(value for value in edge["dep_kinds"] if value["kind"] == "build")["target"] = "cfg(windows)"
                with self.subTest(graph=key, sha2=case), self.assertRaises(ValueError):
                    g.baseline_graph_transition(changed, retained)

    def test_manifest_rejects_activation_wiring_and_unrelated_changes(self):
        old, current = self.old_docs[g.WORKER_MANIFEST], self.current_docs[g.WORKER_MANIFEST]
        feature = g.FEATURE.encode()
        needle = feature + b" = []"
        self.assertEqual(current.count(needle), 1)
        self.assertEqual(current.count(b"[features]\n"), 1)
        self.assertNotIn(b"\ndefault =", current)
        cases = {
            "missing-candidate": old,
            "default-activation": current.replace(b"[features]\n", b'[features]\ndefault = ["' + feature + b'"]\n', 1),
            "candidate-dependency": current.replace(needle, feature + b' = ["worker-pidfd-candidate"]'),
            "extra-feature": current.replace(needle, needle + b"\nworker-unreviewed-candidate = []"),
            "package-version": current.replace(b'version = "0.1.0"', b'version = "0.1.1"', 1),
            "duplicate-feature": current.replace(needle, needle + b"\n" + needle),
        }
        for label, changed in cases.items():
            self.assertNotEqual(changed, current)
            with self.subTest(case=label), self.assertRaises(ValueError):
                g.manifest_transition(old, changed)

    def test_locks_and_registry_archive_bytes_are_exact(self):
        for path, count in ((g.LOCK, 162), (g.FUZZ_LOCK, 142)):
            old, current = self.old_docs[path], self.current_docs[path]
            self.assertEqual(old, current)
            for changed in (current + b"\n", current.replace(b'checksum = "', b'checksum = "0', 1)):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    g.lock_transition(old, changed, count)
            with self.subTest(path=path, case="wrong-count"), self.assertRaises(ValueError):
                g.lock_transition(old, current, count + 1)
        actual = g.previous.read_regular
        for filename in ("serde_json-1.0.157.crate", "libfuzzer-sys-0.4.10.crate", "sha2-0.10.9.crate"):
            def mutate(path, limit=4 << 20, filename=filename):
                raw = actual(path, limit)
                return raw[:-1] + bytes([raw[-1] ^ 1]) if Path(path).name == filename else raw
            with self.subTest(archive=filename), mock.patch.object(g.previous, "read_regular", side_effect=mutate), self.assertRaises(ValueError):
                g.archive_union(self.old_docs, self.current_docs, self.cargo_home)

    def test_workspace_graph_rejects_extra_changes_and_wrong_activation(self):
        cases = (
            ("current_workspace_default", "node", g.WORKER,
             lambda item: item["features"].append(g.FEATURE)),
            ("current_workspace_all", "node", g.WORKER,
             lambda item: item["features"].remove(g.FEATURE)),
            ("current_workspace_all", "node", g.WORKER,
             lambda item: item["features"].append(g.FEATURE)),
            ("current_workspace_default", "package", g.WORKER,
             lambda item: item["features"].pop(g.FEATURE)),
            ("current_workspace_all", "package", g.WORKER,
             lambda item: item["features"].update({g.FEATURE: ["worker-pidfd-candidate"]})),
            ("old_workspace_default", "package", g.WORKER,
             lambda item: item["features"].update({g.FEATURE: []})),
            ("current_workspace_all", "package", g.WORKER,
             lambda item: item["targets"].pop()),
            ("current_workspace_default", "package", g.WORKER,
             lambda item: item.update(description="unreviewed metadata")),
            ("current_workspace_all", "node", "local:crates/trnm-types@0.1.0",
             lambda item: item["features"].append("unreviewed-extra-feature")),
        )
        for key, kind, package, mutate in cases:
            changed = copy.deepcopy(self.graphs)
            mutate(row(changed[key], kind, package))
            with self.subTest(graph=key, kind=kind, package=package), self.assertRaises(ValueError):
                g.graph_transition(changed)

    def test_graph_key_rosters_duplicates_and_fuzz_changes_refuse(self):
        for key in sorted(EXPECTED_KEYS):
            changed = copy.deepcopy(self.graphs)
            del changed[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                g.graph_transition(changed)
        changed = copy.deepcopy(self.graphs)
        changed["unreviewed_graph"] = copy.deepcopy(changed["current_workspace_default"])
        with self.assertRaises(ValueError):
            g.graph_transition(changed)
        for family in ("workspace", "fuzz"):
            for mode in ("default", "all"):
                key = "current_" + family + "_" + mode
                for case in ("duplicate-package", "duplicate-node", "member", "root-path"):
                    changed = copy.deepcopy(self.graphs)
                    graph = changed[key]
                    if case == "duplicate-package":
                        graph["packages"].append(copy.deepcopy(graph["packages"][0]))
                    elif case == "duplicate-node":
                        graph["resolve"]["nodes"].append(copy.deepcopy(graph["resolve"]["nodes"][0]))
                    elif case == "member":
                        graph["workspace_members"].clear()
                    else:
                        graph["workspace_root"] = "@repository/unreviewed"
                    with self.subTest(graph=key, case=case), self.assertRaises(ValueError):
                        g.graph_transition(changed)
        for mode in ("default", "all"):
            changed = copy.deepcopy(self.graphs)
            row(changed["current_fuzz_" + mode], "package", g.FUZZ_ID)["version"] = "0.0.1"
            with self.subTest(fuzz_mode=mode), self.assertRaises(ValueError):
                g.graph_transition(changed)

    def test_actual_metadata_rejects_paths_duplicates_and_incomplete_members(self):
        for key, metadata in self.raw_metadata.items():
            root = self.old_root if key.startswith("old_") else self.root
            family = "workspace" if "_workspace_" in key else "fuzz"
            normalize = (lambda value: g.v49.normalize(value, root / "trillionnium", self.cargo_home)) if family == "workspace" else (lambda value: g.normalize_fuzz(value, root, self.cargo_home))
            for case in ("duplicate-package", "duplicate-node", "target-outside-owner", "member", "noncanonical-target-dir"):
                changed = copy.deepcopy(metadata)
                if case == "duplicate-package":
                    changed["packages"].append(copy.deepcopy(changed["packages"][0]))
                elif case == "duplicate-node":
                    changed["resolve"]["nodes"].append(copy.deepcopy(changed["resolve"]["nodes"][0]))
                elif case == "target-outside-owner":
                    next(item for item in changed["packages"] if item["source"] is None)["targets"][0]["src_path"] = "/unrelated/source.rs"
                elif case == "member":
                    changed["workspace_members"].clear()
                else:
                    changed["target_directory"] = "/unrelated/target"
                with self.subTest(graph=key, case=case), self.assertRaises(ValueError):
                    normalize(changed)

    def test_authority_and_normalized_payload_mutations_refuse(self):
        for name in (g.AUTHORITY, g.GRAPHS):
            with self.subTest(path=name), changed_read(self.root / name, lambda raw: raw[:-1] + bytes([raw[-1] ^ 1])), self.assertRaises(ValueError):
                g.authority(self.root)

    def test_current_historical_documents_and_retained_workflow_mutations_refuse(self):
        paths = [source / name for source in (self.root, self.old_root)
                 for name in (g.WORKER_MANIFEST, g.LOCK, g.FUZZ_LOCK, g.FUZZ_MANIFEST,
                              "trillionnium/crates/trnm-bench/README.md", "tests/fuzz/README.md")]
        paths.append(self.root / HISTORICAL_WORKFLOW)
        for path in paths:
            with self.subTest(path=str(path)), changed_read(path, lambda raw: raw + b"\n"), self.assertRaises(ValueError):
                g.verify_documents(self.root, self.old_root, self.head, self.doc)
        with self.assertRaises(ValueError):
            g.verify_documents(self.root, self.old_root, "0" * 40, self.doc)

    def test_worker_build_and_unchanged_target_mutations_refuse(self):
        for path in (self.root / WORKER_BUILD, self.old_root / WORKER_BUILD,
                     self.root / "trillionnium/crates/trnm-bench/src/main.rs"):
            with self.subTest(path=str(path)), changed_read(path, lambda raw: raw + b"\n"), self.assertRaises(ValueError):
                g.verify_target_transition(self.root, self.old_root, self.head, self.graphs)

    def test_obsolete_workflow_and_wrong_historical_git_blob_refuse(self):
        original = g.git
        obsolete = g.predecessor.OLD_WORKFLOW
        reached = []

        def restored_workflow(root, *args, raw=False):
            if Path(root) == self.root and args == ("ls-tree", self.head, obsolete):
                reached.append("obsolete-current")
                return "100644 blob " + "0" * 40 + "\t" + obsolete
            return original(root, *args, raw=raw)

        with mock.patch.object(g, "git", side_effect=restored_workflow), self.assertRaisesRegex(ValueError, "obsolete V55"):
            g.verify_documents(self.root, self.old_root, self.head, self.doc)
        self.assertEqual(reached, ["obsolete-current"])

        for mutation in ("different-blob", "missing-original"):
            reached = []

            def wrong_original(root, *args, raw=False):
                observed = original(root, *args, raw=raw)
                if (Path(root) != self.old_root or args[:4] != ("ls-tree", "-rz", g.OLD, "--")
                        or not raw or DISPATCHER not in args[4:]):
                    return observed
                lines = observed.split(b"\0")
                target = b"\t" + DISPATCHER.encode()
                matches = [index for index, line in enumerate(lines) if line.endswith(target)]
                self.assertEqual(len(matches), 1)
                index = matches[0]
                if mutation == "different-blob":
                    metadata, path = lines[index].split(b"\t", 1)
                    mode, kind, _ = metadata.split()
                    lines[index] = b" ".join((mode, kind, b"0" * 40)) + b"\t" + path
                else:
                    del lines[index]
                changed = b"\0".join(lines)
                self.assertNotEqual(changed, observed)
                reached.append(mutation)
                return changed

            with self.subTest(case=mutation), mock.patch.object(g, "git", side_effect=wrong_original), self.assertRaisesRegex(ValueError, "original e4ac Git blob"):
                g.historical_evidence(self.root, head=self.head, old_root=self.old_root)
            self.assertEqual(reached, [mutation])

    def test_workflow_routing_preserves_archives_guards_and_native_matrix(self):
        historical = g.read_regular(self.root / HISTORICAL_WORKFLOW)
        self.assertEqual((len(historical), hashlib.sha256(historical).hexdigest()),
                         (7526, "c4726ff7802e4b90f2b4d24efb133b64d486c067dea6d606d057b307d361f979"))
        old = historical.decode()
        dispatch = g.read_regular(self.root / DISPATCHER).decode()
        reusable = g.read_regular(self.root / REUSABLE).decode()
        paths = lambda text: set(re.findall(r"(?m)^      - (.+)$", text.split("permissions:", 1)[0]))
        additions = {REUSABLE, "scripts/ci/hia_exact_ci_graph_v58.py", "scripts/ci/test_hia_exact_ci_graph_v58.py",
                     "config/pon/hia-current-cargo-graph-v58.json", "hia/qualification/current-cargo-graph-v58/**",
                     "hia/qualification/current-cargo-graph-v57-bpro-inert-20261224/**",
                     "trillionnium/crates/**/README.md"}
        self.assertEqual(paths(dispatch), paths(old) | additions)
        self.assertIn("    types: [opened, reopened, synchronize]\n    branches: [main]\n", dispatch)
        condition = ("github.repository == 'TrillionniumFoundation/Trillionnium-Chain' && "
                     "github.event.pull_request.number == 949 && github.event.pull_request.draft == true && "
                     "github.event.pull_request.head.repo.full_name == github.repository && "
                     "github.event.pull_request.head.ref == 'feature/chain-hia-native'")
        self.assertEqual(re.findall(r"(?m)^    if: (.+)$", dispatch), [condition])
        self.assertEqual(re.findall(r"(?m)^    if: (.+)$", reusable),
                         [condition + " && inputs.head_sha == github.event.pull_request.head.sha"])
        self.assertEqual(re.findall(r"(?m)^    uses: (.+)$", dispatch), ["./" + REUSABLE])
        self.assertIn("      head_sha: ${{ github.event.pull_request.head.sha }}\n", dispatch)
        self.assertIn("on:\n  workflow_call:\n    inputs:\n      head_sha:\n", reusable)
        self.assertIn("        required: true\n        type: string\n", reusable)
        for text in (dispatch, reusable):
            self.assertEqual(text.count("permissions:\n  contents: read\n"), 1)
            self.assertNotIn("continue-on-error:", text)
            self.assertNotIn("secrets:", text)
        self.assertEqual(re.findall(r"(?m)^          - runner: (.+)$", reusable),
                         ["ubuntu-24.04", "ubuntu-24.04-arm"])
        self.assertEqual(re.findall(r"(?m)^            arch: (.+)$", reusable), ["X64", "ARM64"])
        self.assertIn("    timeout-minutes: 20\n", reusable)
        self.assertIn('      RUSTUP_TOOLCHAIN: "1.95.0"\n', reusable)
        self.assertIn("      HIA_DIAGNOSTIC_HEAD: ${{ inputs.head_sha }}\n", reusable)
        self.assertIn("          ref: ${{ inputs.head_sha }}\n", reusable)
        self.assertIn("          persist-credentials: false\n", reusable)
        self.assertIn("            hia/qualification/current-cargo-graph-v57-bpro-inert-20261224\n", reusable)
        self.assertIn('          hia_metadata_bin="$(dirname "$(rustup which --toolchain 1.95.0 cargo)")"\n', reusable)
        self.assertIn('          test -x "$hia_metadata_bin/cargo"\n', reusable)
        self.assertIn('          test -x "$hia_metadata_bin/rustc"\n', reusable)
        self.assertIn('          printf \'%s\\n\' "$hia_metadata_bin" >> "$GITHUB_PATH"\n', reusable)
        self.assertEqual(re.findall(r"uses: (actions/[^\s]+)", reusable),
                         re.findall(r"uses: (actions/[^\s]+)", old))
        self.assertIn("      - uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n        if: always()\n", reusable)
        self.assertIn("          pin=" + g.OLD + "\n", reusable)
        self.assertIn("python3 -B scripts/ci/test_hia_exact_ci_graph_v58.py", reusable)
        self.assertIn("python3 -B scripts/ci/hia_exact_ci_graph_v58.py --mode hosted", reusable)
        self.assertNotIn("python3 -B scripts/ci/hia_exact_ci_graph_v56.py", reusable)

    def test_local_aliases_size_limits_and_unhosted_claim_refuse(self):
        with tempfile.TemporaryDirectory(prefix="hia-v58-path-control-") as temporary:
            folder = Path(temporary)
            actual = folder / "actual"
            actual.write_bytes(b"owned control")
            linked = folder / "linked"
            linked.symlink_to(actual)
            with self.assertRaises(ValueError):
                g.read_regular(linked)
            with self.assertRaises(ValueError):
                g.read_regular(actual, 1)
            hard = folder / "hard"
            os.link(actual, hard)
            with self.assertRaises(ValueError):
                g.read_regular(hard)
            proxy = folder / "rustup"
            proxy.write_bytes(b"owned negative tool-identity fixture\n")
            proxy.chmod(0o755)
            for name in ("cargo", "rustc"):
                (folder / name).symlink_to(proxy)
            with mock.patch.dict(os.environ, {"PATH": str(folder)}), self.assertRaises(ValueError):
                g._tool_paths()
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}), self.assertRaises(ValueError):
            g.prior.hosted_binding(self.root, self.head, "hosted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--metadata-output", type=Path)
    args = parser.parse_args()
    GraphV58.root = args.root.resolve(strict=True)
    GraphV58.old_root = args.historical_root.resolve(strict=True)
    GraphV58.cargo_home = args.cargo_home.resolve(strict=True)
    GraphV58.head = args.head
    if args.metadata_output is not None:
        output = args.metadata_output.absolute()
    elif os.environ.get("RUNNER_TEMP"):
        output = Path(os.environ["RUNNER_TEMP"]).absolute() / "hia-v58-results/controls"
    else:
        output = Path(tempfile.mkdtemp(prefix="hia-v58-controls-")) / "observations"
    if (output.resolve(strict=False) != output or output.exists()
            or output == GraphV58.root or GraphV58.root in output.parents
            or output == GraphV58.old_root or GraphV58.old_root in output.parents):
        raise ValueError("controls require a fresh external observation directory")
    output.mkdir(parents=True, mode=0o700)
    GraphV58.metadata_output = output
    print(json.dumps({"actual_metadata_observations": str(output), "expected_graph_commands": 8}), flush=True)
    outcome = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(GraphV58))
    sys.exit(0 if outcome.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
