from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest
import order_mix as m

RESULT = json.loads(Path(__file__).with_name("order_mix.json").read_bytes())
SOURCE = os.getenv("TIMELINE")


class Mixtures(unittest.TestCase):
    def test_bounds(self):
        game = {"A":{"X":11,"Y":12},"B":{"X":16,"Y":10}}
        cert = {"plan":{"A":"6/7","B":"1/7"},"order":{"X":"2/7","Y":"5/7"}}
        self.assertEqual(m.prove(game,cert),F(82,7))
        with self.assertRaises(ValueError):
            m.prove(game|{"C":{"X":12,"Y":12}},cert)
        with self.assertRaises(ValueError):
            m.prove(game,dict(cert,plan={"A":"1"}))
        with self.assertRaises(ValueError):
            m.prove(game,dict(cert,order={"X":"-1","Y":"2"}))

    def test_results(self):
        for key,n in zip(m.CASES,(243,32,12,2),strict=True):
            for b in m.BENCH:
                r = RESULT[key][b]
                self.assertEqual(r["count"],n)
                self.assertGreaterEqual(F(r["mixed"]),r["fixed"])
        self.assertEqual(RESULT["any"]["single"]["mixed"],"82/7")
        self.assertEqual(RESULT["any"]["best_local"]["mixed"],"393/76")
        self.assertEqual(RESULT["safe"]["single"]["mixed"],"-51")

    @unittest.skipUnless(SOURCE,"order totals")
    def test_exact(self):
        self.assertEqual(m.summarize(SOURCE,RESULT),RESULT)
        data = m.load(SOURCE)
        table = m.matrix(m.game(data,"any"),m.costs(data)["single"])
        self.assertEqual(table["LSWWL"],table["LSSWL"])
        self.assertEqual(table["SSWWL"],table["SSSWL"])
        self.assertEqual(min(table["LSWWL"].values()),11)
        cert = dict(plan={"LSWWL":"6/7","SSWWL":"1/7"},order={"1320":"2/7","2013":"5/7"})
        self.assertEqual(m.prove(table,cert),F(82,7))
        self.assertEqual([min(v[j][k] for v in data) for j,k in enumerate(
            ("local","shared","watch","watch","local"))],[4,5,0,0,-13])

    @unittest.skipUnless(SOURCE,"order totals")
    def test_search(self):
        try:
            import scipy.optimize
        except ImportError:
            self.skipTest("linear programming solver")
        alt = m.summarize(SOURCE)
        for k,block in RESULT.items():
            for b,r in block.items():
                self.assertEqual(alt[k][b]["mixed"],r["mixed"])


if __name__=="__main__":
    unittest.main()
