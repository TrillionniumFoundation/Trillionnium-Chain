from unittest import TestCase
from fractions import Fraction as F
from math import log
from audit_floor import A,Q,U,G,R,run,lower


class Floors(TestCase):
    def test_match(self):
        z=run()
        self.assertLess(23682*U,z["unrestricted"]["adaptive_floor"])
        self.assertLess(z["unrestricted"]["blind_floor"],23683*U)
        self.assertEqual(z["clean_cap"],133340)
        self.assertLess(508*U,z["rows"][0]["blind_floor"])
        self.assertLess(z["rows"][0]["blind_floor"],509*U)
        for r in z["rows"]:
            self.assertLess(r["adaptive_floor"],r["blind_floor"])
            for key,p in (("null",Q),("strong",A)):
                x,y=map(F,r[key])
                self.assertEqual((1-R)*x+R*y,p)
                self.assertEqual((1-R)*x+R*(1-y),F(r["eta"]))

    def test_float(self):
        def binary(p,q):
            return p*log(p/q)+(1-p)*log((1-p)/(1-q))
        for x in (None,F(1,20),F(1,250)):
            z=lower(x)
            a,b=map(float,map(F,z["strong"]))
            c,d=map(float,map(F,z["null"]))
            t=binary(.95,.001)
            self.assertAlmostEqual(z["adaptive_floor"]/U,t/max(binary(a,c),binary(b,d)),places=6)
            self.assertAlmostEqual(z["blind_floor"]/U,t/((1-R)*binary(a,c)+R*binary(b,d)),places=6)

    def test_boundary(self):
        for x in (G,F(),1-R):
            self.assertRaises(ValueError,lower,x)
