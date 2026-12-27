"""Cross-check ideal eligibility and the clock arguments seen on the real host."""
from itertools import product
import json
import unittest
import release_rate as m
from release_rate import HERE,S,c


class Calendar(unittest.TestCase):
    def test_horizon(self):
        for p,a,b in product([1,1000,1150,4000,8400,8500,9000,9950,10000,12000],
                             (0,1,7,30,120),(0,1,6)):
            tick=p*10**6
            count=m.horizon(tick,a*S,b*S)
            for j in (1,2,15,16,79,80,*(()if count is None else(count,count+1))):
                plan=10*S+(j-1)*tick
                ideal=m.ideal(j,tick,a*S,b*S)
                earliest=ideal["earliest"]
                self.assertEqual(ideal["due"],plan)
                self.assertEqual(plan+ideal["debt"],earliest)
                self.assertTrue(earliest>=plan and earliest//S+a>=10*j)
                self.assertTrue(earliest-1<plan or (earliest-1)//S+a<10*j)
                self.assertEqual(earliest>plan+b*S,count is not None and j>count)

    def test_boundaries(self):
        self.assertEqual(m.horizon(1150*10**6),15)
        self.assertEqual(m.horizon(8400*10**6),79)
        self.assertEqual(m.horizon(1000*10**6),15)
        self.assertIsNone(m.horizon(10*S))
        self.assertEqual(m.ideal(80,1150*10**6)["debt"],579150000000)


class Service(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=c.collect(HERE/"observations")
        cls.data=m.report(cls.rows)

    def test_records(self):
        self.assertEqual(len(self.rows),4)
        self.assertEqual(self.data,json.loads((HERE/"summary.json").read_bytes()))
        self.assertFalse(self.data["production"])
        self.assertEqual([r["period_ms"] for r in self.data["trials"]],[1150,1150,8400,10000])
        self.assertEqual(sum(r["call_argument_checks"]for r in self.data["trials"]),1024)

    def test_wall(self):
        for r,(_,k,ms,bill,x,_) in zip(self.data["trials"],self.rows,strict=True):
            n=r["n"]
            t=x["tail"]
            begin=t["clocks"][0]
            self.assertEqual(begin[-1],0)
            attempts=[h for label,h,a,b,w in t["clocks"]if label=="release-test"]
            self.assertEqual(len(attempts),r["retries"]+r["blocks"])
            self.assertEqual(sum(attempts.count(h)>1 for h in set(attempts)),r["delayed"])
            total=0
            for key,h,a,b,w in t["clocks"]:
                if key in ("source-admit-before","source-activate-before",
                           "reader-admit-before","reader-activate-before"):
                    total+=1
                    self.assertTrue(all(w//S+120>=10*(i-n)for i in range(1,h+1)))
            self.assertEqual(total,r["call_argument_checks"])
            self.assertEqual(t["trace"][-1][15],r["confirmed"])
            self.assertEqual(r["confirmed"],160*r["blocks"])

    def test_latency(self):
        for r,row in zip(self.data["trials"],self.rows,strict=True):
            t=row[4]["tail"]
            scheduled=[a[14]-10*S-j*r["period_ms"]*1000000 for j,a in enumerate(t["trace"])]
            self.assertEqual(sum(v>6*S for v in scheduled),r["phases"]["planned"]["misses"])
            self.assertEqual(sum(scheduled),sum(r["phases"][k]["total"]
                             for k in ("before","test_to_start","post_release")))
            self.assertEqual(max(scheduled),r["phases"]["planned"]["peak"])


if __name__=="__main__":
    unittest.main()
