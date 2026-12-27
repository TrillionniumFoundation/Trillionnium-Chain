import itertools
import json
import os
from pathlib import Path
import unittest
import feedback_credit as c

EVIDENCE = os.getenv("FEEDBACK_EVIDENCE")
OUT = json.loads(Path(__file__).with_name("feedback_credit.json").read_bytes())


class Audit(unittest.TestCase):
    def test_bound(self):
        for n in range(8):
            cells = {}
            for pairs in itertools.product(range(4),repeat=n):
                a = sum(x//2 for x in pairs)
                b = sum(x%2 for x in pairs)
                cells.setdefault((a,b),set()).add((pairs.count(1),pairs.count(2)))
            for (a,b),values in cells.items():
                low,high,minimum,maximum = c.change(n,a,b)
                self.assertEqual(values,{(x,x+a-b) for x in range(low,high+1)})
                self.assertEqual([minimum,maximum],[low+a-b,high+a-b])
        with self.assertRaises(ValueError):
            c.change(2,3,1)

    def test_results(self):
        self.assertFalse(OUT["eligible"] or OUT["payment"])
        for reports in OUT["results"].values():
            for g,v in reports.items():
                self.assertEqual(sum(v["twice_average"]),2*(v["correct"][3]-v["correct"][0]))
                self.assertEqual(v["extra"],v["correct"][3]-v["correct"][1])
                self.assertEqual(c.totals(v["domains"].values()),
                    [v["n"],*v["correct"],v["extra"],*v["gained"],*v["lost"]])
                self.assertEqual(v["lost"],[x-v["extra"] for x in v["gained"]])
        self.assertEqual(OUT["results"]["path"]["repeat"]["lost"],[25,87])

    @unittest.skipUnless(EVIDENCE,"aggregate upstream file")
    def test_source(self):
        self.assertEqual(c.read(EVIDENCE),OUT)
        data = json.loads(Path(EVIDENCE).read_bytes())
        data["summary"]["total"]["cue/all"][1] += 1
        with self.assertRaises(ValueError):
            c.review(data)


if __name__=="__main__":
    unittest.main()
