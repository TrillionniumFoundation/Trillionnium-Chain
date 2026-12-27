"""Use trits, explicit permutations and an independent scalar Bellman recurrence."""
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import combinations,permutations,product
import json
from pathlib import Path
import unittest

import order_value as m

PAIRS = tuple(combinations(range(4),2))
ASK = set(range(6))
REQUESTS = (*combinations(range(4),3),tuple(range(4)))


def worlds():
    for desc in product((-1,0,1),repeat=6):
        w = frozenset(p[::d] for p,d in zip(PAIRS,desc) if d)
        if all((x,z) in w for x,y in w for a,z in w if y==a):
            yield w


def sorted_ok(task,g):
    return any(all((b,a) not in g for a,b in combinations(order,2))
               for order in permutations(task))


@lru_cache(None)
def tasks(g):
    return sum(sorted_ok(q,g) for q in REQUESTS)


def roots():
    groups = defaultdict(list)
    for w in worlds():
        groups[frozenset(b[::-1] if b[::-1] in w else b for b in PAIRS)].append(w)
    return groups


def price(c):
    @lru_cache(None)
    def value(witness,known,states):
        result = tasks(witness)*len(states)
        if result==5*len(states):
            return result
        for k in ASK-known:
            a,b = PAIRS[k]
            left = tuple(w for w in states if (a,b) in w or (b,a) in w)
            right = tuple(w for w in states if (a,b) not in w and (b,a) not in w)
            candidate = -len(states)*c
            if left:
                candidate += value(witness,known|{k},left)
            if right:
                candidate += value(witness-{(a,b)},known|{k},right)
            result = max(result,candidate)
        return result
    return sum(value(g,frozenset(),tuple(s)) for g,s in roots().items())


class TestCost(unittest.TestCase):
    def setUp(self):
        self.r = json.loads(Path(__file__).with_name("order_value.json").read_text())

    def test_raw(self):
        self.assertEqual(self.r,m.report())
        self.assertEqual({sum(m.edge(*e) for e in w) for w in worlds()},set(m.orders()))
        self.assertFalse(self.r["settlement"] or self.r["eligible"])
        self.assertEqual(self.r["priority"]["frontier"],[[0,1095]])

    def test_optimal(self):
        r = self.r["trajectory"]
        self.assertEqual(len(roots()),40)
        worst = 0
        for history,group in roots().items():
            batch, = {tuple(r["min_total_policy"][str(sum(m.edge(*e) for e in w))]) for w in group}
            self.assertEqual(len(set(batch)),len(batch))
            self.assertEqual(tasks(frozenset.union(*group)),5)
            for w in group:
                final = history-{PAIRS[k] for k in batch if PAIRS[k] not in w}
                self.assertTrue(w<=final)
                self.assertEqual(tasks(final),5)
                count = min(len(q) for n in range(7) for q in combinations(PAIRS,n)
                            if sorted_ok(range(4),history-(set(q)-w)))
                self.assertEqual(count,len(batch))
                worst = max(worst,count)
        self.assertEqual(worst,r["minimum_worst"])

    def test_prices(self):
        r = self.r["trajectory"]
        self.assertEqual(r["cut_prices"],["3","2","3/2"])
        self.assertEqual(r["frontier"],[[0,1010],[8,1034],[34,1086],[40,1095]])
        for c in map(Fraction,("0","1","3/2","7/4","2","5/2","3","4")):
            self.assertEqual(price(c),max(g-c*q for q,g in r["frontier"]))


if __name__=="__main__":
    unittest.main()
