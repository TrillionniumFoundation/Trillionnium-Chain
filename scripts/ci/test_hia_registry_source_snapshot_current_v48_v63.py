#!/usr/bin/env python3
"""Current registry source and routing controls; no native execution is simulated."""
from __future__ import annotations

import ast
import copy
import inspect
import os
import shutil
import subprocess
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


class RetainedAuthorityInterval(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix="v63-retained-interval-")
        cls.addClassCleanup(cls.directory.cleanup)
        cls.root = Path(cls.directory.name) / "source"
        cls.root.mkdir()
        # Independent Git metadata borrows immutable original objects through a read-only alternate.
        history_git = reader.authority.predecessor.historical.predecessor.git
        original_objects = Path(history_git(reader.ROOT, "rev-parse", "--git-path", "objects"))
        if not original_objects.is_absolute():
            original_objects = reader.ROOT / original_objects
        original_objects = original_objects.resolve(strict=True)
        history_git(cls.root, "init", "--quiet")
        (cls.root / ".git/objects/info/alternates").write_text(str(original_objects) + "\n")
        names = set(reader.authority.retained_replay_input_digests()) | {
            reader.authority.AUTHORITY, reader.authority.GRAPHS,
            reader.authority.HISTORICAL_WORKFLOW,
        }
        for name in sorted(names):
            destination = cls.root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(reader.ROOT / name, destination)

    def test_complete_physical_domain_includes_the_transitive_v60_archive(self):
        captured = reader.authority.retained_replay_source_snapshot(self.root)
        self.assertEqual(len(captured), 81)
        name = "hia/qualification/current-cargo-graph-v60/normalized-graphs.json.gz"
        self.assertEqual(captured[name]["identity"]["sha256"],
                         "4337fda36ee76d11473dd44b6183d168e48922ea3981e4ff7d7744885bc8cbbb")
        self.assertEqual(captured, reader.authority.retained_replay_source_snapshot(self.root))

    def test_changed_missing_symlinked_and_hardlinked_history_are_refused(self):
        path = self.root / "hia/qualification/current-cargo-graph-v60/normalized-graphs.json.gz"
        original = path.read_bytes()
        mode = path.stat().st_mode & 0o777
        backup = self.root / "original-v60.fixture"
        backup.write_bytes(original)
        try:
            for mutation in ("bytes", "missing", "symlink", "hardlink"):
                with self.subTest(mutation=mutation):
                    path.unlink()
                    try:
                        if mutation == "bytes":
                            path.write_bytes(original + b"\n")
                        elif mutation == "symlink":
                            path.symlink_to(backup)
                        elif mutation == "hardlink":
                            os.link(backup, path)
                        with self.assertRaises((ValueError, OSError)):
                            reader.authority.retained_replay_source_snapshot(self.root)
                    finally:
                        if path.exists() or path.is_symlink():
                            path.unlink()
                        path.write_bytes(original)
                        path.chmod(mode)
        finally:
            backup.unlink()

    def test_same_bytes_replacement_and_mode_change_do_not_keep_the_interval(self):
        path = self.root / reader.authority.predecessor.AUTHORITY
        original, mode = path.read_bytes(), path.stat().st_mode & 0o777
        before = reader.authority.retained_replay_source_snapshot(self.root)
        try:
            path.chmod(mode ^ 0o100)
            self.assertNotEqual(before, reader.authority.retained_replay_source_snapshot(self.root))
        finally:
            path.chmod(mode)
        before = reader.authority.retained_replay_source_snapshot(self.root)
        replacement = path.with_name(path.name + ".replacement")
        replacement.write_bytes(original)
        replacement.chmod(mode)
        os.replace(replacement, path)
        self.assertNotEqual(before, reader.authority.retained_replay_source_snapshot(self.root))

    def test_changed_replay_domain_cannot_omit_or_substitute_inputs(self):
        original = reader.authority.HISTORICAL_AUTHORITIES
        for change in ("omit", "substitute", "add"):
            candidate = dict(original)
            name = reader.authority.predecessor.AUTHORITY
            if change == "omit":
                candidate.pop(name)
            elif change == "substitute":
                candidate[name] = "0" * 64
            else:
                candidate["unreviewed-history.json"] = "0" * 64
            with self.subTest(change=change), patch.object(reader.authority, "HISTORICAL_AUTHORITIES", candidate):
                with self.assertRaisesRegex(ValueError, "physical input domain"):
                    reader.authority.retained_replay_input_digests()

    def test_every_attempt_still_requires_the_original_cold_authority(self):
        with patch.object(reader.authority, "retained_authority", side_effect=RuntimeError("cold replay refused")) as cold:
            for _ in range(2):
                with self.assertRaisesRegex(RuntimeError, "cold replay refused"):
                    reader.authority.authority(reader.ROOT)
            self.assertEqual(cold.call_count, 2)

    def test_actual_authority_refuses_same_byte_history_replacement_during_replay(self):
        prior = reader.authority.predecessor
        document = reader.authority.strict_json((self.root / prior.AUTHORITY).read_bytes())
        graphs = prior._read_graphs(self.root, document)
        path = self.root / prior.AUTHORITY

        def replace_during_replay(root):
            self.assertEqual(root, self.root)
            replacement = path.with_name(path.name + ".during-replay")
            shutil.copy2(path, replacement)
            os.replace(replacement, path)
            return document, graphs

        with patch.object(reader.authority, "retained_authority", side_effect=replace_during_replay):
            with self.assertRaisesRegex(ValueError, "retained replay physical source interval changed"):
                reader.authority.authority(self.root)


