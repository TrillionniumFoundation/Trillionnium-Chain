import unittest
from hia.platform.node_initialization_successor_v13 import admission as a, retained_roles as roles
class V13SourceControls(unittest.TestCase):
    def test_unchanged_v54_required_source_scope(self):
        self.assertIsNone(a.OLD)
        self.assertEqual(a.PQ_ADDITIONS, ())
        self.assertEqual(a.ALLOWED_MODIFIED, roles.CENTRAL)
    def test_exact_bounded_additive_roles(self):
        self.assertEqual(a.NEW_FOUNDATION_IDS, ('data-availability/cell-tensor-stream-readback-bulk-v2',))
        self.assertEqual(set(a.CALLER_IDS), {'checkpoint/tile_assemble','state/integer-training-backward'})
        self.assertTrue(a.ALLOWED_ADMITTED.isdisjoint(a.ALLOWED_MODIFIED))
