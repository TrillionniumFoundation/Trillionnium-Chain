from fractions import Fraction as F
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest

from retention import availability, frontier, observations, plans, read, verify, witness


class Retention(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["PUBLIC_RETENTION"])
        cls.costs,cls.groups = observations(cls.root)

    def test_versions(self):
        with TemporaryDirectory() as t:
            name = "offline1.json"
            f = Path(t)/name
            f.write_bytes((self.root/name).read_bytes()+b" ")
            with self.assertRaises(ValueError):
                read(Path(t),"offline1")

    def test_frontiers(self):
        self.assertEqual(verify(self.groups),3250)
        self.assertEqual(len(list(plans(self.groups))),25)
        self.assertEqual([row["bytes"] for row in frontier(self.groups,"mean")],
                         [0,3200,4727,9097,11055])
        self.assertEqual([row["bytes"] for row in frontier(self.groups,"minimum")],
                         [0,7570,11055])

    def test_all_masks(self):
        for p in (F(0),F(1,4),F(1,2),F(4,5),F(1)):
            law = [(p**sum(bits)*(1-p)**(3-sum(bits)),
                    frozenset(i for i,k in enumerate(bits) if k))
                   for bits in product((0,1),repeat=3)]
            for cost,requirements,_ in plans(self.groups):
                for peers in requirements:
                    self.assertEqual(sum(w for w,s in law if peers<=s),availability(peers,p,True))
                    self.assertEqual(sum(w for w,s in witness(p) if peers<=s),availability(peers,p,False))
                if all(not peers for peers in requirements):
                    self.assertGreaterEqual(cost,11055)
