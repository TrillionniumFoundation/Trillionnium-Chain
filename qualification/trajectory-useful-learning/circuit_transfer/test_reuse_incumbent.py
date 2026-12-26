from fractions import Fraction as Q
from itertools import product
import json
import os
from pathlib import Path
import unittest

import reuse_incumbent as c


class Incumbent(unittest.TestCase):
    def setUp(self):
        self.result = json.loads(Path(__file__).with_name("reuse_incumbent.json").read_bytes())

    def test_direction(self):
        rows = self.result["results"]
        self.assertEqual(self.result["order"][1],"mms_issue/o4")
        for t in c.WORST:
            case = rows[f"128/32/{t}"]
            self.assertEqual(case["better"],5)
            self.assertEqual(case["cases"][1]["choice"],["skip"]*4)
            self.assertEqual(case["cases"][1]["bound"],case["common"])
            self.assertLess(Q(case["common"]),0)
        self.assertGreater(Q(rows["128/8/1"]["common"]),0)
        self.assertFalse(self.result["production"] or self.result["payment"])

    @unittest.skipUnless(os.getenv("REUSE"),"source data")
    def test_all_menus(self):
        root = Path(os.environ["REUSE"])
        self.assertEqual(c.run(root),self.result)
        data = c.load(root)
        for label,panel in self.result["results"].items():
            n,m,t = map(int,label.split("/"))
            for i,row in enumerate(panel["cases"]):
                baseline = data[m][i]["p"]["raw"]
                scores = data[n][i]["p"]
                w = row["weights"]
                self.assertTrue(sum(w)==4 and min(w)>=0 and sum(abs(z-1) for z in w)<=2*t)
                values = [[(scores[k][j]-baseline[j])*w[j]/4 for k in c.BUY] for j in range(4)]
                self.assertEqual(max(sum(x) for x in product(*values)),Q(row["bound"]))


if __name__=="__main__":
    unittest.main()
