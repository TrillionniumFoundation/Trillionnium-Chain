#!/usr/bin/env python3
"""Finite source/Git controls; these are not Cargo or native qualification."""
from __future__ import annotations
import ast
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT, ROOT / "scripts/ci"):
    sys.path.insert(0, str(path))
import hia_current_source_successor_v64 as source


def functions(raw):
    return {node.name: node for node in ast.parse(raw).body
            if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


class FiniteRelation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.relation = source.load_relation(ROOT)
        cls.authority = json.loads((ROOT / source.AUTHORITY).read_bytes())
        cls.before, cls.after = source.anchor_bytes(ROOT, cls.relation)

    def test_genuine_git_endpoints_and_complete_byte_transforms(self):
        source.validate_transition(self.before, self.after, self.relation)
        for name in source.PATHS:
            row = self.relation["changes"][name]
            self.assertEqual(source.apply_edits(self.before[name], row["edits"]), self.after[name])
            self.assertEqual(row["git_mode"], "100644")
            self.assertEqual(row["physical_mode"], "0644")
        self.assertEqual(self.relation["after_parent"], source.BEFORE)
        self.assertEqual(self.relation["after_commit"], source.AFTER)

    def test_exactly_two_of_all_688_entries_change_without_mutating_the_old_authority(self):
        original = copy.deepcopy(self.authority)
        maps = source.source_maps(self.authority, self.relation, self.before, self.after)
        before = self.authority["source_maps"]["current"]
        changed = {(field, name) for field in before for name in before[field]
                   if before[field][name] != maps[field][name]}
        self.assertEqual(changed, {("extra", name) for name in source.PATHS})
        self.assertEqual({key: len(rows) for key, rows in maps.items()}, source.COUNTS)
        self.assertEqual(sum(len(rows) for rows in maps.values()), 688)
        self.assertEqual(self.authority, original)
        self.assertEqual(self.relation["normalized_graph_archive"], original["normalized_graph_archive"])

    def test_actual_current_git_bytes_modes_and_ancestry_are_required(self):
        head = source.git(ROOT, "rev-parse", "HEAD").decode().strip()
        maps, binding = source.admit(ROOT, head, self.authority)
        self.assertEqual(maps, source.source_maps(self.authority, self.relation, self.before, self.after))
        self.assertEqual((binding["retained_source_entries"], binding["changed_source_entries"]), (686, 2))
        self.assertTrue(binding["actual_current_metadata_required"])
        for field in ("graph_observation_changed", "runtime_commands_changed",
                      "historical_native_qualifies_current", "native_execution_qualified",
                      "production_activation"):
            self.assertIs(binding[field], False)

    def test_modified_or_missing_before_and_after_bytes_are_refused(self):
        for period in ("before", "after"):
            for name in source.PATHS:
                left, right = dict(self.before), dict(self.after)
                changed = left if period == "before" else right
                changed[name] = changed[name][:-1] + bytes([changed[name][-1] ^ 1])
                with self.subTest(period=period, path=name), self.assertRaises(ValueError):
                    source.validate_transition(left, right, self.relation)
            left, right = dict(self.before), dict(self.after)
            (left if period == "before" else right).pop(source.PATHS[0])
            with self.assertRaises(ValueError):
                source.validate_transition(left, right, self.relation)
        with self.assertRaises(ValueError):
            source.validate_transition(self.after, self.before, self.relation)

    def test_relation_fields_edits_extra_leaf_and_numeric_coercion_are_bound(self):
        variants = []
        for field in self.relation:
            value = copy.deepcopy(self.relation)
            value.pop(field)
            variants.append(value)
        for field, wrong in (("source_entry_count", 688.0), ("changed_source_entries", True),
                             ("retained_source_entries", 685), ("graph_observation_changed", True),
                             ("runtime_commands_changed", True), ("native_execution_qualified", True)):
            variants.append({**copy.deepcopy(self.relation), field: wrong})
        value = copy.deepcopy(self.relation)
        value["changes"]["unreviewed.py"] = value["changes"][source.PATHS[0]]
        variants.append(value)
        value = copy.deepcopy(self.relation)
        value["changes"][source.PATHS[0]]["edits"].reverse()
        variants.append(value)
        for value in variants:
            with self.subTest(fields=list(value)), self.assertRaises(ValueError):
                source.validate_relation(value)
        row = self.relation["changes"][source.PATHS[0]]["edits"][0]
        for altered in ({**row, "occurrences": True}, {**row, "occurrences": 2},
                        {**row, "old": ""}, {**row, "extra": True}):
            with self.assertRaises(ValueError):
                source.apply_edits(self.before[source.PATHS[0]], [altered])
        with self.assertRaises(ValueError):
            json.loads('{"schema":"one","schema":"two"}', object_pairs_hook=source.unique)

    def test_other_source_and_complete_graph_authority_changes_are_refused(self):
        for field in source.COUNTS:
            value = copy.deepcopy(self.authority)
            name = next(name for name in value["source_maps"]["current"][field]
                        if name not in source.PATHS)
            value["source_maps"]["current"][field][name]["sha256"] = "0" * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                source.source_maps(value, self.relation, self.before, self.after)
        value = copy.deepcopy(self.authority)
        value["normalized_graph_archive"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            source.source_maps(value, self.relation, self.before, self.after)

    def test_four_exact_historical_git_records_and_old_v63_domains(self):
        records = source.historical_git_records(ROOT)
        self.assertEqual(len(records), 4)
        self.assertEqual({(row["revision"], row["path"]) for row in records},
                         {(revision, name) for revision in (source.BEFORE, source.AFTER)
                          for name in source.PATHS})
        for row in records:
            period = "before" if row["revision"] == source.BEFORE else "after"
            self.assertEqual(row["tree"], self.relation[period + "_tree"])
            self.assertEqual({key: row[key] for key in ("bytes", "sha256")},
                             {key: self.relation["changes"][row["path"]][period][key]
                              for key in ("bytes", "sha256")})
        import hia_current_graph_compat_current_v48_v64 as compat
        import hia_exact_ci_inputs_current_v48_v64 as inputs
        old = {"schema": "trnm.generation-current-producer-graph.v48-v63",
               "workspace_members": 30, "registry_packages": 162}
        with self.assertRaises(ValueError):
            compat.profile(old)
        with self.assertRaises(ValueError):
            inputs.producer_schema(old)

    def test_prior_v63_readers_are_byte_frozen(self):
        source.verify_retained_readers(ROOT, self.relation)
        self.assertEqual(set(self.relation["retained_readers"]), {
            "scripts/ci/hia_current_cargo_graph_v48_v63.py",
            "scripts/ci/hia_exact_ci_inputs_current_v48_v63.py",
            "scripts/ci/hia_current_graph_compat_current_v48_v63.py"})

    def test_all_original_input_functions_and_capture_are_unchanged(self):
        left = functions((ROOT / "scripts/ci/hia_exact_ci_inputs_current_v48_v63.py").read_bytes())
        right = functions((ROOT / "scripts/ci/hia_exact_ci_inputs_current_v48_v64.py").read_bytes())
        self.assertEqual(set(left), set(right))
        for name, node in left.items():
            if name == "producer_graph":
                expected = ast.unparse(node).replace("trnm_current_v48_v63_graph_admission",
                                                     "trnm_current_v48_v64_graph_admission")
                node = ast.parse(expected).body[0]
            with self.subTest(operation=name):
                self.assertEqual(ast.dump(node), ast.dump(right[name]))

    def test_complete_metadata_comparison_and_authority_replays_are_unchanged(self):
        left = functions((ROOT / "scripts/ci/hia_current_cargo_graph_v48_v63.py").read_bytes())
        right = functions((ROOT / "scripts/ci/hia_current_cargo_graph_v48_v64.py").read_bytes())
        for name in ("validate_normalized_default", "validate_metadata", "validate_documents"):
            with self.subTest(operation=name):
                self.assertEqual(ast.dump(left[name]), ast.dump(right[name]))
        body = ast.unparse(right["validate_normalized_default"])
        for call in ("graph == admit(", "verified_document, verified_graphs = observed.authority(root)",
                     "verified_document == document and verified_graphs == graphs",
                     "normalized == graphs['current_workspace_default']"):
            self.assertIn(call, body)

    def test_all_original_688_source_reads_and_git_binding_checks_remain(self):
        left = functions((ROOT / "scripts/ci/hia_current_cargo_graph_v48_v63.py").read_bytes())
        right = functions((ROOT / "scripts/ci/hia_current_cargo_graph_v48_v64.py").read_bytes())
        original = copy.deepcopy(right["_source_authority"])
        original.body[0] = copy.deepcopy(left["_source_authority"].body[0])
        original.body[-1] = copy.deepcopy(left["_source_authority"].body[-1])

        class RemoveAddedReaders(ast.NodeTransformer):
            def visit_BinOp(self, node):
                self.generic_visit(node)
                if (isinstance(node.op, ast.BitOr) and isinstance(node.right, ast.Call)
                        and isinstance(node.right.func, ast.Name) and node.right.func.id == "set"
                        and len(node.right.args) == 1 and isinstance(node.right.args[0], ast.Name)
                        and node.right.args[0].id == "SUCCESSOR_READERS"):
                    return node.left
                return node
        self.assertEqual(ast.dump(RemoveAddedReaders().visit(original)), ast.dump(left["_source_authority"]))
        self.assertIn("source_successor.admit(root, expected_head, document)",
                      ast.unparse(right["_source_authority"]))

    def test_complete_old_graph_and_input_controls_have_only_namespace_changes(self):
        for name in ("test_hia_current_cargo_graph_v48_v63.py",
                     "test_hia_exact_ci_inputs_current_v48_v63.py"):
            old = (ROOT / "scripts/ci" / name).read_text()
            expected = old.replace("_v48_v63", "_v48_v64").replace("v48-v63", "v48-v64")
            expected = expected.replace("hia_current_execution_scope_current_v48_v64",
                                        "hia_current_execution_scope_current_v48_v63")
            self.assertEqual((ROOT / "scripts/ci" / name.replace("_v63", "_v64")).read_text(), expected)

    def test_added_source_namespace_is_in_the_real_ordinary_capture(self):
        from hia.platform.worker_private_consumer_v3_qualification import contract
        names = (source.SELF, source.RELATION,
                 "scripts/ci/hia_current_cargo_graph_v48_v64.py",
                 "scripts/ci/hia_exact_ci_inputs_current_v48_v64.py",
                 "scripts/ci/hia_current_graph_compat_current_v48_v64.py",
                 "scripts/ci/test_hia_current_source_successor_v64.py",
                 "scripts/ci/test_hia_current_cargo_graph_v48_v64.py",
                 "scripts/ci/test_hia_exact_ci_inputs_current_v48_v64.py")
        for name in names:
            with self.subTest(path=name):
                self.assertTrue(contract.active(name))


class PhysicalGitControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="v64-source-controls-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.name = "scripts/ci/fixture.py"
        self.path = self.root / self.name
        self.path.parent.mkdir(parents=True)
        self.raw = b"Explicit genuine Git fixture; no native qualification.\n"
        self.path.write_bytes(self.raw)
        self.path.chmod(0o644)
        self.git("init", "--quiet")
        self.commit()
        self.head = self.git("rev-parse", "HEAD").decode().strip()
        self.record = source.source_identity(self.raw)

    def git(self, *arguments):
        return source.git(self.root, *arguments)

    def commit(self):
        self.git("add", "--", self.name)
        self.git("-c", "user.name=Source integrity fixture",
                 "-c", "user.email=source-integrity-fixture@example.invalid",
                 "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgSign=false",
                 "commit", "--quiet", "-m", "Genuine isolated source fixture")

    def test_actual_git_blob_and_both_regular_modes(self):
        self.assertEqual(source.git_blob(self.root, self.head, self.name, self.record), self.raw)
        self.path.chmod(0o755)
        self.commit()
        head = self.git("rev-parse", "HEAD").decode().strip()
        self.assertEqual(source.git_blob(self.root, head, self.name, self.record, "100755"), self.raw)
        with self.assertRaises(ValueError):
            source.git_blob(self.root, head, self.name, self.record)

    def test_wrong_git_blob_path_mode_and_mutable_revision_are_refused(self):
        for head, path, expected, mode in (
            ("HEAD", self.name, self.record, "100644"),
            (self.head, "scripts/ci/missing.py", self.record, "100644"),
            (self.head, self.name, {**self.record, "git_blob": "0" * 40}, "100644"),
            (self.head, self.name, {**self.record, "sha256": "0" * 64}, "100644"),
            (self.head, self.name, self.record, "100755"),
            (self.head, self.name, self.record, "120000")):
            with self.subTest(path=path, mode=mode), self.assertRaises(ValueError):
                source.git_blob(self.root, head, path, expected, mode)

    def test_symlink_hardlink_parent_alias_and_path_alias_are_refused(self):
        target = self.root / "target"
        self.path.rename(target)
        self.path.symlink_to(target)
        with self.assertRaises(ValueError):
            source.regular(self.root, self.name)
        self.path.unlink()
        os.link(target, self.path)
        with self.assertRaises(ValueError):
            source.regular(self.root, self.name)
        self.path.unlink()
        target.rename(self.path)
        parent, alias = self.path.parent, self.root / "real-parent"
        parent.rename(alias)
        parent.symlink_to(alias, target_is_directory=True)
        with self.assertRaises(ValueError):
            source.regular(self.root, self.name)
        for name in ("../fixture.py", "./scripts/ci/fixture.py", "scripts//ci/fixture.py",
                     "/scripts/ci/fixture.py", "scripts\\ci\\fixture.py"):
            with self.subTest(path=name), self.assertRaises(ValueError):
                source.regular(self.root, name)

    def test_complete_relation_file_bytes_and_nonexecutable_permission_bits_are_required(self):
        path = self.root / source.RELATION
        path.parent.mkdir(parents=True)
        raw = (ROOT / source.RELATION).read_bytes()
        path.write_bytes(raw)
        path.chmod(0o644)
        self.assertEqual(source.load_relation(self.root), source.load_relation(ROOT))
        for mode in (0o600, 0o444, 0o664, 0o755):
            path.chmod(mode)
            with self.subTest(mode=oct(mode)), self.assertRaises(ValueError):
                source.load_relation(self.root)
        path.chmod(0o644)
        path.write_bytes(raw + b"\n")
        with self.assertRaises(ValueError):
            source.load_relation(self.root)


if __name__ == "__main__":
    unittest.main()
