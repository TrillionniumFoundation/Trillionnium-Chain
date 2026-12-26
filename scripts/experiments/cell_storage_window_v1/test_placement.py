import unittest

import numpy as np
import placement as work
from window import Release, metrics


def keyed(shared, rho):
    return {(r["layout"], r["grouping"]): r for r in work.outcomes(shared, rho)}


class PlacementTests(unittest.TestCase):
    def test_evolution_matches_full_matrix(self):
        # Independent uncompressed transition matrix from the definition.
        up, initial, _ = work.distribution(.03)
        rho = .72
        p = np.ones((1, 1))
        for q in up:
            redraw = np.array([[1-q, q], [1-q, q]])
            p = np.kron(p, rho*np.eye(2) + (1-rho)*redraw)
        masses = np.column_stack((initial, np.arange(512)/512**2))
        np.testing.assert_allclose(work.advance(masses, up, rho), p.T @ masses, atol=1.e-14)
        np.testing.assert_allclose(p.T @ initial, initial, atol=1.e-14)

    def test_no_shared_outage_reduces_to_exact_count_chain(self):
        for rho in (0., .9, .99):
            rows = keyed(0., rho)
            for d, label in ((3, "three"), (6, "six")):
                exact = metrics(Release(65, 10, 2), d, .05, rho, .98, 72)
                row = rows[label, "shortened"]
                self.assertAlmostEqual(row["release_single"], exact["single"], places=12)
                self.assertAlmostEqual(row["release_all"], exact["all_pass"], places=12)

    def test_fully_shared_outages_erase_the_split(self):
        rows = keyed(.05, .9)
        for kind in work.GROUPS:
            for metric in ("release_single", "release_all", "demanded_block", "mean_shard_requests"):
                self.assertAlmostEqual(rows["three", kind][metric], rows["six", kind][metric], places=13)

    def test_margins_and_fixed_budget(self):
        for shared in (0., .03, .05):
            _, initial, positions = work.distribution(shared)
            for counts in positions.values():
                self.assertAlmostEqual(initial @ counts, .95*6)
        for groups in work.GROUPS.values():
            self.assertEqual(sum(k for k, _ in groups), 65)
            self.assertEqual(sum(k+a for k, a in groups)*6, 474)
            for j in range(7):
                all_blocks, one, work_units = work.conditional(groups, j)
                self.assertLessEqual(all_blocks, one+1.e-12)
                self.assertTrue(0 <= one <= 1+1.e-12)
                self.assertTrue(1 <= work_units <= 79)
        with self.assertRaises(ValueError):
            work.conditional([(65, 15)], 6)

    def test_temporal_edges(self):
        for q in (.0, .03, .05):
            for row in work.outcomes(q, 0., 5):
                self.assertAlmostEqual(row["release_all"], row["release_single"]**5, places=12)
            for row in work.outcomes(q, 1., 1):
                self.assertAlmostEqual(row["release_all"], row["release_single"])


if __name__ == "__main__":
    unittest.main()
