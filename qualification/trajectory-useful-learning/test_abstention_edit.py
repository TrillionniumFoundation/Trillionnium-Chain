from itertools import product
import unittest
from abstention_edit import join, optimum, solve, summarize


def brute(traces, cap):
    def score(offset):
        def hit(y,x):
            v = [x[0]+offset,*x[1:]]
            return v.index(max(v)) == y
        all_hits = [[hit(y,x) for y,x in trace] for trace in traces]
        return sum(map(all,all_hits)), sum(map(sum,all_hits))
    return tuple(min(((t,score(t)[k]) for t in range(-cap,cap+1)),
                     key=lambda p:(-p[1],abs(p[0]),p[0])) for k in (0,1))


class Correction(unittest.TestCase):
    def test_exhaustive(self):
        points = list(product(range(3),list(product((-2,0,2),repeat=3))))
        for u,v in product(points,repeat=2):
            sample = [[u,v],[u],[v,u,u]]
            for k in (0,1,2,3):
                self.assertEqual(solve(summarize(sample,k)),brute(sample,k))

    def test_union(self):
        a = [[(1,[0,-2]), (1,[0,-2])]]
        b = [[(0,[0,2])],[(1,[1,4])]]
        s = [summarize(v,3) for v in (a,b)]
        self.assertEqual(summarize(a+b,3),join(reversed(s)))
        self.assertEqual(solve(join(s)),brute(a+b,3))

    def test_tie_and_endpoints(self):
        self.assertEqual(optimum({-2:1,-1:-1,2:1,3:-1},2),(-2,1))
        self.assertEqual(optimum({},2),(0,0))
        self.assertEqual(solve(summarize([[(0,[3,3,1]),(2,[0,4,4])]],1)),((0,0),(0,1)))

    def test_invalid(self):
        for samples in ([],[[]],[[(True,[1,1])]], [[(3,[0,1])]], [[(1,[0,.1])]],
                        [[(1,[1,1])],[(1,[1,1,1])]]):
            with self.assertRaises(ValueError):
                summarize(samples,2)
        for events in ({-3:1,0:-1},{0:1},{1:-1,2:1}):
            with self.assertRaises(ValueError):
                optimum(events,2)
        with self.assertRaises(ValueError):
            join([summarize([[(1,[1,1])]],i) for i in (1,2)])
