"""Ordinary proc callers stay finite, owner-bound and separate from native sources."""
from pathlib import Path
import tempfile
import unittest

from hia.tools.check_migration import (
    _WORKER_PROC_CHILDREN_TEST_WITNESSES, external_test_witnesses, source_inventory,
)

OWNER = "worker-agent/proc-children"
PREFIX = "trillionnium/crates/trnm-worker-agent/"
EXPECTED = frozenset(PREFIX + name for name in (
    "Cargo.toml", "build.rs", "build_worker_proc_children.rs", "src/main.rs",
    "src/command_runtime_exec.rs", "src/command_runtime_proc_children_hia.rs",
    "src/command_runtime_proc_children_tests.rs",
))


def record(paths, owner=OWNER):
    return {"id": owner, "tests": sorted(paths)}


class ExternalWorkerChildrenWitnessPaths(unittest.TestCase):
    def test_exact_seven_caller_paths_are_registered(self):
        self.assertEqual(_WORKER_PROC_CHILDREN_TEST_WITNESSES, {OWNER: EXPECTED})
        self.assertEqual(len(EXPECTED), 7)
        self.assertEqual(external_test_witnesses([record(EXPECTED)]), EXPECTED)

    def test_each_missing_caller_is_refused(self):
        for path in EXPECTED:
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "roster differs"):
                external_test_witnesses([record(EXPECTED - {path})])

    def test_wrong_owner_cannot_inherit_proc_authority(self):
        with self.assertRaisesRegex(ValueError, "Unregistered"):
            external_test_witnesses([record(EXPECTED, "worker-agent/unregistered-owner")])

    def test_no_wildcard_extra_absolute_or_parent_path_is_admitted(self):
        for path in (PREFIX + "*", PREFIX + "src/unknown.rs", "/tmp/proc.rs", "../proc.rs"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Unregistered"):
                external_test_witnesses([record(EXPECTED | {path})])

    def test_rust_caller_does_not_become_a_native_source(self):
        caller = PREFIX + "src/command_runtime_exec.rs"
        inventory = {"components": [{"id": OWNER, "source": caller,
                     "node_integration_complete": False, "tests": sorted(EXPECTED - {caller})}],
                     "native_foundations": []}
        with tempfile.TemporaryDirectory() as temporary, self.assertRaisesRegex(ValueError, "native source"):
            source_inventory(inventory, Path(temporary))

    def test_source_inventory_requires_actual_regular_caller_paths(self):
        native = "hia/src/worker_agent/proc_children.hepta"
        inventory = {"components": [{"id": OWNER, "source": native,
                     "node_integration_complete": False, "tests": sorted(EXPECTED)}],
                     "native_foundations": []}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in EXPECTED | {native}:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("retained caller fixture\n")
            self.assertEqual(source_inventory(inventory, root), (1, 0, 1))
            selected = root / (PREFIX + "src/command_runtime_proc_children_hia.rs")
            selected.unlink()
            with self.assertRaisesRegex(ValueError, "Missing migration source/test"):
                source_inventory(inventory, root)
            selected.symlink_to(root / native)
            with self.assertRaisesRegex(ValueError, "Aliased migration source/test"):
                source_inventory(inventory, root)
