"""The current Node boundary caller roster is finite and never a native source exemption."""
from pathlib import Path
import tempfile
import unittest

from hia.tools.check_migration import (
    _NODE_TEST_WITNESSES, _MEMPOOL_DURABLE_TEST_WITNESSES,
    external_test_witnesses, source_inventory,
)

WITNESS = "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_schema_validation.rs"
OWNER = "platform/node-init-schema-v1"


def record(owner, tests):
    return {"id": owner, "tests": list(tests)}


class ExternalNodeWitnessPaths(unittest.TestCase):
    def test_durable_callers_are_complete_and_owner_bound(self):
        loader = "trillionnium/crates/trnm-mempool/durable_build.rs"
        caller = "trillionnium/crates/trnm-pon-node/src/store/mempool.rs"
        for owner, paths in _MEMPOOL_DURABLE_TEST_WITNESSES.items():
            with self.subTest(owner=owner):
                self.assertIn(loader, paths)
                self.assertIn(caller, paths)
                self.assertEqual(external_test_witnesses([record(owner, paths)]), paths)
                with self.assertRaisesRegex(ValueError, "roster differs"):
                    external_test_witnesses([record(owner, paths - {loader})])
                with self.assertRaisesRegex(ValueError, "Unregistered"):
                    external_test_witnesses([record("mempool/unregistered-owner", paths)])

    def test_durable_authority_does_not_admit_crate_wildcards(self):
        unexpected = "trillionnium/crates/trnm-pon-node/src/not_a_registered_caller.rs"
        for owner, paths in _MEMPOOL_DURABLE_TEST_WITNESSES.items():
            with self.subTest(owner=owner), self.assertRaisesRegex(ValueError, "Unregistered"):
                external_test_witnesses([record(owner, paths | {unexpected})])

    def test_durable_caller_cannot_replace_hia_native_source(self):
        owner = "mempool/durable-batch-v1"
        paths = _MEMPOOL_DURABLE_TEST_WITNESSES[owner]
        inv = {"components": [], "native_foundations": [{
            "id": owner, "sources": ["trillionnium/crates/trnm-mempool/durable_build.rs"],
            "tests": sorted(paths - {"trillionnium/crates/trnm-mempool/durable_build.rs"}),
            "node_integration_complete": False, "retirement_accepted": False}]}
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "native source"):
            source_inventory(inv, Path(tmp))

    def test_exact_existing_owner_path_roster(self):
        rows = [record(owner, sorted(paths)) for owner, paths in _NODE_TEST_WITNESSES.items()]
        self.assertEqual(sum(len(row["tests"]) for row in rows), 31)
        self.assertEqual(len(external_test_witnesses(rows)), 10)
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

    def test_new_combined_callers_remain_exact_and_owner_bound(self):
        expected = {'platform/node-directory-create-all-v1': ('trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_create_all.rs',), 'platform/node-directory-metadata-statx-v1': ('trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_metadata_statx.rs',), 'platform/node-directory-names-v1': ('trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs',), 'platform/node-directory-permissions-v1': ('trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_permissions.rs',), 'platform/node-path-exists-v1': ('trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_exists.rs',)}
        retained = set(_NODE_TEST_WITNESSES) - set(expected)
        self.assertEqual(sum(len(_NODE_TEST_WITNESSES[k]) for k in retained), 26)
        for owner, paths in expected.items():
            with self.subTest(owner=owner):
                wanted = frozenset(paths)
                self.assertEqual(_NODE_TEST_WITNESSES[owner], wanted)
                self.assertEqual(external_test_witnesses([record(owner, paths)]), wanted)
                with self.assertRaisesRegex(ValueError, "Unregistered"):
                    external_test_witnesses([record("unregistered-combined-owner", paths)])
