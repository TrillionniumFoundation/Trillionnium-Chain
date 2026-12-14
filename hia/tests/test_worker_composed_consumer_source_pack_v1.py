"""Controls for the new composed carrier; real archive builds have their own gate."""
import copy
import io
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import unittest

from hia.platform.worker_composed_consumer_source_pack_v1 import contract as c, pack


class ComposedSourceCarrierV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pin = c.input_pin()
        cls.admitted = c.reference_admission(c.ROOT, check_render=True)
        cls.directory = tempfile.TemporaryDirectory(prefix="trnm-composed-pack-controls-", dir="/tmp")
        cls.base = Path(cls.directory.name)
        cls.reference, cls.selected = cls.base / "reference", cls.base / "selected"
        names = set(cls.admitted["legacy"]["union"]) | set(cls.pin["sources"]) | set(c.DELIVERY_SUPPORT)
        for root in (cls.reference, cls.selected):
            root.mkdir()
            for name in names:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(c.ROOT / name, path)
        for name, raw in cls.admitted["preview"].items():
            path = cls.selected / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_frozen_and_composed_source_domains_remain_distinct(self):
        result = c.source_domains(self.reference, self.selected)
        self.assertEqual(result["legacy_admission_counts"], dict(c.legacy.ADMISSIONS))
        self.assertEqual(result["original_admission_union"], 466)
        self.assertEqual(result["original_v6_inputs"], 439)
        self.assertEqual(result["composed_original_sources"], 556)
        self.assertEqual(result["composed_effective_sources"], 563)
        self.assertEqual(len(result["candidate_sources"]), 11)
        self.assertEqual(result["inverse"], {name: c.identity(c.read(self.reference, name)) for name in c.ORDINARY})
        self.assertFalse(result["legacy_pins_changed"])
        self.assertFalse(result["inverse_used_as_current_selected_bytes"])
        self.assertNotIn("worker_runtime_accepted", result)
        self.assertIn("private submission v6 source identity differs:", result["original_only_selected_refusal"])

    def test_exact_seventeen_paths_and_two_separate_archives(self):
        self.assertEqual(len(c.ORDINARY), 4)
        self.assertEqual(len(c.GENERATED_SOURCES), 7)
        self.assertEqual(len(c.ARTIFACTS), 6)
        self.assertEqual(len(set(c.ORDINARY) | set(c.GENERATED)), 17)
        self.assertFalse(set(c.ARTIFACTS) & set(self.pin["candidate_sources"]))
        self.assertFalse(set(c.ARTIFACTS) & set(self.pin["sources"]))
        self.assertEqual(len(self.pin["native_source_names"]), 549)
        self.assertFalse(any(name.startswith(c.PREFIX) for name in self.pin["sources"]))
        a, b = (self.pin["components"][role] for role in c.ROLES)
        self.assertEqual((len(a["defined_globals"]), len(b["defined_globals"])), (43, 17))
        self.assertFalse(set(a["defined_globals"]) & set(b["defined_globals"]))
        self.assertNotEqual(a["archive"], b["archive"])

    def test_changed_construction_binding_is_refused(self):
        with tempfile.TemporaryDirectory(prefix="trnm-composed-pin-", dir="/tmp") as temp:
            root = Path(temp)
            path = root / c.INPUT_PIN
            path.parent.mkdir(parents=True)
            path.write_bytes(c.read(c.ROOT, c.INPUT_PIN))
            self.assertEqual(c.input_pin(root), self.pin)
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "construction input binding changed"):
                c.input_pin(root)

    def test_missing_or_changed_new_generated_sources_are_refused(self):
        for name in (c.transform.BUILDER, c.transform.DISPATCH, c.transform.LIBRARY):
            with self.subTest(name=name):
                path = self.selected / name
                raw = path.read_bytes()
                try:
                    path.unlink()
                    with self.assertRaises(FileNotFoundError):
                        c.source_domains(self.reference, self.selected)
                    path.write_bytes(raw + b"\n")
                    with self.assertRaisesRegex(ValueError, "reviewed eleven sources"):
                        c.source_domains(self.reference, self.selected)
                finally:
                    path.write_bytes(raw)

    def test_composed_reference_and_unchanged_candidate_inputs_are_bound(self):
        name = "hia/platform/worker_journal_ingress_snapshot_static_v1/owner_sections.ld"
        for root in (self.reference, self.selected):
            with self.subTest(role=root.name):
                path = root / name
                raw = path.read_bytes()
                try:
                    path.write_bytes(raw + b"\n")
                    with self.assertRaisesRegex(ValueError, "Composed original source changed|unmodified input"):
                        c.source_domains(self.reference, self.selected)
                finally:
                    path.write_bytes(raw)

    def test_both_bridge_formatting_modules_are_required(self):
        for bridge in ("worker_private_manual_pending_error_bridge", "worker_private_pending_error_bridge"):
            name = "hia/platform/" + bridge + "/adapter_tests.rs"
            with self.subTest(name=name):
                path = self.selected / name
                raw = path.read_bytes()
                try:
                    path.unlink()
                    with self.assertRaises(FileNotFoundError):
                        c.source_domains(self.reference, self.selected)
                    path.write_bytes(raw + b"\n")
                    with self.assertRaisesRegex(ValueError, "delivery support differs"):
                        c.source_domains(self.reference, self.selected)
                finally:
                    path.write_bytes(raw)

    def test_inventory_retains_original_and_adds_every_composed_input(self):
        original = c.read(c.ROOT, c.INVENTORY)
        original_names = c.inventory_names(original)
        self.assertEqual(len(original_names), 2196)
        names = sorted(set(c.reference_names(original_names)) | set(c.GENERATED))
        derived = c.selected_inventory(names, "1" * 40, "2" * 40)
        self.assertIn(b"pub const COMPOSED_FILES_V1", derived)
        self.assertNotIn(b"SELECTED_FILES_V2", derived)
        for name in (*c.GENERATED, c.transform.OWN + "regression_tests.rs"):
            self.assertIn(('        "' + name + '",').encode(), derived)
            with self.assertRaises(ValueError):
                c.selected_inventory(sorted(set(names) - {name}), "1" * 40, "2" * 40)
        self.assertEqual(c.read(c.ROOT, c.INVENTORY), original)
        with self.assertRaisesRegex(ValueError, "distinct real commit"):
            c.selected_inventory(names, "1" * 40, "1" * 40)

    def metadata_fixture(self):
        """Format-control data only; this never supplies a complete accepted carrier."""
        value = copy.deepcopy(self.pin["package_policy"])
        value.update(sources=copy.deepcopy(self.pin["sources"]),
                     candidate_sources=copy.deepcopy(self.pin["candidate_sources"]),
                     overwritten_reference_sources={name: self.pin["sources"][name] for name in c.ORDINARY},
                     frozen_private_admission=c.frozen_private_record(self.reference))
        native = copy.deepcopy(self.pin["native_policy"])
        native.update(source_inputs={name: self.pin["sources"][name] for name in self.pin["native_source_names"]},
                      frozen_ack=copy.deepcopy(self.pin["frozen_ack"]),
                      partial_link={**copy.deepcopy(self.pin["partial_link"]), "command": c.identity(b"format-control command")},
                      components={})
        for field in ("defined_globals", "public", "runtime_imports"):
            native[field] = sorted(set().union(*(set(self.pin["components"][role][field]) for role in c.ROLES)))
        value["archives"], value["scripts"] = {}, {}
        for role in c.ROLES:
            expected = self.pin["components"][role]
            directory = "/format-control/native/" + role
            native[role + "_directory"] = directory
            native["components"][role] = {
                "directory": directory,
                "archive": {"path": directory + "/owner.a", **expected["archive"]},
                "linker_script": {"path": directory + "/owner_sections.ld", **expected["linker_script"]},
                "manifest": {"path": directory + "/static-owner.json", **c.identity(b"format-control manifest")},
                **{field: expected[field] for field in ("defined_globals", "public", "runtime_imports")},
            }
            value["archives"][role] = {"path": role + ".hex", "decoded": expected["archive"],
                                      "hex": c.identity(b"format-control only"),
                                      "encoding": "lowercase-hex-64-byte-lines-lf"}
            value["scripts"][role] = {"path": role + ".ld", **expected["linker_script"]}
        value["native"] = native
        value["native_composition_manifest"] = c.identity(pack.serialized(native))
        return value

    def test_package_source_roles_component_rosters_and_policy_cannot_change(self):
        baseline = self.metadata_fixture()
        self.assertEqual(c.package_manifest(baseline, self.reference), baseline)
        variants = []
        row = copy.deepcopy(baseline)
        row["sources"][c.ORDINARY[0]] = row["candidate_sources"][c.ORDINARY[0]]
        variants.append(row)
        row = copy.deepcopy(baseline)
        row["native"]["defined_globals"].pop()
        variants.append(row)
        row = copy.deepcopy(baseline)
        row["archives"]["private"]["path"] = "ingress.hex"
        variants.append(row)
        row = copy.deepcopy(baseline)
        row["original_private_binding_replaced"] = True
        variants.append(row)
        row = copy.deepcopy(baseline)
        row["sources"][c.ARTIFACTS[1]] = c.identity(b"self hash")
        variants.append(row)
        for index, row in enumerate(variants):
            with self.subTest(index=index), self.assertRaises(ValueError):
                c.package_manifest(row, self.reference)

    def test_embedded_native_manifest_requires_its_canonical_json_identity(self):
        baseline = self.metadata_fixture()
        self.assertEqual(c.package_manifest(baseline, self.reference), baseline)
        canonical = pack.serialized(baseline["native"])
        alternatives = (
            c.identity(b"format-control unrelated native composition"),
            c.identity(canonical[:-1]),
            c.identity(json.dumps(baseline["native"], sort_keys=True).encode("utf-8")),
        )
        for supplied in alternatives:
            with self.subTest(identity=supplied):
                changed = copy.deepcopy(baseline)
                changed["native_composition_manifest"] = supplied
                with self.assertRaisesRegex(ValueError, "does not bind the embedded canonical JSON"):
                    c.package_manifest(changed, self.reference)

    def test_native_per_run_directory_changes_require_a_new_composition_identity(self):
        value = self.metadata_fixture()
        role = "private"
        directory = "/format-control/another-native/" + role
        value["native"][role + "_directory"] = directory
        part = value["native"]["components"][role]
        part["directory"] = directory
        for field, filename in (("archive", "owner.a"), ("linker_script", "owner_sections.ld"),
                                ("manifest", "static-owner.json")):
            part[field]["path"] = directory + "/" + filename
        with self.assertRaisesRegex(ValueError, "does not bind the embedded canonical JSON"):
            c.package_manifest(value, self.reference)
        value["native_composition_manifest"] = c.identity(pack.serialized(value["native"]))
        self.assertEqual(c.package_manifest(value, self.reference), value)

    def test_directory_verification_receipt_has_a_distinct_directory_only_scope(self):
        self.assertEqual(pack.DIRECTORY_RECEIPT_SCHEMA,
                         "trnm.worker-composed-consumer-source-directory-verification.v1")
        self.assertNotEqual(pack.DIRECTORY_RECEIPT_SCHEMA, c.SCHEMA)
        self.assertTrue(pack.DIRECTORY_SCOPE["directory_payload_verified"])
        self.assertFalse(pack.DIRECTORY_SCOPE["archive_write_verified"])
        self.assertFalse(pack.DIRECTORY_SCOPE["archive_readback_verified"])
        self.assertNotIn("source_pack_round_trip_verified", pack.DIRECTORY_SCOPE)
        self.assertEqual({name: pack.DIRECTORY_SCOPE[name] for name in pack.SCOPE}, pack.SCOPE)
        self.assertNotIn("directory_payload_verified", pack.SCOPE)

    def test_complete_binding_matches_the_actual_package_generator(self):
        from hia.platform.worker_ingress_consumer_v1 import package
        value = self.metadata_fixture()
        raw = pack.serialized(value)
        self.assertEqual(c.binding_source(value, raw), package.binding(value, raw))
        altered = c.binding_source(value, raw + b"\n")
        self.assertNotEqual(altered, c.binding_source(value, raw))
        self.assertNotIn(c.ARTIFACTS[1].encode(), c.binding_source(value, raw))

    def test_fake_artifact_bytes_cannot_complete_a_valid_metadata_roster(self):
        with tempfile.TemporaryDirectory(prefix="trnm-composed-artifact-control-", dir="/tmp") as temp:
            root = Path(temp)
            value = self.metadata_fixture()
            private_raw = bytes.fromhex(c.read(self.reference, c.legacy.BOUNDARY + "private_submission_v6_selfhost.hex").decode())
            encoded = c.encoded_archive(private_raw)
            self.assertEqual(c.identity(private_raw), self.pin["components"]["private"]["archive"])
            (root / "private.hex").write_bytes(encoded)
            (root / "private.ld").write_bytes(c.read(self.reference, c.legacy.BOUNDARY + "private_submission_v6_sections.ld"))
            value["archives"]["private"]["hex"] = c.identity(encoded)
            invalid = c.encoded_archive(b"!<arch>\n")
            (root / "ingress.hex").write_bytes(invalid)
            value["archives"]["ingress"]["hex"] = c.identity(invalid)
            raw = pack.serialized(value)
            (root / "manifest.json").write_bytes(raw)
            (root / "binding.rs").write_bytes(c.binding_source(value, raw))
            with self.assertRaisesRegex(ValueError, "archive or linker bytes differ: ingress"):
                c.package_artifacts(root, self.reference)
            (root / "binding.rs").write_bytes((root / "binding.rs").read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "Generated composed binding"):
                c.package_artifacts(root, self.reference)

    def test_source_only_control_cannot_grant_missing_artifact_acceptance(self):
        with self.assertRaisesRegex(ValueError, "Source root must be an existing absolute directory"):
            c.source_pair(self.reference, self.selected)

    def test_real_commit_tree_and_roles_are_verified(self):
        context = {"role": "reference", "head": c.snapshot.git(c.ROOT, "rev-parse", "HEAD").decode().strip(),
                   "tree": c.snapshot.git(c.ROOT, "rev-parse", "HEAD^{tree}").decode().strip(),
                   "origin": c.snapshot.git(c.ROOT, "remote", "get-url", "origin").decode().strip()}
        proof = c.proof(c.ROOT, context)
        c.verify_proof(proof, expected_head=context["head"], role="reference")
        changed = copy.deepcopy(proof)
        changed["entries"][next(iter(changed["entries"]))]["blob"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "Full retained Git tree"):
            c.verify_proof(changed, expected_head=context["head"], role="reference")
        with self.assertRaisesRegex(ValueError, "identity or role"):
            c.verify_pair_proof(proof, proof, expected_reference=context["head"], expected_candidate="f" * 40)

    def test_old_private_manifest_is_refused_before_any_extraction(self):
        with tempfile.TemporaryDirectory(prefix="trnm-composed-old-schema-", dir="/tmp") as temp:
            root = Path(temp)
            raw = pack.serialized({"schema": c.legacy.SCHEMA})
            archive = root / "old.tar.gz"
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
