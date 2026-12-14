"""Focused source-role and real-provenance controls for the selected carrier."""
import copy
import io
from pathlib import Path
import shutil
import tarfile
import tempfile
import unittest

from hia.platform.worker_private_consumer_source_pack_v1 import contract as c, pack


class SelectedPrivateSourcePackV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.admitted = c.reference_admission(c.ROOT, check_render=True)
        cls.directory = tempfile.TemporaryDirectory(prefix="trnm-selected-pack-controls-", dir="/tmp")
        cls.base = Path(cls.directory.name)
        cls.reference, cls.selected = cls.base / "reference", cls.base / "selected"
        names = set(cls.admitted["union"]) | set(c.DELIVERY_SUPPORT)
        for root in (cls.reference, cls.selected):
            root.mkdir()
            for name in names:
                destination = root / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(c.ROOT / name, destination)
        transform = c.load_module(cls.reference, c.TRANSFORM,
                                  cls.admitted["manifest"]["sources"][c.TRANSFORM])
        for name, raw in transform.preview(cls.reference).items():
            destination = cls.selected / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_all_old_and_current_admissions_remain_exact(self):
        proof = c.source_pair(self.reference, self.selected)
        self.assertEqual(proof["legacy_admission_counts"], dict(c.ADMISSIONS))
        self.assertEqual(proof["original_admission_union"], 466)
        self.assertEqual(proof["original_v6_inputs"], 439)
        self.assertEqual(proof["effective_sources_and_artifacts"], 444)
        self.assertEqual(set(proof["candidate_sources"]), set(c.ORDINARY) | set(c.GENERATED))
        self.assertEqual(proof["inverse"], {name: c.identity(c.read(self.reference, name)) for name in c.ORDINARY})
        self.assertFalse(proof["legacy_pins_changed"])
        self.assertFalse(proof["inverse_used_as_current_selected_bytes"])
        self.assertIn("private submission v6 source identity differs:",
                      proof["original_only_selected_refusal"])

    def test_missing_or_changed_generated_path_is_refused(self):
        path = self.selected / c.GENERATED[0]
        raw = path.read_bytes()
        try:
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                c.source_pair(self.reference, self.selected)
            path.write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ValueError, "reviewed nine files"):
                c.source_pair(self.reference, self.selected)
        finally:
            path.write_bytes(raw)

    def test_reference_payload_and_admission_program_cannot_be_rebound(self):
        path = self.reference / c.GENERATOR
        raw = path.read_bytes()
        try:
            path.write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ValueError, "Pinned admission program changed"):
                c.reference_admission(self.reference)
        finally:
            path.write_bytes(raw)
        path = self.reference / c.ORDINARY[0]
        raw = path.read_bytes()
        try:
            path.write_bytes(c.read(self.selected, c.ORDINARY[0]))
            with self.assertRaises(ValueError):
                c.reference_admission(self.reference)
        finally:
            path.write_bytes(raw)

    def test_unchanged_native_delivery_byte_cannot_change_in_selected_payload(self):
        path = self.selected / (c.BOUNDARY + "private_submission_v6_selfhost.hex")
        raw = path.read_bytes()
        try:
            path.write_bytes((b"1" if raw[:1] != b"1" else b"0") + raw[1:])
            with self.assertRaisesRegex(ValueError, "unmodified admitted input"):
                c.source_pair(self.reference, self.selected)
        finally:
            path.write_bytes(raw)

    def test_selected_inventory_adds_all_five_without_rewriting_original(self):
        original = c.read(c.ROOT, c.INVENTORY)
        names = c.inventory_names(original)
        self.assertTrue(set(self.admitted["union"]) <= set(names))
        self.assertFalse(set(c.GENERATED) & set(names))
        self.assertFalse(set(c.DELIVERY_SUPPORT) & set(names))
        selected_names = sorted(set(names) | set(c.GENERATED) | set(c.DELIVERY_SUPPORT))
        derived = c.selected_inventory(selected_names, "1" * 40, "2" * 40)
        self.assertIn(b"pub const SELECTED_FILES_V2", derived)
        self.assertNotIn(b"SELECTED_FILES_V1", derived)
        self.assertIn(b"pub const REFERENCE_HEAD", derived)
        self.assertIn(b"pub const CANDIDATE_HEAD", derived)
        for name in c.GENERATED:
            self.assertIn(('        "' + name + '",').encode(), derived)
        self.assertEqual(c.read(c.ROOT, c.INVENTORY), original)
        with self.assertRaisesRegex(ValueError, "every generated source"):
            c.selected_inventory(sorted(set(selected_names) - {c.GENERATED[0]}), "1" * 40, "2" * 40)
        with self.assertRaisesRegex(ValueError, "real commit identities"):
            c.selected_inventory(selected_names, "1" * 40, "1" * 40)
        with self.assertRaisesRegex(ValueError, "explicit delivery support"):
            c.selected_inventory(sorted(set(selected_names) - {c.GENERATOR}), "1" * 40, "2" * 40)
        with self.assertRaisesRegex(ValueError, "include-bytes syntax"):
            c.inventory_names(original + b"// unreviewed replacement\n")

    def test_workspace_formatting_support_is_explicit_and_preserved(self):
        modules = {
            "tests/fuzz/fuzz_targets/support/work_certificate.rs",
            "hia/platform/worker_private_manual_pending_error_bridge/adapter_tests.rs",
            "hia/platform/worker_private_pending_error_bridge/adapter_tests.rs",
        }
        self.assertEqual(set(c.DELIVERY_SUPPORT), {c.GENERATOR} | modules)
        proof = c.source_pair(self.reference, self.selected)
        for name in sorted(modules):
            with self.subTest(name=name):
                self.assertNotIn(name, self.admitted["manifest"]["sources"])
                self.assertNotIn(name, c.inventory_names(c.read(c.ROOT, c.INVENTORY)))
                self.assertEqual(proof["delivery_support_sources"][name],
                                 c.identity(c.read(c.ROOT, name)))
                for root in (self.reference, self.selected):
                    path = root / name
                    raw = path.read_bytes()
                    try:
                        path.unlink()
                        with self.assertRaises(FileNotFoundError):
                            c.source_pair(self.reference, self.selected)
                    finally:
                        path.write_bytes(raw)
                path = self.selected / name
                raw = path.read_bytes()
                try:
                    path.write_bytes(raw + b"\n")
                    with self.assertRaisesRegex(ValueError, "delivery support differs"):
                        c.source_pair(self.reference, self.selected)
                finally:
                    path.write_bytes(raw)

    def test_bridge_path_modules_are_in_the_selected_include_bytes_inventory(self):
        names = sorted(set(c.inventory_names(c.read(c.ROOT, c.INVENTORY)))
                       | set(c.GENERATED) | set(c.DELIVERY_SUPPORT))
        derived = c.selected_inventory(names, "1" * 40, "2" * 40)
        for bridge in ("worker_private_manual_pending_error_bridge",
                       "worker_private_pending_error_bridge"):
            with self.subTest(bridge=bridge):
                adapter = "hia/platform/" + bridge + "/adapter.rs"
                module = "hia/platform/" + bridge + "/adapter_tests.rs"
                self.assertIn(b'#[path = "adapter_tests.rs"]', c.read(c.ROOT, adapter))
                self.assertIn(adapter, names)
                self.assertIn(('        "' + module + '",').encode(), derived)
                with self.assertRaisesRegex(ValueError, "explicit delivery support"):
                    c.selected_inventory(sorted(set(names) - {module}), "1" * 40, "2" * 40)

    def test_previous_carrier_schema_is_refused_before_provenance_or_extraction(self):
        self.assertEqual(c.SCHEMA, "trnm.worker-private-consumer-selected-source-pack.v2")
        legacy = dict.fromkeys((
            "reference", "candidate", "original_inventory_names", "reference_sources",
            "selected_sources", "tools", "derived", "source_pair",
        ))
        legacy.update(schema="trnm.worker-private-consumer-selected-source-pack.v1",
                      scope=copy.deepcopy(pack.SCOPE), delivery_support=dict(c.DELIVERY_SUPPORT))
        with self.assertRaisesRegex(ValueError, "schema or scope"):
            pack.verify_manifest(legacy, reference_head="1" * 40, candidate_head="2" * 40)
        with tempfile.TemporaryDirectory(prefix="trnm-previous-carrier-control-", dir="/tmp") as temp:
            root = Path(temp)
            raw = pack.serialized(legacy)
            archive = root / "previous.tar.gz"
            with tarfile.open(archive, "w:gz") as stream:
                info = tarfile.TarInfo("manifest.json")
                info.mode, info.size = 0o644, len(raw)
                stream.addfile(info, io.BytesIO(raw))
            with self.assertRaisesRegex(ValueError, "schema or scope"):
                pack.unpack_archive(archive, root / "readback", manifest_sha256=c.identity(raw)["sha256"],
                                    reference_head="1" * 40, candidate_head="2" * 40)
            self.assertEqual(list((root / "readback").iterdir()), [])

    def test_real_commit_and_complete_tree_recompute_without_fabricated_git_metadata(self):
        context = {"role": "reference",
                   "head": c.snapshot.git(c.ROOT, "rev-parse", "HEAD").decode().strip(),
                   "tree": c.snapshot.git(c.ROOT, "rev-parse", "HEAD^{tree}").decode().strip(),
                   "origin": c.snapshot.git(c.ROOT, "remote", "get-url", "origin").decode().strip()}
        proof = c.proof(c.ROOT, context)
        c.verify_proof(proof, expected_head=context["head"], role="reference")
        changed = copy.deepcopy(proof)
        name = next(iter(changed["entries"]))
        changed["entries"][name]["blob"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "Full retained Git tree"):
            c.verify_proof(changed, expected_head=context["head"], role="reference")
        with self.assertRaisesRegex(ValueError, "identity or role"):
            c.verify_proof(proof, expected_head="f" * 40, role="reference")
        with self.assertRaisesRegex(ValueError, "identity or role"):
            c.verify_proof(proof, expected_head=context["head"], role="candidate")

    def test_noncanonical_or_colliding_git_tree_paths_are_refused(self):
        row = {"mode": "100644", "blob": "1" * 40}
        with self.assertRaisesRegex(ValueError, "Noncanonical"):
            c.tree_identity({"../outside": row})
        with self.assertRaisesRegex(ValueError, "prefix collision"):
            c.tree_identity({"file": row, "file/child": row})
        with self.assertRaisesRegex(ValueError, "Invalid retained"):
            c.tree_identity({"link": {"mode": "120000", "blob": "1" * 40}})

    def test_payload_bytes_modes_and_exact_roster_are_checked(self):
        with tempfile.TemporaryDirectory(prefix="trnm-payload-control-", dir="/tmp") as temp:
            root = Path(temp)
            path = root / "source.rs"
            path.write_bytes(b"complete source\n")
            path.chmod(0o644)
            entry = {"source.rs": {"mode": "100644", "blob": c.common.git_blob(path.read_bytes())}}
            proof = c.payload_snapshot(root, ["source.rs"], entry)
            self.assertEqual(proof["source.rs"]["mode"], "100644")
            path.chmod(0o755)
            with self.assertRaisesRegex(ValueError, "bytes or mode"):
                c.payload_snapshot(root, ["source.rs"], entry)
            path.chmod(0o644)
            (root / "extra").mkdir()
            with self.assertRaisesRegex(ValueError, "extra or missing directory"):
                c.payload_snapshot(root, ["source.rs"], entry)

    def test_unselected_manifest_is_refused_before_payload_extraction(self):
        with tempfile.TemporaryDirectory(prefix="trnm-carrier-control-", dir="/tmp") as temp:
            root = Path(temp)
            raw = b'{"schema":"unrelated"}\n'
            archive = root / "owned.tar.gz"
            with tarfile.open(archive, "w:gz") as stream:
                info = tarfile.TarInfo("manifest.json")
                info.mode, info.size = 0o644, len(raw)
                stream.addfile(info, io.BytesIO(raw))
            with self.assertRaisesRegex(ValueError, "schema or scope"):
                pack.unpack_archive(archive, root / "readback", manifest_sha256=c.identity(raw)["sha256"],
                                    reference_head="1" * 40, candidate_head="2" * 40)
            self.assertEqual(list((root / "readback").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
