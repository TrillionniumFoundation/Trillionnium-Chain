"""Bounded pure contracts for the six-member marker publication.

Synthetic manifests below are validation fixtures only. They do not claim an
emission or a source-qualified build. Archive input comes from an explicitly
supplied real static composition or the current installed publication.
"""
import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "hia/platform/node_init_marker_validation_v1/"
SPEC = importlib.util.spec_from_file_location("_marker_publication_tests", ROOT / PREFIX / "install_publication.py")
pub = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pub)

def synthetic_receipt(original, source, source_map):
    return {
        "schema": "trnm.hia.selfhost-build.v1", "ok": True, "kind": "object",
        "status": "native_emitted_not_executed", "exports": ["f0"],
        "compiler_sha256": pub.COMPILER_SHA256,
        "artifact_bytes": original["bytes"], "artifact_sha256": original["sha256"],
        "object_sha256": original["sha256"],
        "claims": {"direct_machine_code": True, "external_linker_used": False,
                   "fallback_used": False, "python_emitter_used": False,
                   "self_hosted": True, "whole_native_delivery_qualified": False},
        "chain_migration": {
            "backend": "selfhost", "toolchain_revision": pub.TOOLCHAIN_COMMIT,
            "toolchain_repository": "TrillionniumFoundation/Hepta",
            "whole_chain_native": False, "hosted_build_driver": True,
            "source_sha256": source_map[source]["sha256"],
            "composed_source_sha256": source_map[source]["sha256"],
            "inputs": [{"path": source.removeprefix("hia/"), "sha256": source_map[source]["sha256"]},
                       {"path": "components.json", "sha256": source_map["hia/components.json"]["sha256"]}],
        },
    }

def synthetic_manifest(owner, sources, callers):
    source_by_stem = {
        "node_init_io_step": pub.BASE.BASE.STEP,
        "node_init_marker_encode": pub.BASE.BASE.ENCODER,
        "node_init_cleanup_step": pub.BASE.STEP,
        "node_init_marker_validation": pub.STEP,
    }
    records = {}
    for stem, original in owner.ORIGINALS.items():
        records[stem] = {
            "original": original,
            "renamed": owner.MEMBERS[stem + ".o"]["object"],
            "export": owner.MEMBERS[stem + ".o"]["defined_symbols"][0],
            "receipt": synthetic_receipt(original, source_by_stem[stem], sources),
        }
    result = {
        "schema": owner.STATIC_SCHEMA, "status": "EMITTED_NOT_EXECUTED",
        "profile": "selfhost", "target": "x86_64-unknown-linux-gnu",
        "source_files": {n: sources[n] for n in owner.NATIVE_SOURCES},
        "support_files": {n: sources[n] for n in owner.SUPPORT_SOURCES},
        "tooling_files": {n: sources[n] for n in owner.TOOLING_SOURCES},
        "caller_sources": {n: sources[n] for n in callers},
        "compiler": owner.COMPILER, "archive": owner.ARCHIVE,
        "archive_hex": owner.ARCHIVE_HEX, "archive_members": copy.deepcopy(owner.MEMBERS),
        "member_order": list(owner.MEMBER_ORDER), "public_symbols": list(owner.PUBLIC_SYMBOLS),
        "build_records": records, "minimum_caller_binding_present": True,
        "source_interval_unchanged": True, "native_io_executed_by_this_build": False,
        "whole_node_qualified": False, "production_activation": False,
    }
    if owner is pub.BASE.BASE:
        result["private_step_symbol"] = owner.STEP_SYMBOL
        result["transport_call"] = owner.TRANSPORT_CALL
    else:
        result["private_step_symbols"] = list(owner.PRIVATE_STEP_SYMBOLS)
        result["transport_calls"] = copy.deepcopy(owner.TRANSPORT_CALLS)
        if owner is pub:
            result["prior_five_manifest"] = synthetic_manifest(owner.BASE, sources, callers)
            result["prior_five_archive_unchanged"] = True
        else:
            result["prior_three_manifest"] = synthetic_manifest(owner.BASE, sources, callers)
            result["prior_three_archive_unchanged"] = True
    return result

class NodeMarkerPublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registration_files = {
            n: pub.read_regular(ROOT, n) for n in
            ("hia/components.json", "config/hia-migration-additions-v2.json", *pub.IMMUTABLE)
        }
        encoded = Path(os.environ.get(
            "TRNM_NODE_MARKER_PUBLICATION_TEST_ARCHIVE",
            str(ROOT / pub.NATIVE / pub.PUBLICATION_NAMES[0]),
        )).absolute()
        cls.encoded = pub.read_regular(encoded.parent, encoded.name)
        cls.archive = bytes.fromhex(cls.encoded.decode().strip())
        cls.members = pub.validate_archive(cls.archive, cls.encoded)
        cls.callers = pub.REQUIRED_CALLERS
        names = set(pub.NATIVE_SOURCES + pub.SUPPORT_SOURCES + pub.TOOLING_SOURCES + cls.callers)
        cls.sources = {n: pub.identity(("synthetic-only-source:" + n).encode()) for n in names}
        cls.synthetic = synthetic_manifest(pub, cls.sources, cls.callers)

    def test_registration_recovers_complete_fifteenth_and_earlier_graphs(self):
        answer = pub.validate_registration(self.registration_files)
        self.assertEqual(answer["current_include_entries"], 763)
        self.assertEqual(answer["current_additional_foundations"], 69)
        restored = pub.registration_parent(self.registration_files)
        self.assertEqual(pub.identity(restored["hia/components.json"]), pub.PARENT_COMPONENTS)
        self.assertEqual(pub.identity(restored["config/hia-migration-additions-v2.json"]), pub.PARENT_MIGRATION)
        self.assertEqual(answer["open_gates"], answer["prior_registration_exact"]["open_gates"])
        self.assertFalse(answer["whole_chain_native"])
        self.assertFalse(answer["retirement_accepted"])
        self.assertEqual(pub.identity(pub.read_regular(ROOT, pub.PARENT_PATH)),
                         {"bytes": pub.PARENT_PIN[0], "sha256": pub.PARENT_PIN[1]})
        for name in ("hia/tests/node_init_cleanup_original_v15.py",
                     "hia/tests/test_node_init_cleanup_original.py",
                     pub.BOUNDARY + "unix_layout_witness.c"):
            self.assertIn(name, pub.REUSED_CALLERS)
            self.assertIn(name, pub.REQUIRED_CALLERS)
            size, sha = pub.REVIEWED[name]
            self.assertEqual(pub.identity(pub.read_regular(ROOT, name)),
                             {"bytes": size, "sha256": sha})

    def test_registration_rejects_missing_duplicate_changed_or_reowned_inputs(self):
        bad = []
        changed = dict(self.registration_files)
        changed["hia/components.json"] = changed["hia/components.json"].replace(pub.COMPONENT_DELTA, b"", 1)
        bad.append(changed)
        changed = dict(self.registration_files)
        changed["hia/components.json"] = changed["hia/components.json"].replace(
            pub.COMPONENT_DELTA, pub.COMPONENT_DELTA + pub.COMPONENT_DELTA, 1)
        bad.append(changed)
        for mutation in ("scope", "owner", "prior-byte"):
            changed = dict(self.registration_files)
            data = pub.parse_json(changed["config/hia-migration-additions-v2.json"], "fixture")
            if mutation == "scope":
                data["production_activation"] = True
            elif mutation == "owner":
                data["native_foundations"][-1]["id"] = pub.BASE.FOUNDATION_ID
            else:
                data["native_foundations"][0]["unexpected_marker_fixture_field"] = True
            changed["config/hia-migration-additions-v2.json"] = pub.canonical_json(data)
            bad.append(changed)
        changed = dict(self.registration_files)
        key = next(iter(pub.IMMUTABLE))
        changed[key] += b"\n"
        bad.append(changed)
        for index, files in enumerate(bad):
            with self.subTest(index=index):
                with self.assertRaises(ValueError):
                    pub.validate_registration(files)

    def test_current_marker_source_inverse_recovers_exact_frozen_parent(self):
        answer = pub.marker_source_binding(ROOT)
        self.assertTrue(answer["marker_validation_projection_applied"])
        self.assertEqual(answer["parent_store"], {
            "bytes": 397038, "sha256": "e329bb588b7b95c162fa58b501d2321ec96afa56647fcc6997ed6b61ca9d86a0"})
        self.assertEqual(answer["parent_library"], {
            "bytes": 2939, "sha256": "4cb5fd527fe309202a3800fbd69b4b009ecc1ad888a92920b069d7f5fa269da6"})

    def test_marker_source_inverse_refuses_changed_selected_or_retained_bytes(self):
        metadata = json.loads(pub.read_regular(ROOT, PREFIX + "store_inverse.json"))
        names = set(metadata["required_sources"]) | {PREFIX + "store_original.py", PREFIX + "store_inverse.json"}
        with tempfile.TemporaryDirectory(prefix="marker-publication-inverse-") as temporary:
            root = Path(temporary).resolve()
            for n in names:
                path = root / n
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(pub.read_regular(ROOT, n))
            pub.marker_source_binding(root)
            path = root / (pub.NODE + "src/store.rs")
            raw = path.read_bytes()
            path.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "bound source differs"):
                pub.marker_source_binding(root)

    def test_six_actual_members_retain_all_five_predecessor_objects(self):
        self.assertEqual(tuple(self.members), pub.MEMBER_ORDER)
        self.assertEqual(len(self.members), 6)
        for name in pub.BASE.MEMBER_ORDER:
            self.assertEqual(pub.identity(self.members[name]), pub.BASE.MEMBERS[name]["object"])
        self.assertEqual(pub.identity(self.members[pub.MARKER_MEMBER]), pub.MEMBERS[pub.MARKER_MEMBER]["object"])
        self.assertEqual(pub.identity(self.archive), pub.ARCHIVE)
        self.assertEqual(self.encoded, self.archive.hex().encode() + b"\n")

    def test_archive_refuses_old_only_truncation_extra_and_changed_member(self):
        changed = bytearray(self.archive)
        changed[-1] ^= 1
        marker_at = self.archive.index(self.members[pub.MARKER_MEMBER])
        for raw in (self.archive[:marker_at - 60], self.archive[:-1], self.archive + b"\0", bytes(changed)):
            with self.subTest(length=len(raw)):
                with self.assertRaisesRegex(ValueError, "complete six-member archive"):
                    pub.validate_archive(raw, raw.hex().encode() + b"\n")

    def test_synthetic_manifest_requires_all_source_groups_and_nested_records(self):
        self.assertEqual(pub.validate_static_manifest(self.synthetic, self.sources, self.callers), self.sources)
        prior = self.synthetic["prior_five_manifest"]
        earliest = prior["prior_three_manifest"]
        for manifest in (self.synthetic, prior, earliest):
            self.assertEqual(manifest["support_files"], self.synthetic["support_files"])
            self.assertEqual(manifest["caller_sources"], self.synthetic["caller_sources"])
        self.assertEqual(set(prior["build_records"]), set(pub.BASE.ORIGINALS))
        self.assertEqual(set(earliest["build_records"]), set(pub.BASE.BASE.ORIGINALS))

    def test_each_generation_refuses_stale_registry_receipt_or_changed_object(self):
        locations = (
            ((), "node_init_marker_validation"),
            (("prior_five_manifest",), "node_init_cleanup_step"),
            (("prior_five_manifest", "prior_three_manifest"), "node_init_io_step"),
            (("prior_five_manifest", "prior_three_manifest"), "node_init_marker_encode"),
        )
        for path, stem in locations:
            changed = copy.deepcopy(self.synthetic)
            owner = changed
            for key in path:
                owner = owner[key]
            owner["build_records"][stem]["receipt"]["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
            with self.subTest(stem=stem):
                with self.assertRaises(ValueError):
                    pub.validate_static_manifest(changed, self.sources, self.callers)
        changed = copy.deepcopy(self.synthetic)
        changed["build_records"]["node_init_marker_validation"]["renamed"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            pub.validate_static_manifest(changed, self.sources, self.callers)

    def test_member_symbol_transport_scope_and_caller_omissions_are_refused(self):
        changes = []
        for field in ("member_order", "public_symbols", "private_step_symbols"):
            changed = copy.deepcopy(self.synthetic)
            changed[field].pop()
            changes.append(changed)
        changed = copy.deepcopy(self.synthetic)
        changed["transport_calls"].pop(next(iter(changed["transport_calls"])))
        changes.append(changed)
        changed = copy.deepcopy(self.synthetic)
        changed["prior_five_archive_unchanged"] = False
        changes.append(changed)
        changed = copy.deepcopy(self.synthetic)
        changed["whole_node_qualified"] = True
        changes.append(changed)
        for name in (PREFIX + "store_chain.py",
                     "hia/tests/node_init_cleanup_original_v15.py",
                     "hia/tests/test_node_init_cleanup_original.py",
                     pub.BOUNDARY + "unix_layout_witness.c"):
            changed = copy.deepcopy(self.synthetic)
            changed["caller_sources"].pop(name)
            changes.append(changed)
        changed = copy.deepcopy(self.synthetic)
        changed["source_files"].pop(pub.STEP)
        changes.append(changed)
        for index, manifest in enumerate(changes):
            with self.subTest(index=index):
                with self.assertRaises(ValueError):
                    pub.validate_static_manifest(manifest, self.sources, self.callers)
        reduced = dict(self.sources)
        reduced.pop(PREFIX + "store_chain.py")
        with self.assertRaises(ValueError):
            pub.validate_static_manifest(self.synthetic, reduced, self.callers)

    def test_binding_keeps_existing_constants_sorted_roster_and_excludes_generated_cycles(self):
        raw = pub.canonical_json(self.synthetic)
        text = pub.render_binding(raw, self.sources).decode()
        for name, value in (("ARCHIVE_BYTES", pub.ARCHIVE["bytes"]),
                            ("ARCHIVE_HEX_BYTES", pub.ARCHIVE_HEX["bytes"]),
                            ("MANIFEST_BYTES", len(raw))):
            self.assertIn("pub const " + name + ": usize = " + str(value) + ";", text)
        self.assertIn(pub.ARCHIVE["sha256"], text)
        self.assertIn(pub.identity(raw)["sha256"], text)
        positions = [text.index(json.dumps(name)) for name in sorted(self.sources)]
        self.assertEqual(positions, sorted(positions))
        for name in pub.PUBLICATION_NAMES:
            with self.assertRaisesRegex(ValueError, "generated publication source cycle"):
                pub.validate_source_map({pub.NATIVE + name: pub.identity(b"generated")})
        bad = dict(self.sources)
        key = next(iter(bad))
        bad[key] = {"bytes": True, "sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "malformed source identity"):
            pub.validate_source_map(bad)

    def test_previous_receipt_requires_installed_complete_parent_or_current_group(self):
        def receipt(owner):
            return {
                "schema": owner.SCHEMA, "status": "INSTALLED_NOT_EXECUTED",
                "archive": owner.ARCHIVE, "archive_members": owner.MEMBERS,
                "source_interval_unchanged": True,
                "publication": {n: pub.identity(("fixture:" + n).encode()) for n in pub.PUBLICATION_NAMES},
            }
        for owner in (pub.BASE, pub):
            expected = receipt(owner)
            self.assertEqual(pub.previous_installation(expected), expected["publication"])
            for field, value in (
                ("status", "PREPARED_NOT_EXECUTED"),
                ("archive", pub.BASE.BASE.ARCHIVE),
                ("archive_members", {}),
                ("source_interval_unchanged", False),
                ("schema", pub.BASE.BASE.SCHEMA),
            ):
                changed = copy.deepcopy(expected)
                changed[field] = value
                with self.subTest(owner=owner.SCHEMA, field=field):
                    with self.assertRaises(ValueError):
                        pub.previous_installation(changed)
            changed = copy.deepcopy(expected)
            changed["publication"].pop(pub.PUBLICATION_NAMES[2])
            with self.assertRaises(ValueError):
                pub.previous_installation(changed)
            changed = copy.deepcopy(expected)
            changed["publication"][pub.PUBLICATION_NAMES[0]]["bytes"] = True
            with self.assertRaises(ValueError):
                pub.previous_installation(changed)

    def test_missing_required_source_refuses_before_any_build_launch(self):
        with tempfile.TemporaryDirectory(prefix="marker-publication-absent-source-") as temporary:
            parent = Path(temporary).resolve()
            root = parent / "source"
            (root / pub.NODE / "src").mkdir(parents=True)
            (root / pub.BOUNDARY / "src").mkdir(parents=True)
            output = parent / "publication"
            with mock.patch.object(pub.subprocess, "run") as launch:
                with self.assertRaises((ValueError, FileNotFoundError)):
                    pub.prepare(root, output, parent / "not-a-compiler")
                launch.assert_not_called()
            self.assertFalse(output.exists())

if __name__ == "__main__":
    unittest.main()
