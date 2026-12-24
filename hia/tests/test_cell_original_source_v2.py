"""Focused historical Cell source admission and exact dependency role controls."""
import hashlib
import unittest
from hia.tests import cell_original_source_v2 as source

class HistoricalCellSourceV2(unittest.TestCase):
    def test_exact_original_git_sources_and_current_lock_distinct(self):
        before=source.active_lock()
        for name,expected in source.PINS.items():
            with self.subTest(name=name):
                raw=source.read_frozen_cell(source.ROOT/"trillionnium"/name,expected)
                self.assertEqual(hashlib.sha256(raw).hexdigest(),expected)
        binding=source.original_cell_binding()
        self.assertEqual(binding["frozen_lock"]["sha256"],source.PINS["Cargo.lock"])
        self.assertEqual(binding["active_lock"],source.identity(before))
        self.assertTrue(binding["historical_source_role"])
        self.assertFalse(binding["active_graph_substituted"])
        self.assertEqual(source.active_lock(),before)
        graph=source.frozen_cell_lock_dependencies()
        self.assertEqual(graph["serde_json"]["version"],"1.0.149")
        self.assertEqual(graph["serde"]["version"],"1.0.229")

    def test_unknown_or_wrong_original_source_identity_refuses(self):
        root=source.ROOT/"trillionnium"
        for name,pin in (("not-a-reviewed-input",None),("Cargo.lock","0"*64),
                         ("../PROJECT_ID",source.PINS["Cargo.lock"])):
            with self.subTest(name=name), self.assertRaises(ValueError):
                source.read_frozen_cell(root/name,pin)
