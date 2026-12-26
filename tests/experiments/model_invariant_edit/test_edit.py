"""Check the finite token accounting, tie outcome and native pairing."""
import json
import unittest

from learn import HERE, estimate, inputs, f
from measure import frozen, all_names, logits, winner, design, UPDATE
from observe import pair


class Coordinate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.weights = frozen()
        cls.result = json.loads((HERE / "measurements.json").read_bytes())

    def test_order_independent(self):
        a = inputs()
        self.assertEqual(estimate(a), estimate(list(reversed(a))))
        self.assertEqual(estimate(a)[0], self.weights)

    def test_comment_exclusion(self):
        variables = set()
        for d, y, x, z in inputs():
            variables.update(i for i in range(257) if x[i] != z[i])
            self.assertEqual(logits(self.weights, x), logits(self.weights, z))
            self.assertEqual(winner(logits(self.weights, x)), y)
        self.assertEqual(sorted(variables), [12, 157, 223])
        self.assertTrue(all(v[i] == 0 for v in self.weights for i in variables))

    def test_score_assumption_fails(self):
        counts = [0, 0, 0]
        for d, y, x, _ in inputs():
            v = logits(self.weights, x)
            if v[y] < 2:
                self.assertEqual((d, y, v), (0, 0, [0, 0, 0]))
                counts[y] += 1
        self.assertEqual(counts, [6, 0, 0])

    def test_assignment(self):
        # Check membership of coordinates in this fixed feature grammar only.
        actions = f.features(design.ACTIONS[0][0])
        self.assertEqual(actions[12], 1)
        self.assertEqual(f.features("fn")[15], -1)
        self.assertEqual(sum(abs(x) for v in self.weights for x in v), 5)

    def test_independent_token_counts(self):
        # Count scores by projecting a single token through the retained rows.
        # None of the five relevant coordinates clips on these examples.
        winners = [0, 0, 0]
        for j in range(256):
            for direction in (-1, 1):
                votes = [direction * v[j] for v in self.weights]
                winners[votes.index(max(votes))] += 1
        self.assertEqual(winners, [507, 3, 2])
        for d, y, shift, votes, worst, hist in all_names(self.weights):
            self.assertEqual(sum(hist), 512)
            if d == y == 0:
                self.assertEqual((hist, worst, votes), (winners, -1, [0, 0, 0]))
            else:
                self.assertEqual(hist[y], 512)
                self.assertGreater(worst, 0)

    def test_later_errors_are_one_name(self):
        errors = []
        for d, y, i, shift, s in design.later(UPDATE):
            answer = winner(logits(self.weights, f.features(s)))
            if answer != y:
                errors.append((d, y, i, shift))
        self.assertEqual(len(errors), 4)
        self.assertEqual({(d, y) for d, y, _, _ in errors}, {(0, 0)})
        self.assertEqual(len({i for _, _, i, _ in errors}), 1)
        self.assertEqual([s for _, _, _, s in errors], list(design.SHIFTS))

    def test_both_panels(self):
        for name, passed, a in (("first", True, 1152), ("second", False, 1148)):
            group = self.result[name]
            self.assertEqual(group["totals"]["coordinate"][0][0], a)
            self.assertEqual(group["totals"]["coordinate"][1][0], 1152)
            self.assertEqual(group["comparisons"]["coordinate"]["accuracy_conditions"], passed)
            self.assertFalse(group["comparisons"]["coordinate"]["beats_rule"])

    def test_confirmed(self):
        chain = pair(self.data, HERE / "observations")
        self.assertEqual(chain["score"], 666666)
        self.assertEqual([x[-1] for x in chain["observed"]], [False, False, True])
        self.assertEqual(chain, json.loads((HERE / "summary.json").read_bytes())["native"])


if __name__ == "__main__":
    unittest.main()
