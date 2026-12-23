"""Strict checks for the versioned identical-OUT_DIR event adapter."""
import copy
import importlib.util
from pathlib import Path
import sys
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

if __name__ == "__main__":
    unittest.main()
