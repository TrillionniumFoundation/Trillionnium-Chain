"""Read the actual delivery schedules and cross-check demand against a byte oracle."""
from itertools import product
import json
import unittest
from reservation import Request,earliest,feasibility,rate
from slots import run
import windows as w
from windows import HERE,S


class Reservation(unittest.TestCase):
    def test_integer_flow(self):
        self.assertEqual(run(),dict(total=4560,impossible=1860,finite=2700,
          uninterrupted_edf_misses_at_minimum=70,answers=13680))

    def test_zero_and_ties(self):
        self.assertIsNone(rate([Request(10,0,1)],10,0)["bps"])
        self.assertIsNone(rate([Request(8,0,1)],10,2)["bps"])
        jobs=[Request(0,0,1),Request(0,0,2)]
        self.assertEqual(rate(jobs,S,0)["bps"],24)
        self.assertEqual(earliest(jobs,S,0,24)["misses"],[])
        self.assertEqual(earliest(jobs,S,0,23)["misses"],[1])
        for a,b,n in ((1.5,2,1),(-1,1,1),(0,1,0)):
            with self.assertRaises(ValueError):
                Request(a,b,n)

    def test_busy_interval(self):
        # At tick one the second demand is the first available. One byte
        # of its service can fit before a tighter, delayed job shows up.
        js=[Request(1,1,3),Request(2,0,2)]
        r=feasibility(js,4,0)
        self.assertEqual(r["bps"],10**10)
        self.assertTrue(r["uninterrupted"]["misses"])
        self.assertFalse(r["ideal"]["misses"])
        self.assertEqual(r["jobs"],[0,1])

    def test_single_demand(self):
        for size,wanted,available in product((1,2,303),(0,1,S),(0,S,2*S)):
            r=rate([Request(available,wanted,size)],2*S,S//10)
            window=wanted+2*S-S//10-max(available,wanted)
            self.assertEqual(r["bps"],None if window<=0 else (8*size*S+window-1)//window)


class Readback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=w.c.collect(w.c.HERE/"observations")
        cls.result=w.report(cls.rows)

    def test_archive(self):
        self.assertEqual(self.result,json.loads((HERE/"report.json").read_bytes()))
        self.assertEqual(len(self.result["links"]),8)
        self.assertFalse(self.result["production"])
        self.assertEqual(self.result["qualification"],"HOLD_NO_GO")

    def test_demand(self):
        for row,rec in zip(self.rows[2:],self.result["links"],strict=True):
            tape=row[4]["tail"]["requests"]
            self.assertEqual(len(tape),100)
            self.assertEqual(sum(r[6][5]for r in tape),rec["bytes"])
            for index,name in ((2,"at_receipt"),(5,"after_read")):
                for r in rec[name]:
                    d=r["allowance"]-r["one_way"]
                    a,b=r["window"]
                    if r["bps"]is None:
                        self.assertTrue(any(max(v[index],v[0])>=v[0]+d for v in tape))
                        continue
                    expect=[i for i,v in enumerate(tape)if a<=max(v[index],v[0]) and v[0]+d<=b]
                    self.assertEqual(expect,r["jobs"])
                    demand=8*S*sum(tape[i][6][5]for i in expect)
                    self.assertTrue((r["bps"]-1)*(b-a)<demand<=r["bps"]*(b-a))
                    for speed in (8,16,32):
                        self.assertEqual(r[str(speed)][0]==0,speed*10**6>=r["bps"])


if __name__=="__main__":
    unittest.main()
