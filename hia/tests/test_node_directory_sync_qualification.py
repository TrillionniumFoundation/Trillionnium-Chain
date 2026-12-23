"""Strict checks for the versioned identical-OUT_DIR event adapter."""
import copy
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
DIRECTORY = ROOT / "hia/platform/node_directory_sync_v1"

class LinkSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(DIRECTORY))
        try:
            spec = importlib.util.spec_from_file_location("_directory_qualifier_tests", DIRECTORY / "qualify_node.py")
            cls.module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.module)
        finally:
            sys.path.pop(0)

    def event(self):
        return {"out_dir": "/qualification/targets/selected/ordinary/out",
                "linked_paths": ["native=/qualification/targets/selected/ordinary/out"] * 2,
                "cfgs": ["node_init_io_hia", "trnm_sqlite_layout_witness"],
                "linked_libs": ["static=trnm_node_init_io_hia_exact",
                                "static=trnm_sqlite_layout_witness"]}

    def test_identical_duplicate_retains_actual_event(self):
        event = self.event()
        before = copy.deepcopy(event)
        self.assertEqual(self.module.reviewed_link_searches("selected", event),
                         [event["linked_paths"][0]])
        self.assertEqual(event, before)

    def test_distinct_paths_and_alias_spellings_are_refused(self):
        for other in ("native=/qualification/other/out",
                      "native=/qualification/targets/selected/ordinary/./out",
                      "native=/qualification/targets/selected/ordinary/x/../out",
                      "/qualification/targets/selected/ordinary/out"):
            event = self.event()
            event["linked_paths"][1] = other
            with self.assertRaisesRegex(ValueError, "unreviewed repeated or distinct"):
                self.module.reviewed_link_searches("selected", event)
        event = self.event()
        event["linked_paths"].append("native=/qualification/other/out")
        with self.assertRaises(ValueError):
            self.module.reviewed_link_searches("selected", event)

    def test_extra_duplicate_missing_witness_and_default_are_refused(self):
        event = self.event()
        event["linked_paths"].append(event["linked_paths"][0])
        with self.assertRaises(ValueError):
            self.module.reviewed_link_searches("selected", event)
        for field in ("cfgs", "linked_libs"):
            event = self.event()
            event[field] = []
            with self.assertRaises(ValueError):
                self.module.reviewed_link_searches("selected", event)
        with self.assertRaises(ValueError):
            self.module.reviewed_link_searches("default", self.event())

    def test_exact_single_search_is_preserved(self):
        for mode in ("default", "selected"):
            event = self.event()
            event["linked_paths"] = event["linked_paths"][:1]
            self.assertEqual(self.module.reviewed_link_searches(mode, event), event["linked_paths"])

    def test_current_store_recovery_preserves_frozen_predecessor(self):
        refresh = self.module.refresh
        raw = (ROOT / refresh.NODE).read_bytes()
        original = refresh.recover_predecessor_store(ROOT, raw)
        self.assertEqual(refresh.static_build.identity(original),
                         self.module.store_original.PARENT)
        self.assertEqual((ROOT / refresh.NODE).read_bytes(), raw)

    def test_store_predecessor_and_unreviewed_edits_are_refused(self):
        refresh = self.module.refresh
        raw = (ROOT / refresh.NODE).read_bytes()
        prior = refresh.active_read_epoch_original.recover_store(raw)
        changed = bytearray(raw)
        changed[len(changed) // 2] ^= 1
        for other in (prior, bytes(changed), raw + b"\n"):
            with self.subTest(bytes=len(other)), self.assertRaisesRegex(
                    ValueError, "^Current active read epoch store identity differs$"):
                refresh.recover_predecessor_store(ROOT, other)

    def test_current_account_tests_retain_exact_eleven_test_prefix(self):
        refresh = self.module.refresh
        raw = (ROOT / refresh.ACCOUNT_TESTS).read_bytes()
        original = refresh.recover_account_tests(raw)
        self.assertEqual(refresh.static_build.identity(original),
                         {"bytes": 19189, "sha256":
                          "95b60a3fdc3992a6efc03b01a1882088b0ef1c828c0ed22d88fd0d76c6cb9ddf"})
        self.assertEqual(original.count(b"\n#[test]\n"), 11)
        self.assertEqual(raw.count(b"\n#[test]\n"), 15)
        self.assertEqual((ROOT / refresh.ACCOUNT_TESTS).read_bytes(), raw)

    def test_old_tests_prefix_edits_and_unreviewed_additions_are_refused(self):
        refresh = self.module.refresh
        raw = (ROOT / refresh.ACCOUNT_TESTS).read_bytes()
        prior = refresh.recover_account_tests(raw)
        changes = []
        for offset in (0, len(prior) - 1, len(prior), len(raw) - 1):
            changed = bytearray(raw)
            changed[offset] ^= 1
            changes.append(bytes(changed))
        for other in (prior, raw + b"\n", *changes):
            with self.subTest(bytes=len(other)), self.assertRaisesRegex(
                    ValueError, "^current account-query test source identity differs$"):
                refresh.recover_account_tests(other)

    def test_changed_frozen_source_is_refused_before_recovery(self):
        refresh = self.module.refresh
        raw = (ROOT / refresh.NODE).read_bytes()
        originals = refresh.active_read_epoch_original.contract()["historical_sources"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in originals:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((ROOT / name).read_bytes())
            name = "hia/platform/node_init_cleanup_v1/qualification_common.py"
            path = root / name
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaises(ValueError) as caught:
                refresh.recover_predecessor_store(root, raw)
            self.assertEqual(str(caught.exception), "Historical source identity differs: " + name)

    def test_fresh_emission_binds_current_source_controls_and_tests(self):
        builder = self.module.static_build
        self.assertTrue({
            "hia/platform/node_directory_sync_v1/active_read_epoch_original.py",
            "hia/platform/node_directory_sync_v1/active_read_epoch_inverse.json",
            "hia/tests/test_active_read_epoch_original.py",
        } <= set(builder.SOURCES))
        self.assertIn(self.module.refresh.ACCOUNT_TESTS, builder.REQUIRED_CALLERS)

if __name__ == "__main__":
    unittest.main()
