"""Exact ordinary subreaper callers remain witnesses, not HIA sources."""
from pathlib import Path
import tempfile
import unittest
from hia.tools.check_migration import (
    _WORKER_SUBREAPER_TEST_WITNESSES, external_test_witnesses, source_inventory,
)

OWNER = "platform/worker-subreaper-consumer-v1"
EXPECTED = frozenset({
    "trillionnium/crates/trnm-worker-agent/Cargo.toml",
    "trillionnium/crates/trnm-worker-agent/build.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs",
})

def record(paths, owner=OWNER):
    return {"id": owner, "tests": sorted(paths)}

class ExternalWorkerSubreaperWitnessPaths(unittest.TestCase):
    def test_complete_five_callers_are_admitted(self):
        self.assertEqual(_WORKER_SUBREAPER_TEST_WITNESSES, {OWNER: EXPECTED})
        self.assertEqual(external_test_witnesses([record(EXPECTED)]), EXPECTED)

    def test_each_missing_caller_is_refused(self):
        for name in EXPECTED:
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "roster differs"):
                external_test_witnesses([record(EXPECTED - {name})])

    def test_another_owner_cannot_inherit_callers(self):
        with self.assertRaisesRegex(ValueError, "Unregistered"):
            external_test_witnesses([record(EXPECTED, "platform/unregistered-subreaper")])

    def test_wildcard_absolute_parent_and_extra_paths_are_refused(self):
        for name in ("trillionnium/crates/trnm-worker-agent/*", "../worker.rs", "/tmp/worker.rs",
                     "trillionnium/crates/trnm-worker-agent/src/unreviewed.rs"):
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "Unregistered"):
                external_test_witnesses([record(EXPECTED | {name})])

    def test_rust_adapter_cannot_become_a_native_source(self):
        source = "trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs"
        inventory = {"components": [], "native_foundations": [{
            "id": OWNER, "sources": [source], "retirement_accepted": False,
            "node_integration_complete": False, "tests": sorted(EXPECTED - {source})}]}
        with tempfile.TemporaryDirectory() as temporary, self.assertRaisesRegex(ValueError, "native source"):
            source_inventory(inventory, Path(temporary))

    def test_missing_and_aliased_real_callers_are_refused(self):
        source = "hia/platform/worker_subreaper_consumer_v1/emitter.hepta"
        inventory = {"components": [], "native_foundations": [{
            "id": OWNER, "sources": [source], "retirement_accepted": False,
            "node_integration_complete": False, "tests": sorted(EXPECTED)}]}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in EXPECTED | {source}:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("source inventory fixture\n")
            self.assertEqual(source_inventory(inventory, root), (0, 1, 1))
            caller = root / "trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs"
            caller.unlink()
            with self.assertRaisesRegex(ValueError, "Missing migration source/test"):
                source_inventory(inventory, root)
            caller.symlink_to(root / source)
            with self.assertRaisesRegex(ValueError, "Aliased migration source/test"):
                source_inventory(inventory, root)

    def test_old_shared_owner_never_receives_new_callers(self):
        old = record({"hia/tests/test_worker_subreaper_shared.py"}, "platform/worker-subreaper-shared")
        self.assertEqual(external_test_witnesses([old, record(EXPECTED)]), EXPECTED)
        with self.assertRaisesRegex(ValueError, "Unregistered"):
            external_test_witnesses([record(EXPECTED, "platform/worker-subreaper-shared")])

if __name__ == "__main__":
    unittest.main()
