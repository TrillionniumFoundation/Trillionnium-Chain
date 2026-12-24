"""The complete HIA tree must have unique ownership, including runtime sources."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from hia.tools.check_migration import ROOT, migration_inventory, source_inventory, original_portable_packages


class AdditiveInventory(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="trnm-hia-additions-")
        self.root = Path(self.directory.name)
        (self.root / "config").mkdir()
        self.base_path = self.root / "config/hia-migration-v1.json"
        self.base = (ROOT / "config/hia-migration-v1.json").read_bytes()
        self.base_path.write_bytes(self.base)
        self.extra_path = self.root / "config/hia-migration-additions-v2.json"
        self.extra = json.loads((ROOT / "config/hia-migration-additions-v2.json").read_bytes())
        self.write(self.extra)

    def tearDown(self):
        self.directory.cleanup()

    def write(self, value):
        self.extra_path.write_text(json.dumps(value))

    def test_original_records_and_acceptance_flags_are_preserved(self):
        old = json.loads(self.base)
        current = migration_inventory(self.root)
        expected = deepcopy(old)
        records = {row["id"]: row for row in expected["components"] + expected["native_foundations"]}
        for name, paths in self.extra["caller_extensions"].items():
            records[name]["tests"].extend(paths)
        expected["native_foundations"].extend(self.extra["native_foundations"])
        self.assertEqual(current, expected)
        self.assertEqual(self.base_path.read_bytes(), self.base)
        self.assertFalse(current["whole_chain_native"])
        self.assertFalse(current["old_stack_can_be_removed"])

    def test_changed_base_and_changed_base_binding_are_refused(self):
        self.base_path.write_bytes(self.base + b"\n")
        with self.assertRaisesRegex(ValueError, "Frozen migration"):
            migration_inventory(self.root)
        self.base_path.write_bytes(self.base)
        changed = deepcopy(self.extra)
        changed["base"]["sha256"] = "0" * 64
        self.write(changed)
        with self.assertRaisesRegex(ValueError, "additive migration"):
            migration_inventory(self.root)

    def test_duplicate_fields_and_missing_extension_are_refused(self):
        self.extra_path.write_text('{"schema":"first","schema":"second"}')
        with self.assertRaisesRegex(ValueError, "Duplicate migration"):
            migration_inventory(self.root)
        self.extra_path.unlink()
        with self.assertRaises(FileNotFoundError):
            migration_inventory(self.root)

    def test_new_acceptance_claims_and_replaced_owners_are_refused(self):
        for name in ("whole_chain_native", "production_activation"):
            changed = deepcopy(self.extra)
            changed[name] = True
            self.write(changed)
            with self.subTest(name=name), self.assertRaises(ValueError):
                migration_inventory(self.root)
        old = json.loads(self.base)
        for row in (old["native_foundations"][0],
                    dict(self.extra["native_foundations"][0], retirement_accepted=True)):
            changed = deepcopy(self.extra)
            changed["native_foundations"] = [row]
            self.write(changed)
            with self.assertRaisesRegex(ValueError, "Replacing or prematurely"):
                migration_inventory(self.root)

    def test_unknown_duplicate_and_existing_callers_are_refused(self):
        old = json.loads(self.base)["native_foundations"][0]
        for name, paths in (("unrecognized-owner", ["hia/tests/new.py"]),
                            (old["id"], ["hia/tests/new.py"] * 2),
                            (old["id"], [old["tests"][0]])):
            changed = deepcopy(self.extra)
            changed["caller_extensions"] = {name: paths}
            self.write(changed)
            with self.assertRaisesRegex(ValueError, "caller extension"):
                migration_inventory(self.root)


class CompleteSourceInventory(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="trnm-hia-inventory-")
        self.root = Path(self.directory.name)
        for name in ("hia/src/kernel.hepta", "hia/platform/fixture.hepta",
                     "hia/storage/owner.hepta", "hia/tests/test_kernel.py", "hia/tools/qualify_storage.py"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("source inventory fixture\n")
        self.inventory = {
            "components": [{"id": "kernel", "source": "hia/src/kernel.hepta", "tests": ["hia/tests/test_kernel.py"],
                            "node_integration_complete": False}],
            "native_foundations": [{"id": "owner", "sources": ["hia/storage/owner.hepta", "hia/platform/fixture.hepta"],
                                    "tests": ["hia/tools/qualify_storage.py"],
                                    "node_integration_complete": False, "retirement_accepted": False}],
        }

    def tearDown(self):
        self.directory.cleanup()

    def test_kernels_runtime_and_native_callers_are_all_accounted_for(self):
        self.assertEqual(source_inventory(self.inventory, self.root), (1, 1, 3))

    def test_unlisted_source_in_any_hia_subdirectory_is_refused(self):
        for name in ("hia/src/extra.hepta", "hia/storage/extra.hepta", "hia/platform/caller.hepta", "hia/tests/hidden.hepta"):
            path = self.root / name
            path.write_text("unlisted source\n")
            with self.subTest(name=name), self.assertRaises(ValueError):
                source_inventory(self.inventory, self.root)
            path.unlink()

    def test_duplicate_source_or_identity_cannot_hide_ownership(self):
        for field in ("source", "identity"):
            value = deepcopy(self.inventory)
            if field == "source":
                value["native_foundations"][0]["sources"].append("hia/src/kernel.hepta")
            else:
                value["native_foundations"][0]["id"] = "kernel"
            with self.subTest(field=field), self.assertRaises(ValueError):
                source_inventory(value, self.root)

    def test_missing_aliased_or_escaping_inputs_are_refused(self):
        missing = self.root / "hia/storage/owner.hepta"
        original = missing.read_bytes()
        missing.unlink()
        with self.assertRaises(ValueError):
            source_inventory(self.inventory, self.root)
        missing.symlink_to(self.root / "hia/src/kernel.hepta")
        with self.assertRaises(ValueError):
            source_inventory(self.inventory, self.root)
        missing.unlink(); missing.write_bytes(original)
        for bad in ("../outside.hepta", "/tmp/outside.hepta", "hia/storage/./owner.hepta", None):
            value = deepcopy(self.inventory)
            value["native_foundations"][0]["sources"][0] = bad
            with self.subTest(path=bad), self.assertRaises(ValueError):
                source_inventory(value, self.root)

    def test_finite_kernel_cannot_claim_node_integration(self):
        for claim in (True, 0, "false", None):
            value = deepcopy(self.inventory)
            value["components"][0]["node_integration_complete"] = claim
            with self.subTest(claim=claim), self.assertRaisesRegex(ValueError, "kernel node integration"):
                source_inventory(value, self.root)

    def test_each_owner_requires_a_nonempty_distinct_test_roster(self):
        for table in ("components", "native_foundations"):
            for roster in ([], "hia/tests/test_kernel.py", [None],
                           ["hia/tests/test_kernel.py"] * 2):
                value = deepcopy(self.inventory)
                value[table][0]["tests"] = roster
                with self.subTest(table=table, roster=roster), self.assertRaisesRegex(ValueError, "test roster"):
                    source_inventory(value, self.root)

    def test_hia_source_cannot_substitute_for_a_test_caller(self):
        value = deepcopy(self.inventory)
        value["components"][0]["tests"] = ["hia/storage/owner.hepta"]
        with self.assertRaisesRegex(ValueError, "test caller"):
            source_inventory(value, self.root)

    def test_distinct_owners_may_share_a_real_test_caller(self):
        value = deepcopy(self.inventory)
        value["native_foundations"][0]["tests"] = ["hia/tests/test_kernel.py"]
        self.assertEqual(source_inventory(value, self.root), (1, 1, 3))

    def test_finite_foundation_cannot_claim_node_integration_or_retirement(self):
        for field in ("node_integration_complete", "retirement_accepted"):
            for claim in (True, 0, "false"):
                value = deepcopy(self.inventory)
                value["native_foundations"][0][field] = claim
                with self.subTest(field=field, claim=claim), self.assertRaises(ValueError):
                    source_inventory(value, self.root)




class ExactAuxiliaryBoundary(unittest.TestCase):
    def test_original_set_and_new_auxiliary_are_exact(self):
        portable = json.loads((ROOT / "config/portability-inventory-v1.json").read_bytes())
        original = json.loads((ROOT / "config/hia-migration-v1.json").read_bytes())
        self.assertEqual(set(original_portable_packages(portable)),
                         {row["package"] for row in original["legacy_packages"]})
        bridge = next(row for row in portable["packages"]
                      if row["package"] == "trnm-pq-public-verify-bridge")
        for field, value in (("migration_auxiliary", False), ("consensus_authority", True),
                             ("production_activation", True), ("module", "M15"),
                             ("path", "trillionnium/crates/other")):
            changed = deepcopy(portable)
            next(row for row in changed["packages"] if row["package"] == bridge["package"])[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                original_portable_packages(changed)
        changed = deepcopy(portable)
        changed["packages"].append(dict(bridge, package="unreviewed-auxiliary"))
        with self.assertRaisesRegex(ValueError, "Unexpected auxiliary"):
            original_portable_packages(changed)


if __name__ == "__main__":
    unittest.main()
