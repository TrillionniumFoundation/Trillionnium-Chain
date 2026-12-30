#!/usr/bin/env python3
"""Current registry source and routing controls; no native execution is simulated."""
from __future__ import annotations

import ast
import copy
import inspect
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import hia_registry_source_snapshot_current_v48_v63 as reader


class CurrentRegistryDomain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Genuine immutable V63 authority, including every historical authority.
        cls.policy = reader.current_policy()
        cls.lock = (reader.ROOT / "trillionnium/Cargo.lock").read_bytes()

    def metadata(self, active="default"):
        rows = (self.policy["default_active"] if active == "default" else
                [row[:3] for row in self.policy["locked"]])
        return {"packages": [{"name": name, "version": version, "source": source}
                             for name, version, source in rows]}

    def receipt_fixture(self):
        """Typed archive-header data only; never an executed or physical audit."""
        policy = self.policy
        home = Path("/fixture-cargo-home")
        source = home / "registry/src" / reader.REGISTRY_DIRECTORY
        active = set(policy["default_active"])
        packages = {}
        for name, version, origin, _ in policy["locked"]:
            label = name + "-" + version
            packages[label] = {
                "archive": {"path": str(home / "registry/cache" / reader.REGISTRY_DIRECTORY / (label + ".crate")),
                            **policy["archives"][label + ".crate"], "executable": False},
                "source": str(source / label), "active": (name, version, origin) in active,
                "present": (name, version, origin) in active, "cargo_checksum_manifest_trusted": False,
            }
        return {
            "schema": reader.SCHEMA,
            "lock": {"path": "/fixture-source/trillionnium/Cargo.lock",
                     **{key: policy["declaration"]["lock"][key] for key in ("bytes", "sha256")},
                     "executable": False},
            "cargo_home": str(home), "registry_source_root": str(source),
            "locked_registry_packages": 162, "active_registry_packages": 157,
            "materialized_registry_packages": 157,
            "current_registry_sha256": reader.CURRENT_REGISTRY_SHA256,
            "active_registry_sha256": reader.CURRENT_DEFAULT_ACTIVE_SHA256,
            "current_registry_authority": copy.deepcopy(policy["declaration"]),
            "packages": packages, "read_only": True, "compiled_registry_sources_qualified": False,
        }

    def test_genuine_v63_policy_has_exact_complete_registry_and_unchanged_physical_reader(self):
        self.assertEqual(len(self.policy["locked"]), 162)
        self.assertEqual(len(self.policy["default_active"]), 157)
        self.assertEqual(len(self.policy["archives"]), 162)
        self.assertEqual(reader.digest(self.policy["locked"]), reader.CURRENT_REGISTRY_SHA256)
        self.assertNotEqual(reader.CURRENT_REGISTRY_SHA256, reader.retained.ORIGINAL_REGISTRY_SHA256)
        self.assertNotEqual(reader.CURRENT_DEFAULT_ACTIVE_SHA256, reader.retained.DEFAULT_ACTIVE_SHA256)
        self.assertIs(reader.audit_package, reader.retained.audit_package)
        self.assertIs(reader.file_identity, reader.retained.file_identity)
        self.assertIs(reader.canonical, reader.retained.canonical)
        self.assertEqual(self.policy["declaration"]["retained_physical_reader"],
                         {"path": reader.RETAINED, **reader.RETAINED_IDENTITY})
        self.assertIs(self.policy["declaration"]["historical_registry_identity_qualifies_current"], False)

    def test_current_lock_and_both_original_registry_sizes_are_exactly_admitted(self):
        self.assertEqual(reader.admit_lock(self.lock, self.policy), self.policy["locked"])
        for mode, expected in (("default", 157), ("all", 162)):
            with self.subTest(mode=mode):
                self.assertEqual(len(reader.admit_active(self.metadata(mode), self.policy)), expected)

    def test_original_collector_still_refuses_current_lock_without_reaching_cache(self):
        with tempfile.TemporaryDirectory(prefix="current-registry-old-refusal-") as directory:
            with self.assertRaisesRegex(ValueError, "original 162 registry identities/checksums changed"):
                reader.retained.snapshot(reader.ROOT, Path(directory), self.metadata())

    def test_same_count_changed_lock_checksum_version_or_unreviewed_bytes_are_refused(self):
        mutations = [
            self.lock.replace(b'version = "1.0.157"', b'version = "1.0.149"', 1),
            self.lock.replace(b"debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc", b"0" * 64, 1),
            self.lock + b"\n# unreviewed lock bytes\n",
        ]
        for changed in mutations:
            self.assertNotEqual(changed, self.lock)
            with self.subTest(sha256=reader.authority.ident(changed)["sha256"]), self.assertRaises(ValueError):
                reader.admit_lock(changed, self.policy)

    def test_missing_duplicate_extra_and_same_count_substituted_active_packages_are_refused(self):
        original = self.metadata()
        cases = []
        changed = copy.deepcopy(original)
        changed["packages"].pop()
        cases.append(changed)
        changed = copy.deepcopy(original)
        changed["packages"].append(copy.deepcopy(changed["packages"][0]))
        cases.append(changed)
        inactive = next(row[:3] for row in self.policy["locked"] if row[:3] not in self.policy["default_active"])
        changed = copy.deepcopy(original)
        changed["packages"][0] = dict(zip(("name", "version", "source"), inactive))
        cases.append(changed)
        changed = copy.deepcopy(original)
        changed["packages"].append(dict(zip(("name", "version", "source"), inactive)))
        cases.append(changed)
        for changed in cases:
            with self.subTest(count=len(changed["packages"])), self.assertRaises(ValueError):
                reader.admit_active(changed, self.policy)

    def test_foreign_registry_or_historical_serde_json_cannot_keep_the_current_active_count(self):
        for field, wrong in (("source", "registry+https://unreviewed.invalid/index"),
                             ("version", "1.0.149")):
            changed = self.metadata()
            package = next(row for row in changed["packages"] if row["name"] == "serde_json")
            package[field] = wrong
            self.assertEqual(len(changed["packages"]), 157)
            with self.subTest(field=field), self.assertRaises(ValueError):
                reader.admit_active(changed, self.policy)

    def test_foreign_import_and_changed_original_physical_reader_are_refused(self):
        with patch.object(reader.retained, "__file__", str(reader.ROOT / reader.SELF)):
            with self.assertRaisesRegex(ValueError, "another checkout"):
                reader.current_policy()
        with patch.object(reader, "RETAINED_IDENTITY", {"bytes": 1, "sha256": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "physical archive/source reader changed"):
                reader.current_policy()

    def test_receipt_domain_fixture_is_read_only_and_never_native_qualification(self):
        original = self.receipt_fixture()
        before = copy.deepcopy(original)
        self.assertIs(reader._admit_snapshot(original, self.policy), original)
        self.assertEqual(original, before)
        self.assertIs(original["read_only"], True)
        self.assertIs(original["compiled_registry_sources_qualified"], False)

    def test_historical_schema_digest_field_or_false_success_alias_is_refused(self):
        original = self.receipt_fixture()
        changes = [
            ("schema", "trnm.hia.original-registry-source-snapshot.v1"),
            ("current_registry_sha256", reader.retained.ORIGINAL_REGISTRY_SHA256),
            ("active_registry_sha256", reader.retained.DEFAULT_ACTIVE_SHA256),
            ("read_only", 1), ("compiled_registry_sources_qualified", True),
            ("locked_registry_packages", True), ("locked_registry_packages", 161),
            ("active_registry_packages", 162), ("materialized_registry_packages", True),
        ]
        for key, wrong in changes:
            changed = copy.deepcopy(original)
            changed[key] = wrong
            with self.subTest(field=key, wrong=wrong), self.assertRaises(ValueError):
                reader._admit_snapshot(changed, self.policy)
        changed = copy.deepcopy(original)
        changed["original_registry_sha256"] = changed.pop("current_registry_sha256")
        with self.assertRaises(ValueError):
            reader._admit_snapshot(changed, self.policy)

    def test_every_current_authority_field_and_lock_identity_is_bound(self):
        original = self.receipt_fixture()
        for field in original["current_registry_authority"]:
            changed = copy.deepcopy(original)
            del changed["current_registry_authority"][field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                reader._admit_snapshot(changed, self.policy)
        for field, wrong in (("bytes", 1), ("sha256", "0" * 64), ("executable", True),
                             ("path", "/fixture-source/../other/Cargo.lock")):
            changed = copy.deepcopy(original)
            changed["lock"][field] = wrong
            with self.subTest(lock=field), self.assertRaises(ValueError):
                reader._admit_snapshot(changed, self.policy)
        changed = copy.deepcopy(original)
        changed["current_registry_authority"]["normalized_graph_archive"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            reader._admit_snapshot(changed, self.policy)

    def test_a_same_count_package_rename_or_missing_current_package_is_refused(self):
        original = self.receipt_fixture()
        label = "serde_json-1.0.157"
        for replacement in (None, "serde_json-1.0.149"):
            changed = copy.deepcopy(original)
            row = changed["packages"].pop(label)
            if replacement:
                changed["packages"][replacement] = row
                self.assertEqual(len(changed["packages"]), 162)
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                reader._admit_snapshot(changed, self.policy)

    def test_each_official_archive_identity_location_and_active_flag_is_bound(self):
        original = self.receipt_fixture()
        label = "serde_json-1.0.157"
        for field, wrong in (("sha256", "0" * 64), ("bytes", 1), ("executable", 1),
                             ("path", "/foreign/serde_json-1.0.157.crate")):
            changed = copy.deepcopy(original)
            changed["packages"][label]["archive"][field] = wrong
            with self.subTest(archive=field), self.assertRaises(ValueError):
                reader._admit_snapshot(changed, self.policy)
        for field, wrong in (("active", False), ("active", 1), ("present", False),
                             ("source", "/foreign/source"), ("cargo_checksum_manifest_trusted", True)):
            changed = copy.deepcopy(original)
            changed["packages"][label][field] = wrong
            with self.subTest(package=field), self.assertRaises(ValueError):
                reader._admit_snapshot(changed, self.policy)

    def test_malformed_source_root_alias_and_materialized_denominator_are_refused(self):
        original = self.receipt_fixture()
        for field, wrong in (("cargo_home", "/fixture-cargo-home/../alias"),
                             ("cargo_home", "/fixture-cargo-home/"),
                             ("registry_source_root", "/foreign/registry/src"),
                             ("materialized_registry_packages", 156)):
            changed = copy.deepcopy(original)
            changed[field] = wrong
            with self.subTest(field=field), self.assertRaises(ValueError):
                reader._admit_snapshot(changed, self.policy)


class CurrentRegistryRoutes(unittest.TestCase):
    def test_initial_context_and_final_capture_use_only_the_current_reader(self):
        import run_generation_current_consumers_v48 as runner
        self.assertIs(runner.registry, reader)
        source = inspect.getsource(runner.qualify)
        tree = ast.parse(source)
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Attribute)
                 and isinstance(node.func.value, ast.Name)
                 and node.func.value.id == "registry" and node.func.attr == "snapshot"]
        self.assertEqual(len(calls), 3)  # initial, both context phases, final-after
        self.assertIn('interval(context, "before")', source)
        self.assertIn('interval(context, "after")', source)
        self.assertIn('"test_hia_registry_source_snapshot.py"', source)
        self.assertIn('"test_hia_registry_source_snapshot_current_v48_v63.py"', source)
        self.assertEqual((len(runner.CONTEXTS), len(runner.FEATURES)), (31, 4))

    def test_both_new_readers_are_in_the_complete_current_input_scope(self):
        import hia_current_execution_scope_current_v48_v63 as scope
        import hia_current_cargo_graph_v48_v63 as graph
        names = {reader.SELF, "scripts/ci/test_hia_registry_source_snapshot_current_v48_v63.py"}
        self.assertTrue(names <= set(scope.CURRENT_READERS))
        self.assertTrue(names <= set(graph.CURRENT_READERS))
        declared = scope.declared_scope()
        self.assertTrue(names <= set(declared["current_cargo_reader_sources"]))
        self.assertEqual((len(declared["source_sha256"]), len(declared["cargo_authority_sha256"]),
                          declared["unique_contexts"], len(declared["feature_axes"])), (69, 8, 31, 4))

    def test_join_uses_complete_current_admission_and_keeps_all_policy_fields(self):
        import join_generation_current_consumers_v48 as joined
        self.assertIs(joined.runner.registry, reader)
        source = inspect.getsource(joined.registry_domain)
        self.assertIn("runner.registry.admit_snapshot(value, ROOT)", source)
        self.assertNotIn("original_registry_sha256", source)
        self.assertNotIn("ORIGINAL_REGISTRY_SHA256", source)
        fixture_owner = CurrentRegistryDomain()
        fixture_owner.policy = reader.current_policy()
        fixture = fixture_owner.receipt_fixture()
        before = copy.deepcopy(fixture)
        domain = joined.registry_domain(fixture)
        self.assertEqual(domain["current_registry_authority"], fixture["current_registry_authority"])
        self.assertEqual(domain["current_registry_sha256"], reader.CURRENT_REGISTRY_SHA256)
        self.assertEqual(domain["active_registry_sha256"], reader.CURRENT_DEFAULT_ACTIVE_SHA256)
        self.assertEqual(fixture, before)
        changed = copy.deepcopy(fixture)
        changed["schema"] = "trnm.hia.original-registry-source-snapshot.v1"
        with self.assertRaises(ValueError):
            joined.registry_domain(changed)


if __name__ == "__main__":
    unittest.main()
