"""Finite Executor callers and their artifacts retain owner-specific authority."""
from pathlib import Path
import tempfile
import unittest

from hia.tools.check_migration import (
    _EXECUTOR_PROFILE_TEST_WITNESSES, _EXECUTOR_SCHEDULE_TEST_WITNESSES, external_test_witnesses, source_inventory,
)

OWNER = "executor/profile-native-v1"
EXPECTED = frozenset((
    'trillionnium/crates/trnm-executor/Cargo.toml',
    'trillionnium/crates/trnm-executor/build.rs',
    'trillionnium/crates/trnm-executor/build_profile_native.rs',
    'trillionnium/crates/trnm-executor/src/lib.rs',
    'trillionnium/crates/trnm-executor/src/profile_native.rs',
    'trillionnium/crates/trnm-executor/native/executor_profile_selfhost.manifest',
    'trillionnium/crates/trnm-executor/native/executor_profile_selfhost.hex',
))


def record(paths, owner=OWNER):
    return {"id": owner, "tests": sorted(paths)}


class ExternalExecutorProfileWitnessPaths(unittest.TestCase):
    def test_complete_caller_and_archive_boundary_is_admitted(self):
        self.assertEqual(_EXECUTOR_PROFILE_TEST_WITNESSES, {OWNER: EXPECTED})
        self.assertEqual(external_test_witnesses([record(EXPECTED)]), EXPECTED)

    def test_each_missing_caller_or_archive_is_refused(self):
        for name in EXPECTED:
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "roster differs"):
                external_test_witnesses([record(EXPECTED - {name})])

    def test_another_owner_cannot_inherit_executor_witnesses(self):
        with self.assertRaisesRegex(ValueError, "Unregistered"):
            external_test_witnesses([record(EXPECTED, "executor/unregistered-owner")])

    def test_extra_wildcard_absolute_and_parent_paths_are_refused(self):
        for name in ("trillionnium/crates/trnm-executor/*", "../executor.rs", "/tmp/executor.rs",
                     "trillionnium/crates/trnm-executor/src/unreviewed.rs"):
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "Unregistered"):
                external_test_witnesses([record(EXPECTED | {name})])

    def test_a_rust_adapter_cannot_be_declared_as_the_native_source(self):
        source = "trillionnium/crates/trnm-executor/src/profile_native.rs"
        inventory = {"components": [], "native_foundations": [{"id": OWNER, "sources": [source], "retirement_accepted": False,
                     "node_integration_complete": False, "tests": sorted(EXPECTED - {source})}]}
        with tempfile.TemporaryDirectory() as temporary, self.assertRaisesRegex(ValueError, "native source"):
            source_inventory(inventory, Path(temporary))

    def test_missing_or_aliased_real_artifacts_are_refused(self):
        source = "hia/src/executor/profile.hepta"
        inventory = {"components": [], "native_foundations": [{"id": OWNER, "sources": [source], "retirement_accepted": False,
                     "node_integration_complete": False, "tests": sorted(EXPECTED)}]}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in EXPECTED | {source}:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("source inventory fixture\n")
            self.assertEqual(source_inventory(inventory, root), (0, 1, 1))
            archive = root / "trillionnium/crates/trnm-executor/native/executor_profile_selfhost.hex"
            archive.unlink()
            with self.assertRaisesRegex(ValueError, "Missing migration source/test"):
                source_inventory(inventory, root)
            archive.symlink_to(root / source)
            with self.assertRaisesRegex(ValueError, "Aliased migration source/test"):
                source_inventory(inventory, root)

    def test_profile_and_schedule_keep_separate_complete_owners(self):
        schedule = _EXECUTOR_SCHEDULE_TEST_WITNESSES["executor/schedule"]
        records = [record(EXPECTED), record(schedule, "executor/schedule")]
        self.assertEqual(external_test_witnesses(records), EXPECTED | schedule)
