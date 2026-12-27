import itertools
import json
import os
from pathlib import Path
import unittest
import peer_cost as p

INPUT = os.getenv("PEER_EVIDENCE")
RESULT = json.loads(Path(__file__).with_name("peer_cost.json").read_bytes())


def brute(days):
    v = {}
    for choice in itertools.product(*days):
        prev = "local"
        value = cost = 0
        for j,d in zip(choice,days,strict=True):
            value += d[j]
            cost += int(j!="local" and j!=prev)
            prev = j
        v[cost] = max(v.get(cost,value),value)
    return v


class Peer(unittest.TestCase):
    def test_enumerate(self):
        for row in itertools.product((-1,0,1),repeat=6):
            days = [{"local":0,1:row[i],2:row[i+1]} for i in (0,2,4)]
            self.assertEqual(p.schedule(days),brute(days))
        self.assertEqual(p.schedule([]),{0:0})

    def test_budget(self):
        v = {0:0}
        for table in RESULT["folds"].values():
            v = p.extend(v,{int(k):n for k,n in table.items()})
        self.assertEqual(RESULT["frontier"][-1],[10,18])
        self.assertEqual(max(v.values()),18)
        self.assertEqual(max(y/x for x,y in v.items() if x),3)
        self.assertFalse(RESULT["eligible"])

    @unittest.skipUnless(INPUT,"upstream batch panel")
    def test_data(self):
        self.assertEqual(p.read(INPUT),RESULT)
        src = json.loads(Path(INPUT).read_bytes())
        for k,v in src["folds"].items():
            q = p.replay(v["trace"])[3]
            self.assertEqual(brute(q),{int(i):x for i,x in RESULT["folds"][k].items()})
        src["folds"]["airline/claude"]["trace"]["1"][2] = 2
        with self.assertRaises(ValueError):
            p.examine(src)


if __name__=="__main__":
    unittest.main()
