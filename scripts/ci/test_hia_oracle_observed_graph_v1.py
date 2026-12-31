#!/usr/bin/env python3
"""Finite graph, real-file source and acceptance-routing controls; no Cargo."""
from __future__ import annotations

import copy
import hashlib
import itertools
import json
import lzma
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import types
import unittest
from unittest.mock import patch

import hia_oracle_observed_relation_v1 as relation
import hia_current_cargo_graph_v48_oracle_observed_v1 as current
import run_oracle_observed_metadata_v1 as runner

ROOT = Path(__file__).resolve().parents[2]


class CompleteGraphs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.relation_raw = (ROOT / relation.RELATION).read_bytes()
        cls.archive_raw = (ROOT / relation.ARCHIVE).read_bytes()
        cls.doc = relation.load_relation(cls.relation_raw)
        cls.old = relation.read_retained_graphs(cls.archive_raw, cls.doc)
        cls.expected = relation.expected_graphs(cls.old, cls.doc)
        cls.explicit = relation.expected_explicit_graphs(cls.expected, cls.doc)

    def test_complete_old_twenty_have_exact_fixed_raw_and_graph_identities(self):
        self.assertEqual(len(self.old), 20)
        self.assertEqual(set(self.old), relation.TWENTY)
        for name, graph in self.old.items():
            self.assertEqual(relation.identity(relation.canonical(graph)),
                             self.doc["retained_graph_identities"][name])

    def test_complete_twenty_successors_have_exact_full_graph_identities(self):
        self.assertEqual(len(self.expected), 20)
        for key, graph in self.expected.items():
            self.assertEqual(relation.compare_normalized(graph, self.expected, key),
                             self.doc["current_graph_identities"][key])
        for key in ("fuzz_default", "fuzz_all"):
            self.assertEqual(self.old[key], self.expected[key])

    def test_original_sixteen_actual_commands_are_retained(self):
        old = self.doc["retained_public_generation"]
        self.assertEqual(old["head"], "010f1261d7afa6de31965a71b9ad878f9a0c4060")
        self.assertEqual(set(old["commands"]), relation.PAIRS)
        for label, row in old["commands"].items():
            command = row["command"]
            self.assertEqual(command["timeout_seconds"], 60)
            self.assertEqual(command["exit_code"], 0)
            self.assertIs(command["timed_out"], False)
            self.assertEqual(row["normalized"], self.doc["retained_graph_identities"]["generation/" + label])
            self.assertEqual(set(row["files"]), {"command.json", "stdout.raw", "stderr.raw"})

    def test_all_sixteen_explicit_graphs_keep_normal_sha2_and_add_only_build_kind(self):
        self.assertEqual(set(self.explicit), relation.PAIRS)
        for label, graph in self.explicit.items():
            self.assertEqual(relation.identity(relation.canonical(graph)),
                             self.doc["explicit_oracle_graph_identities"][label])
            node = relation.one(graph["resolve"]["nodes"], "id", relation.ORACLE, "Oracle node")
            self.assertEqual(node["features"], [relation.FEATURE])
            dependency = relation.one(node["deps"], "pkg", relation.SHA2, "sha2 dependency")
            self.assertEqual(dependency["dep_kinds"],
                             sorted([{"kind": None, "target": None}, {"kind": "build", "target": None}],
                                    key=relation.canonical))
            self.assertEqual(node["dependencies"].count(relation.SHA2), 1)

    def test_each_old_graph_refuses_changed_complete_preimage(self):
        for key in sorted(self.old):
            with self.subTest(key=key):
                altered = dict(self.old)
                altered[key] = copy.deepcopy(self.old[key])
                altered[key]["metadata"] = {"unreviewed": True}
                with self.assertRaisesRegex(ValueError, "predecessor differs"):
                    relation.expected_graphs(altered, self.doc)

    def test_each_current_graph_refuses_an_unrelated_field_even_with_same_counts(self):
        for key in sorted(self.expected):
            with self.subTest(key=key):
                altered = copy.deepcopy(self.expected[key])
                altered["metadata"] = {"unreviewed": True}
                with self.assertRaisesRegex(ValueError, "complete actual metadata graph differs"):
                    relation.compare_normalized(altered, self.expected, key)

    def test_wrong_or_duplicate_package_identity_is_refused(self):
        old = copy.deepcopy(self.old["workspace_default"])
        row = relation.one(old["packages"], "id", relation.ORACLE, "Oracle package")
        old["packages"].append(copy.deepcopy(row))
        with self.assertRaisesRegex(ValueError, "exactly one"):
            relation.expected_current_graph(old, "workspace", "default")
        row["id"] = "local:crates/not-oracle@0.1.0"
        old["packages"].pop()
        with self.assertRaisesRegex(ValueError, "exactly one"):
            relation.expected_current_graph(old, "workspace", "default")

    def test_no_count_only_or_boolean_type_projection(self):
        for field in ("version", "metadata"):
            altered = copy.deepcopy(self.expected["workspace_default"])
            altered[field] = False
            with self.assertRaises(ValueError):
                relation.compare_normalized(altered, self.expected, "workspace_default")

    def test_explicit_sha2_normal_edge_cannot_be_removed_or_retyped(self):
        for kind in ("build", "dev", "normal"):
            graph = copy.deepcopy(self.expected["generation/default"])
            node = relation.one(graph["resolve"]["nodes"], "id", relation.ORACLE, "Oracle node")
            dep = relation.one(node["deps"], "pkg", relation.SHA2, "sha2 dependency")
            dep["dep_kinds"] = [{"kind": kind, "target": None}]
            with self.assertRaisesRegex(ValueError, "normal dependency differs"):
                relation.expected_explicit_graph(graph)

    def test_unexpected_prior_feature_selection_refuses_explicit_projection(self):
        graph = copy.deepcopy(self.expected["generation/default"])
        relation.one(graph["resolve"]["nodes"], "id", relation.ORACLE, "Oracle node")["features"] = ["other"]
        with self.assertRaisesRegex(ValueError, "unexpected Oracle feature"):
            relation.expected_explicit_graph(graph)

    def test_fixed_relation_bytes_and_duplicate_json_are_refused(self):
        changed = copy.deepcopy(self.doc)
        changed["source_entry_count"] = 705
        with self.assertRaisesRegex(ValueError, "complete input identity"):
            relation.load_relation(json.dumps(changed).encode())
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            relation.strict_json(b'{"x":1,"x":2}')
        with self.assertRaises(ValueError):
            relation.strict_json(b'{"x":NaN}')

    def test_archive_truncation_bitflip_and_additional_frame_are_refused(self):
        for raw in (self.archive_raw[:-1], b"x" + self.archive_raw[1:], self.archive_raw + lzma.compress(b"{}")):
            with self.subTest(bytes=len(raw)), self.assertRaises(ValueError):
                relation.read_retained_graphs(raw, self.doc)

    def test_decompressor_refuses_trailing_frame_even_under_matching_transport_pin(self):
        raw = self.archive_raw + lzma.compress(b"{}")
        doc = copy.deepcopy(self.doc)
        doc["retained_twenty_archive"].update(relation.identity(raw))
        with self.assertRaisesRegex(ValueError, "payload differs"):
            relation.read_retained_graphs(raw, doc)

    def test_missing_or_extra_old_or_generation_graph_is_refused(self):
        old = dict(self.old)
        old.pop("generation/default")
        with self.assertRaisesRegex(ValueError, "roster differs"):
            relation.expected_graphs(old, self.doc)
        old["unreviewed"] = self.old["generation/default"]
        with self.assertRaisesRegex(ValueError, "roster differs"):
            relation.expected_graphs(old, self.doc)
        current_graphs = dict(self.expected)
        current_graphs.pop("generation/default")
        with self.assertRaisesRegex(ValueError, "roster differs"):
            relation.expected_explicit_graphs(current_graphs, self.doc)

    def test_composed_source_maps_require_real_v64_two_leaf_predecessor(self):
        v64 = copy.deepcopy(self.doc["source_fields"])
        v64.pop("oracle_observed_additions")
        for name, row in self.doc["oracle_existing_changes"].items():
            for field in row["fields"]:
                v64[field][name] = copy.deepcopy(row["before"])
        self.assertEqual(len(relation.merge_fields(v64)), 688)
        mapped = relation.source_maps(v64, self.doc)
        self.assertEqual(mapped, self.doc["source_fields"])
        self.assertEqual(len(relation.merge_fields(mapped)), 704)
        for name, row in self.doc["public_m14_changes"].items():
            altered = copy.deepcopy(v64)
            altered["extra"][name] = copy.deepcopy(row["before"])
            with self.assertRaisesRegex(ValueError, "genuine V64 M14 successor"):
                relation.source_maps(altered, self.doc)

    def test_fifteen_preimages_and_source_rosters_are_strict(self):
        v64 = copy.deepcopy(self.doc["source_fields"])
        v64.pop("oracle_observed_additions")
        for name, row in self.doc["oracle_existing_changes"].items():
            for field in row["fields"]:
                v64[field][name] = copy.deepcopy(row["before"])
        for name, row in self.doc["oracle_existing_changes"].items():
            altered = copy.deepcopy(v64)
            for field in row["fields"]:
                altered[field][name]["sha256"] = "0" * 64
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "source predecessor differs"):
                relation.source_maps(altered, self.doc)
        altered = copy.deepcopy(v64)
        name = next(iter(altered["documents"]))
        altered["documents"][name + ".extra"] = altered["documents"].pop(name)
        with self.assertRaises(ValueError):
            relation.source_maps(altered, self.doc)

    def test_all_thirty_six_command_specs_preserve_original_cwd_features_and_budgets(self):
        root = Path("/source/checkpoint")
        cargo = Path("/rust/1.95/bin/cargo")
        specs = runner.original_command_plan(root, cargo)
        self.assertEqual(len(specs), 36)
        self.assertEqual([row["timeout_seconds"] for row in specs], [120] * 4 + [60] * 32)
        self.assertEqual({row["cwd"] for row in specs[:4]}, {str(root)})
        self.assertEqual({row["cwd"] for row in specs[4:]}, {str(root / "trillionnium")})
        originals = {row["pair"]: row for row in specs if row["group"] == "original-sixteen"}
        explicit = {row["pair"]: row for row in specs if row["group"] == "explicit-candidate-sixteen"}
        self.assertEqual(set(originals), relation.PAIRS)
        self.assertEqual(set(explicit), relation.PAIRS)
        for label, original in originals.items():
            old = original["argv"]
            new = explicit[label]["argv"]
            if "--features" in old:
                expected = list(old)
                expected[-1] += ",trnm-oracle/" + relation.FEATURE
            else:
                expected = old + ["--features", "trnm-oracle/" + relation.FEATURE]
            self.assertEqual(new, expected)
            self.assertEqual(old.count("--no-default-features"), int(label != "default"))
        for row in specs[:4]:
            self.assertEqual(row["argv"][:4], ["cargo", "metadata", "--locked", "--offline"])
            self.assertEqual(row["argv"].count("--all-features"), int(row["mode"] == "all"))

    def test_matching_complete_metadata_still_requires_source_policy(self):
        # This is a routing fixture, not a mock public qualification. Normalized
        # graphs act as the synthetic normalizer output; the real admission is
        # deliberately unavailable and must be reached rather than bypassed.
        legacy = types.SimpleNamespace(require_unique_metadata_entries=lambda value: None,
            observed=types.SimpleNamespace(core=types.SimpleNamespace(
                v49=types.SimpleNamespace(normalize=lambda value, *args: value),
                previous=types.SimpleNamespace(normalize_fuzz=lambda value, *args: value))))
        graph = {"schema": current.SCHEMA, "producer_head": "0" * 40}
        with patch.object(current, "backends", return_value=legacy), \
                patch.object(current, "admit", side_effect=ValueError("real policy unavailable")) as actual:
            with self.assertRaisesRegex(ValueError, "real policy unavailable"):
                current.validate_metadata_set(ROOT, graph, self.expected, ROOT,
                                              explicit_metadata=self.explicit)
        self.assertEqual(actual.call_count, 1)

    def test_matching_complete_metadata_requires_second_source_replay(self):
        legacy = types.SimpleNamespace(require_unique_metadata_entries=lambda value: None,
            observed=types.SimpleNamespace(core=types.SimpleNamespace(
                v49=types.SimpleNamespace(normalize=lambda value, *args: value),
                previous=types.SimpleNamespace(normalize_fuzz=lambda value, *args: value))))
        graph = {"schema": current.SCHEMA, "producer_head": "0" * 40}
        with patch.object(current, "backends", return_value=legacy), \
                patch.object(current, "admit", side_effect=[graph, ValueError("second policy failed")]) as actual:
            with self.assertRaisesRegex(ValueError, "second policy failed"):
                current.validate_metadata_set(ROOT, graph, self.expected, ROOT,
                                              explicit_metadata=self.explicit)
        self.assertEqual(actual.call_count, 2)


