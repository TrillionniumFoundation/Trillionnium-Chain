"""The current Node boundary caller roster is finite and never a native source exemption."""
from pathlib import Path
import tempfile
import unittest

from hia.tools.check_migration import (
    _NODE_TEST_WITNESSES, external_test_witnesses, source_inventory,
)

WITNESS = "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_schema_validation.rs"
OWNER = "platform/node-init-schema-v1"


def record(owner, tests):
    return {"id": owner, "tests": list(tests)}


class ExternalNodeWitnessPaths(unittest.TestCase):
    def test_exact_existing_owner_path_roster(self):
        rows = [record(owner, sorted(paths)) for owner, paths in _NODE_TEST_WITNESSES.items()]
        self.assertEqual(sum(len(row["tests"]) for row in rows), 26)
        self.assertEqual(len(external_test_witnesses(rows)), 5)
        self.assertIn(WITNESS, external_test_witnesses(rows))
        self.assertEqual(external_test_witnesses([record("isolated", ["hia/tests/t.py"])]),
                         frozenset())

    def test_wrong_owner_unknown_absolute_and_traversal_are_refused(self):
        for name in (WITNESS, "/tmp/x", "../x", "trillionnium/crates/unknown.rs"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Unregistered"):
                external_test_witnesses([record("unknown", [name])])

    def test_missing_retained_witness_is_refused(self):
        with self.assertRaisesRegex(ValueError, "roster differs"):
            external_test_witnesses([record(OWNER, ["hia/tests/t.py"])])

    def test_native_source_cannot_use_the_external_witness_path(self):
        inv = {"components": [{"id": "test-kernel", "source": WITNESS,
                                "tests": ["hia/tests/t.py"],
                                "node_integration_complete": False}],
               "native_foundations": []}
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "native source"):
            source_inventory(inv, Path(tmp))

    def test_external_witness_must_be_regular_nonlinked_file(self):
        inv = {"components": [], "native_foundations": [{
            "id": OWNER, "sources": ["hia/src/t.hepta"],
            "tests": [WITNESS, "hia/tests/t.py"],
            "node_integration_complete": False, "retirement_accepted": False}]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for p in ("hia/src/t.hepta", "hia/tests/t.py"):
                path = root / p
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture\n")
            w = root / WITNESS
            w.parent.mkdir(parents=True)
            w.symlink_to(root / "hia/tests/t.py")
            with self.assertRaisesRegex(ValueError, "Aliased migration source/test"):
                source_inventory(inv, root)
            w.unlink()
            with self.assertRaisesRegex(ValueError, "Missing migration source/test"):
                source_inventory(inv, root)
            w.write_text("retained witness\n")
            self.assertEqual(source_inventory(inv, root), (0, 1, 1))
