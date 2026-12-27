from itertools import product,permutations
from fractions import Fraction as F
import json
from pathlib import Path
import unittest
from public_allowance import profile,read,HEAD,marginal_limits,incremental


class Allowance(unittest.TestCase):
    def test_repeated_outcomes(self):
        for row in product(range(3),repeat=4):
            bits = [(int(x==2),int(x>=1)) for x in row]
            summary = profile(bits,1)
            for k,item in enumerate(summary["results"],1):
                for t in range(2):
                    a = [int(any(bits[j][t] for j in order))
                         for order in permutations(range(4),k)]
                    col = item["limits"][t]
                    self.assertEqual((min(a),F(sum(a),len(a)),max(a)),
                                     (col["worst"],F(col["mean"]),col["best"]))

    def test_fee_not_monotone(self):
        self.assertEqual(incremental(0,4,2),0)
        self.assertEqual(incremental(4,4,2),0)
        self.assertEqual(marginal_limits([(0,0)]*4,[(1,1)]*4,1,2,0),("0","1/3"))

    def test_tradeoff(self):
        p = profile([(1,1),(0,6)],3)
        self.assertEqual([pair[:2] for pair in p["results"][0]["frontier"]],[[0,2],[1,1]])
        self.assertEqual(p["results"][1]["frontier"],[[1,3,1,[0,1]]])

    def test_clocks(self):
        with self.assertRaises(ValueError):
            profile([(1,0)],1)
        header = "\t".join(HEAD)+"\n"
        good = "timed\t0\t129\t0\t0\t0\t2\t2\t2\t0\t0\n"
        for rows,msg in [(good,"missing"),(good*2,"index"),
                         (good.replace("129","8"),"index"),(good[:-2]+"9\n","status"),
                         (good.replace("2\t2\t2","2\t0\t2"),"clock order")]:
            with self.assertRaisesRegex(ValueError,msg):
                read(header+rows)

    def test_receipts(self):
        data = json.loads(Path(__file__).with_name("public_allowance.json").read_bytes())
        self.assertFalse(data["authority"] or data["payment"])
        g = data["groups"]["all"]
        for k,cap in (("definite",[5,33]),("possible",[6,34])):
            stats = g[k]["results"]
            self.assertEqual([r[0] for r in g[k]["at_least"]],cap)
            self.assertEqual(stats[2]["frontier"][0][:3],cap+[1])
            self.assertEqual(sum(r["subsets"] for r in stats),68405)
        self.assertEqual(g["fees"][0][1],["117/25","131/25"])