class RealSourceFiles(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="oracle-reader-real-source-")
        self.root = Path(self.temporary.name).resolve()
        self.path = self.root / "source.py"
        self.path.write_bytes(b"immutable test source\n")
        self.path.chmod(0o644)

    def tearDown(self):
        self.temporary.cleanup()

    def tree(self, names=None):
        sources = current.capture_sources(self.root, {"source.py"})
        raw = ("100644 blob " + sources["source.py"]["identity"]["git_blob"] + "\tsource.py\0").encode()
        return sources, raw

    def test_actual_regular_fd_and_full_physical_state_are_retained(self):
        raw, row = current.read(self.path)
        self.assertEqual(raw, b"immutable test source\n")
        self.assertEqual(len(row["physical"]), 9)
        self.assertEqual(row["physical"], current.physical(self.path.stat()))
        self.assertEqual(current.read(self.path)[1], row)

    def test_actual_symlink_and_hardlink_are_refused(self):
        alias = self.root / "alias.py"
        alias.symlink_to(self.path)
        with self.assertRaisesRegex(ValueError, "nonordinary"):
            current.read(alias)
        alias.unlink()
        os.link(self.path, alias)
        with self.assertRaisesRegex(ValueError, "nonordinary"):
            current.read(self.path)

    def test_actual_same_value_same_inode_rewrite_changes_owned_interval(self):
        raw, before = current.read(self.path)
        self.path.write_bytes(raw)
        os.utime(self.path, ns=(self.path.stat().st_atime_ns, before["physical"][5] + 1000000))
        raw_after, after = current.read(self.path)
        self.assertEqual(raw, raw_after)
        self.assertEqual(before["physical"][:2], after["physical"][:2])
        self.assertNotEqual(before, after)

    def test_actual_same_value_replacement_changes_owned_interval(self):
        before = current.capture_sources(self.root, {"source.py"})
        other = self.root / "prepared.py"
        other.write_bytes(self.path.read_bytes())
        other.chmod(0o644)
        os.replace(other, self.path)
        after = current.capture_sources(self.root, {"source.py"})
        self.assertEqual(before["source.py"]["identity"], after["source.py"]["identity"])
        self.assertNotEqual(before, after)

    def test_missing_source_and_relative_escape_refuse(self):
        with self.assertRaises(FileNotFoundError):
            current.capture_sources(self.root, {"absent.py"})
        with self.assertRaisesRegex(ValueError, "escapes"):
            current.capture_sources(self.root, {"../foreign.py"})
        with self.assertRaisesRegex(ValueError, "escapes"):
            current.capture_sources(self.root, {str(self.path)})

    def test_exact_tree_binding_and_mode_refusal_use_real_source(self):
        sources, raw = self.tree()
        with patch.object(current, "git", return_value=raw):
            self.assertEqual(set(current.bind_sources(self.root, "1" * 40, sources)), {"source.py"})
            self.path.chmod(0o755)
            with self.assertRaisesRegex(ValueError, "full mode differ"):
                current.bind_sources(self.root, "1" * 40,
                                     current.capture_sources(self.root, {"source.py"}))

    def test_actual_tree_result_missing_duplicate_extra_kind_and_blob_are_refused(self):
        sources, raw = self.tree()
        bad = [b"", raw + raw, raw + raw.replace(b"source.py", b"extra.py"),
               raw.replace(b" blob ", b" tree "),
               raw.replace(sources["source.py"]["identity"]["git_blob"].encode(), b"0" * 40)]
        for row in bad:
            with self.subTest(row=row), patch.object(current, "git", return_value=row), \
                    self.assertRaises(ValueError):
                current.bind_sources(self.root, "1" * 40, sources)

    def test_source_reader_fd_race_is_refused(self):
        original_open = os.open
        def replace_before_open(path, flags, *args, **kwargs):
            if Path(path) == self.path:
                other = self.root / "other.py"
                other.write_bytes(self.path.read_bytes())
                other.chmod(0o644)
                os.replace(other, self.path)
            return original_open(path, flags, *args, **kwargs)
        with patch.object(current.os, "open", side_effect=replace_before_open), \
                self.assertRaisesRegex(ValueError, "FD admission changed"):
            current.read(self.path)

    def test_real_non_git_tree_cannot_be_admitted(self):
        with self.assertRaises(subprocess.CalledProcessError):
            current.admit(self.root, "1" * 40)
        self.assertFalse((self.root / ".git").exists())

    def test_ambient_git_override_is_rejected_without_git_execution(self):
        for key in current.GIT_OVERRIDES:
            with self.subTest(key=key), patch.dict(os.environ, {key: "/foreign"}), \
                    patch.object(current.subprocess, "check_output") as execute:
                with self.assertRaisesRegex(ValueError, "ambient Git"):
                    current.git(self.root, "rev-parse", "HEAD")
                execute.assert_not_called()

    def test_loaded_module_outside_capture_is_rejected(self):
        legacy = types.SimpleNamespace(observed=types.SimpleNamespace(
            _runner_sources=lambda *args, **kwargs: {"scripts/ci/hia_foreign.py": {}}))
        with self.assertRaisesRegex(ValueError, "escaped the finite source closure"):
            current.loaded_sources(self.root, legacy, {})

    def test_implementation_roster_is_six_exact_distinct_ordinary_paths(self):
        self.assertEqual(len(set(relation.IMPLEMENTATION_PATHS)), 6)
        self.assertEqual(set(relation.IMPLEMENTATION_PATHS), {
            "scripts/ci/hia_oracle_observed_relation_v1.py",
            "scripts/ci/hia_current_cargo_graph_v48_oracle_observed_v1.py",
            "scripts/ci/run_oracle_observed_metadata_v1.py",
            "scripts/ci/test_hia_oracle_observed_graph_v1.py",
            "config/pon/hia-oracle-observed-graph-v1.json",
            "hia/qualification/oracle-observed-graph-v1/retained-twenty-graphs.json.xz"})


