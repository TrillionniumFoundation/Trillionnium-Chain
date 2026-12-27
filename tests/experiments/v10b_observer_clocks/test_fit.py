"""Check optimal sampled offsets, counts and the independent prefix projection."""
from itertools import product
import json
import unittest
import time_fit as f
from time_fit import HERE,c,S


class Fits(unittest.TestCase):
    def test_sweep(self):
        intervals=[(a,b)for a in range(-2,3)for b in range(a,3)]
        n=0
        for seq in product(intervals,repeat=3):
            values={k:max(max(0,a-k,k-b)for a,b in seq)for k in range(-5,6)}
            best=min(values.values())
            choices=[k for k,t in values.items()if t==best]
            r=f.fit(seq)
            self.assertEqual((r["slack"],r["offset_low"],r["offset_high"]),
                             (best,min(choices),max(choices)))
            n+=1
        self.assertEqual(n,3375)

    def test_model_bound(self):
        points=[["q",21,3,7,0],["q",22,13,16,13],["q",23,32,35,33]]
        result=f.model(points,20,1150)
        for k,r in result.items():
            value=r["offset_low"]
            for _,height,a,b,_ in points:
                target=10*(height-20)*S*int(k)
                self.assertLessEqual(10000*a+value-r["slack"],target)
                self.assertGreaterEqual(10000*b+value+r["slack"],target)
            self.assertGreater(r["slack"],0)


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=c.collect(HERE/"observations")
        cls.full=f.report(cls.rows)

    def test_complete(self):
        self.assertEqual(self.full,json.loads((HERE/"summary.json").read_bytes()))
        self.assertFalse(self.full["production"])
        self.assertFalse(self.full["unit_clock_installed"])
        self.assertEqual(len(self.rows),6)
        self.assertEqual(sum(r["samples"]for r in self.full["trials"]),2458)

    def test_active_marks(self):
        for r,row in zip(self.full["trials"],self.rows,strict=True):
            n=r["n"]
            t=row[4]["tail"]
            last=t["trace"][-1][0]
            m=t["clocks"]
            self.assertEqual(last,n+16*r["handoffs"])
            self.assertEqual(r["samples"],173*r["handoffs"]+6)
            self.assertEqual(r["calls"]["count"],84*r["handoffs"])
            for name in f.PHASES:
                observed=[(h,w)for k,h,a,b,w in m if k==name+"-before"]
                if name=="answer":
                    expected=[x[0]for x in t["trace"]for a in x[16]]
                else:
                    expected=list(range(n+1,last+1))
                self.assertEqual([h for h,w in observed],expected)
                missed=[h for h,w in observed if any(
                    10*(i-n)>120+w//S for i in range(1,h+1))]
                group=r["calls"]["groups"][name]
                self.assertEqual(len(missed),group["would_defer"])
                self.assertEqual(missed[0]if missed else None,group["first_height"])

    def test_envelopes(self):
        for r,row in zip(self.full["trials"],self.rows,strict=True):
            samples=row[4]["tail"]["clocks"]
            z=r["wall_fit"]
            lo=z["offset_low"]
            hi=z["offset_high"]
            self.assertTrue(all(w<=b+lo+z["slack"] and w>=a+hi-z["slack"]
                                for k,h,a,b,w in samples))
            if z["slack"]:
                small=z["slack"]-1
                self.assertGreater(max(w-b-small for k,h,a,b,w in samples),
                                   min(w-a+small for k,h,a,b,w in samples))


if __name__=="__main__":
    unittest.main()
