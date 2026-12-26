"""Exhaustive integer cuts, inherited deadlines and nanosecond timeline boundaries."""
import itertools
from math import comb
from pathlib import Path
import sys
import unittest

import deadlines as d
import read_entry as r

source=None


class Cuts(unittest.TestCase):
    def test_exact(self):
        # Four events, ties and deadlines before arrival included.
        n=4
        count=0
        for times in itertools.combinations_with_replacement(range(6),n):
            for due in itertools.combinations_with_replacement(range(-1,6),n):
                for opened in range(times[0]+1):
                    q=d.first(opened,times,due)
                    expected=[]
                    for t in range(7):
                        # At t all past obligations have matured. At each later
                        # deadline the receiver has to be caught up again.
                        ready=(t>=opened and all(c<=t for c,u in zip(times,due) if u<t))
                        continuous=all(sum(x<=u for x in times)>=sum(v<=u for v in due)
                                       for u in set(due) if u>=t)
                        expected.append(ready and continuous)
                    self.assertEqual(expected,[t>=q for t in range(7)])
                    count+=1
        self.assertEqual(count,comb(10,5)*comb(10,4))

    def test_suffix(self):
        count=0
        for service in itertools.product(range(1,4),repeat=5):
            for opened,g,due in itertools.product(range(3),range(3),range(1,6)):
                answers=[]
                for cutoff in range(len(service)):
                    t=opened
                    for duration in service[cutoff:-1]:
                        t+=duration
                    if t<=due and max(6,t)+g+service[-1]<=6+due:
                        answers.append(cutoff)
                self.assertEqual(d.prefix_required(opened,service,6,g,due),min(answers,default=None))
                count+=1
        self.assertEqual(count,10935)

    def test_exact_tie(self):
        self.assertEqual(d.first(0,[1,5,7],[0,5,8]),1)
        self.assertEqual(d.first(0,[1,6,7],[0,5,8]),6)
        self.assertEqual(d.first(0,[3,3,4],[-1,-1,4]),3)
        self.assertEqual(d.first(2,[3,3,4],[3,3,4]),2)

    def test_trajectory(self):
        with self.assertRaises(ValueError):
            d.first(0,[3,1],[1,2])
        with self.assertRaises(ValueError):
            d.first(0,[1,3],[2,1])

    def test_reference(self):
        obs=r.timing.v.read(r.c.HERE/"observations")
        for i,b,n,x in obs:
            if n==128:
                for delta in d.WINDOW:
                    for original in (True,False):
                        score=d.summary(x,delta,original)
                        self.assertEqual(score["backlog_reached"]==127,score["by_original_entry"])
                        self.assertEqual(score["successor_late_ns"],0)


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=r.load(r.D/"observations")

    def test_reconstruct(self):
        self.assertEqual(d.summarize(self.rows),r.read(r.D/"summary.json"))

    def test_cross(self):
        c=r.read(r.D/"comparison.json")
        self.assertEqual(len(c["tests"]),192)
        for i in range(0,len(c["tests"]),3):
            a,z,x=c["tests"][i:i+3]
            self.assertEqual(a[:3],z[:3])
            self.assertEqual(a[:3],x[:3])
            self.assertTrue(a[5])
            self.assertFalse(z[5])
            self.assertEqual(a[4],z[4]+1)
            self.assertEqual(x[5],a[4]<=x[4])
            self.assertEqual(x[4],x[1])
        self.assertEqual(c["sources"],d.timing.cohort.SOURCES)
        self.assertFalse(c["native_qualification"])
        if source is not None:
            self.assertEqual(d.bridge(self.rows,source),c)


if __name__=="__main__":
    if sys.argv[1:2]==["--source"]:
        source=Path(sys.argv[2])
        del sys.argv[1:3]
    unittest.main()
