from itertools import product
from pathlib import Path
import json
import os
import unittest
import handoff as h

P = os.getenv("HANDOFF_EVENTS")
R = json.loads(Path(__file__).with_name("handoff.json").read_bytes())


def brute(rows):
    nodes = sorted({z[0] for row in rows for z in row})
    pairs = set()
    for seq in product((0,1),repeat=len(nodes)):
        take = dict(zip(nodes,seq,strict=True))
        miss = saved = 0
        for row in rows:
            for node,n,_,ok in row:
                if take[node] and n:
                    miss += 1-ok
                    saved += n*ok
                    break
        pairs.add((miss,saved))
    return {m:s for m,s in pairs if not any(x<=m and y>=s and (x,y)!=(m,s) for x,y in pairs)}


class Stopping(unittest.TestCase):
    def test_tree(self):
        for a,b,c,d,e,f in product((0,1),repeat=6):
            rows = [[[0,2,1,a],[1,1,0,b]],[[0,2,1,c],[1,1,0,d]],
                    [[0,2,1,0],[2,2,1,e]],[[0,2,1,0]],[[3,1,0,f]]]
            self.assertEqual(h.frontier(rows),brute(rows))
        self.assertEqual(h.frontier([[[1,2,0,0]],[[1,2,0,0]]]),{0:0})

    def test_cost(self):
        self.assertEqual(h.interval([(2,4,True),(-1,-3,True)]),["1/3",False,"1/2",False])
        self.assertIsNone(h.interval([(2,4,True),(-1,-2,False)]))
        self.assertIsNone(h.interval([(0,0,True)]))
        self.assertEqual(h.interval([(0,2,False)]),["0",True,"0",True])
        self.assertEqual(h.interval([(3,-2,True)]),["0",True,None,False])

    def test_structure(self):
        row = [[0,2,1,1],[1,1,1,1],[2,1,1,0]]
        packet = [[0,"gpt",[[2,2,row,row]]]]
        self.assertEqual(h.parse(packet),packet)
        self.assertEqual(h.score(2,row,"raw2")[6:9],[-2,2,1])
        other = [[3,2,1,1],*row[1:]]
        packet[0][2].append([2,2,other,other])
        with self.assertRaises(ValueError):
            h.parse(packet)
        with self.assertRaises(ValueError):
            h.parse([[1,"mini",[[2,2,row,[[0,2,1,1],[1,1,1,1],[2,1,1,1]]]]]])

    def test_report(self):
        self.assertFalse(R["primary"] or R["settlement"])
        g = R["groups"]["unseen"]
        self.assertIsNone(g["both"])
        self.assertEqual(g["shared"]["budget"],[13,13,17,18,19,19,19,19])
        self.assertEqual(g["local"]["budget"],[19,19,23,27,29,30,30,30])
        self.assertEqual(R["groups"]["all"]["both"],["86/109",False,"53/41",False])
        self.assertIsNone(R["groups"]["all"]["also_domains"])
        for case in R["groups"].values():
            for side in ("local","shared"):
                z = case[side]
                self.assertEqual(z["budget"],sorted(z["budget"]))
                self.assertLessEqual(z["unlimited"],z["perfect"])
                self.assertEqual(z["cost_two"],max(b-2*a for a,b in z["frontier"]))

    @unittest.skipUnless(P,"public aggregate and event pair")
    def test_events(self):
        self.assertEqual(h.report(P),R)


if __name__=="__main__":
    unittest.main()
