"""Independent cost and cut checks for the replicated-share scheduler."""
from itertools import combinations, product
from pathlib import Path
from random import Random
import runpy
import unittest

P = Path(__file__).resolve().parent
plan = runpy.run_path(str(P / "replica_deadline.py"))["plan"]
single = runpy.run_path(str(P / "grouped_delivery.py"))["schedule"]
NS = 10**9


def time_used(unit, fee, senders, pools, membership, orders):
    actors = [0]*len(senders)
    totals = [0]*len(pools)
    for row in orders:
        for _, j in row:
            actors[j] += 1
            totals[membership[j]] += 1
    def times(counts, specs, extra):
        for qty, (rate, delay) in zip(counts, specs):
            if qty:
                yield delay + ((unit*qty+extra)*NS+rate-1)//rate
    return max([0, *times(actors, senders, fee), *times(totals, pools, 0)])


def choices(row, n):
    masks, q = row
    for roles in combinations(range(len(masks)), q):
        senders = [[j for j in range(n) if masks[i] >> j & 1] for i in roles]
        for allocation in product(*senders):
            yield list(zip(roles, allocation))


class TestReplica(unittest.TestCase):
    def inspect(self, case, answer):
        unit, fee, lanes, pools, owner, stripes = case
        t, orders, proof = answer
        self.assertEqual(t, time_used(*case[:-1], orders))
        self.assertEqual(len(orders), len(stripes))
        for row, (masks, q) in zip(orders, stripes):
            self.assertEqual(len(row), q)
            self.assertEqual(len({i for i, _ in row}), q)
            for i, j in row:
                self.assertTrue((masks[i] >> j) & 1)
        self.assertEqual(proof["shares"], sum(q for _, q in stripes))
        if t == 0:
            self.assertIsNone(proof["prior_cut"])
            return
        cut = proof["prior_cut"]
        self.assertEqual(cut["at_ns"], t-1)
        side = set(cut["source_side"])
        self.assertTrue(0 in side and 1 not in side)
        def term(i, j, amount):
            return amount if i in side and j not in side else 0
        def quota(r, d, extra):
            # Independent inversion, via enumeration of positive integer quantities.
            limit = (t-1-d)*r
            return sum((unit*h+extra)*NS <= limit for h in range(1, proof["shares"]+1))
        n = len(lanes)
        cap = sum(term(2+j, 2+n+owner[j], quota(r,d,fee)) for j,(r,d) in enumerate(lanes))
        cap += sum(term(2+n+j, 1, quota(r,d,0)) for j,(r,d) in enumerate(pools))
        rows = [(tuple(m), q) for m, q in stripes if q]
        node = 2 + n + len(pools)
        for m, q in sorted(set(rows)):
            count = rows.count((m, q))
            cap += term(0, node, q*count)
            for k, mask in enumerate(m):
                u = node + k + 1
                cap += term(node, u, count)
                for j in range(n):
                    if (mask >> j) & 1:
                        cap += term(u, 2+j, count)
            node += 1 + len(m)
        self.assertTrue(all(0 <= key < node for key in side))
        self.assertEqual(cap, cut["capacity"])
        self.assertLess(cap, proof["shares"])

    def brute(self, case):
        pools = [list(choices(row,len(case[2]))) for row in case[-1]]
        optimum = min((time_used(*case[:-1], a) for a in product(*pools)), default=None)
        got = plan(*case)
        if optimum is None:
            self.assertIsNone(got)
        else:
            self.inspect(case, got)
            self.assertEqual(got[0], optimum)

    def test_all_two_by_two(self):
        rows = [(m, q) for m in product(range(4), repeat=2) for q in range(3)]
        for a, b in product(rows, repeat=2):
            self.brute((17,7,[(3*NS,11),(NS,0)],[(NS+7,1)],[0,0],[a,b]))

    def test_three_lanes(self):
        rng = Random(485)
        for _ in range(180):
            rates = [(rng.randrange(1,4*NS),rng.randrange(90)) for _ in range(5)]
            rows = [(tuple(rng.randrange(8) for _ in range(3)),rng.randrange(1,3)) for _ in range(2)]
            self.brute((101,9,rates[:3],rates[3:],[0,0,1],rows))

    def test_replicas_are_not_extra_roles(self):
        self.assertIsNone(plan(1,0,[(NS,0)]*2,[(NS,0)],[0,0],[([3,0],2)]))
        case = (16384,0,[(NS,0)]*3,[(NS,0),(NS,0)],[0,0,1],[([3,6],2)]*200)
        sol = plan(*case)
        self.inspect(case, sol)
        self.assertEqual(sol[0], 200*16384)
        self.assertEqual(sol[2]["groups"], 1)

    def test_pool_bottleneck(self):
        rows = [([1,2],2)]*10
        common = (1000,0,[(NS,0)]*2)
        shared = (*common,[(NS,0)],[0,0],rows)
        separate = (*common,[(NS,0)]*2,[0,1],rows)
        self.assertEqual(plan(*shared)[0], 20000)
        self.assertEqual(plan(*separate)[0], 10000)
        for case in [shared,separate]:
            self.inspect(case,plan(*case))

    def test_direct_roles(self):
        rates = [(NS,4),(700000003,1),(1250000007,11)]
        stripes = [(7,2)]*12 + [(3,1)]*8 + [(5,1),(0,0)]
        replicas = [([mask & (1 << j) for j in range(3)],q) for mask,q in stripes]
        case = (17,78,rates,rates,[0,1,2],replicas)
        result = plan(*case)
        self.inspect(case, result)
        self.assertEqual(result[0],single(17,78,rates,stripes)[0])

    def test_high_indices_and_integer_precision(self):
        t = 2**62
        case = (3,1,[(NS,t)]*64,[(NS,t)]*64,list(range(64)),[([1<<j for j in range(64)],64)])
        result = plan(*case)
        self.inspect(case,result)
        self.assertEqual(result[0], t+4)


if __name__ == "__main__":
    unittest.main()
