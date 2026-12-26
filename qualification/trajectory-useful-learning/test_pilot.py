from unittest import TestCase
from fractions import Fraction as F
from decimal import Decimal,localcontext
from pilot import Session,exponential,BLOCK,N,H,PILOT,GRID,rejection,certify


def direct(hits,n=PILOT):
    return ([0]*4,[n-hits,hits])


class Pilot(TestCase):
    def test_first(self):
        x=Session()
        self.assertRaises(ValueError,x.result)
        self.assertRaises(ValueError,x.advance,[direct(64)]*4)
        self.assertRaises(ValueError,x.advance,[direct(64,127)]*5)
        self.assertEqual(x.rounds,0)
        x.advance([direct(64)]*5)
        self.assertEqual(x.result(),dict(mode="pilot",rounds=1,choices=[0]*6,proxy=0,audits=640))
        self.assertRaises(ValueError,x.advance,[direct(64)]*5)

    def test_disagreement(self):
        x=Session()
        x.advance([direct(114)]*5)
        self.assertEqual(x.order,("proxy",[BLOCK]*5))
        self.assertRaises(ValueError,x.advance,[([28,0,BLOCK-28,0],[0,0])]*5)
        x.advance([([48,0,BLOCK-48,0],[48,80])]+[([0,922,7270,0],[14,114])]*4)
        self.assertEqual(x.mode,"disagreement")
        self.assertEqual([s[0] for s in x.status],[0,-1,-1,-1,-1,-1])
        self.assertEqual(x.order,("direct",[768]*5))
        x.advance([direct(768,768)]*5)
        self.assertEqual(x.result()["choices"][0],1)
        self.assertEqual(x.result()["choices"][1:],[0]*5)

    def test_fallback(self):
        x=Session(True)
        while x.order:
            price,c=x.order
            self.assertEqual(price,"direct")
            x.advance([direct((n*887)//1000,n) for n in c])
        self.assertLessEqual(x.result()["audits"],H*5)
        y=Session()
        y.advance([direct(114)]*5)
        while y.order:
            p,c=y.order
            if p=="proxy":
                y.advance([([0,n//9,n-n//9,0],[n//9,n-n//9]) for n in c])
            else:
                y.advance([direct(887*n//1000,n) for n in c])
        self.assertLessEqual(y.result()["audits"],H*5)
        self.assertLessEqual(y.result()["proxy"],5*N)

    def test_tails(self):
        z=certify()
        self.assertEqual([z[k] for k in ("fair_proxies","fair_audits","strong_proxies","strong_audits")],
                         [1,641,605907,10141])
        self.assertEqual(len(GRID),25)
        self.assertEqual((rejection(BLOCK),rejection(N)),(28,45))
        with localcontext() as ctx:
            ctx.prec=50
            for j in range(500):
                r=exponential(-F(j,10))
                self.assertGreaterEqual(Decimal(r.numerator)/r.denominator,(-Decimal(j)/10).exp())
