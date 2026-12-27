"""Offline replay and independent finite checks. No service, network or database writes."""
from pathlib import Path
import sys
import unittest

import evidence as e
import finite
from intervals import Marks, classify, partition

source = e.DEFAULT_SOURCE


class Algebra(unittest.TestCase):
    def test_tick_oracle(self):
        self.assertEqual(finite.sweep(), dict(streams=20736, integer_delays=165888,
                         selection_intervals=82432, changes=61696, selected_ack_regressions=321))

    def test_strict_spacing_and_deadline_equality(self):
        x = Marks((0,3,4), (0,3,7), (1,4,8), (1,4,8))
        bands = partition(x, 1, 1, 2)
        self.assertEqual([b[2] for b in bands], [(0,1), (0,2)])
        self.assertEqual(classify(bands), [[1,1,"1111"], [2,2,"1000"]])

    def test_invalid_clocks(self):
        for coordinates in [((3,2), (4,6), (5,7), (5,7)),
                            ((1,2), (2,3), (4,5), (5,6)),
                            ((1,), (2,), (1,), (3,)), ((1.0,), (2,), (3,), (4,))]:
            with self.assertRaises(ValueError):
                Marks(*coordinates)

    def test_coverage_is_disjoint(self):
        rows = [dict(height=j, owner=owner, beyond_stop=later, status=status)
                for j,(owner,later,status) in enumerate([
                    (None,True,"verified"), (1,True,"verified"), (1,False,"before_admit"),
                    (2,False,"between"), (2,False,"verified")])]
        self.assertEqual(list(e.coverage(rows).values()), [[0],[1],[2],[3],[4]])


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixed, cls.bands = e.replay(source)
        cls.rows = {r["name"]:r for r in cls.fixed["fixed"]}
        cls.ranges = {r["name"]:r for r in cls.bands}

    def test_exact_archive(self):
        self.assertEqual(e.compact(self.fixed), (e.HERE/"fixed.json").read_bytes())
        self.assertEqual(e.compact(self.bands), (e.HERE/"bands.json").read_bytes())
        self.assertEqual(self.fixed["qualification"], "HOLD_NO_GO")
        self.assertIs(self.fixed["production"], False)
        self.assertEqual(self.fixed["pilots_excluded"], 3)

    def test_no_silent_exclusions(self):
        self.assertEqual(len(self.rows), 20)
        self.assertEqual(sum(row["blocks"] for row in self.rows.values()), 1344)
        skipped = set()
        cases = 0
        for name, row in self.rows.items():
            self.assertEqual(len(row["cases"]), 2)
            for case in row["cases"]:
                if row["maximum_binding_ns"] > e.G:
                    skipped.add(name)
                    self.assertEqual(case["status"], "binding_limit_exceeded")
                    self.assertNotIn("continuous", case)
                    continue
                for k in ("continuous", "gaps"):
                    cases += 1
                    trace = case[k]
                    self.assertEqual(trace["selected"], sum(map(len, trace["bins"].values())))
        self.assertEqual(skipped, {"s7"} | {f"turn-{i}" for i in range(1,8)})
        self.assertEqual(cases, 48)

    def test_fixed_denominators(self):
        names = ("absent", "beyond_stop", "before_admit", "between", "verified")
        for idx, mode, counts in [(0,"continuous",[22,2,2,0,21]), (0,"gaps",[23,2,2,0,20]),
                                  (1,"continuous",[19,5,0,0,18]), (1,"gaps",[20,5,0,0,17])]:
            cases = [t["cases"][idx] for t in self.rows.values()]
            actual = [sum(len(v[mode]["bins"][k]) for v in cases if mode in v) for k in names]
            self.assertEqual(actual, counts)

    def test_reader_and_pacer_identities(self):
        for name, selected, seen, late in [("s5",192,184,1125352913), ("s6",183,178,577667416)]:
            six, eight = self.rows[name]["cases"]
            row, = six["local_miss_witnesses"]
            self.assertEqual((row["height"], row["minimum_height"], row["declared_reader_height"]),
                             (selected, 130, seen))
            self.assertEqual(row["before_ns"], late)
            self.assertEqual(six["gaps"]["bins"]["before_admit"], [selected])
            self.assertEqual(len(eight["continuous"]["bins"]["verified"]), 2)
        self.assertEqual(self.rows["s6"]["cases"][1]["all_release_misses"], 6)

    def test_full_delay_domain(self):
        included = [z for z in self.bands if "bands" in z]
        self.assertEqual(len(included), 7)
        self.assertEqual(sum(r["checks"] for r in included), 178)
        for row in included:
            self.assertEqual(sum(row["tick_counts"].values()), 2000000001)
            self.assertTrue(all(key.startswith("1") for key in row["tick_counts"]))
            self.assertTrue(all(b[1]+1 == c[0] for b,c in zip(row["bands"], row["bands"][1:])))

    def test_nonmonotone_reselection(self):
        b = self.ranges["s6"]["bands"]
        lo, hi = b[4], b[5]
        self.assertEqual(lo[2], [129,187])
        self.assertEqual(hi[2], [129,188])
        self.assertEqual((lo[1],hi[0]), (6946492290,6946492291))
        self.assertLessEqual(lo[-1], lo[1])
        self.assertGreater(hi[-1], hi[0])
        self.assertGreater(hi[-2], hi[0])
        self.assertLessEqual(hi[4], hi[0])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--source"]:
        source = Path(sys.argv[2]).resolve()
        del sys.argv[1:3]
    unittest.main()
