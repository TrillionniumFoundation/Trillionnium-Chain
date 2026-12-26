from unittest import TestCase
from randomized_audit import (F,Q,A,FALSE,EARLY,VERSIONS,MISS,study,plan,panel,
                              support,factors,fast_row,update)


class Audit(TestCase):
    def test_law(self):
        for m in (4,8,16,32,64):
            for p in (Q,A,1-A,1-Q,F(1,2)):
                for bad0,bad1 in ((0,0),(1-p,p),(1-p,0),(0,p)):
                    d0,d1=F(bad0),F(bad1)
                    probs=(d0/m,1-p-d0+(1-1/F(m))*d1,
                           p-d1+(1-1/F(m))*d0,d1/m)
                    self.assertEqual(sum(probs),1)
                    self.assertEqual(sum(x*y for x,y in zip(probs,support(m),strict=True)),p)
                    bet=F(1,2*m)
                    for stop in (False,True):
                        fs=factors(m,bet,stop)
                        self.assertGreater(min(fs),0)
                        self.assertEqual(sum(x*y for x,y in zip(probs,fs,strict=True)),
                                         1+bet*(A-p if stop else p-Q))

    def test_limits(self):
        self.assertEqual(FALSE,F(1,1000))
        self.assertEqual(FALSE+EARLY+VERSIONS*MISS,F(1,20))
        z=study(64,F(1,250))
        self.assertTrue(z["overflow_certified"])
        self.assertEqual((z["cap"],z["expected_audits"],z["per_peer"]),(133340,15634,199249))
        self.assertFalse(study(64,F(1,20))["overflow_certified"])

    def test_state(self):
        n,h=199249,26668
        rows=[([0,0,n,0],[0,0])]*5
        self.assertEqual(panel(rows)["choices"],[1]*6)
        self.assertRaises(ValueError,panel,rows,extra=[[0,h]]*5)
        rows=[([0,n//8,n-n//8,0],[0,0])]*5
        self.assertEqual(panel(rows)["choices"],[0]*6)
        rows=[([350,0,n-350,0],[350,2760])]*5
        self.assertIsNone(panel(rows)["choices"])
        self.assertEqual(panel(rows,extra=[[0,h-3110]]*5)["choices"],[1]*6)
        self.assertRaises(ValueError,panel,rows,extra=[[0,h-1]]*5)
        self.assertRaises(ValueError,panel,rows[:4])
        cert=plan(1,F())
        self.assertEqual(update([-1,1],[0,0,n,0],[0,h],plan(64,F(1,250)),cert),(-1,1))

    def test_feasibility(self):
        fast_row((1,1,2,1),(1,2),6,3)
        for p,a in [((1,1,2,1),(0,3)),((0,1,3,1),(2,1)),((0,2,2,1),(1,1)),
                    ((0,1,2,1),(2,1)),((0,1,2,2),(2,2)),((False,2,2,1),(1,2))]:
            self.assertRaises(ValueError,fast_row,p,a,6,3)
