"""Direct time-stepped floor checks for generations with leave and deadline ties."""
from itertools import combinations_with_replacement
from pathlib import Path
import sys
import unittest
import entry as e
import receipt as r
source=None


class Proof(unittest.TestCase):
    def test_sweep(self):
        cases=0
        for leave in range(1,6):
            for ts in combinations_with_replacement(range(leave),3):
                views=[(0,0)]+[(t,i)for i,t in enumerate(ts,1)]
                for m in combinations_with_replacement(range(-1,6),3):
                    schedules=[list(zip(m,w))for w in ((1,2,3),(1,3,4))]
                    for lower in range(leave):
                        for due in schedules:
                            valid=[]
                            for t in range(lower,leave):
                                if all(sum(u<=j for u in ts)>=max([0]+[v for u,v in due if u<=j])
                                       for j in range(t,leave)):
                                    valid.append(t)
                            first=e.first(lower,leave,views,due)
                            self.assertEqual(list(range(first,leave))if first is not None else [],valid)
                            cases+=1
        self.assertEqual(cases,2*84*(1+4*2+10*3+20*4+35*5))

    def test_leave_excludes_same_tick(self):
        v=[(0,1),(4,2)]
        self.assertEqual(e.first(1,6,v,[(2,2),(6,3)]),4)
        self.assertIsNone(e.first(1,7,v,[(2,2),(6,3)]))
        self.assertEqual(e.first(1,7,[(0,1),(4,2),(6,3)],[(4,2),(6,3)]),1)

    def test_reset(self):
        with self.assertRaises(ValueError):
            e.first(0,7,[(0,1),(3,0)],[(2,2)])


class Native(unittest.TestCase):
    def test_time_and_original(self):
        jobs=r.load()
        saved=r.read(r.D/"entries.json")
        current=e.run(jobs,source)
        if source:
            self.assertEqual(current,saved)
        for *_,record in saved["results"]:
            if record.get("gamma_exceeded"):
                continue
            tests=record["checks"]
            self.assertEqual(tests[0][0],None)
            self.assertEqual(tests[0][-1],[])
            self.assertTrue(all(x[-1]for x in tests[1:]))
            record["checks"]=[]
        self.assertEqual(e.run(jobs),saved)


if __name__=="__main__":
    if sys.argv[1:2]==["--source"]:
        source=Path(sys.argv[2])
        del sys.argv[1:3]
    unittest.main()
