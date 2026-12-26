from itertools import permutations
from unittest import TestCase
from random import Random
from coalition_cost import account,transform,paths


class Accounting(TestCase):
    def test_basis(self):
        for n in range(1,7):
            for s in range(1,2**n):
                v=[int(i&s==s) for i in range(2**n)]
                r=account(v)
                self.assertEqual(r["excess"],s.bit_count()-1)
                self.assertEqual(r["minimum_external"],r["excess"])
                self.assertEqual(transform(transform(v),1),v)
                self.assertEqual(account([-x for x in v])["minimum_external"],1)

    def test_cancellation(self):
        v=transform([0,0,0,2,0,0,0,-1],1)
        self.assertEqual(account(v)["excess"],0)
        self.assertNotEqual(account(v)["orders"][1:], [0,0])
        self.assertEqual(account([1,0,0,1])["minimum_external"],2)

    def test_all_orders(self):
        rng=Random(31045)
        for _ in range(25):
            a=[[rng.randint(0,9) for _ in range(32)] for _ in range(3)]
            best=100
            reachable={0}
            rising={0}
            for perm in permutations(range(5)):
                s=cost=0
                ok=True
                for i in perm:
                    t=s|1<<i
                    ok=ok and all(v[t]>=v[s] for v in a)
                    cost=max(cost,max(v[0]-v[t] for v in a))
                    if not cost:
                        reachable.add(t)
                    if ok:
                        rising.add(t)
                    s=t
                best=min(best,cost)
            r=paths(a)
            self.assertEqual(r["minimum_loss"],best)
            self.assertEqual(r["no_prefix_loss"]["count"],len(reachable))
            self.assertEqual(r["monotone"]["count"],len(rising))

    def test_failure(self):
        for v in ([],[1],[1,2,3],[True,3],[0,1.5]):
            with self.assertRaises(ValueError):
                account(v)
        for v in ([],[[0,0],[0]*4]):
            with self.assertRaises(ValueError):
                paths(v)
