import unittest
from hia.platform.node_initialization_successor_v10 import admission as a, retained_roles as r

class V10SourceAdmissionControls(unittest.TestCase):
    def test_exact_review_roster_and_relocation(self):
        self.assertEqual(a.OLD, '.github/workflows/hia-current-cargo-graph-v51.yml')
        self.assertEqual(a.ARCHIVE, 'hia/qualification/current-cargo-graph-v51/historical-workflow.yml')
        self.assertNotIn(a.OLD, a.ALLOWED_ADDED)
        self.assertIn(a.ARCHIVE, a.ALLOWED_ADDED)
        self.assertEqual(len(a.PQ_ADDITIONS),5)
    def test_retained_worker_no_current_owner_claim(self):
        self.assertEqual(r.BENCH_MANIFEST, 'trillionnium/crates/trnm-bench/Cargo.toml')
        self.assertNotIn(r.BENCH_MANIFEST, a.ALLOWED_ADMITTED)
        self.assertIn(r.BENCH_MANIFEST,a.ALLOWED_MODIFIED)
