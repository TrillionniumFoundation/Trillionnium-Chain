"""The distributed inventory admits v6 without rebinding its frozen v2 owner."""
import ast
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "scripts/refresh_distributed_source_inventory.py"
SPEC = importlib.util.spec_from_file_location("private_v6_inventory_under_test", GENERATOR)
inventory = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inventory)


class PrivateSubmissionV6Inventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / inventory.PRIVATE_SUBMISSION_V6_MANIFEST).read_bytes()
        cls.manifest = json.loads(cls.raw)

    @contextmanager
    def replace_input(self, name, raw):
        # Change an isolated test copy. No repository source or product is edited.
        with tempfile.TemporaryDirectory(prefix="trnm-private-v6-inventory-") as temporary:
            path = Path(temporary) / "input"
            path.write_bytes(raw)
            original = inventory.source_file
            with patch.object(inventory, "source_file", side_effect=lambda current: path if current == name else original(current)):
                yield

    @contextmanager
    def replace_manifest_for_shape_test(self, value):
        raw = json.dumps(value, sort_keys=True, indent=2).encode() + b"\n"
        # The production pin remains fixed. This local override lets negative
        # controls reach structural checks independently of the first hash gate.
        with self.replace_input(inventory.PRIVATE_SUBMISSION_V6_MANIFEST, raw), \
                patch.object(inventory, "PRIVATE_SUBMISSION_V6_MANIFEST_SHA256", sha256(raw).hexdigest()):
            yield

    def test_exact_reviewed_pin_and_original_source_closure(self):
        admitted = inventory.private_submission_v6_inputs()
        self.assertEqual(admitted, set(self.manifest["sources"]) | set(inventory.PRIVATE_SUBMISSION_V6_STATIC_INPUTS))
        self.assertEqual(len(admitted), 439)
        self.assertEqual(len(self.manifest["candidate_sources"]), 9)
        self.assertEqual(len(inventory.PRIVATE_SUBMISSION_V6_GLOBALS), 43)
        self.assertEqual(self.manifest["static_owner"]["defined_globals"], list(inventory.PRIVATE_SUBMISSION_V6_GLOBALS))
        for name in (
            "hia/platform/worker_private_submission_static_v6/build.py",
            "hia/platform/worker_private_submission_static_v6/qualify.py",
            "hia/platform/worker_private_consumer_v3/transform.py",
            "hia/platform/worker_private_consumer_v3/dispatch.rs",
            "hia/platform/worker_private_consumer_v3/build.rs",
            "hia/tests/test_worker_private_submission_static_v6.py",
            "hia/tests/test_worker_private_consumer_v3.py",
        ):
            self.assertIn(name, admitted)

    def test_renderer_keeps_both_complete_products_without_virtual_files(self):
        rendered = inventory.render()
        names = re.findall(r'^        "([^"]+)",$', rendered, flags=re.MULTILINE)
        self.assertEqual(names, sorted(set(names)))
        self.assertTrue(inventory.private_submission_v6_inputs() <= set(names))
        self.assertTrue(inventory.private_owner_bridge_inputs() <= set(names))
        virtual = set(inventory.PRIVATE_SUBMISSION_V6_CANDIDATES) - set(self.manifest["sources"])
        self.assertTrue(virtual)
        self.assertFalse(virtual & set(names))

    def test_frozen_owner_function_and_pins_are_unchanged(self):
        source = GENERATOR.read_text()
        node = next(node for node in ast.parse(source).body
                    if isinstance(node, ast.FunctionDef) and node.name == "private_owner_bridge_inputs")
        self.assertEqual(sha256(ast.get_source_segment(source, node).encode()).hexdigest(),
                         "ccc353e44f69df9c24c90846e72c880e9bb250c294aad24e75ff3d3ef8826570")
        self.assertEqual(inventory.PRIVATE_OWNER_BRIDGE_MANIFEST_SHA256,
                         "184fd4ec88955e0fdff202bfb9a1dd381e0ed6efd48680cbbd46d6a7f577d8a6")
        self.assertEqual(inventory.PRIVATE_OWNER_BRIDGE_BINDING_SHA256,
                         "10b9fb679d1570cdc1d746ef0004b14d991edcc64109c2fb212992e7edc167b3")
        self.assertEqual(len(inventory.private_owner_bridge_inputs()), 375)

    def test_changed_manifest_source_archive_script_and_binding_are_refused(self):
        source = "hia/platform/worker_private_consumer_v3/dispatch.rs"
        changes = (
            (inventory.PRIVATE_SUBMISSION_V6_MANIFEST, self.raw + b"\n", "manifest identity"),
            (source, (ROOT / source).read_bytes() + b"\n", "source identity"),
            (inventory.PRIVATE_SUBMISSION_V6_STATIC_INPUTS[1], b"00\n", "archive identity"),
            (inventory.PRIVATE_SUBMISSION_V6_STATIC_INPUTS[3], b"changed section plan\n", "section plan"),
            (inventory.PRIVATE_SUBMISSION_V6_STATIC_INPUTS[2], b"changed typed binding\n", "typed binding"),
        )
        for name, raw, diagnostic in changes:
            with self.subTest(path=name), self.replace_input(name, raw):
                with self.assertRaisesRegex(ValueError, diagnostic):
                    inventory.private_submission_v6_inputs()

    def test_source_candidate_member_symbol_and_hia_rosters_cannot_shrink(self):
        cases = []
        for key in ("sources", "candidate_sources"):
            value = deepcopy(self.manifest)
            value[key].pop(next(iter(value[key])))
            cases.append(value)
        value = deepcopy(self.manifest)
        value["public_entries"].pop()
        cases.append(value)
        value = deepcopy(self.manifest)
        value["static_owner"]["defined_globals"].pop()
        cases.append(value)
        for key in ("members", "genuine_hia_objects"):
            value = deepcopy(self.manifest)
            value["static_owner"][key].pop(next(iter(value["static_owner"][key])))
            cases.append(value)
        value = deepcopy(self.manifest)
        value["static_owner"]["member_order"] = list(reversed(value["static_owner"]["member_order"]))
        cases.append(value)
        for index, value in enumerate(cases):
            with self.subTest(case=index), self.replace_manifest_for_shape_test(value):
                with self.assertRaisesRegex(ValueError, "scope or source closure|owner shape"):
                    inventory.private_submission_v6_inputs()

    def test_changed_candidate_bytes_and_nested_original_identity_are_refused(self):
        changed = deepcopy(self.manifest)
        next(iter(changed["candidate_sources"].values()))["sha256"] = "0" * 64
        with self.replace_manifest_for_shape_test(changed):
            with self.assertRaisesRegex(ValueError, "candidate source identities"):
                inventory.private_submission_v6_inputs()
        changed = deepcopy(self.manifest)
        next(iter(changed["static_owner"]["sources"].values()))["sha256"] = "0" * 64
        with self.replace_manifest_for_shape_test(changed):
            with self.assertRaisesRegex(ValueError, "owner shape"):
                inventory.private_submission_v6_inputs()

    def test_binding_encodes_exact_manifest_bytes_and_all_source_identities(self):
        self.assertEqual(inventory.private_submission_v6_binding(self.manifest, self.raw),
                         (ROOT / inventory.PRIVATE_SUBMISSION_V6_STATIC_INPUTS[2]).read_bytes())
        changed = self.raw + b"\n"
        with self.replace_input(inventory.PRIVATE_SUBMISSION_V6_MANIFEST, changed), \
                patch.object(inventory, "PRIVATE_SUBMISSION_V6_MANIFEST_SHA256", sha256(changed).hexdigest()):
            with self.assertRaisesRegex(ValueError, "typed binding"):
                inventory.private_submission_v6_inputs()

    def test_duplicate_fields_and_premature_scope_claims_are_refused(self):
        duplicate = self.raw.replace(b"{\n", b'{\n  "schema": "duplicate",\n', 1)
        with self.replace_input(inventory.PRIVATE_SUBMISSION_V6_MANIFEST, duplicate), \
                patch.object(inventory, "PRIVATE_SUBMISSION_V6_MANIFEST_SHA256", sha256(duplicate).hexdigest()):
            with self.assertRaisesRegex(ValueError, "duplicate fields"):
                inventory.private_submission_v6_inputs()
        for field in ("production_activation", "worker_consumer_selected", "fallback_used"):
            changed = deepcopy(self.manifest)
            changed[field] = True
            with self.subTest(field=field), self.replace_manifest_for_shape_test(changed):
                with self.assertRaisesRegex(ValueError, "scope or source closure"):
                    inventory.private_submission_v6_inputs()

    def test_actual_nineteen_members_and_truncated_archive_refusal(self):
        encoded = (ROOT / inventory.PRIVATE_SUBMISSION_V6_STATIC_INPUTS[1]).read_bytes()
        archive = bytes.fromhex(encoded.decode("ascii"))
        names, members = inventory.private_submission_v6_archive_members(archive)
        self.assertEqual(names, list(inventory.PRIVATE_SUBMISSION_V6_MEMBERS))
        self.assertEqual(members, self.manifest["static_owner"]["members"])
        for broken in (archive[:7], archive[:-1]):
            with self.subTest(bytes=len(broken)), self.assertRaisesRegex(ValueError, "archive"):
                inventory.private_submission_v6_archive_members(broken)


if __name__ == "__main__":
    unittest.main()
