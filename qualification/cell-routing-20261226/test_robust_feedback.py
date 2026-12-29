from copy import deepcopy
from unittest import TestCase

from payout_check import get
from robust_feedback import replies,table
from robust_feedback_check import verify
from robust_feedback_replay import request,replay


class Robust(TestCase):
    def test_changed_unused_report(self):
        self.assertEqual(sorted(replies(3,4,[5,2,0],"changed",0)),[(0,1,6),(1,2,1),(2,0,3)])
        self.assertEqual(sorted(replies(3,4,[5,2,0],"changed",1)),[(0,1,4),(1,2,0)])

    def test_known_erasure(self):
        self.assertEqual(sorted(replies(3,4,[5,2],"erased",0)),[(-1,0,3),(0,1,4),(1,2,0)])
        self.assertEqual(sorted(replies(0,7,[5,2],"erased",0)),[(0,0,5),(1,0,2)])

    def test_two_tasks_redundancy(self):
        self.assertEqual(table(1,15,"none","reliable")[68][0],5)
        self.assertEqual(table(1,15,"five","changed")[68][0],1)
        cost,tree = table(1,15,"exact","changed")[68]
        self.assertEqual(cost,0)
        for t in (2,6):
            row,b = replay(tree,15,t,1,"changed",list(range(1,24)),cost)
            self.assertEqual(b,0)
            self.assertEqual(row["clean"],1)
            self.assertEqual(row["fault"],23*(4 if t==2 else 3))

    def test_budgets(self):
        r = get("robust_feedback.json")["rows"]
        for d in (13,15):
            labels = r["exact"]["changed"][d]["1"]["labels"]
            self.assertEqual([x[0] for x in labels[1:]],[3,2,2,2])
        self.assertEqual([x[0] for x in r["exact"]["changed"][15]["12"]["labels"]],[7,3,3,3,3])
        y = r["bit"]["changed"][14]["12"]["labels"]
        self.assertEqual([v[:2] for v in y[1:3]],[[4,4],[4,8]])

    def test_bad_branch_and_overuse(self):
        _,tree = table(1,15,"exact","changed")[68]
        for seq in ([False],[24],[-1]):
            with self.assertRaises(ValueError):
                request(tree,15,seq)
        with self.assertRaises(ValueError):
            request(tree,0,[])
        copied = deepcopy(tree)
        copied["verify"] = 1
        with self.assertRaises(ValueError):
            replay(copied,15,2,1,"changed",list(range(1,24)),0)

    def test_tampered(self):
        r = get("robust_feedback.json")
        r["rows"]["none"]["reliable"][0]["12"]["cost"] = "0"
        with self.assertRaises(ValueError):
            verify(r)
