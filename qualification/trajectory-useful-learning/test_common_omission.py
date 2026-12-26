from itertools import combinations, product
from random import Random
import unittest
from common_omission import bound, certify, det, polar


class Common(unittest.TestCase):
    def test_identity(self):
        for v,w in product(product((-1,0,1),repeat=4),repeat=2):
            self.assertEqual(det(tuple(x+y for x,y in zip(v,w))),
                             det(v)+det(w)+polar(v,w))

    def test_exhaustive(self):
        rng=Random(523)
        for n in range(3,12):
            for _ in range(7):
                rows=[tuple(rng.randrange(-20,21) for j in range(4)) for i in range(n)]
                worst=None
                for k in range(n):
                    for keep in combinations(rows,n-k):
                        val=det(tuple(map(sum,zip(*keep))))
                        worst=val if worst is None else min(val,worst)
                    evidence=bound(rows,k)
                    self.assertLessEqual(evidence['floor'],worst)
                    self.assertGreaterEqual(evidence['trial_determinant'],worst)

    def test_one_omission(self):
        # On the ordinary rows, all controls lose to edit at (1,1,1).
        clean=[[3,3,3],[5,4,4],[6,6,6],[7,7,7],[0,9,9]]
        extra=[[12,30,30],[13,0,0],[6,0,0],[7,7,7],[0,9,9]]
        doc=dict(columns=["false_call","miss","imperfect_dialogues"],
                 methods=["edit","ridge","words","always","never"],
                 counts=[clean,extra,clean,clean])
        x=certify(doc,3)
        self.assertEqual(x['first_supported'],1)
        z=x['steps'][-1]['witness']
        self.assertEqual(z["removed"],[1])
        for i,r in enumerate(clean[1:]):
            self.assertEqual(3*sum((v-u)*p for v,u,p in zip(r,clean[0],z['prices'])),
                             z['advantage'][i])
        doc["counts"]=[clean]*4
        self.assertEqual(certify(doc,3)["first_supported"],0)
        doc['counts'][0][0][0]=False
        with self.assertRaises(ValueError):
            certify(doc,1)

    def test_tie_is_unresolved(self):
        doc=dict(columns=["false_call","miss","imperfect_dialogues"],
                 methods=["edit","ridge","words","always","never"],
                 counts=[[[2,1,4]]*5]*6)
        r=certify(doc,5)
        self.assertIsNone(r["first_supported"])
        self.assertFalse(r["steps"][0]["exclude"])
        self.assertNotIn("witness",r["steps"][0])
