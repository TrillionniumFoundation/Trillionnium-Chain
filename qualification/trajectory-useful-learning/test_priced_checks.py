from unittest import TestCase
from fractions import Fraction as F
from priced_checks import (Capped,estimate,schedule,rate,profile,upper,FEES,RES,
                           PRICE,BLOCK,H,N,PILOT,M,PEERS,GRID,settings)


def first():
    x=Capped((BLOCK,N))
    x.advance([([0]*4,[14,114])]*5)
    x.advance([([0,922,7270,0],[14,114])]*5)
    return x


class TestPriced(TestCase):
    def test_power(self):
        for k in range(1,33):
            for v in [F(1,3),F(13,7),F(1)]:
                a=upper(v,k)
                self.assertTrue((a-1/F(RES))**16<=v**-k<a**16)
        for close in (False,True):
            old=settings()[0]["close_moment" if close else "miss_moment"]
            self.assertEqual(rate(12,close)[1],1-F(old)-F(3,2*10**9))

    def test_opposite_recursion(self):
        reach={n:q for n,q,*_ in profile()}
        for d in FEES:
            # Work backwards using the complete cost of each suffix.
            prices={N:F()}
            for n in reversed(GRID[:-1]):
                prices[n]=min(cost+reach[n]*(d+(j-n)*PEERS*(PRICE+F(1,M)))
                              for j,cost in prices.items())
            path=schedule(PRICE,d)
            got=estimate(path,PRICE,d)[3]
            self.assertEqual(got-estimate((BLOCK,N),PRICE,d)[3],
                             prices[BLOCK]-reach[BLOCK]*(d+(N-BLOCK)*PEERS*(PRICE+F(1,M))))
            self.assertLessEqual(got,estimate(GRID,PRICE,d)[3])

    def test_local_limit(self):
        x=first()
        self.assertEqual(x.order,("proxy",[N-BLOCK]*5))
        cap=H-PILOT-128
        a=cap//9
        n=N-BLOCK
        b=n//9
        ok=([0,b,n-b,0],[0,0])
        invalid=([0,a,cap-a,0],[a,cap-a-1])
        self.assertRaises(ValueError,x.advance,[invalid]+[ok]*4)
        self.assertEqual(x.rounds,2)
        x.advance([([0,a,cap-a,0],[a,cap-a])]+[ok]*4)
        while x.order:
            mode,row=x.order
            self.assertEqual(mode,"direct")
            self.assertEqual(row[0],0)
            x.advance([([0]*4,[s//9,s-s//9]) for s in row])
        self.assertLessEqual(x.result()["audits"],PEERS*H)
        self.assertEqual(sum(x.rows[0][4:]),H)

    def test_impossible(self):
        for path in ((),(N,),(BLOCK,BLOCK,N),(BLOCK,20000,N)):
            self.assertRaises(ValueError,Capped,path)
        self.assertRaises(ValueError,schedule,F(-1),1)
        self.assertRaises(ValueError,schedule,F(1),True)
        x=first()
        self.assertRaises(ValueError,x.advance,[([0,0,N-BLOCK,0],[0,H])]*5)

    def test_fair(self):
        x=Capped(schedule(PRICE,250))
        x.advance([([0]*4,[64,64])]*5)
        self.assertEqual(x.result()["audits"],640)
        self.assertEqual(x.result()["rounds"],1)
