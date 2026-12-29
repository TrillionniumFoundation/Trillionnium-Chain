"""Finite registration controls for the genuine W/U/M2 subreaper union."""
from __future__ import annotations

import copy
import os
from pathlib import Path
import tempfile
import unittest

from hia.tools import worker_subreaper_merged_migration_v1 as relation

ROOT = Path(__file__).resolve().parents[2]


class MergedSubreaperRegistryControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.value = relation.validate_manifest((ROOT / relation.SIDECAR).read_bytes())
        cls.registries = {
            label: relation.blob(ROOT, reference["head"], relation.REGISTRY,
                                 cls.value["parent_registries"][label])
            for label, reference in relation.REFERENCES.items()
        }
        cls.checkers = {
            label: relation.blob(ROOT, reference["head"], relation.CHECKER,
                                 cls.value["parent_checkers"][label])
            for label, reference in relation.REFERENCES.items()
        }

    def union(self, values):
        return relation.registry_union(*(values[name] for name in (
            "base", "incoming", "current_parent")))

    def test_actual_finite_source_relationship(self):
        result = relation.validate_relation(ROOT)
        self.assertIs(result["committed_source_verified"], False)
        self.assertEqual(set(result["sources"]), set(relation.source_names()))
        self.assertIs(result["retained_relation"]["original_helper_unchanged"], True)
        self.assertIs(result["retained_relation"]["historical_physical_reader_executed"], False)
        self.assertEqual(result["retained_relation"]["retained_callers"], 26)
        self.assertEqual(len(relation.IMPORTED), 24)

    def test_complete_m2_registry_and_single_u_foundation_are_preserved(self):
        actual = self.union(self.registries)
        self.assertEqual(actual, (ROOT / relation.REGISTRY).read_bytes())
        previous = relation.parse(self.registries["current_parent"])
        value = relation.parse(actual)
        self.assertEqual(value["native_foundations"][:-1], previous["native_foundations"])
        self.assertEqual(value["native_foundations"][-1]["id"], relation.OWNER)
        for key in previous:
            if key != "native_foundations":
                self.assertEqual(relation.encoded(value[key]), relation.encoded(previous[key]))

    def test_changed_old_incoming_foundation_is_refused(self):
        values = dict(self.registries)
        changed = relation.parse(values["incoming"])
        changed["native_foundations"][0]["unreviewed"] = True
        values["incoming"] = relation.registry_bytes(changed)
        with self.assertRaisesRegex(ValueError, "old foundation"):
            self.union(values)

    def test_extra_or_missing_incoming_foundation_is_refused(self):
        original = relation.parse(self.registries["incoming"])
        for remove in (True, False):
            changed = copy.deepcopy(original)
            if remove:
                changed["native_foundations"].pop()
            else:
                row = copy.deepcopy(changed["native_foundations"][-1])
                row["id"] = "platform/unreviewed-subreaper"
                changed["native_foundations"].append(row)
            values = dict(self.registries, incoming=relation.registry_bytes(changed))
            with self.subTest(remove=remove), self.assertRaises(ValueError):
                self.union(values)

    def test_incoming_caller_or_acceptance_changes_are_refused(self):
        for field in ("caller_extensions", "whole_chain_native", "production_activation"):
            changed = relation.parse(self.registries["incoming"])
            if field == "caller_extensions":
                changed[field]["unreviewed"] = ["trillionnium/unreviewed.rs"]
            else:
                changed[field] = True
            values = dict(self.registries, incoming=relation.registry_bytes(changed))
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.union(values)

    def test_manifest_scope_and_source_integer_aliases_are_refused(self):
        changed = copy.deepcopy(self.value)
        changed["scope"]["native_execution_qualified"] = 0
        with self.assertRaises(ValueError):
            relation.manifest_value(changed)
        name = next(iter(self.value["source_rules"]))
        for field, value in (("bytes", True), ("mode", True), ("mode", 0o755), ("mode", 0o600)):
            changed = copy.deepcopy(self.value)
            changed["source_rules"][name]["current"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                relation.manifest_value(changed)

    def test_missing_extra_source_or_origin_is_refused(self):
        name = next(iter(self.value["source_rules"]))
        for mutation in ("missing", "extra", "origin"):
            changed = copy.deepcopy(self.value)
            if mutation == "missing":
                changed["source_rules"].pop(name)
            elif mutation == "extra":
                changed["source_rules"]["hia/unreviewed.py"] = copy.deepcopy(changed["source_rules"][name])
            else:
                changed["source_rules"][name]["origin"] = "unreviewed"
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                relation.manifest_value(changed)

    def test_competing_parent_source_change_is_refused(self):
        changed = copy.deepcopy(self.value)
        name = next(name for name in relation.IMPORTED
                    if changed["source_rules"][name]["parents"]["current_parent"] is not None)
        row = changed["source_rules"][name]["parents"]["current_parent"]
        row["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "competing"):
            relation.manifest_value(changed)

    def test_true_git_body_and_absence_are_enforced(self):
        pin = copy.deepcopy(self.value["parent_registries"]["current_parent"])
        pin["sha256"] = "0" * 64
        head = relation.REFERENCES["current_parent"]["head"]
        with self.assertRaises(ValueError):
            relation.blob(ROOT, head, relation.REGISTRY, pin)
        with self.assertRaises(ValueError):
            relation.blob(ROOT, head, relation.REGISTRY, None)
        _, current = relation.read(ROOT, relation.MODULE)
        with self.assertRaisesRegex(ValueError, "not committed"):
            relation.committed_entry(ROOT, head, relation.MODULE, current)

    def test_complete_checker_successor_is_reconstructed(self):
        helper = relation.identity((ROOT / relation.MODULE).read_bytes())
        actual = relation.checker_bytes(self.checkers["current_parent"],
                                        self.checkers["incoming"], helper)
        self.assertEqual(actual, (ROOT / relation.CHECKER).read_bytes())
        changed = self.checkers["current_parent"].replace(
            b"_worker_children_relation(root).validate_relation(root, extra)",
            b"_worker_children_relation(root).unreviewed(root, extra)")
        with self.assertRaisesRegex(ValueError, "invocation"):
            relation.checker_bytes(changed, self.checkers["incoming"], helper)

    def test_source_aliases_and_restored_byte_interval_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "source.py"
            path.write_bytes(b"exact source\n")
            path.chmod(0o644)
            raw, before = relation.read(root, "source.py")
            (root / "alias.py").symlink_to(path)
            with self.assertRaises(ValueError):
                relation.read(root, "alias.py")
            os.link(path, root / "hardlink.py")
            with self.assertRaises(ValueError):
                relation.read(root, "source.py")
            (root / "hardlink.py").unlink()
            _, before = relation.read(root, "source.py")
            path.write_bytes(raw + b"transient")
            path.write_bytes(raw)
            current = path.stat()
            os.utime(path, ns=(current.st_atime_ns, current.st_mtime_ns + 1))
            with self.assertRaisesRegex(ValueError, "interval"):
                relation.verify_snapshot(root, {"source.py": before})

    def test_duplicate_fields_and_escaping_paths_are_refused(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                relation.parse(raw)
        for name in ("", ".", "..", "../source", "/source", "hia//source",
                     "hia/*", ".git/config", "hia/\nsource"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                relation.relative(name)

    def test_unrelated_root_cannot_execute_the_current_reader(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(ValueError):
            relation.validate_relation(Path(folder))


if __name__ == "__main__":
    unittest.main()
