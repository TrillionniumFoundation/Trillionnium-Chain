"""Only source/inverse tests; no Cargo, Node, or filesystem cleanup execution."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
PLATFORM = ROOT / "hia/platform/node_init_cleanup_v1"
spec = importlib.util.spec_from_file_location("node_cleanup_original", PLATFORM / "store_original.py")
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)

class NodeInitCleanupOriginalTests(unittest.TestCase):
    def setUp(self):
        self.raw = (ROOT/"trillionnium/crates/trnm-pon-node/src/store.rs").read_bytes()
        self.info = original.contract()

    def test_exact_whole_store_recovers_frozen_node14_parent(self):
        parent = original.read_original_store(ROOT)
        self.assertEqual(original.identity(parent), original.PARENT)

    def test_existing_initialization_tests_remain_byte_exact(self):
        parent = original.recover_store(self.raw)
        n = self.info["original_tests"]["bytes"]
        old_at = self.info["original_tests_offset"]
        new_at = self.info["selected_tests_offset"]
        self.assertEqual(parent[old_at:old_at+n], self.raw[new_at:new_at+n])
        self.assertEqual(original.identity(parent[old_at:old_at+n]), self.info["original_tests"])

    def test_mutation_outside_selected_region_or_in_original_test_is_refused(self):
        for at in [0, 1, len(self.raw)-1, self.info["selected_tests_offset"]+200]:
            changed = bytearray(self.raw);changed[at] ^= 1
            with self.assertRaisesRegex(ValueError, "^Current cleanup store identity differs$"):
                original.recover_store(bytes(changed))

    def test_selected_cfg_or_call_mutation_and_rollback_cannot_impersonate_current(self):
        new = bytes.fromhex(self.info["selected_region_hex"])
        for token in [b'not(feature', b'fs::remove_file', b'sync_dir', b'node_init_cleanup::cleanup']:
            at = self.raw.index(token, self.raw.index(new))
            changed = bytearray(self.raw);changed[at] ^= 1
            with self.assertRaisesRegex(ValueError, "^Current cleanup store identity differs$"):
                original.recover_store(bytes(changed))
        with self.assertRaisesRegex(ValueError, "^Current cleanup store identity differs$"):
            original.recover_store(original.recover_store(self.raw))

    def test_cached_intent_default_operations_and_commit_cut_order_remain(self):
        new = bytes.fromhex(self.info["selected_region_hex"])
        old = bytes.fromhex(self.info["original_region_hex"])
        self.assertEqual(old, b"        if intent {\n            fs::remove_file(marker)?;\n            sync_dir(&directory)?;\n        }\n")
        self.assertTrue(new.startswith(b"        if intent {\n"))
        self.assertEqual(new.count(b'#[cfg(not(feature = "hia-node-init-io-native"))]'), 2)
        self.assertEqual(new.count(b'#[cfg(feature = "hia-node-init-io-native")]'), 1)
        self.assertEqual(new.count(b"trnm_sqlite_io_boundary::node_init_cleanup::cleanup(&marker, &directory)?;"), 1)
        cleanup = self.raw.index(new)
        commit = self.raw.rfind(b"tx.commit()?;", 0, cleanup)
        committed = self.raw.rfind(b'cut(&mut hook, "init-committed")?;', 0, cleanup)
        cached = self.raw.rfind(b"let intent = marker.exists();", 0, cleanup)
        self.assertLess(cached, commit)
        self.assertLess(commit, committed)
        self.assertLess(committed, cleanup)
        self.assertNotIn(b"unsafe", new)
        self.assertNotIn(b"exists", new)
        self.assertNotIn(b"metadata", new)
        self.assertNotIn(b"rename", new)

    def test_path_boundary_has_no_host_nul_utf8_trim_or_filesystem_fallback(self):
        source = (ROOT/"trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_cleanup.rs").read_text()
        body = source[source.index("pub fn cleanup("):source.index("#[cfg(test)]")]
        self.assertIn("Frame::new(marker, directory)?", body)
        self.assertEqual(body.count("trnm_node_init_cleanup_hia_v1("), 1)
        for token in ["CString", ".trim(", "from_utf8", "remove_file", "File::open", "sync_all", "std::fs", ".contains("]:
            self.assertNotIn(token, body)

if __name__ == "__main__":
    unittest.main()
