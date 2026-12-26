"""Decision checks for the fixes and explicit historical regression."""
import json
import unittest

from repair import HERE, SCALE, BIAS
from panels import all_names, candidate, certify, winner, logits, margin, design, f, THIRD
from observe import pair


class Margin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.w = candidate()
        cls.counts = json.loads((HERE / "counts.json").read_bytes())
        cls.summary = json.loads((HERE / "summary.json").read_bytes())

    def test_integer_region(self):
        choices = []
        for b in range(1, 17):
            for s in range(1, 129):
                # Three possibilities for a pairwise score shift from a name.
                lower = min(x + shift for x in (8*b, 3*s - 8*b, 3*s, 3*s + 8*b)
                            for shift in (-s, 0, s))
                self.assertEqual(lower > 0, s < 8*b < 2*s)
                if lower > 0:
                    choices.append((b, s))
        self.assertEqual(choices[0], (BIAS, SCALE))

    def test_disjoint_support(self):
        columns = [set(i for i, v in enumerate(row[:256]) if v) for row in self.w]
        self.assertEqual([len(c) for c in columns], [1, 2, 2])
        self.assertEqual(len(set.union(*columns)), 5)
        for cue in ("fn", *design.REGIONS):
            self.assertFalse(any(f.features(cue)[i] for i in set.union(*columns)))

    def test_twelve_thousand(self):
        certificate = certify(self.w)
        self.assertEqual(certificate, self.counts["certificate"])
        self.assertEqual(certificate["cases"], 12288)
        self.assertEqual(certificate["minimum"], 2)

    def test_strict_tie_boundary(self):
        for scale in (4, 8):
            other = [[v * scale // SCALE for v in row] for row in self.w]
            other[0][-1] = 1
            self.assertEqual(min(r[4] for r in all_names(other)), 0)

    def test_fresh_names(self):
        for _, label, _, _, s in design.later(THIRD):
            score = logits(self.w, f.features(s))
            self.assertGreaterEqual(margin(score, label), 2)
            self.assertEqual(winner(score), label)

    def test_exact_controls(self):
        for case in self.counts["panels"].values():
            self.assertTrue(case["paired"]["accuracy_conditions"])
            self.assertFalse(case["paired"]["beats_rule"])
            self.assertEqual(case["total"], 2304)

    def test_regression_retained(self):
        self.assertEqual(self.counts["historical"]["margin"], [5, 2, 5])
        self.assertEqual(self.counts["historical"]["parent"], [8, 0, 0])
        self.assertFalse(self.summary["historic_non_regression"])

    def test_observations(self):
        self.assertEqual(self.summary["native"], pair(self.data, HERE / "observations"))
        self.assertFalse(self.summary["production_activation"])


if __name__ == "__main__":
    unittest.main()
