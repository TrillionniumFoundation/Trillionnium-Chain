"""Independently replay all rational cut points on small two-stage schedules."""
from fractions import Fraction
from itertools import product
import json
import unittest
import receiver as h
from receiver import HERE,S,c


class Intervals(unittest.TestCase):
    def test_exact(self):
        # Only the last suffix can be reduced. Response transfers are earlier.
        grid=sorted({Fraction(a,b)for b in range(1,5)for a in range(b+1)})
        count=0
        for first,second,shrink,lag,period,budget,reverse in product(
                (1,4,7),(2,5,8),(0,1,2),(1,3),(1,4),(1,3),(False,True)):
            ready=[S,(1+period)*S]
            starts=[ready[0],max(ready[1],ready[0]+first*S)]
            seg=[dict(h=i+1,due=r,base=t,ready=r,work=w*S,finish=t+w*S,change=min(shrink,w-1)*S)
                 for i,(r,t,w)in enumerate(zip(ready,starts,(first,second)))]
            tape=[]
            for i in ([1,0]if reverse else[0,1]):
                r=seg[i]
                tape.append([r["ready"]+lag*S,lag,r["base"]+S,None,0,S,[i,i+1]])
            save=[r["change"]for r in seg]
            limits,note=h.constraints(seg,tape,budget*S)
            answer=h.minimum(seg,save,limits)[0]if limits else None
            expected=None
            for rate in grid:
                # The only candidate denominators are positive sums of
                # integer removable seconds over an interval, at most four.
                x=1+first-rate*min(shrink,first-1)
                y=max(x,1+period)+second-rate*min(shrink,second-1)
                sent=[2,max(x,1+period)+1]
                earliest=0
                ok=x<=7 and y<=7+period
                for request in tape:
                    i=request[-1][0]
                    target=1+period*i+lag
                    earliest=max(target,sent[i],earliest)+1
                    ok=ok and earliest<=target+budget
                if ok:
                    expected=rate
                    break
            self.assertEqual(answer,expected)
            count+=1
        self.assertEqual(count,432)


class Measurements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=c.collect(c.HERE/"observations")
        cls.full=h.report(cls.rows)

    def test_report(self):
        self.assertEqual(self.full,json.loads((HERE/"report.json").read_bytes()))
        self.assertTrue(self.full["conditional"])
        self.assertFalse(self.full["production"])
        self.assertEqual(len(self.rows),8)

    def test_busy_suffix(self):
        for row,ans in zip(self.rows,self.full["trials"],strict=True):
            x=row[4]
            t=x["tail"]
            seg=h.split(x)
            expected=0
            for z,r in zip(seg,t["trace"],strict=True):
                expected=max(expected,r[8])+z["work"]
                self.assertEqual(expected,r[14])
                self.assertEqual(z["parts"]["queue"],z["base"]-r[8])
            over=ans["full"]
            self.assertEqual(over["changes"],sum(a["released"]-a["times"][0]for a in t["switches"]))
            self.assertEqual(over["wall"],sum(r["finish"]-r["base"]for r in seg))

    def test_order_and_deadlines(self):
        for (_,_,_,_,x,_),ans in zip(self.rows,self.full["trials"],strict=True):
            seg=h.split(x)
            tape=x["tail"]["requests"]
            for item in ans["sensitivity"]:
                cuts=h.reductions(seg,item["field"])
                for rate in (Fraction(0),Fraction(1,3),Fraction(2,3),Fraction(1)):
                    finals,delays=h.replay(seg,cuts,tape,rate)
                    blocks=all(z-a["due"]<=6*S for z,a in zip(finals,seg,strict=True))
                    for bound in item["limits"]:
                        v=bound["fraction"]
                        b=bound["budget"]
                        self.assertEqual(v is not None and Fraction(*v)<=rate,
                                         blocks and (b is None or max(delays)<=b))


if __name__=="__main__":
    unittest.main()
