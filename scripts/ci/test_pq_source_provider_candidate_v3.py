#!/usr/bin/env python3
"""Ordinary offline metadata controls; these do not test cryptographic security."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import check_pq_source_provider_candidate_v3 as gate


class GitObjectControls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
        self.git("init", "--quiet")
        self.git("config", "user.name", "Metadata control")
        self.git("config", "user.email", "metadata-control@example.invalid")
        (self.root / "subject.txt").write_bytes(b"committed version one\n")
        self.commit()

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], env=self.env,
                                       stderr=subprocess.PIPE)

    def commit(self):
        self.git("add", "subject.txt")
        self.git("commit", "--quiet", "-m", "ordinary metadata control")

    def test_read_uses_actual_commit_even_when_working_file_changes(self):
        source = gate.GitSource(self.root)
        (self.root / "subject.txt").write_bytes(b"uncommitted version two\n")
        self.assertEqual(source.read("subject.txt"), b"committed version one\n")
        self.assertEqual(source.identity("subject.txt")["sha256"],
                         gate.digest(b"committed version one\n"))
        source.unchanged_head()

    def test_new_commit_requires_a_new_head_observation(self):
        source = gate.GitSource(self.root)
        (self.root / "subject.txt").write_bytes(b"committed version two\n")
        self.commit()
        self.assertEqual(source.read("subject.txt"), b"committed version one\n")
        with self.assertRaisesRegex(gate.CandidateError, "HEAD changed"):
            source.unchanged_head()
        self.assertEqual(gate.GitSource(self.root).read("subject.txt"), b"committed version two\n")

    def test_absent_committed_path_is_not_filled_from_working_tree(self):
        source = gate.GitSource(self.root)
        (self.root / "later.txt").write_text("not committed")
        with self.assertRaisesRegex(gate.CandidateError, "missing committed path"):
            source.read("later.txt")

    def test_immutable_revision_can_be_read_after_head_moves(self):
        old = self.git("rev-parse", "HEAD").decode().strip()
        (self.root / "subject.txt").write_bytes(b"committed version two\n")
        self.commit()
        source = gate.GitSource(self.root, old)
        self.assertEqual(source.read("subject.txt"), b"committed version one\n")
        self.assertEqual(source.env["GIT_NO_LAZY_FETCH"], "1")
        self.assertEqual(source.env["GIT_TERMINAL_PROMPT"], "0")


class LockAndCoverageControls(unittest.TestCase):
    def test_full_lock_keeps_unselected_packages_and_disambiguated_versions(self):
        lock = b'''version = 4
[[package]]
name = "root"
version = "1.0.0"
dependencies = ["dep 1.0.0", "dep 2.0.0"]
[[package]]
name = "dep"
version = "1.0.0"
[[package]]
name = "dep"
version = "2.0.0"
[[package]]
name = "unselected-target-package"
version = "3.0.0"
'''
        packages, graph = gate.lock_graph(lock)
        self.assertEqual(len(packages), 4)
        self.assertEqual(graph["root 1.0.0 (path)"]["dependencies"],
                         ["dep 1.0.0 (path)", "dep 2.0.0 (path)"])
        self.assertIn("unselected-target-package 3.0.0 (path)", graph)

    def test_unresolved_lock_reference_has_no_inferred_package(self):
        lock = b'version=4\n[[package]]\nname="root"\nversion="1.0.0"\ndependencies=["missing"]\n'
        with self.assertRaisesRegex(gate.CandidateError, "unresolved/ambiguous"):
            gate.lock_graph(lock)

    def test_complete_owner_coverage_includes_names_without_pq_prefix(self):
        path = gate.CRATES + "trnm-release-bundle/src/records.rs"
        roots = (gate.CRATES + "trnm-release-bundle",)
        entry = {"mode": "100644", "kind": "blob", "git_blob": "0" * 40}
        self.assertEqual(gate.check_coverage({path: entry}, {path}, roots), 1)
        with self.assertRaisesRegex(gate.CandidateError, "omitted"):
            gate.check_coverage({path: entry}, set(), roots)

    def test_current_pq_named_source_cannot_be_omitted(self):
        path = gate.CRATES + "trnm-protocol/src/pq_current.rs"
        entry = {"mode": "100644", "kind": "blob", "git_blob": "0" * 40}
        with self.assertRaisesRegex(gate.CandidateError, "omitted"):
            gate.check_coverage({path: entry}, set(), (gate.CRATES + "trnm-protocol/src",))

    def test_missing_covered_directory_is_not_silently_skipped(self):
        with self.assertRaisesRegex(gate.CandidateError, "missing committed PQ source directory"):
            gate.check_coverage({}, set())


def ordinary_metadata_fixture():
    """Small valid dependency metadata, deliberately labelled as synthetic."""
    specs = [("ml-dsa", "0.1.3"), ("hybrid-array", "0.4.0"),
             ("module-lattice", "0.2.6"), ("shake", "0.1.0")]
    packages = {}
    graph = {}
    metadata = {"version": 1, "packages": [], "resolve": {"nodes": []}}
    for name, version in specs:
        package = {"name": name, "version": version, "source": gate.REGISTRY,
                   "checksum": gate.MLDSA_SHA256 if name == "ml-dsa" else "0" * 64}
        ident = gate.package_id(package)
        packages[ident] = package
        graph[ident] = {"checksum": package["checksum"], "dependencies": []}
        features = {"alloc": [], "zeroize": []}
        if name == "ml-dsa":
            features["zeroize"] = ["dep:zeroize", "hybrid-array/zeroize",
                                   "module-lattice/zeroize", "shake/zeroize"]
        metadata["packages"].append({**package, "id": ident, "features": features})
        metadata["resolve"]["nodes"].append({"id": ident, "dependencies": [],
                                               "deps": [], "features": ["alloc", "zeroize"]})
    provider = gate.package_id(packages[metadata["packages"][0]["id"]])
    children = sorted(set(packages) - {provider})
    graph[provider]["dependencies"] = children
    metadata["resolve"]["nodes"][0]["dependencies"] = children
    metadata["resolve"]["nodes"][0]["deps"] = [{"pkg": child} for child in children]
    unused = {"name": "not-selected-for-recorded-target", "version": "1.0.0"}
    packages[gate.package_id(unused)] = unused
    graph[gate.package_id(unused)] = {"checksum": None, "dependencies": []}
    return packages, graph, metadata


class ResolvedFeatureControls(unittest.TestCase):
    def test_target_filtered_metadata_does_not_drop_full_lock_inventory(self):
        packages, graph, metadata = ordinary_metadata_fixture()
        result = gate.check_metadata(json.dumps(metadata).encode(), packages, graph)
        self.assertEqual((len(packages), result["package_count"], result["resolve_node_count"]), (5, 4, 4))
        self.assertFalse(result["native_execution_or_memory_erasure_proved"])

    def test_declared_zeroize_without_resolved_zeroize_is_not_accepted(self):
        packages, graph, metadata = ordinary_metadata_fixture()
        metadata["resolve"]["nodes"][-1]["features"] = ["alloc"]
        with self.assertRaisesRegex(gate.CandidateError, "zeroize not resolved"):
            gate.check_metadata(json.dumps(metadata).encode(), packages, graph)

    def test_metadata_requires_resolve_graph_instead_of_package_declarations_only(self):
        packages, graph, metadata = ordinary_metadata_fixture()
        metadata["resolve"] = None
        with self.assertRaisesRegex(gate.CandidateError, "resolve graph required"):
            gate.check_metadata(json.dumps(metadata).encode(), packages, graph)

    def test_actual_provider_identity_must_match_official_archive_checksum(self):
        packages, graph, metadata = ordinary_metadata_fixture()
        packages = copy.deepcopy(packages)
        packages[metadata["packages"][0]["id"]]["checksum"] = "1" * 64
        with self.assertRaisesRegex(gate.CandidateError, "official 0.1.3"):
            gate.check_metadata(json.dumps(metadata).encode(), packages, graph)


if __name__ == "__main__":
    unittest.main()
