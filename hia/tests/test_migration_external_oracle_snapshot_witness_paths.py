"""Ordinary Oracle Snapshot callers have finite ownership separate from HIA sources."""
from pathlib import Path
import tempfile
import unittest

from hia.tools.check_migration import (
    _ORACLE_SNAPSHOT_TEST_WITNESSES, external_test_witnesses, source_inventory,
)

OWNER = "oracle/snapshot-guards-callable-v1"
PREFIX = "trillionnium/crates/trnm-oracle/"
EXPECTED = frozenset(PREFIX + name for name in (
    "Cargo.toml", "build.rs", "snapshot_build.rs", "src/snapshot_hia.rs", "src/lib.rs",
))
NATIVE = "hia/platform/oracle_snapshot_guards_callable_v1/entry.hepta"


def record(paths, owner=OWNER):
    return {"id": owner, "tests": sorted(paths)}


class ExternalOracleSnapshotWitnessPaths(unittest.TestCase):
    def test_exact_five_caller_paths_are_registered(self):
        self.assertEqual(_ORACLE_SNAPSHOT_TEST_WITNESSES, {OWNER: EXPECTED})
        self.assertEqual(len(EXPECTED), 5)
        self.assertEqual(external_test_witnesses([record(EXPECTED)]), EXPECTED)

    def test_each_missing_caller_is_refused(self):
        for path in EXPECTED:
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "roster differs"):
                external_test_witnesses([record(EXPECTED - {path})])

    def test_another_owner_cannot_inherit_oracle_snapshot_caller_authority(self):
        for owner in ("oracle/id-callable-v1", "oracle/values", "oracle/serde-json", "oracle/unregistered-owner"):
            with self.subTest(owner=owner), self.assertRaisesRegex(ValueError, "Unregistered"):
                external_test_witnesses([record(EXPECTED, owner)])

    def test_wildcard_extra_absolute_and_parent_paths_are_refused(self):
        for path in (PREFIX + "*", PREFIX + "src/unknown.rs", "/tmp/oracle.rs", "../oracle.rs"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Unregistered"):
                external_test_witnesses([record(EXPECTED | {path})])

    def test_rust_caller_cannot_substitute_for_a_native_source(self):
        caller = PREFIX + "src/snapshot_hia.rs"
        inventory = {"components": [], "native_foundations": [{
            "id": OWNER, "sources": [caller], "tests": sorted(EXPECTED - {caller}),
            "node_integration_complete": False, "retirement_accepted": False,
        }]}
        with tempfile.TemporaryDirectory() as temporary, self.assertRaisesRegex(
                ValueError, "native source"):
            source_inventory(inventory, Path(temporary))

    def test_source_inventory_requires_actual_unaliased_caller_paths(self):
        inventory = {"components": [], "native_foundations": [{
            "id": OWNER, "sources": [NATIVE], "tests": sorted(EXPECTED),
            "node_integration_complete": False, "retirement_accepted": False,
        }]}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in EXPECTED | {NATIVE}:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("ordinary Oracle caller fixture\n")
            self.assertEqual(source_inventory(inventory, root), (0, 1, 1))
            selected = root / (PREFIX + "src/snapshot_hia.rs")
            selected.unlink()
            with self.assertRaisesRegex(ValueError, "Missing migration source/test"):
                source_inventory(inventory, root)
            selected.symlink_to(root / NATIVE)
            with self.assertRaisesRegex(ValueError, "Aliased migration source/test"):
                source_inventory(inventory, root)


if __name__ == "__main__":
    unittest.main()
