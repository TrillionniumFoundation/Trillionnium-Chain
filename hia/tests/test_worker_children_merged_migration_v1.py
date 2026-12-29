"""Refusal controls for the finite merged Worker metadata relation."""
from __future__ import annotations
import copy
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from hia.tools import worker_children_merged_migration_v1 as relation

ROOT = Path(__file__).resolve().parents[2]


class MergedWorkerRegistryControls(unittest.TestCase):
    # External draft tests may read a genuine bare source-object store.
    # This is not a current-checkout qualification.
    source_objects = ROOT

    def manifest(self):
        return relation.validate_manifest((ROOT / relation.SIDECAR).read_bytes())

    def registries(self):
        value = self.manifest()
        return {label: relation.source_entry(
            self.source_objects, row["commit"], relation.REGISTRY,
            value["parent_registries"][label])
            for label, row in value["references"].items()}

    def union(self, values):
        return relation.registry_union(*(values[name] for name in ("base", "profile", "incoming")))

    def test_complete_actual_parent_registry_union(self):
        self.assertEqual(self.union(self.registries()), (ROOT / relation.REGISTRY).read_bytes())
        self.assertEqual(len(relation.CALLERS), 26)
        self.assertEqual(len(relation.EXTERNAL), 7)

    def test_frozen_manifest_rejects_scope_or_caller_change(self):
        value = self.manifest()
        for field in ("whole_chain_native", "production_activation", "ordinary_worker_execution_qualified"):
            changed = copy.deepcopy(value)
            changed["scope"][field] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                relation.validate_manifest(relation.encoded(changed))
        changed = copy.deepcopy(value)
        changed["current_sources"].pop(next(iter(changed["current_sources"])))
        with self.assertRaises(ValueError):
            relation.validate_manifest(relation.encoded(changed))

    def test_duplicate_json_fields_are_refused(self):
        for data in (b'{"a":1,"a":2}', b'{"nested":{"same":1,"same":1}}'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                relation.parse(data)

    def test_parent_registry_caller_removal_is_refused(self):
        values = self.registries()
        base = relation.parse(values["base"])
        owner = next(name for name, paths in base["caller_extensions"].items() if paths)
        changed = relation.parse(values["incoming"])
        changed["caller_extensions"][owner].pop(0)
        values["incoming"] = relation.registry_bytes(changed)
        with self.assertRaises(ValueError):
            self.union(values)

    def test_parent_registry_duplicate_caller_is_refused(self):
        values = self.registries()
        changed = relation.parse(values["incoming"])
        owner = next(name for name, paths in changed["caller_extensions"].items() if paths)
        changed["caller_extensions"][owner].append(changed["caller_extensions"][owner][0])
        values["incoming"] = relation.registry_bytes(changed)
        with self.assertRaises(ValueError):
            self.union(values)

    def test_parent_registry_retirement_is_refused(self):
        for field in ("node_integration_complete", "retirement_accepted"):
            values = self.registries()
            changed = relation.parse(values["incoming"])
            changed["native_foundations"][0][field] = True
            values["incoming"] = relation.registry_bytes(changed)
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.union(values)

    def test_two_sided_foundation_changes_require_review(self):
        values = self.registries()
        name = relation.parse(values["base"])["native_foundations"][0]["id"]
        for label in ("profile", "incoming"):
            changed = relation.parse(values[label])
            row = next(row for row in changed["native_foundations"] if row["id"] == name)
            row["unreviewed_mutation"] = label
            values[label] = relation.registry_bytes(changed)
        with self.assertRaises(ValueError):
            self.union(values)

    def test_missing_original_foundation_is_refused(self):
        values = self.registries()
        name = relation.parse(values["base"])["native_foundations"][0]["id"]
        changed = relation.parse(values["incoming"])
        changed["native_foundations"] = [row for row in changed["native_foundations"] if row["id"] != name]
        values["incoming"] = relation.registry_bytes(changed)
        with self.assertRaises(ValueError):
            self.union(values)

    def test_historical_git_blob_and_absence_are_exact(self):
        value = self.manifest()
        reference = value["references"]["profile"]["commit"]
        row = value["parent_registries"]["profile"]
        changed = dict(row, sha256="0" * 64)
        with self.assertRaises(ValueError):
            relation.source_entry(self.source_objects, reference, relation.REGISTRY, changed)
        with self.assertRaises(ValueError):
            relation.source_entry(self.source_objects, reference, relation.REGISTRY, None)

    def test_git_environment_cannot_select_another_index_or_object_store(self):
        foreign = {"GIT_DIR": "/foreign", "GIT_WORK_TREE": "/foreign",
                   "GIT_INDEX_FILE": "/foreign/index", "GIT_OBJECT_DIRECTORY": "/foreign/objects",
                   "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.bare", "GIT_CONFIG_VALUE_0": "true"}
        with mock.patch.dict(os.environ, foreign):
            actual = relation.git_environment()
        self.assertTrue(set(foreign).isdisjoint(actual))
        self.assertEqual(actual["GIT_NO_LAZY_FETCH"], "1")
        self.assertEqual(actual["GIT_NO_REPLACE_OBJECTS"], "1")
        self.assertEqual(actual["GIT_OPTIONAL_LOCKS"], "0")

    def test_source_names_reject_escape_and_git_pathspec(self):
        for name in ("", ".", "..", "../source", "/source", "hia//source", "hia/./source",
                     "hia/*", "hia/\nsource", "hia/\0source", "hia/:source"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                relation.relative(name)

    def test_source_symlink_and_hardlink_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            original = root / "source.py"
            original.write_bytes(b"exact\n")
            self.assertEqual(relation.read(root, "source.py")[0], b"exact\n")
            (root / "alias.py").symlink_to(original)
            with self.assertRaises(ValueError):
                relation.read(root, "alias.py")
            os.link(original, root / "hardlink.py")
            with self.assertRaises(ValueError):
                relation.read(root, "source.py")

    def test_caller_modes_and_integer_types_are_exact(self):
        pin = {"bytes": 1, "sha256": "0" * 64, "mode": 0o644}
        relation.pin(pin)
        for changed in (dict(pin, mode=0o755), dict(pin, mode=0o600),
                        dict(pin, bytes=True), dict(pin, mode=True)):
            with self.subTest(pin=changed), self.assertRaises(ValueError):
                relation.pin(changed)

    def test_unrelated_root_cannot_run_the_merged_relation(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(ValueError):
            relation.validate_relation(Path(folder))


if __name__ == "__main__":
    unittest.main()
