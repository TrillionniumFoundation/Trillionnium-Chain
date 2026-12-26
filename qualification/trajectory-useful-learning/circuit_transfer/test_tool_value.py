from fractions import Fraction as Q
import json
import os
from pathlib import Path
import unittest

import tool_value as t


class Prices(unittest.TestCase):
    def setUp(self):
        self.file = json.loads(Path(__file__).with_name("tool_value.json").read_bytes())

    def test_threshold(self):
        self.assertIsNone(t.threshold(Q(-1),Q(-1),Q(1,10)))
        self.assertEqual(t.threshold(Q(1),Q(-1),Q(1,10)),Q(1,9))
        self.assertEqual(t.threshold(Q(0),Q(-1),Q(1,10)),0)
        self.assertEqual(t.threshold(Q(1),Q(-1),Q(9,10)),1)

    def test_gross(self):
        self.assertEqual(self.file["verified"],768)
        self.assertEqual(self.file["training"]["32"],2944)
        free = self.file["prices"][0]
        self.assertEqual(Q(free["declared"]),Q(3245,49163))
        self.assertEqual(Q(free["old"]),-Q(24803,48323))
        self.assertEqual(Q(free["history"]),Q(1543,49163))
        self.assertEqual(free["thresholds"][2]["concentrated_slots"],32)

    def test_full_grid(self):
        for row in self.file["prices"]:
            for record in row["thresholds"]:
                p = Q(record["share"])
                for key,now,old in (("random","declared","old"),("any_mode","declared_min","old_min")):
                    a,b = Q(row[now]),Q(row[old])
                    point = record[key]
                    if a<0:
                        self.assertIsNone(point)
                    else:
                        self.assertEqual(p*a+(1-p)*Q(point)*b,0)
                        self.assertTrue(0<=Q(point)<=1)
                if record["random"] is not None:
                    self.assertLessEqual(Q(record["concentrated_slots"],48323),Q(record["random"]))

    def test_enumeration(self):
        n,l,h = 9,5,2
        for a in map(Q,("0","1/2","2")):
            for c in map(Q,("0","1/100")):
                for v in range(118):
                    g = Q(v,100)
                    expect = max(m for m in range(n+1) if n*g>=min(m,l)+a*min(m,h)+c*m)
                    self.assertEqual(t.concentration((n,l,h),g,a,c,Q(1,2)),expect)

    @unittest.skipUnless(os.getenv("EXPAND75"),"needs the public Hepta records")
    def test_originals(self):
        self.assertEqual(t.run(Path(os.environ["EXPAND75"])),self.file)


if __name__=="__main__":
    unittest.main()
