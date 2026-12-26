import json
import unittest
from verify import HERE, account, capacity, derive, read, roots


class Controls(unittest.TestCase):
    def setUp(self):
        self.raw, self.meta = read()
        self.cases = {k: [json.loads(l) for l in b.splitlines()] for k, b in self.raw.items()}

    def test_totals(self):
        result = derive(self.raw, self.meta)
        self.assertEqual(result, json.loads((HERE / 'summary.json').read_bytes()))
        self.assertEqual(sum(r['current_faster'] for r in result['verification']), 48)
        self.assertAlmostEqual(result['capacity']['validator_admission_fraction'], 0.718342)

    def test_upstream_scope(self):
        self.assertEqual(self.meta['checker']['executed_tests'], 1)
        self.assertEqual(self.meta['checker']['scope'], 'named-libtest-execution-only')
        self.assertIn('synthetic_preallocated_genesis=true', self.meta['final'])

    def test_tree_sizes(self):
        self.assertEqual([r['accounts'] for r in account(self.cases['verify'])], [4, 68, 132, 196, 260, 4])
        self.assertEqual([r['accounts'] for r in roots(self.cases['roots'])], [1024, 9216])

    def test_phase_accounting(self):
        report = capacity(self.cases['capacity'], self.meta)
        total = sum(report['phases_seconds'].values()) + report['unassigned_seconds']
        self.assertAlmostEqual(total, report['total_seconds'], delta=0.00002)
        self.assertLess(report['first_twenty_optimistic_speedup_if_admission_free'], 3.551)


if __name__ == '__main__':
    unittest.main()