class CurrentReceiptShapeRefusal(unittest.TestCase):
    def test_invalid_shape_is_refused_without_replaying_history(self):
        with patch.object(reader, "current_policy", side_effect=AssertionError("unexpected history replay")) as policy:
            for value in (None, [], {}, {"schema": "historical"}):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    reader.admit_snapshot(value)
            policy.assert_not_called()

    def test_shape_alone_never_admits_a_receipt_or_reuses_a_policy(self):
        value = {name: None for name in (
            "schema", "lock", "cargo_home", "registry_source_root",
            "locked_registry_packages", "active_registry_packages",
            "materialized_registry_packages", "current_registry_sha256",
            "active_registry_sha256", "current_registry_authority",
            "packages", "read_only", "compiled_registry_sources_qualified")}
        value["schema"] = reader.SCHEMA
        with patch.object(reader, "current_policy", side_effect=RuntimeError("original policy refused")) as policy:
            for _ in range(2):
                with self.assertRaisesRegex(RuntimeError, "original policy refused"):
                    reader.admit_snapshot(value)
            self.assertEqual(policy.call_count, 2)



class RetainedGitAuthorityInterval(unittest.TestCase):
    def test_complete_git_domain_has_the_original_tree_and_all_exact_blob_modes(self):
        history = reader.authority.predecessor.historical
        observed = reader.authority.retained_replay_git_snapshot(reader.ROOT)
        self.assertEqual(observed["commit"], "56eb81595334cead1980e5efc7a1370cd2175728")
        self.assertEqual(observed["tree"], "1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6")
        self.assertEqual(len(observed["entries"]), 69)
        self.assertEqual(observed["entries"], {
            name: (row["mode"], "blob", row["git_blob"])
            for name, row in history.SOURCES.items()
        })

    def test_git_tree_roster_mode_and_blob_mutations_are_refused(self):
        history = reader.authority.predecessor.historical
        query_tree = ("rev-parse", history.HISTORICAL_HEAD + "^{tree}")
        query_entries = ("ls-tree", "-rz", history.HISTORICAL_HEAD,
                         "--", *sorted(history.SOURCES))
        original_git = history.predecessor.git
        tree = original_git(reader.ROOT, *query_tree)
        raw = original_git(reader.ROOT, *query_entries, raw=True)
        rows = raw.split(b"\0")
        self.assertEqual(rows[-1], b"")
        self.assertEqual(len(rows), 70)
        header, name = rows[0].split(b"\t", 1)
        mode, kind, oid = header.split()
        changed_mode = (b"100755" if mode == b"100644" else b"100644") + b" " + kind + b" " + oid + b"\t" + name
        changed_blob = mode + b" " + kind + b" " + b"0" * 40 + b"\t" + name
        changes = (
            ("tree", "0" * 40, raw),
            ("missing", tree, b"\0".join(rows[1:])),
            ("extra", tree, raw + header + b"\tunreviewed-history-input\0"),
            ("duplicate", tree, raw + rows[0] + b"\0"),
            ("mode", tree, b"\0".join([changed_mode, *rows[1:]])),
            ("blob", tree, b"\0".join([changed_blob, *rows[1:]])),
        )
        for mutation, observed_tree, observed_rows in changes:
            def read_git(root, *args, raw=False):
                self.assertEqual(root, reader.ROOT)
                if args == query_tree:
                    self.assertFalse(raw)
                    return observed_tree
                self.assertEqual(args, query_entries)
                self.assertTrue(raw)
                return observed_rows

            with self.subTest(mutation=mutation), patch.object(history.predecessor, "git", side_effect=read_git):
                with self.assertRaisesRegex(ValueError, "retained replay historical Git"):
                    reader.authority.retained_replay_git_snapshot(reader.ROOT)

    def assert_real_git_refusal_after_cold_replay(self, objects, failed_query):
        original_cold = reader.authority.retained_authority
        source_before = reader.authority.retained_replay_source_snapshot(reader.ROOT)
        environment_before = dict(os.environ)
        completed = []
        with patch.dict(os.environ):
            def cold_then_redirect_objects(root):
                result = original_cold(root)
                completed.append(root)
                os.environ["GIT_OBJECT_DIRECTORY"] = str(objects)
                os.environ["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = ""
                return result

            with patch.object(reader.authority, "retained_authority", side_effect=cold_then_redirect_objects):
                with self.assertRaises(subprocess.CalledProcessError) as caught:
                    reader.authority.authority(reader.ROOT)
        self.assertEqual(dict(os.environ), environment_before)
        self.assertEqual(completed, [reader.ROOT])
        self.assertEqual(caught.exception.cmd,
                         ["git", "-C", str(reader.ROOT), "--no-replace-objects", *failed_query])
        self.assertEqual(reader.authority.retained_replay_source_snapshot(reader.ROOT), source_before)

    def test_actual_authority_refuses_unreadable_git_after_the_original_cold_replay(self):
        history = reader.authority.predecessor.historical
        with tempfile.TemporaryDirectory(prefix="v63-empty-history-objects-") as directory:
            objects = Path(directory) / "objects"
            objects.mkdir()
            self.assert_real_git_refusal_after_cold_replay(
                objects, ("rev-parse", history.HISTORICAL_HEAD + "^{tree}"))

    def test_actual_authority_requires_the_complete_git_tree_after_the_original_cold_replay(self):
        history = reader.authority.predecessor.historical
        payloads = [
            ("commit", history.HISTORICAL_HEAD,
             history.predecessor.git(reader.ROOT, "cat-file", "commit", history.HISTORICAL_HEAD, raw=True)),
            ("tree", history.HISTORICAL_TREE,
             history.predecessor.git(reader.ROOT, "cat-file", "tree", history.HISTORICAL_TREE, raw=True)),
        ]
        with tempfile.TemporaryDirectory(prefix="v63-incomplete-history-objects-") as directory:
            objects = Path(directory) / "objects"
            objects.mkdir()
            object_env = {**os.environ, "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
                          "GIT_OPTIONAL_LOCKS": "0", "GIT_OBJECT_DIRECTORY": str(objects),
                          "GIT_ALTERNATE_OBJECT_DIRECTORIES": ""}
            for kind, expected, raw in payloads:
                actual = subprocess.check_output(
                    ["git", "-C", str(reader.ROOT), "--no-replace-objects",
                     "hash-object", "-w", "-t", kind, "--stdin"],
                    input=raw, timeout=60, env=object_env).decode().strip()
                self.assertEqual(actual, expected)
            with patch.dict(os.environ, object_env, clear=True):
                self.assertEqual(
                    history.predecessor.git(reader.ROOT, "rev-parse", history.HISTORICAL_HEAD + "^{tree}"),
                    history.HISTORICAL_TREE)
            self.assert_real_git_refusal_after_cold_replay(
                objects, ("ls-tree", "-rz", history.HISTORICAL_HEAD, "--", *sorted(history.SOURCES)))


if __name__ == "__main__":
    unittest.main()
