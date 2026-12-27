from fractions import Fraction as F
from pathlib import Path
from itertools import product
import json
import unittest
import os
import calc_graph as g


def read():
    return json.loads(Path(__file__).with_name("calc_graph.json").read_bytes())


class ExactNeighborhoods(unittest.TestCase):
    def test_own_is_retained_and_drop_is_only_outgoing(self):
        for k in g.OWN:
            for e in g.SETS[k]:
                self.assertFalse(e&(1<<k))
                self.assertEqual(g.active(e,k),e)
                for drop in g.OWN:
                    self.assertFalse(g.active(e,drop)&(1<<drop))
                    self.assertEqual((g.active(e,drop)|(1<<k))&(1<<k),1<<k)

    def test_symmetric_constant_labels(self):
        x = g.np.ones((32,1))
        y = g.np.zeros((32,4),dtype=int)
        y[:,1] = 1
        r = g.panel(list(range(32)),x,y)
        self.assertTrue(all(row[1:]==[7]*15 for row in r["totals"]))
        opt = g.search({"identical":r},1,"local")
        self.assertEqual(opt["safe"],[[0]]*4)
        self.assertEqual(F(opt["full"]["floor"]),F(-84*10,32))
        self.assertEqual(opt["bounds"][3]["total"]["edges"],(0,0,0,0))
        self.assertRaises(ValueError,g.panel,[0]*32,x,y)

    def test_witness_and_brute_force(self):
        data = read()
        self.assertFalse(data["production"] or data["settlement"])
        for z in data["settings"]:
            for d,t in z["bounds"].items():
                self.assertEqual(t["count"],{1:256,2:2401,3:4096}[int(d)])
                self.assertEqual(t["safe_count"],g.np.prod([sum(e.bit_count()<=int(d) for e in row) for row in z["safe"]]))
                for w in [t["total"],t["safe"],z["full"],z["empty"]]:
                    if w is None:
                        continue
                    self.assertEqual(sum(map(F,w["contributions"])),F(w["floor"]))
                    self.assertEqual(w["total_paths"],30)
        setting = data["settings"][1]
        self.assertEqual(setting["safe"],[[0,2,4],[0],[0,1,11],[0]])
        scores = []
        for edges in product(*setting["safe"]):
            gains = []
            for r in data["input"].values():
                for t in g.DROPS:
                    vals = []
                    for i,e in enumerate(edges):
                        sources = [u for u in g.OWN if u!=t and (1<<u)&e]
                        group = (1<<i)+sum(1<<b for b in sources)
                        y = r["totals"][i]
                        val = y[group]-y[1<<i]-F(7*len(sources),100)
                        self.assertGreaterEqual(val,0)
                        vals.append(val)
                    gains.append(sum(vals)*1000/r["n"])
            scores.append((min(gains),edges))
        self.assertEqual(max(q[0] for q in scores),F(3790,1491))
        self.assertIn((F(3790,1491),(4,0,11,0)),scores)
        self.assertEqual(setting["full"]["witness"],["cc_source",1])
        self.assertEqual(F(setting["full"]["floor"]),F(-2630,1491))
        self.assertIsNone(data["settings"][-1]["bounds"]["3"]["safe"])

    @unittest.skipUnless(os.getenv("COG175"),"public archives")
    def test_source(self):
        raw = g.raw(*(Path(os.environ[k]) for k in ("ARITHMETIC_ROOT","TRANSFER_INPUT","COG175","CALC_BASE")))
        self.assertEqual(g.encode(g.summary(raw)),g.encode(read()))
