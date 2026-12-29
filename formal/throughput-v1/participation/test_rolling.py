"""Finite positive checks of rolling integer-cut extrema."""
from itertools import combinations_with_replacement,product
import unittest
from rolling import Point,Trace


def brute(points, end, w):
    rows=[]
    for s in range(end-w+1):
        a,b=points[s],points[s+w]
        rows.append((max(0,b.lower-a.upper),b.upper-a.lower,b.done-a.done,
                     all(t.upper>t.done for t in points[s:s+w]),
                     all(t.lower>t.done for t in points[s:s+w])))
    return (max(t[0] for t in rows),max(t[1] for t in rows),
            min(t[2] for t in rows),max(t[2] for t in rows),
            min((t[2] for t in rows if t[3]),default=None),
            min((t[2] for t in rows if t[4]),default=None))


def extract(e):
    return tuple(e[k] for k in ("arrival_max_lower","arrival_max_upper",
                 "delivery_min","delivery_max","busy_min_lower","busy_min_upper"))


class Rolling(unittest.TestCase):
    def test_exhaustive_integer_starts(self):
        samples=0
        end=7
        # Two serial, distinct arrivals of unequal size, including coincident
        # application observations. The receiver has one unit pending initially.
        for a,b,c,d in combinations_with_replacement(range(1,end+1),4):
            for first,last in combinations_with_replacement(range(1,end+1),2):
                if first<b or last<d:
                    continue
                ticks=[Point(t,1+2*(b<=t)+5*(d<=t),1+2*(a<=t)+5*(c<=t),
                             3*(first<=t)+5*(last<=t)) for t in range(end+1)]
                steps=[ticks[t] for t in sorted({0,a,b,c,d,first,last})]
                trace=Trace(steps,end)
                for w in range(1,end+1):
                    self.assertEqual(extract(trace.envelope(w)),brute(ticks,end,w))
                    samples+=1
        self.assertEqual(samples,12936)

    def test_every_possible_publication_in_small_brackets(self):
        checked=0
        end=5
        for a,b,c,d in combinations_with_replacement(range(1,end+1),4):
            trace=Trace([Point(t,1+2*(b<=t)+5*(d<=t),1+2*(a<=t)+5*(c<=t),
                               3*(b<=t)+5*(d<=t)) for t in sorted({0,a,b,c,d})],end)
            for width in range(1,end+1):
                envelope=trace.envelope(width)
                for u,v in product(range(a,b+1),range(c,d+1)):
                    checked+=1
                    actual=[1+2*(u<=t)+5*(v<=t) for t in range(end+1)]
                    delivered=[3*(b<=t)+5*(d<=t) for t in range(end+1)]
                    increments=[]
                    busy=[]
                    for s in range(end-width+1):
                        increments.append(actual[s+width]-actual[s])
                        if all(actual[t]>delivered[t] for t in range(s,s+width)):
                            busy.append(delivered[s+width]-delivered[s])
                    self.assertLessEqual(envelope["arrival_max_lower"],max(increments))
                    self.assertGreaterEqual(envelope["arrival_max_upper"],max(increments))
                    if busy:
                        self.assertLessEqual(envelope["busy_min_lower"],min(busy))
                    if envelope["has_certain_busy"]:
                        self.assertTrue(busy)
                        self.assertGreaterEqual(envelope["busy_min_upper"],min(busy))
        self.assertGreater(checked,500)

    def test_possible_and_certain_differ(self):
        trace=Trace([Point(0,0,1,0),Point(3,1,1,0),Point(5,1,1,1)],5)
        a=trace.envelope(3)
        self.assertIsNone(a["busy_min_upper"])
        self.assertEqual(a["busy_min_lower"],0)
        self.assertEqual(trace.gap(2),(0,1))

    def test_exact_positive_service(self):
        trace=Trace([Point(0,3,3,0),Point(4,3,3,3)],4)
        self.assertEqual(extract(trace.envelope(4)),(0,0,3,3,3,3))


if __name__=="__main__":
    unittest.main()
