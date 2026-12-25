import unittest
from hia.platform.node_initialization_successor_v19 import admission as a, retained_roles as roles
class V19SourceControls(unittest.TestCase):
    def test_no_active_graph_relocation_or_new_pq_paths(self):
        self.assertIsNone(a.OLD)
        self.assertIsNone(a.ARCHIVE)
        self.assertEqual(a.PQ_ADDITIONS,())
    def test_only_central_modified_and_two_existing_base_roles(self):
        self.assertEqual(a.ALLOWED_MODIFIED, roles.CENTRAL)
        self.assertEqual(a.NEW_FOUNDATION_IDS,())
        self.assertEqual(a.CALLER_IDS,('checkpoint/tile_quantize','types/request-status'))
