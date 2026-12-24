import unittest
from hia.platform.node_initialization_successor_v15 import admission as a, retained_roles as roles
class V15SourceControls(unittest.TestCase):
    def test_exact_v56_active_graph_relocation(self):
        self.assertEqual(a.OLD, '.github/workflows/hia-current-cargo-graph-v55.yml')
        self.assertEqual(a.ARCHIVE, 'hia/qualification/current-cargo-graph-v55/historical-workflow.yml')
        self.assertEqual(len(a.PQ_ADDITIONS),5)
        self.assertIn(a.ARCHIVE,a.ALLOWED_ADDED)
    def test_exact_existing_growth_source_and_role_scope(self):
        self.assertEqual(len(roles.GROWTH),2)
        self.assertTrue(roles.GROWTH <= a.ALLOWED_MODIFIED)
        self.assertEqual(a.NEW_FOUNDATION_IDS,())
        self.assertEqual(a.CALLER_IDS,())
