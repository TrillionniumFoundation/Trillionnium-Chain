import unittest
from hia.platform.node_initialization_successor_v11 import admission as a, retained_roles as roles

class V11SourceControls(unittest.TestCase):
    def test_exact_active_graph_and_historical_relocation(self):
        self.assertEqual(a.OLD, '.github/workflows/hia-current-cargo-graph-v52.yml')
        self.assertEqual(a.ARCHIVE, 'hia/qualification/current-cargo-graph-v52/historical-workflow.yml')
        self.assertEqual(len(a.PQ_ADDITIONS), 5)
        self.assertIn(a.ARCHIVE, a.ALLOWED_ADDED)
    def test_exact_bounded_m17_current_transition(self):
        self.assertEqual(len(roles.M17_CHANGED), 4)
        self.assertTrue(roles.M17_CHANGED <= a.ALLOWED_MODIFIED)
        self.assertTrue(roles.M17_CHANGED.isdisjoint(a.ALLOWED_ADMITTED))