class ActualObservationReadback(unittest.TestCase):
    """Real files with explicit unit fixtures; these do not execute Cargo."""
    def fixture(self, root):
        spec = {"name": "unit-observation", "argv": ["cargo", "metadata", "--locked", "--offline"],
                "cwd": "/unit-fixture/checkout", "timeout_seconds": 60}
        command = {"argv": list(spec["argv"]), "cwd": spec["cwd"], "timeout_seconds": 60,
                   "returncode": 0, "timed_out": False, "seconds": 0.01,
                   "stdout": runner.identity(b'{"unit_fixture":true}\n'),
                   "stderr": runner.identity(b"")}
        directory = root / "commands" / spec["name"]
        directory.mkdir(parents=True)
        (directory / "command.json").write_text(json.dumps(command) + "\n")
        (directory / "stdout.raw").write_bytes(b'{"unit_fixture":true}\n')
        (directory / "stderr.raw").write_bytes(b"")
        normalized = root / "normalized" / (spec["name"] + ".json")
        normalized.parent.mkdir()
        normalized.write_bytes(b'{"normalized_unit_fixture":true}\n')
        row = {"specification": spec, "command": command,
               "normalized": runner.identity(normalized.read_bytes())}
        return row, directory, normalized

    def test_real_observation_files_are_read_without_modification(self):
        with tempfile.TemporaryDirectory(prefix="oracle-observation-readback-") as name:
            root = Path(name).resolve()
            row, directory, normalized = self.fixture(root)
            paths = [directory / leaf for leaf in ("command.json", "stdout.raw", "stderr.raw")] + [normalized]
            before = {str(path): runner.read(path)[1] for path in paths}
            self.assertIsNone(runner.readback_metadata_observations(root, [row]))
            self.assertEqual({str(path): runner.read(path)[1] for path in paths}, before)

    def test_changed_missing_or_linked_saved_observations_are_refused(self):
        cases = ("command", "stdout", "stderr", "normalized-change", "normalized-truncate",
                 "normalized-missing", "normalized-symlink", "normalized-hardlink")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix="oracle-observation-refusal-") as name:
                root = Path(name).resolve()
                row, directory, normalized = self.fixture(root)
                if case == "command":
                    changed = {**row["command"], "foreign_field": True}
                    (directory / "command.json").write_text(json.dumps(changed) + "\n")
                elif case in ("stdout", "stderr"):
                    path = directory / (case + ".raw")
                    path.write_bytes(path.read_bytes() + b"changed")
                elif case == "normalized-change":
                    normalized.write_bytes(normalized.read_bytes() + b" ")
                elif case == "normalized-truncate":
                    normalized.write_bytes(normalized.read_bytes()[:-1])
                elif case == "normalized-missing":
                    normalized.unlink()
                elif case == "normalized-symlink":
                    donor = root / "normalized-donor.json"
                    donor.write_bytes(normalized.read_bytes())
                    normalized.unlink()
                    normalized.symlink_to(donor)
                else:
                    os.link(normalized, root / "normalized-alias.json")
                with self.assertRaises((ValueError, FileNotFoundError)):
                    runner.readback_metadata_observations(root, [row])

    def test_saved_terminal_contract_cannot_disagree_with_original_request(self):
        changes = {"argv": ["cargo", "check"], "cwd": "/different-checkout",
                   "timeout_seconds": 61, "returncode": 1, "timed_out": True}
        for field, value in changes.items():
            with self.subTest(field=field), tempfile.TemporaryDirectory(prefix="oracle-command-refusal-") as name:
                root = Path(name).resolve()
                row, directory, normalized = self.fixture(root)
                row["command"][field] = value
                (directory / "command.json").write_text(json.dumps(row["command"]) + "\n")
                with self.assertRaisesRegex(ValueError, "actual original command contract differs"):
                    runner.readback_metadata_observations(root, [row])


if __name__ == "__main__":
    unittest.main()
