from itertools import product
from pathlib import Path
import unittest
from persistent_sources import (F,ALPHA,A,Q,D,trial,oracle,witness,design,decide,run,json)


class Persistent(unittest.TestCase):
    def test_saddle(self):
        # All ordered combinations of five common latent rates, up to four sources.
        grid=[A-D+i*(Q+2*D-A)/4 for i in range(5)]
        for m in range(1,5):
            for alpha in (ALPHA,F(1,10)):
                value,k=oracle(m,alpha)
                best=F()
                for x in product(grid,repeat=m):
                    null,alt,miss=witness(x,alpha)
                    self.assertEqual(alt*(1-trial(x,alpha)),miss)
                    self.assertLessEqual(null*trial(x,alpha),alpha)
                    best=max(best,miss)
                self.assertEqual(value,1-best)
                self.assertEqual(value,1-witness([Q+D]*k+[A-D]*(m-k),alpha)[2])

    def test_mixture(self):
        for y in (A-D,Q+D):
            null,alt,_=witness([y])
            self.assertEqual(null*y+(1-null)*(Q-D),Q)
            self.assertEqual(alt*y+(1-alt)*(A+D),A)
        self.assertLess(oracle(4)[0],F(19,20))
        self.assertGreater(oracle(5)[0],F(19,20))
        self.assertEqual(oracle(12)[0],1)
        self.assertRaises(ValueError,oracle,True)
        self.assertRaises(ValueError,trial,[0.99])

    def test_withdrawal(self):
        c=design(5)
        b=c["per_owner_group"]
        n=c["kept_cut"]
        for x in (n-1,n,n+1):
            line=[x//14+int(j<x%14) for j in range(14)]
            neutral=[[b//2]*14 for j in range(4)]
            self.assertEqual(decide([line]+neutral,c),int(x>=n))
            self.assertEqual(decide([[b-y for y in line]]+neutral,c),-int(x>=n))
            self.assertEqual(decide([line,[b-y for y in line]]+neutral[1:],c),0)
        self.assertEqual(decide([[b]*15]*5,c),1)
        self.assertRaises(ValueError,decide,[[b]*13]*5,c)
        self.assertRaises(ValueError,decide,[[b+1]*14]*5,c)

    def test_certificate(self):
        expected=json.loads(Path(__file__).with_name("persistent_sources.json").read_bytes())
        self.assertEqual(run(),expected)
        for c in expected["sufficient"]:
            self.assertLessEqual(F(c["false_upper"]),ALPHA)
            self.assertGreaterEqual(F(c["power_lower"]),F(19,20))
            self.assertEqual(c["observations"],15*c["per_owner_group"]*c["groups"])
