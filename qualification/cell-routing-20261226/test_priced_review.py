from fractions import Fraction as Q
from unittest import TestCase

import priced_review as pr
from priced_review_check import limit
from priced_review_replay import trace
from payout_check import get
from robust_feedback_check import POINTS


class TestReview(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = get("priced_review.json")
        cls.exact = cls.raw["rows"]["exact"]

    def shared(self,s):
        return [r["changes"]["12"] for r in self.raw["rows"][s]]

    def test_free_joint(self):
        rows = self.shared("exact")
        self.assertEqual(max(pr.labels(r[0],0)[0] for r in rows),7)
        self.assertEqual(max(pr.labels(r[1],0)[0] for r in rows),5)
        self.assertTrue(all(pr.labels(r[1],0)[0]==pr.labels(r[4],0)[0] for r in rows))

    def test_first_price_gap(self):
        rows = self.shared("bit")
        self.assertEqual(max(pr.required(r,Q(299,100),5) for r in rows),1)
        self.assertIn(None,[pr.required(r,3,5) for r in rows])

    def test_ceiling(self):
        for s in ["five","exact"]:
            rows = self.shared(s)
            self.assertEqual(max(pr.required(r,Q(399,100),5) for r in rows),1)
            self.assertIsNone(pr.required(rows[7],4,5))
            self.assertEqual(pr.labels(rows[7][4],4),[6,1,[1,2,4,8,48,64]])

    def test_full_supply(self):
        c = self.shared("exact")[15]
        self.assertEqual([pr.labels(c[1],p)[0] for p in (0,1,2,3,4,5,6,100)],
                         [3,3,4,4,5,5,7,7])
        self.assertEqual(pr.required(c,Q(3,2),3),1)
        self.assertIsNone(pr.required(c,2,3))

    def test_single_fee_exception(self):
        for d in (13,15):
            r = self.exact[d]["changes"]["1"]
            self.assertEqual(pr.required(r,Q(1,2),2),2)
            self.assertIsNone(pr.required(r,1,2))

    def test_high_price_equal(self):
        for s in pr.SIGNALS:
            for record in self.raw["rows"][s]:
                for limits in record["changes"].values():
                    self.assertEqual(pr.labels(limits[0],0),pr.labels(limits[-1],Q(100)))

    def test_exact_frontier(self):
        for f in [1,2]:
            rows = pr.table(f,7,"exact")
            for p in (3,4):
                ref = limit(f,7,POINTS["exact"],p)
                for r,v in zip(rows,ref,strict=True):
                    self.assertEqual([a>p for a,_ in r],v)

    def test_positive_trade(self):
        # Replaying a tree with a claimed higher limit must reject a tight action.
        rows = pr.table(1,7,"exact")
        for m,(a,node) in enumerate(rows[1],1):
            if 0<a<25:
                for t in pr.members(m):
                    _,smallest,_ = trace(node,7,t,1,POINTS["exact"],1,a)
                    if smallest==a:
                        with self.assertRaises((ValueError,AssertionError,RuntimeError)):
                            trace(node,7,t,1,POINTS["exact"],1,a+1)
                        return
        self.fail("missing tight example")

    def test_mask_saturation(self):
        for row in self.exact:
            for matrix in row["ceiling"].values():
                self.assertEqual(len(matrix),5)
                self.assertEqual(len(matrix[0]),127)
                self.assertTrue(set(matrix[0])<={"A","Z"})

    def test_scope(self):
        self.assertFalse(self.raw["external"])
        self.assertFalse(self.raw["settlement"])
