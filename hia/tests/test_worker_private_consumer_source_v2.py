"""Raw historical and two-domain source refusal controls; no runtime selection."""
from contextlib import contextmanager
from copy import deepcopy
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from hia.platform.worker_private_consumer_source_v2 import contract as c, snapshot


class WorkerPrivateConsumerSourceV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history = c.historical(c.ROOT)
        cls.main = c.read_source(c.ROOT, c.MAIN)
        cls.retained = c.read_source(c.ROOT, c.RETAINED)
        cls.manifests = {kind: c.unique_json(c.read_source(c.ROOT, c.BOUNDARY + kind + "_source.json"))
                         for kind in c.COUNTS}
        cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-private-source-v2-tests-")
        cls.copy = Path(cls.temporary.name)
        for name in set(cls.history["sources"]) | set(cls.history["raw_bindings"]) | set(cls.history["legacy_raw_gates"]):
            path = cls.copy / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(c.ROOT / name, path)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    @contextmanager
    def changed(self, name):
        path = self.copy / name
        original = path.read_bytes()
        path.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        try:
            yield path
        finally:
            path.write_bytes(original)

    def test_actual_original_git_payload_and_tree_are_retained(self):
        snapshot.require_origin_payload(c.ROOT, self.retained)
        self.assertEqual(self.main, self.retained)
        actual_blob = snapshot.git(c.ROOT, "rev-parse", c.ORIGINAL_COMMIT + ":" + c.MAIN).decode().strip()
        self.assertEqual(c.git_blob(self.retained), actual_blob)

    def test_raw_manifests_keep_109_138_167_and_exact_231_union(self):
        self.assertEqual({kind: len(value["sources"]) for kind, value in self.manifests.items()}, c.COUNTS)
        self.assertEqual(len(self.history["sources"]), 231)
        shared = set.intersection(*(set(row["sources"]) for row in self.manifests.values()))
        self.assertEqual(len(shared), 45)
        self.assertEqual(self.history, c.historical(self.copy))

    def test_all_eleven_raw_binding_files_are_exact(self):
        self.assertEqual(len(c.RAW_BINDINGS), 11)
        for name, (size, digest) in c.RAW_BINDINGS.items():
            self.assertEqual(c.identity(c.read_source(c.ROOT, c.BOUNDARY + name)),
                             {"bytes": size, "sha256": digest})

    def test_all_sixteen_existing_raw_main_source_gates_stay_exact(self):
        self.assertEqual(len(c.LEGACY_RAW_GATES), 16)
        for name, (size, digest) in c.LEGACY_RAW_GATES.items():
            self.assertEqual(c.identity(c.read_source(c.ROOT, name)), {"bytes": size, "sha256": digest})

    def test_changed_legacy_raw_gate_outside_manifest_union_is_refused(self):
        name = "hia/tests/test_worker_execute_payload_digest.py"
        self.assertNotIn(name, self.history["sources"])
        with self.changed(name):
            with self.assertRaisesRegex(ValueError, "Original raw source gate changed"):
                c.historical(self.copy)

    def test_all_three_real_encoded_archives_match_original_manifests(self):
        for kind in c.COUNTS:
            raw = bytes.fromhex(c.read_source(c.ROOT, c.BOUNDARY + kind + "_selfhost.hex").decode())
            self.assertTrue(raw.startswith(b"!<arch>\n"))
            self.assertEqual(c.identity(raw), c.ARCHIVES[kind])
            self.assertEqual(self.manifests[kind]["archive"], c.ARCHIVES[kind])

    def test_changed_manifest_is_refused_before_any_rebinding(self):
        with self.changed(c.BOUNDARY + "task_lock_source.json"):
            with self.assertRaisesRegex(ValueError, "Raw historical binding changed"):
                c.historical(self.copy)

    def test_changed_typed_binding_is_refused(self):
        with self.changed(c.BOUNDARY + "ack_append_binding.rs"):
            with self.assertRaisesRegex(ValueError, "Raw historical binding changed"):
                c.historical(self.copy)

    def test_changed_encoded_archive_is_refused(self):
        with self.changed(c.BOUNDARY + "log_append_selfhost.hex"):
            with self.assertRaisesRegex(ValueError, "Raw historical binding changed"):
                c.historical(self.copy)

    def test_changed_linker_script_is_refused(self):
        with self.changed(c.BOUNDARY + "ack_append_sections.ld"):
            with self.assertRaisesRegex(ValueError, "Raw historical binding changed"):
                c.historical(self.copy)

    def test_changed_historical_current_main_is_refused(self):
        with self.changed(c.MAIN):
            with self.assertRaisesRegex(ValueError, "Historical source drift"):
                c.historical(self.copy)

    def test_historical_union_cannot_drop_an_input(self):
        changed = deepcopy(self.manifests)
        changed["task_lock"]["sources"].pop(c.MAIN)
        with self.assertRaisesRegex(ValueError, "Historical source roster differs"):
            c.join_manifests(changed)

    def test_historical_overlap_cannot_rebind_one_manifest(self):
        changed = deepcopy(self.manifests)
        changed["ack_append"]["sources"][c.MAIN] = c.identity(self.main + b"\n")
        with self.assertRaisesRegex(ValueError, "Historical source union conflict"):
            c.join_manifests(changed)

    def test_identity_inverse_records_both_actual_domains(self):
        result = c.identity_inverse(self.main, self.main, self.retained)
        c.validate_inverse(result)
        self.assertEqual(result["candidate_raw"], c.MAIN_IDENTITY)
        self.assertEqual(result["reference_raw"], c.MAIN_IDENTITY)
        self.assertEqual(result["edits"], [])
        self.assertFalse(result["projected_bytes_claimed_as_current"])

    def test_nonidentity_candidate_is_not_projected_through_legacy_gate(self):
        with self.assertRaisesRegex(ValueError, "Only the identity main inverse is admitted"):
            c.identity_inverse(self.main + b"\n", self.main, self.retained)

    def test_changed_retained_original_payload_is_refused(self):
        with self.assertRaisesRegex(ValueError, "Retained original main payload differs"):
            c.identity_inverse(self.main, self.main, self.retained + b"\n")

    def test_unversioned_inverse_edits_are_not_admitted(self):
        proof = c.identity_inverse(self.main, self.main, self.retained)
        proof["edits"] = [{"offset": 0, "insert_hex": "00"}]
        with self.assertRaisesRegex(ValueError, "Unsupported or stale main inverse"):
            c.validate_inverse(proof)

    def test_candidate_and_reference_byte_drift_are_separately_refused(self):
        expected = {c.MAIN: c.MAIN_IDENTITY}
        with self.changed(c.MAIN):
            for role in ("candidate", "reference"):
                with self.subTest(role=role), self.assertRaisesRegex(ValueError, role + " source drift"):
                    c.require_map(self.copy, expected, role)

    def test_both_source_intervals_refuse_changed_or_missing_bytes(self):
        before = {c.MAIN: c.MAIN_IDENTITY, "other.rs": c.identity(b"original")}
        for after in ({c.MAIN: c.MAIN_IDENTITY},
                      {c.MAIN: c.identity(self.main + b"\n"), "other.rs": c.identity(b"original")}):
            for role in ("candidate", "reference"):
                with self.subTest(role=role), self.assertRaisesRegex(ValueError, role + " source interval changed"):
                    c.require_interval(before, after, role)

    def test_domain_differences_are_reported_without_substitution(self):
        old, new = c.identity(b"reference"), c.identity(b"actual candidate")
        result = c.compare_domains({"file.rs": new, "new.rs": new}, {"file.rs": old, "old.rs": old})
        self.assertEqual(result["shared_raw_differences"], {"file.rs": {"candidate": new, "reference": old}})
        self.assertEqual(result["candidate_only"], ["new.rs"])
        self.assertEqual(result["reference_only"], ["old.rs"])

    def test_reference_cannot_be_mislabeled_as_original_rust_commit(self):
        good = {"role": "reference", "head": c.REFERENCE_COMMIT, "tree": c.REFERENCE_TREE,
                "clean_worktree": True}
        c.require_reference_context(good)
        for key, value in (("head", c.ORIGINAL_COMMIT), ("tree", c.ORIGINAL_RUST_TREE),
                           ("role", "candidate"), ("clean_worktree", False)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "actual frozen static-owner source checkout"):
                c.require_reference_context({**good, key: value})

    def test_noncanonical_paths_and_duplicate_json_fields_are_refused(self):
        for name in ("../main.rs", "/main.rs", "x//y", "x/./y", "x\\y", "x\ny", ".", ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                c.canonical(name)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON field"):
            c.unique_json('{"schema":1,"schema":2}')

    def test_source_symlink_and_hardlink_aliases_are_refused(self):
        with tempfile.TemporaryDirectory(prefix="trnm-source-alias-control-") as directory:
            root = Path(directory)
            original = root / "original.rs"
            original.write_bytes(b"real input")
            (root / "linked.rs").symlink_to(original)
            with self.assertRaisesRegex(ValueError, "Symlink source path"):
                c.read_source(root, "linked.rs")
            os.link(original, root / "hardlink.rs")
            with self.assertRaisesRegex(ValueError, "aliased"):
                c.read_source(root, "hardlink.rs")

    def test_complete_preflight_manifest_closure_is_active(self):
        import tomllib
        workspace = tomllib.loads((c.ROOT / "trillionnium/Cargo.toml").read_text())
        names = ["PROJECT_ID", "PROJECT_BOUNDARY.json", "scripts/project-preflight.sh",
                 "scripts/ci/project_boundary.py", "config/portability-inventory-v1.json",
                 "trillionnium/Cargo.toml", *["trillionnium/" + name + "/Cargo.toml"
                                             for name in workspace["workspace"]["members"]]]
        self.assertEqual(len(workspace["workspace"]["members"]), 28)
        for name in names:
            self.assertFalse(snapshot.archived(name))
            self.assertTrue(c.read_source(c.ROOT, name))


if __name__ == "__main__":
    unittest.main()
