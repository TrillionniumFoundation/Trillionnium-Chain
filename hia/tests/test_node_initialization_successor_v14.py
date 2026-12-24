import unittest
from hia.platform.node_initialization_successor_v14 import admission as a, retained_roles as roles
class V14SourceControls(unittest.TestCase):
    def test_exact_v55_active_graph_relocation(self):
        self.assertEqual(a.OLD, '.github/workflows/hia-current-cargo-graph-v54.yml')
        self.assertEqual(a.ARCHIVE, 'hia/qualification/current-cargo-graph-v54/historical-workflow.yml')
        self.assertEqual(len(a.PQ_ADDITIONS),5)
        self.assertIn(a.ARCHIVE,a.ALLOWED_ADDED)
    def test_exact_existing_m12_source_and_role_scope(self):
        self.assertEqual(len(roles.M12),2)
        self.assertTrue(roles.M12 <= a.ALLOWED_MODIFIED)
        self.assertEqual(a.NEW_FOUNDATION_IDS,())
        self.assertEqual(a.CALLER_IDS,('types/request-status',))
