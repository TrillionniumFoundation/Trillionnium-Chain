import unittest
from itertools import product,combinations
from cohort_release import inspect,partition,summary


class Release(unittest.TestCase):
    def test_omissions(self):
        for n in range(4,11):
            for p in range(n):
                plan,ok = partition(n,1,p)
                self.assertTrue(ok)
                self.assertEqual(inspect(n,[p],plan)["isolated"],sorted(set(range(n))-{p}))
        s = summary()
        self.assertEqual(len(s["single"]),8)
        self.assertFalse(any(row["authorized"] for rows in s.values() for row in rows))

    def test_joint(self):
        rows = [[0,1],[0,2],[1,2]]
        for a,b in combinations(rows,2):
            self.assertTrue(inspect(3,[],[a,b,a])["ambiguous"])
        self.assertEqual(inspect(3,[],rows)["isolated"],[0,1,2])
        self.assertEqual(inspect(3,[0],[rows[0]])["isolated"],[1])

    def test_all_three(self):
        # All 128 schedules. Enumerate null displacements independently.
        keys = [list(g) for n in range(1,4) for g in combinations(range(3),n)]
        for mask in range(128):
            releases = [g for i,g in enumerate(keys) if mask>>i&1]
            for known in ([],[0],[1,2],[0,1,2]):
                possible = set()
                for v in product(range(-2,3),repeat=3):
                    if any(v[i] for i in known):
                        continue
                    if all(not sum(v[i] for i in g) for g in releases):
                        possible.update(i for i,x in enumerate(v) if x)
                actual = inspect(3,known,releases)
                self.assertEqual(actual["isolated"],sorted(set(range(3))-set(known)-possible))

    def test_bounds(self):
        for n,k,sets in [(True,[],[]),(0,[],[]),(2,[True],[]),(2,[],[[1,1]]),(2,[],[[]]),
                         (3,[-1],[]),(3,[],[[3]]),(3,[],[[.0]]),(3,[],"bad")]:
            self.assertRaises(ValueError,inspect,n,k,sets)
        self.assertFalse(inspect(1,[],[])["ambiguous"])
        self.assertFalse(inspect(2,[0,1],[[0,1]])["ambiguous"])
