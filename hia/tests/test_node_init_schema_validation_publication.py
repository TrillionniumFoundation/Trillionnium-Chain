"""Finite pure contracts for the prepared nine-member schema publication.

All synthetic receipts/manifests below are schema fixtures, never build evidence.
The archive fixture is the exact real external nine-member static composition.
"""
import copy
import importlib.util
import json
import os
import shutil
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "hia/platform/node_init_schema_validation_v1/"
spec = importlib.util.spec_from_file_location("_schema_publication_tests", ROOT / PREFIX / "install_publication.py")
pub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pub)

def synthetic_receipt(original, source, sources):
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
            "source_sha256": sources[source]["sha256"],
            "composed_source_sha256": sources[source]["sha256"],
            "inputs": [{"path": source.removeprefix("hia/"), "sha256": sources[source]["sha256"]},
                       {"path": "components.json", "sha256": sources["hia/components.json"]["sha256"]}],
        },
    }

def synthetic_manifest(owner, sources, callers):
    by_stem = {
        "node_init_io_step": pub.BASE.BASE.BASE.BASE.BASE.STEP,
        "node_init_marker_encode": pub.BASE.BASE.BASE.BASE.BASE.ENCODER,
        "node_init_cleanup_step": pub.BASE.BASE.BASE.BASE.STEP,
        "node_init_marker_validation": pub.BASE.BASE.BASE.STEP,
        "node_init_path_validation": pub.BASE.BASE.STEP,
        "node_init_guard_validation": pub.BASE.STEP,
        "node_init_schema_validation": pub.STEP,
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
        "build_records": {
            stem: {"original": original, "renamed": owner.MEMBERS[stem + ".o"]["object"],
                   "export": owner.MEMBERS[stem + ".o"]["defined_symbols"][0],
                   "receipt": synthetic_receipt(original, by_stem[stem], sources)}
            for stem, original in owner.ORIGINALS.items()
        },
        "minimum_caller_binding_present": True, "source_interval_unchanged": True,
        "native_io_executed_by_this_build": False, "whole_node_qualified": False,
        "production_activation": False,
    }
    if owner is pub.BASE.BASE.BASE.BASE.BASE:
        result["private_step_symbol"] = owner.STEP_SYMBOL
        result["transport_call"] = owner.TRANSPORT_CALL
    else:
        result["private_step_symbols"] = list(owner.PRIVATE_STEP_SYMBOLS)
        result["transport_calls"] = copy.deepcopy(owner.TRANSPORT_CALLS)
        count = "eight" if owner is pub else "seven" if owner is pub.BASE else "six" if owner is pub.BASE.BASE else "five" if owner is pub.BASE.BASE.BASE else "three"
        result["prior_" + count + "_manifest"] = synthetic_manifest(owner.BASE, sources, callers)
        result["prior_" + count + "_archive_unchanged"] = True
    return result

class NodeSchemaPublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registration = {n: pub.read_regular(ROOT, n) for n in
                            ("hia/components.json", "config/hia-migration-additions-v2.json", *pub.IMMUTABLE)}
        path = Path(os.environ["TRNM_NODE_SCHEMA_PUBLICATION_TEST_ARCHIVE"]).absolute()
        cls.encoded = pub.read_regular(path.parent, path.name)
        cls.archive = bytes.fromhex(cls.encoded.decode().strip())
        cls.members = pub.validate_archive(cls.archive, cls.encoded)
        cls.callers = pub.REQUIRED_CALLERS
        names = set(pub.NATIVE_SOURCES + pub.SUPPORT_SOURCES + pub.TOOLING_SOURCES + cls.callers)
        cls.sources = {n: pub.identity(("synthetic-contract-only:" + n).encode()) for n in names}
        cls.synthetic = synthetic_manifest(pub, cls.sources, cls.callers)

    def test_registration_restores_all_predecessor_bytes(self):
        answer = pub.validate_registration(self.registration)
        self.assertEqual(answer["current_include_entries"], 766)
        self.assertEqual(answer["current_additional_foundations"], 72)
        restored = pub.registration_parent(self.registration)
        self.assertEqual(pub.identity(restored["hia/components.json"]), pub.PARENT_COMPONENTS)
        self.assertEqual(pub.identity(restored["config/hia-migration-additions-v2.json"]), pub.PARENT_MIGRATION)
        self.assertFalse(answer["whole_chain_native"])
        self.assertFalse(answer["retirement_accepted"])
        self.assertEqual(answer["open_gates"], answer["prior_registration_exact"]["open_gates"])

    def test_registration_refuses_missing_duplicate_changed_or_reowned_input(self):
        changes = []
        for replacement in (b"", pub.COMPONENT_DELTA * 2):
            changed = dict(self.registration)
            changed["hia/components.json"] = changed["hia/components.json"].replace(pub.COMPONENT_DELTA, replacement, 1)
            changes.append(changed)
        for key in ("scope", "owner", "prior"):
            changed = dict(self.registration)
            data = pub.parse_json(changed["config/hia-migration-additions-v2.json"], "fixture")
            if key == "scope":
                data["production_activation"] = True
            elif key == "owner":
                data["native_foundations"][-1]["id"] = pub.BASE.FOUNDATION_ID
            else:
                data["native_foundations"][0]["unexpected_path_field"] = True
            changed["config/hia-migration-additions-v2.json"] = pub.canonical_json(data)
            changes.append(changed)
        changed = dict(self.registration)
        changed[next(iter(pub.IMMUTABLE))] += b"\n"
        changes.append(changed)
        for value in changes:
            with self.assertRaises(ValueError):
                pub.validate_registration(value)

    def test_eight_real_members_retain_all_seven_original_objects(self):
        self.assertEqual(tuple(self.members), pub.MEMBER_ORDER)
        self.assertEqual(len(self.members), 9)
        self.assertEqual({n: pub.identity(self.members[n]) for n in pub.BASE.MEMBER_ORDER},
                         {n: pub.BASE.MEMBERS[n]["object"] for n in pub.BASE.MEMBER_ORDER})
        self.assertEqual(pub.identity(self.members[pub.SCHEMA_MEMBER]), pub.MEMBERS[pub.SCHEMA_MEMBER]["object"])
        self.assertEqual(self.encoded, self.archive.hex().encode() + b"\n")

    def test_archive_refuses_truncation_extra_changed_member_and_noncanonical_hex(self):
        changed = bytearray(self.archive)
        changed[-1] ^= 1
        for raw in (self.archive[:-1], self.archive + b"\0", bytes(changed)):
            with self.assertRaisesRegex(ValueError, "complete nine-member archive"):
                pub.validate_archive(raw, raw.hex().encode() + b"\n")
        with self.assertRaises(ValueError):
            pub.validate_archive(self.archive, self.encoded.upper())

    def test_synthetic_manifest_binds_all_five_generation_source_groups(self):
        self.assertEqual(pub.validate_static_manifest(self.synthetic, self.sources, self.callers), self.sources)
        child = self.synthetic
        for field in ("prior_eight_manifest", "prior_seven_manifest", "prior_six_manifest", "prior_five_manifest", "prior_three_manifest"):
            child = child[field]
            self.assertEqual(child["caller_sources"], self.synthetic["caller_sources"])
            self.assertEqual(child["support_files"], self.synthetic["support_files"])

    def test_each_hia_generation_refuses_stale_registry_receipt(self):
        locations = (
            ((), "node_init_schema_validation"),
            (("prior_eight_manifest",), "node_init_guard_validation"),
            (("prior_eight_manifest", "prior_seven_manifest"), "node_init_path_validation"),
            (("prior_eight_manifest", "prior_seven_manifest", "prior_six_manifest"), "node_init_marker_validation"),
            (("prior_eight_manifest", "prior_seven_manifest", "prior_six_manifest", "prior_five_manifest"), "node_init_cleanup_step"),
            (("prior_eight_manifest", "prior_seven_manifest", "prior_six_manifest", "prior_five_manifest", "prior_three_manifest"), "node_init_io_step"),
            (("prior_eight_manifest", "prior_seven_manifest", "prior_six_manifest", "prior_five_manifest", "prior_three_manifest"), "node_init_marker_encode"),
        )
        for path, stem in locations:
            changed = copy.deepcopy(self.synthetic)
            owner = changed
            for field in path:
                owner = owner[field]
            owner["build_records"][stem]["receipt"]["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                pub.validate_static_manifest(changed, self.sources, self.callers)

    def test_manifest_refuses_scope_member_transport_or_source_omissions(self):
        changes = []
        for field in ("member_order", "public_symbols", "private_step_symbols"):
            item = copy.deepcopy(self.synthetic)
            item[field].pop()
            changes.append(item)
        for field, value in (("prior_eight_archive_unchanged", False), ("whole_node_qualified", True)):
            item = copy.deepcopy(self.synthetic)
            item[field] = value
            changes.append(item)
        item = copy.deepcopy(self.synthetic)
        item["transport_calls"].pop(next(iter(item["transport_calls"])))
        changes.append(item)
        for name in (PREFIX + "store_chain.py", PREFIX + "source_census.py",
                     pub.BOUNDARY + "unix_layout_witness.c", pub.QUALIFICATION_SOURCES[0]):
            item = copy.deepcopy(self.synthetic)
            item["caller_sources"].pop(name)
            changes.append(item)
        for item in changes:
            with self.assertRaises(ValueError):
                pub.validate_static_manifest(item, self.sources, self.callers)

    def test_binding_preserves_constants_sorted_sources_and_cycle_refusal(self):
        raw = pub.canonical_json(self.synthetic)
        text = pub.render_binding(raw, self.sources).decode()
        self.assertIn(pub.ARCHIVE["sha256"], text)
        self.assertIn(pub.identity(raw)["sha256"], text)
        positions = [text.index(json.dumps(name)) for name in sorted(self.sources)]
        self.assertEqual(positions, sorted(positions))
        for name in pub.PUBLICATION_NAMES:
            with self.assertRaisesRegex(ValueError, "generated publication source cycle"):
                pub.validate_source_map({pub.NATIVE + name: pub.identity(b"generated")})

    def test_full_store_library_chain_preserves_original_test_module(self):
        proof = pub.schema_source_binding(ROOT)
        self.assertEqual(tuple(proof["store_chain"]), ("initialization_schema", "initialization_guards", "path_validation", "marker", "cleanup", "initialization", "original"))
        self.assertEqual(tuple(proof["library_chain"]), ("initialization_schema", "initialization_guards", "path_validation", "marker", "cleanup", "initialization"))
        self.assertEqual(proof["store_chain"]["original"], {
            "bytes": 394623, "sha256": "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820"})
        self.assertEqual(proof["original_tests"], {
            "bytes": 17519, "sha256": "bd964d320f797adab4cc1cf8adbbdf2be13d98053c9bc7013ce57f799c94eb2b"})
        self.assertIsNone(proof["actual_accepted_node19_parent"])

    def test_full_inverse_refuses_changed_current_source_or_contract(self):
        chain = pub._support_module(ROOT, PREFIX + "store_chain.py")
        raw = pub.read_regular(ROOT, pub.NODE + "src/store.rs")
        inverse = chain.contract()
        for changed in (raw[:-1], raw + b"\n", raw[:-1] + bytes([raw[-1] ^ 1])):
            with self.assertRaises(ValueError):
                chain.recover_original_store(changed, inverse)
        wrong = copy.deepcopy(inverse)
        wrong["original"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            chain.recover_original_store(raw, wrong)

    def test_available_caller_census_binds_typed_bridge_build_recursive_includes_and_c(self):
        census = pub._support_module(ROOT, PREFIX + "source_census.py")
        available = tuple(n for n in pub.REQUIRED_CALLERS if n not in pub.QUALIFICATION_SOURCES)
        names = census.caller_sources(ROOT, available)
        for name in (pub.BOUNDARY + "src/node_init_schema_validation.rs",
                     pub.BOUNDARY + "build_node_init_io.rs", pub.BOUNDARY + "unix_layout_witness.c",
                     "hia/tests/node_init_schema_source.rs",
                     "trillionnium/crates/trnm-pon-node/tests/support/current_elf_host.rs"):
            self.assertIn(name, names)
        self.assertFalse(set(names) & set(census.GENERATED))
        proof = census.witness_binding(ROOT)
        self.assertEqual(proof["git_mode"], "100644")
        self.assertEqual(proof["git_blob"], "68d25a4b68a112828721019b35b4c4414988ce29")
        self.assertFalse(proof["sqlite_io_qualification_claim"])
        # Complete publisher composition must keep every inherited byte input.
        inherited = set(pub.BASE.caller_sources(ROOT, pub.REQUIRED_CALLERS))
        complete = set(pub.caller_sources(ROOT))
        self.assertLessEqual(inherited, complete)
        with tempfile.TemporaryDirectory(prefix="schema-census-data-") as folder:
            fixture = Path(folder).resolve() / "checkout"
            shutil.copytree(ROOT, fixture)
            code = "census_code_root.rs"
            data = "census_opaque_data.rs"
            missing = "census_missing_generated.rs"
            (fixture / code).write_text(
                'const RAW: &str = include_str!("census_opaque_data.rs");\n')
            (fixture / data).write_text(
                'include!("census_missing_generated.rs");\n')
            discovered = census.caller_sources(fixture, (*available, code))
            self.assertIn(code, discovered)
            self.assertIn(data, discovered)
            self.assertNotIn(missing, discovered)
            rebound = census.caller_sources(
                fixture, available, bound_inputs=discovered)
            self.assertLessEqual(set(discovered), set(rebound))
            self.assertNotIn(missing, rebound)
            # A byte binding cannot suppress an explicitly required code root.
            for bound in ((), discovered):
                with self.assertRaises(FileNotFoundError) as rejected:
                    census.caller_sources(
                        fixture, (*available, data), bound_inputs=bound)
                self.assertEqual(Path(rejected.exception.filename), fixture / missing)
            # Every inherited byte input must still physically exist.
            with self.assertRaises(FileNotFoundError) as rejected:
                census.caller_sources(
                    fixture, available, bound_inputs=(missing,))
            self.assertEqual(Path(rejected.exception.filename), fixture / missing)
            # Generated native outputs cannot enter through the data domain.
            for generated in census.GENERATED:
                with self.subTest(generated=generated):
                    with self.assertRaisesRegex(ValueError, "^generated publication source cycle$"):
                        census.caller_sources(
                            fixture, available, bound_inputs=(generated,))


    def test_original_c_refuses_changed_bytes_or_executable_mode(self):
        census = pub._support_module(ROOT, PREFIX + "source_census.py")
        raw = pub.read_regular(ROOT, census.WITNESS)
        with tempfile.TemporaryDirectory(prefix="schema-census-witness-") as folder:
            root = Path(folder).resolve()
            path = root / census.WITNESS
            path.parent.mkdir(parents=True)
            path.write_bytes(raw)
            path.chmod(0o600)
            census.witness_binding(root)
            path.chmod(0o700)
            with self.assertRaisesRegex(ValueError, "unexpectedly executable"):
                census.witness_binding(root)
            path.chmod(0o600)
            path.write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ValueError, "witness bytes differ"):
                census.witness_binding(root)

    def test_unbound_actual_parent_refuses_install_before_output_or_process(self):
        self.assertIsNone(pub.ACTUAL_NODE19_COMMIT)
        self.assertIsNone(pub.ACTUAL_NODE19_RECEIPT)
        with tempfile.TemporaryDirectory(prefix="schema-unbound-install-") as folder:
            output = Path(folder).resolve() / "new-publication"
            with mock.patch.object(pub.subprocess, "run") as launch:
                with self.assertRaisesRegex(ValueError, "actual19.*unbound"):
                    pub.prepare(ROOT, output, Path(folder) / "compiler", install=True,
                                expected_existing=Path(folder) / "forged-receipt")
                launch.assert_not_called()
            self.assertFalse(output.exists())

    def test_previous_receipt_requires_exact_installed_seven_member_parent(self):
        prior = {"schema": pub.BASE.SCHEMA, "status": "INSTALLED_NOT_EXECUTED",
                 "archive": pub.BASE.ARCHIVE, "archive_members": pub.BASE.MEMBERS,
                 "source_interval_unchanged": True,
                 "publication": {n: pub.identity(("fixture:" + n).encode()) for n in pub.PUBLICATION_NAMES}}
        self.assertEqual(pub.previous_installation(prior), prior["publication"])
        for key, value in (("schema", pub.SCHEMA), ("status", "PREPARED_NOT_EXECUTED"),
                           ("archive", pub.ARCHIVE), ("archive_members", {}),
                           ("source_interval_unchanged", False)):
            changed = copy.deepcopy(prior)
            changed[key] = value
            with self.assertRaises(ValueError):
                pub.previous_installation(changed)

    def test_missing_guard_qualification_sources_refuse_before_build(self):
        self.assertTrue(set(pub.QUALIFICATION_SOURCES) <= set(pub.REQUIRED_CALLERS))
        original_read = pub.read_regular
        def missing(root, name):
            if name in pub.QUALIFICATION_SOURCES:
                raise FileNotFoundError("deliberately absent schema qualifier: " + name)
            return original_read(root, name)
        with tempfile.TemporaryDirectory(prefix="schema-source-incomplete-") as folder:
            output = Path(folder).resolve() / "new-publication"
            with mock.patch.object(pub, "caller_sources", return_value=pub.REQUIRED_CALLERS), \
                    mock.patch.object(pub, "read_regular", side_effect=missing), \
                    mock.patch.object(pub.subprocess, "run") as launch:
                with self.assertRaisesRegex(FileNotFoundError, "deliberately absent schema qualifier"):
                    pub.prepare(ROOT, output, Path(folder) / "compiler")
                launch.assert_not_called()
            self.assertFalse(output.exists())

if __name__ == "__main__":
    unittest.main()
