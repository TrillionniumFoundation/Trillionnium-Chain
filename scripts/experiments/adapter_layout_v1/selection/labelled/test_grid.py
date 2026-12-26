"""Integer checks against independent small outcome trees and the frozen design."""
from fractions import Fraction
import itertools
import json
import unittest

from fixed_common import terminal, fixed_min, curtailed
from verify_grid import CAPS, HERE, forward, lower, validate, verify


class Grid(unittest.TestCase):
    def test_envelope(self):
        cases = json.loads((HERE.parent/"forward.json").read_bytes())["cases"]
        points = [Fraction(row["q0"]) for row in cases if row["name"]=="half"]
        self.assertEqual(len(points),16)
        self.assertGreaterEqual(min(points),Fraction(560,5000))
        self.assertLessEqual(max(points)/2,Fraction(281,5000))

    def test_all_selected_tables(self):
        for cap in CAPS:
            data = json.loads((HERE/f"grid{cap}.json").read_bytes())
            self.assertEqual(data["cap"],cap)
            result = verify(data)
            self.assertLess(result["max_gap"],1.18)
            if cap==768:
                self.assertLess(result["max_gap"],.077)

    def test_small_ordered_paths(self):
        for p in (560,281):
            for max_reversals in (1,3):
                success = 0
                for events in itertools.product((0,1),repeat=8):
                    count = sum(events)
                    if count <= max_reversals:
                        success += p**count*(5000-p)**(8-count)
                cut = max_reversals+1
                self.assertEqual(forward([[0,1],[cut,cut]],8,p),(Fraction(success,5000**8),8))
        self.assertEqual(lower(8,[0,0]),8)
        with self.assertRaises(ValueError):
            lower(8,[-1,0])

    def test_cutoff_and_curtailment(self):
        self.assertEqual(fixed_min(8,True),528)
        n = fixed_min(8,False)
        self.assertEqual(n,536)
        k = terminal(n)[0]
        self.assertEqual(k,40)
        table = curtailed(n,k)
        alt,n1 = forward(table,n,281)
        null,n0 = forward(table,n,560)
        self.assertEqual(alt,terminal(n)[3])
        self.assertLessEqual(null,Fraction(1,640))
        self.assertLess(n0,n1)
        self.assertLess(n1,n)

    def test_refusal(self):
        for rows in ([[1,1],[0,0]],[[0,1],[0,1]],[[0,1],[3,1]],[[0,1],[True,1]]):
            with self.assertRaises(ValueError):
                validate(rows,8)
        r = json.loads((HERE/"grid768.json").read_bytes())
        r["rule"][1] = [9,9]
        with self.assertRaises(ValueError):
            verify(r)


if __name__=="__main__":
    unittest.main()
