from itertools import product
from math import inf
from random import Random
from unittest import TestCase
from first_transfer import interval, ceiling


def run(target,values,cut,feedback):
    out = []
    p,j,s,q = [],[],[],[]
    last = 0
    active = False
    for i,step in enumerate(values):
        a,b,v,c = step[last]
        p.append(a)
        j.append(b)
        s.append(v)
        q.append(c)
        out.append(c if active else b if v>cut else a)
        active |= v>cut
        last = out[-1] if feedback else target[i]
    return out,(p,j,s,q)


class Transfer(TestCase):
    def test_sequential(self):
        r = Random(97)
        bank = []
        for n in range(1,6):
            for y in product(range(4),repeat=n):
                target = list(y)
                values = [[(r.randrange(2),r.randrange(2,4),r.randrange(3),r.randrange(4))
                           for _ in range(4)] for _ in target]
                hist = run(target,values,0,False)[1]
                x = interval(target,*hist,2)
                ok = {}
                for t in (-inf,0,1,2):
                    p = run(target,values,t,True)[0]
                    q = run(target,values,t,False)[0]
                    first = lambda z:next((i for i,a in enumerate(z) if a!=y[i]),n)
                    self.assertEqual(first(p),first(q))
                    self.assertEqual(p[:first(p)+1],q[:first(p)+1])
                    self.assertEqual(target==p,x.accepts(t))
                    ok[t] = target==p
                bank.append((x,ok))
        for _ in range(80):
            sample = list(r.sample(bank,120))+list(r.sample(bank[:20],16))
            for budget in (0,1,4,1000):
                base = sum(v[2] for x,v in sample if not x.novel)
                options = []
                for t in (-inf,0,1,2):
                    old = sum(v[t] for x,v in sample if not x.novel)
                    new = sum(v[t] for x,v in sample if x.novel)
                    if old>=base-budget:
                        options.append((new+old,new,t))
                d = ceiling([x for x,v in sample],budget)
                self.assertEqual((d["total"],d["mixed"]),max(options)[:2])
                self.assertEqual(d["maximum_mixed"],max(x[1] for x in options))
                t = -inf if d["cut"] is None else d["cut"]
                self.assertIn((d["total"],d["mixed"],t),options)

    def test_boundary(self):
        x = interval([0,2,0],[0,0,0],[2,2,2],[1,1,9],[0,0,0],2)
        self.assertEqual(x.reason,"order")
        z = interval([2,0],[1,1],[2,2],[0,9],[1,0],2)
        self.assertTrue(z.accepts(-inf))
        self.assertFalse(z.accepts(0))
        self.assertIsNone(ceiling([z],0)["cut"])
        for s in (True,inf,-inf,float("nan")):
            with self.assertRaises(ValueError):
                interval([2],[1],[2],[s],[1],2)
        with self.assertRaises(ValueError):
            interval([2],[2],[2],[1],[1],2)
        with self.assertRaises(ValueError):
            ceiling([x],-1)
