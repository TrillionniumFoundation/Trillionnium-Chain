from copy import deepcopy
import json
import unittest

from verify import HERE, cap, exhaustive, ident, make, run, verify_round, evo
from order import dense, matrix, simulate
from plan import fixture


class Retention(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = make()
        cls.base = HERE / "observations"
        cls.first, cls.second = json.loads((cls.base / "trial-0.json").read_text())["rounds"]

    def test_receipts(self):
        self.assertEqual(run(self.p, self.base), json.loads((HERE / "summary.json").read_text()))

    def test_all_fixed_counts(self):
        self.assertEqual(exhaustive(), 12528)
        self.assertEqual([cap(25, 19, p) for p in (3, 19, 20, 24, 25)], [6, 6, 5, 1, 0])

    def test_ranges(self):
        for args in [(0, 0, 0), (33, 0, 1), (2, -1, 1), (3, 0, 4), (True, 0, 1)]:
            with self.assertRaises(ValueError):
                cap(*args)

    def test_both_panels(self):
        m = self.p["models"]
        self.assertEqual(m["new72"]["correct"], [6, 0, 6])
        self.assertEqual(m["both72"]["correct"], [7, 6, 6])
        self.assertEqual(m["all72"]["correct"], [24, 2, 2])
        self.assertEqual(m["all185"]["correct"], [25, 6, 6])

    def test_reversed_and_transposed(self):
        rows = sum((w["rows"] for w in fixture.generate()[1]["windows"]), [])
        for seq in [list(reversed(range(12))), [1, 11, 0, 9, 2, 8, 5, 10, 4, 6, 3, 7]]:
            self.assertEqual(simulate(matrix(rows), [t["label"] for t in rows], seq, 72), dense(rows, seq))

    def bad(self, change):
        entry = deepcopy(self.second)
        change(entry)
        with self.assertRaises(ValueError):
            verify_round(1, entry, self.p["models"]["new72"], self.first["release"],
                         self.p["roots"][1], self.first["end_tip"], ident(evo.vector()["author"]))

    def test_shadowed_old_evaluation(self):
        self.bad(lambda x: x["evidence"].__setitem__(0, self.p["roots"][0]))

    def test_noncurrent_parent(self):
        self.bad(lambda x: x.update(parent=self.first["parent"]))

    def test_conflicting_release_label(self):
        self.bad(lambda x: x.update(release=self.first["release"]))

    def test_observation_date(self):
        self.bad(lambda x: x["observations"][1].__setitem__(-1, True))


if __name__ == "__main__":
    unittest.main()
