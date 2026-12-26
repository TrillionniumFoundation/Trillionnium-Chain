"""Source-dependent construction and sign checks without SciPy."""
import json
import unittest

from maps import HERE, MODES, PAIRS, bound, dense, examples, fits, recover, sparse
from evaluate import cases
from observe import pair


class Joint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.models, cls.w = recover()
        cls.results = json.loads((HERE / "arithmetic.json").read_bytes())

    def test_criteria_are_separate(self):
        for m in MODES:
            b = bound(self.w[m])
            self.assertEqual(fits("joint", b), m == "joint")
            self.assertEqual(fits("grammar", b), m != "history")
            self.assertEqual(fits("history", b), m != "grammar")

    def test_absolute_difference(self):
        for w in self.w.values():
            for (y, k), limit in zip(PAIRS, bound(w)["contrast_limits"]):
                vals = [sign * (w[y][j] - w[k][j]) for j in range(256) for sign in (-1, 1)]
                self.assertEqual(limit, max(vals))

    def test_storage(self):
        for w in self.w.values():
            self.assertEqual(w, dense(sparse(w)))
        with self.assertRaises(ValueError):
            dense([[], [[2, 1], [2, 1]], []])

    def test_effective_map(self):
        h, g = examples()
        for key, w in self.w.items():
            def correct(panel):
                n = 0
                for label, x in panel:
                    logits = [sum(a*b for a, b in zip(r, x)) for r in w]
                    n += label == logits.index(max(logits))
                return n
            self.assertEqual(correct(h), self.models[key]["correct"][0])
            if key != "history":
                self.assertEqual(correct(g), 24)

    def test_full_enumeration(self):
        for key, w in self.w.items():
            result = cases(w)
            self.assertEqual(result, self.results["exposed"][key]["finite"])
            self.assertGreaterEqual(result["minimum"], bound(w)["grammar"])
            self.assertEqual(result["total"], 12288)

    def test_not_counted_as_new(self):
        self.assertEqual(self.results["independent_held_out_rows"], 0)
        self.assertEqual(self.models["history"]["score"], 0)
        self.assertEqual(self.models["grammar"]["score"], self.models["joint"]["score"])
        self.assertEqual(self.models["joint"]["correct"], [25, 18, 18])
        self.assertEqual(self.models["grammar"]["correct"], [5, 18, 18])

    def test_later_performance(self):
        for row in self.results["panels"]:
            x = row["correct_wins_losses"]
            self.assertEqual(x["dictionary"], x["joint"])
            self.assertEqual(x["joint"], x["grammar"])
            self.assertEqual(x["joint"][0], 2304)

    def test_native(self):
        result = pair(self.data, HERE / "observations")
        self.assertEqual(result["score"], 666666)
        self.assertEqual(result["trials"], 2)
        self.assertEqual(result, json.loads((HERE / "summary.json").read_text())["native"])


if __name__ == "__main__":
    unittest.main()
