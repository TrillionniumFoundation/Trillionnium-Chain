import unittest
from pathlib import Path
from paired_control import (F,A,Q,C,D,CUT,SCALE,K,OWNERS,ALPHA,FALSE,EARLY,POWER,
                            T,RHO,MISS,VALUES,root,factors,inverse,law,ticks,logs,
                            Panel,build,run,json)


class Contrasts(unittest.TestCase):
    def test_log(self):
        self.assertGreaterEqual(CUT,SCALE*logs(F(T))[1])
        for x in (F(1,7),F(3,4),F(99,100),F(1),F(2),F(11,7),F(T)):
            self.assertTrue(0<=logs(x)[0]*SCALE-ticks(x)<=2)
            self.assertGreaterEqual(root(x)**4*x**3,1)
        self.assertEqual(1-FALSE-EARLY-K*MISS,POWER)
        self.assertEqual(FALSE,ALPHA)

    def test_worst(self):
        e=F(1,2000)
        for c in (C,1-C,F(1,2)):
            for step in range(-3,4):
                z=D*step/3
                for off in (-e,0,e):
                    for p in (A,A+D):
                        a=p+z
                        b=c+z+off
                        for h in (min(a,b),a*b,max(F(),a+b-1)):
                            points=(b-h,1-a-b+2*h,a-h)
                            self.assertTrue(min(points)>=0 and sum(points)==1)
                            bet=F(3,100)
                            m=sum(w*root(x) for w,x in zip(points,factors(c,e,bet)))
                            self.assertLessEqual(m,inverse(c,e,bet))
                            self.assertLessEqual(sum(w*(1+F(1,2)*(A-e-c-v))
                                                     for w,v in zip(points,VALUES)),1)
                    m=sum(w*x for w,x in zip(law(Q+z,c+z+off),factors(c,e,F(3,100))))
                    self.assertLessEqual(m,1)

    def test_checkpoints(self):
        config=build()
        n=config["per_member"]
        p=Panel(config)
        self.assertRaises(ValueError,p.result)
        self.assertRaises(ValueError,p.update,[[0,0,3]]*(OWNERS-1))
        self.assertFalse(p.update([[0,1,0]]*OWNERS))
        self.assertRaises(ValueError,p.update,[[0,1,0]]*OWNERS)
        self.assertRaises(ValueError,p.update,[[0,0,2]]*OWNERS)
        self.assertEqual(p.stamp,1)
        self.assertTrue(p.update([[0,n,0]]*OWNERS))
        self.assertEqual(p.result(),[1]*K)
        self.assertRaises(ValueError,p.update,[[0,n,0]]*OWNERS)
        other=Panel(config)
        self.assertTrue(other.update([[n,0,0]]*OWNERS))
        self.assertEqual(other.result(),[-1]*K)

    def test_budget(self):
        result=json.loads(Path(__file__).with_name("paired_control.json").read_bytes())
        self.assertEqual(run(),result)
        self.assertEqual(result["configs"][11]["pairs"],229035)
        self.assertEqual(result["fair"][11]["expected_pairs_ceiling"],301)
        self.assertRaises(ValueError,build,C,(A-Q)/2)
