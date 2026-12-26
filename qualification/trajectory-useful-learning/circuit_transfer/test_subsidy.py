from fractions import Fraction as Q
import json
import os
from pathlib import Path
import unittest

import subsidy as g


def proof(data):
    return list(map(Q,data["t"])),{int(k):Q(v) for k,v in data["dual"].items()}


class Coalition(unittest.TestCase):
    def setUp(self):
        self.saved = json.loads(Path(__file__).with_name("subsidy.json").read_bytes())

    def test_tight_example(self):
        # A different critical coalition in different environments.
        b = {m:Q(-1) for m in g.ALL}
        b.update({5:Q(-1,100),11:Q(2,100),14:Q(5,100),15:Q(0)})
        record = g.solve(b)
        t,y = proof(record)
        self.assertEqual(g.verify(b,g.ALL,t,y),Q(3,100))
        self.assertEqual(y,{5:Q(1,2),11:Q(1,2),14:Q(1,2)})
        self.assertEqual(g.solve(b,g.GROUPS[0])["value"],"0")
        self.assertRaises(ValueError,g.verify,b,g.ALL,[x-Q(1,10**25) for x in t],y)
        self.assertRaises(ValueError,g.verify,b,g.ALL,t,{**y,5:Q(1,3)})

    def test_negative_contributions(self):
        b = {m:Q(-1) for m in g.ALL}
        b.update({1:Q(2,9),14:Q(-1,3),15:Q()})
        t,y = proof(g.solve(b))
        self.assertEqual(g.verify(b,g.ALL,t,y),0)
        self.assertGreater(t[0],0)
        self.assertLess(min(t),0)

    def test_bases(self):
        self.assertEqual(len(g.bases(g.ALL)),698)
        for masks,d,inv,lam in g.bases(g.ALL):
            for i,m in enumerate(masks):
                for j,v in enumerate(zip(*inv)):
                    self.assertEqual(g.members(v,m),int(i==j)*d)
            for slot in g.SINGLE:
                self.assertEqual(sum(v for v,m in zip(lam,masks) if slot&m),d)

    def test_outcome(self):
        self.assertFalse(self.saved["production"])
        groups = self.saved["records"]
        self.assertEqual(len(groups),12)
        for budget,num,robust in ((32,4,1),(128,2,0)):
            series = [groups["%d/%d"%(budget,i)] for i in range(6)]
            self.assertEqual(sum(g["equal"]["all"]["value"]=="0" for g in series),num)
            self.assertEqual(sum(g["fixed"]["all"]["value"]=="0" for g in series),robust)
        sample = groups["128/2"]
        self.assertTrue(all(sample[k]["all"]["value"]=="0" for k in "abcd"))
        self.assertAlmostEqual(float(Q(sample["fixed"]["all"]["value"])),0.0218069,places=7)

    @unittest.skipUnless(os.getenv("SYMBOL81"),"requires three public receipts")
    def test_all_certificates(self):
        root = Path(os.environ["SYMBOL81"])
        data = g.load(root)
        checks = 0
        for (fold,budget),values in data.items():
            for mode in g.ENV:
                b = g.constraints(values,mode)
                for label,group in zip(("single","all"),g.GROUPS,strict=True):
                    record = self.saved["records"]["%d/%d"%(budget,fold)][mode][label]
                    self.assertEqual(g.verify(b,group,*proof(record)),Q(record["value"]))
                    checks += 1
        self.assertEqual(checks,144)
        self.assertEqual(g.run(root),self.saved)


if __name__=="__main__":
    unittest.main()
