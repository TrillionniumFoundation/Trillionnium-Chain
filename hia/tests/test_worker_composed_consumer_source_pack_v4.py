"""Five-owner controls; complete carriers require genuine R/C/K commits."""
import copy
import gzip
import io
import json
import os
from pathlib import Path
import shutil
import tarfile
import tempfile
import unittest

from hia.platform.worker_composed_consumer_source_pack_v4 import contract as c, pack, codec


class FiveOwnerSourceControls(unittest.TestCase):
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
        self.assertEqual(result["composed_original_sources"], len(self.pin["sources"]))
        self.assertEqual(result["composed_effective_sources"], len(self.pin["sources"]) + 9)
        self.assertEqual(len(result["candidate_sources"]), 15)
        self.assertEqual(result["inverse"], {name: c.identity(c.read(self.reference, name)) for name in c.ORDINARY})
        self.assertFalse(result["legacy_pins_changed"])
        self.assertFalse(result["inverse_used_as_current_selected_bytes"])
        self.assertNotIn("worker_runtime_accepted", result)
        self.assertIn("private submission v6 source identity differs:", result["original_only_selected_refusal"])

    def test_exact_twenty_seven_paths_and_five_separate_archives(self):
        self.assertEqual(len(c.ORDINARY), 6)
        self.assertEqual(len(c.GENERATED_SOURCES), 9)
        self.assertEqual(len(c.ARTIFACTS), 12)
        self.assertEqual(len(set(c.ORDINARY) | set(c.GENERATED)), 27)
        self.assertFalse(set(c.ARTIFACTS) & set(self.pin["candidate_sources"]))
        self.assertFalse(set(c.ARTIFACTS) & set(self.pin["sources"]))
        self.assertGreaterEqual(len(self.pin["native_source_names"]), 620)
        self.assertFalse(any(name.startswith(c.PREFIX) for name in self.pin["sources"]))
        globals_by_role = [self.pin["components"][role]["defined_globals"] for role in c.ROLES]
        self.assertEqual([len(rows) for rows in globals_by_role], [43, 17, 14, 1, 4])
        self.assertEqual(sum(map(len, globals_by_role)), len(set().union(*map(set, globals_by_role))))
        self.assertEqual(c.OBJECT_COUNTS, dict(zip(c.ROLES, (19, 6, 4, 1, 2))))
        self.assertEqual(sum(c.OBJECT_COUNTS.values()), 32)
        self.assertEqual(len({self.pin["components"][role]["archive"]["sha256"] for role in c.ROLES}), 5)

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
        for name in (c.transform.BUILDER, c.transform.flush.cas.DISPATCH, c.transform.flush.cas.JOURNAL_SELECTED, c.transform.LIBRARY):
            with self.subTest(name=name):
                path = self.selected / name
                raw = path.read_bytes()
                try:
                    path.unlink()
                    with self.assertRaises(FileNotFoundError):
                        c.source_domains(self.reference, self.selected)
                    path.write_bytes(raw + b"\n")
                    with self.assertRaisesRegex(ValueError, "reviewed fifteen sources"):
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
        self.assertIn(b"pub const COMPOSED_FILES_V4", derived)
        self.assertNotIn(b"SELECTED_FILES_V2", derived)
        for name in (*c.GENERATED, c.transform.flush.cas.OWN + "regression_tests.rs"):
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
                     native_members=copy.deepcopy(self.pin["native_members"]),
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
                         "trnm.worker-composed-consumer-source-directory-verification.v4")
        self.assertNotEqual(pack.DIRECTORY_RECEIPT_SCHEMA, c.SCHEMA)
        self.assertTrue(pack.DIRECTORY_SCOPE["directory_payload_verified"])
        self.assertFalse(pack.DIRECTORY_SCOPE["archive_write_verified"])
        self.assertFalse(pack.DIRECTORY_SCOPE["archive_readback_verified"])
        self.assertNotIn("source_pack_round_trip_verified", pack.DIRECTORY_SCOPE)
        self.assertEqual({name: pack.DIRECTORY_SCOPE[name] for name in pack.SCOPE}, pack.SCOPE)
        self.assertNotIn("directory_payload_verified", pack.SCOPE)

    def test_complete_binding_matches_the_actual_package_generator(self):
        from hia.platform.worker_ingress_consumer_v4 import package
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
            with self.assertRaisesRegex(ValueError, "Actual five-owner package manifest changed"):
                c.package_artifacts(root, self.reference)
            (root / "binding.rs").write_bytes((root / "binding.rs").read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "Actual five-owner package manifest changed"):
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
        with self.assertRaisesRegex(ValueError, "actual five-owner construction pair"):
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
                                    reference_head="1" * 40, candidate_head="2" * 40, constructor_head="3" * 40)
            self.assertEqual(list((root / "readback").iterdir()), [])

    def test_constructor_role_tree_and_tools_are_genuine_and_separate(self):
        head = c.snapshot.git(c.ROOT, "rev-parse", "HEAD").decode().strip()
        context = {"role": "constructor", "head": head,
                   "tree": c.snapshot.git(c.ROOT, "rev-parse", "HEAD^{tree}").decode().strip(),
                   "origin": c.snapshot.git(c.ROOT, "remote", "get-url", "origin").decode().strip()}
        proof = c.proof(c.ROOT, context)
        reference = copy.deepcopy(proof)
        reference["role"] = "reference"
        # This isolates the legal K=R proof case; it does not accept an R/C carrier.
        c.verify_constructor_proof(proof, reference, expected_constructor=head, tools=pack.tool_names())
        for key, value in (("role", "candidate"), ("head", "0" * 40),
                           ("tree", "0" * 40), ("commit_hex", "00")):
            changed = copy.deepcopy(proof)
            changed[key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                c.verify_constructor_proof(changed, reference, expected_constructor=head, tools=pack.tool_names())
        changed = copy.deepcopy(reference)
        name = "hia/platform/worker_ingress_consumer_v4/transform.py"
        changed["entries"][name]["blob"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "Constructor changed an original business or transform"):
            c.verify_constructor_proof(proof, changed, expected_constructor=head, tools=pack.tool_names())

    def test_constructor_tool_payload_bytes_modes_and_universe_are_bound(self):
        entries = c.snapshot.tree_entries(c.ROOT)
        names = [c.PREFIX + "codec.py", c.PREFIX + "contract.py"]
        with tempfile.TemporaryDirectory(prefix="trnm-v4-tool-payload-", dir="/tmp") as temp:
            root = Path(temp)
            for name in names:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(c.read(c.ROOT, name))
                path.chmod(0o755 if entries[name]["mode"] == "100755" else 0o644)
            baseline = c.payload_snapshot(root, names, entries)
            path = root / names[0]
            raw = path.read_bytes()
            for mutation in ("bytes", "mode", "missing", "extra"):
                with self.subTest(mutation=mutation):
                    if mutation == "bytes":
                        path.write_bytes(raw + b"\n")
                    elif mutation == "mode":
                        path.chmod(0o755)
                    elif mutation == "missing":
                        path.unlink()
                    else:
                        (root / "unexpected.py").write_bytes(b"# unrelated\n")
                    with self.assertRaises((ValueError, FileNotFoundError)):
                        c.payload_snapshot(root, names, entries)
                    path.write_bytes(raw)
                    path.chmod(0o644)
                    (root / "unexpected.py").unlink(missing_ok=True)
                    self.assertEqual(c.payload_snapshot(root, names, entries), baseline)

    def test_frozen_v1_pin_and_receipt_scope_are_unchanged(self):
        name = "hia/platform/worker_composed_consumer_source_pack_v1/construction_inputs_v1.json"
        self.assertEqual(c.identity(c.read(c.ROOT, name)), {
            "bytes": 148158, "sha256": "10d488feaa9a052c32364c17414a69836fb228a5411c79df184e370a7f3a0aba"})
        self.assertTrue(pack.SCOPE["constructor_is_separate_provenance_domain"])
        self.assertFalse(pack.SCOPE["constructor_ancestry_or_worker_runtime_claimed"])
        self.assertFalse(pack.SCOPE["original_or_selected_worker_executed"])
        self.assertNotIn("source_pack_round_trip_verified", pack.DIRECTORY_SCOPE)


class ArchiveCodecControls(unittest.TestCase):
    """Byte-transport controls only: no fabricated accepted source/native carrier."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="trnm-v4-codec-", dir="/tmp")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.payload = b"bounded transport control\n"
        self.value = {name: {} for name in ("reference_sources", "selected_sources", "tools", "derived")}
        self.value["derived"]["control.txt"] = {"mode": "100644", **c.identity(self.payload)}
        self.raw = codec.serialized(self.value)

    def archive(self, rows, name="control.tar.gz"):
        path = self.root / name
        with tarfile.open(path, "w:gz", format=tarfile.PAX_FORMAT) as stream:
            for label, raw, options in rows:
                member = tarfile.TarInfo(label)
                member.size, member.mode = len(raw), 0o644
                for key, value in options.items():
                    setattr(member, key, value)
                stream.addfile(member, io.BytesIO(raw) if member.isfile() else None)
        return path

    def rows(self):
        return [("manifest.json", self.raw, {}), ("derived/control.txt", self.payload, {})]

    def unpack(self, path, label="readback"):
        def admit_transport(value):
            self.assertEqual(value, self.value)
            return value
        return codec.unpack_members(path, self.root / label,
            manifest_sha256=c.identity(self.raw)["sha256"], admit_manifest=admit_transport)

    def test_real_deterministic_transport_write_readback_preserves_bytes(self):
        carrier = self.root / "transport"
        (carrier / "derived").mkdir(parents=True)
        (carrier / "manifest.json").write_bytes(self.raw)
        (carrier / "derived/control.txt").write_bytes(self.payload)
        a, b = self.root / "a.tar.gz", self.root / "b.tar.gz"
        self.assertEqual(codec.write_archive(carrier, a), codec.write_archive(carrier, b))
        self.assertEqual(a.read_bytes(), b.read_bytes())
        self.assertEqual(self.unpack(a), self.value)
        self.assertEqual((self.root / "readback/derived/control.txt").read_bytes(), self.payload)
        self.assertNotIn("schema", self.value)

    def test_all_expanded_input_is_counted_before_tar_parsing(self):
        raw = b"small ordinary transport budget control"
        compressed = gzip.compress(raw, mtime=0)
        destination = io.BytesIO()
        self.assertEqual(codec.expand_bounded(io.BytesIO(compressed), destination, limit=len(raw)), len(raw))
        self.assertEqual(destination.getvalue(), raw)
        with self.assertRaisesRegex(ValueError, "complete expanded-input byte budget"):
            codec.expand_bounded(io.BytesIO(compressed), io.BytesIO(), limit=8)

    def test_parser_reads_and_seeks_cannot_exceed_explicit_bounds(self):
        source = io.BytesIO(b"small bounded parser source")
        transport = codec.TarInput(source, len(source.getvalue()))
        for size in (-1, codec.READ_BYTES + 1):
            with self.subTest(size=size), self.assertRaisesRegex(ValueError, "metadata read"):
                transport.read(size)
            self.assertEqual(source.tell(), 0)
        for offset in (-1, transport.size + 1):
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, "outside the bounded"):
                transport.seek(offset)
        self.assertEqual(transport.read(5), b"small")

    def test_nonzero_data_after_tar_end_is_refused(self):
        path = self.archive(self.rows())
        with gzip.open(path, "ab") as extra:
            extra.write(b"small undeclared trailing data")
        with self.assertRaisesRegex(ValueError, "nonzero trailing tar data"):
            self.unpack(path)

    def test_duplicate_member_is_refused(self):
        with self.assertRaisesRegex(ValueError, "duplicate member"):
            self.unpack(self.archive(self.rows() + [self.rows()[1]]))

    def test_unlisted_member_is_refused(self):
        with self.assertRaisesRegex(ValueError, "Undeclared"):
            self.unpack(self.archive(self.rows() + [("derived/extra.txt", b"extra", {})]))

    def test_missing_member_is_refused(self):
        with self.assertRaisesRegex(ValueError, "truncated or missing"):
            self.unpack(self.archive(self.rows()[:1]))

    def test_changed_payload_or_mode_is_refused(self):
        for label, row in (("bytes", ("derived/control.txt", b"changed", {})),
                           ("mode", ("derived/control.txt", self.payload, {"mode": 0o755}))):
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "admitted bytes or mode"):
                self.unpack(self.archive([self.rows()[0], row], label + ".tar.gz"), label)

    def test_links_and_irregular_members_are_refused_before_writing(self):
        for index, kind in enumerate((tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.DIRTYPE,
                                      tarfile.FIFOTYPE, tarfile.CHRTYPE, tarfile.BLKTYPE)):
            row = ("derived/control.txt", b"", {"type": kind, "linkname": "elsewhere"})
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "irregular"):
                self.unpack(self.archive([self.rows()[0], row], str(index) + ".tar.gz"), "r" + str(index))
            self.assertFalse((self.root / ("r" + str(index)) / "derived/control.txt").exists())

    def test_noncanonical_paths_are_refused_before_writing(self):
        for index, name in enumerate(("../outside", "/absolute", "derived/../outside", "derived//double")):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Noncanonical"):
                self.unpack(self.archive([self.rows()[0], (name, b"bad", {})], str(index) + ".tar.gz"), "r" + str(index))
        self.assertFalse((self.root / "outside").exists())

    def test_manifest_identity_order_and_duplicates_are_refused(self):
        variants = (self.rows()[::-1], [("manifest.json", self.raw + b"\n", {})],
                    [("manifest.json", self.raw, {"mode": 0o755})])
        for index, rows in enumerate(variants):
            with self.subTest(index=index), self.assertRaisesRegex(ValueError, "externally selected manifest"):
                self.unpack(self.archive(rows, str(index) + ".tar.gz"), "r" + str(index))
        with self.assertRaisesRegex(ValueError, "Duplicate JSON field"):
            c.common.unique_json(b'{"field": 1, "field": 2}')

    def test_member_metadata_and_size_are_bounded(self):
        for key, value in (("size", c.common.MAX_SOURCE_BYTES + 1), ("mode", 0o4755),
                           ("uid", 1), ("gid", 1), ("mtime", 1), ("uname", "foreign"),
                           ("pax_headers", {"comment": "extra"}), ("sparse", [])):
            member = tarfile.TarInfo("bounded.bin")
            member.mode = 0o644
            setattr(member, key, value)
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "irregular"):
                codec.member_header(member)

    def test_prefix_collision_and_total_budget_are_refused(self):
        value = copy.deepcopy(self.value)
        value["derived"]["control.txt/child"] = value["derived"]["control.txt"]
        with self.assertRaisesRegex(ValueError, "prefix collision"):
            codec.declared_members(value)
        value = copy.deepcopy(self.value)
        value["derived"] = {str(index): {"mode": "100644", "bytes": c.common.MAX_SOURCE_BYTES,
                                       "sha256": "0" * 64} for index in range(33)}
        with self.assertRaisesRegex(ValueError, "byte budget"):
            codec.declared_members(value)

    def test_existing_and_linked_destinations_are_refused(self):
        path = self.archive(self.rows())
        (self.root / "existing").mkdir()
        (self.root / "linked").symlink_to(self.root / "existing", target_is_directory=True)
        for label in ("existing", "linked"):
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "fresh canonical"):
                self.unpack(path, label)
        alias = self.root / "alias.tar.gz"
        os.link(path, alias)
        with self.assertRaisesRegex(ValueError, "aliased"):
            self.unpack(alias, "hardlink")

    def test_old_schema_cannot_enter_public_v4_unpack(self):
        for index, schema in enumerate((c.legacy.SCHEMA, "trnm.worker-composed-consumer-selected-source-pack.v1")):
            raw = codec.serialized({"schema": schema})
            path = self.archive([("manifest.json", raw, {})], str(index) + ".tar.gz")
            destination = self.root / ("legacy" + str(index))
            with self.assertRaisesRegex(ValueError, "schema or scope"):
                pack.unpack_archive(path, destination, manifest_sha256=c.identity(raw)["sha256"],
                    reference_head="1" * 40, candidate_head="2" * 40, constructor_head="3" * 40)
            self.assertEqual(list(destination.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
