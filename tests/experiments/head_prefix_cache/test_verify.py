import unittest
from state_model import enumerate_legal
from verify import ROOT, analyse, dual_model, load, validate


class Cases(unittest.TestCase):
    def setUp(self):
        self.series = load(ROOT/'runs.csv')

    def test_finite_cartesian_states_and_edges(self):
        self.assertEqual(enumerate_legal(),{
            'sessions':2,'max_completed_each':33,'states':4489,'committed_edges':8844,
            'finishes':4422,'retirements':2278})

    def test_dual_counts(self):
        expected=dual_model()
        self.assertEqual(expected['comparisons'],1004)
        self.assertEqual(expected['full_scans'],85)
        self.assertEqual(expected['cold_pending'],126)
        self.assertEqual(expected['cold_bodies'],3384)

    def test_full(self):
        actual=analyse(self.series,load(ROOT/'repeat.csv'))
        self.assertEqual(len(actual['groups']),28)
        self.assertEqual({r['observations'] for r in actual['groups']},{8})

    def test_missing_series(self):
        with self.assertRaisesRegex(ValueError,'matrix size'):
            validate(self.series[1:])

    def test_cold_count(self):
        self.series[-1]['scanned_rows']-=1
        with self.assertRaisesRegex(ValueError,'reopen accounting'):
            validate(self.series)

    def test_rollback(self):
        self.series[2]['rollbacks']-=1
        with self.assertRaisesRegex(ValueError,'rollback'):
            validate(self.series)

    def test_steps(self):
        self.series[10]['total_steps']-=1
        with self.assertRaisesRegex(ValueError,'VM accounting'):
            validate(self.series)

    def test_mixed_cost(self):
        self.series[-1]['comparisons']+=1
        with self.assertRaisesRegex(ValueError,'mixed controls'):
            validate(self.series)

    def test_order(self):
        self.series[5],self.series[6]=self.series[6],self.series[5]
        with self.assertRaisesRegex(ValueError,'rotating'):
            validate(self.series)

    def test_unstable(self):
        self.series[3]['statements']+=1
        with self.assertRaisesRegex(ValueError,'unstable SQL'):
            analyse(self.series)


if __name__=='__main__':
    unittest.main()
