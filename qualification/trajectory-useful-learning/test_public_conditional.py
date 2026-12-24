"""Small exact examples and binding checks. No raw simulation archives required."""
from fractions import Fraction as F
from itertools import permutations,product
import json
from math import comb,factorial
import unittest

from public_budget_tail import hits
import public_conditional as c
import public_conditional_run as audit
from public_conditional_run import oracle,source


def average(rows):
    return tuple(sum(column)/len(rows) for column in zip(*rows,strict=True))


class Conditioning(unittest.TestCase):
    def test_shuffles_count_edges(self):
        for m in range(1,6):
            counter = [[0]*(m+1) for _ in range(m)]
            for word in product((0,1),repeat=2*m):
                if sum(word) != m:
                    continue
                a = b = 0
                for side in word:
                    if not side:
                        counter[a][b] += 1
                        a += 1
                    else:
                        b += 1
            self.assertEqual(tuple(map(tuple,counter)),c.weights(m))

    def test_all_binary_conditional_values(self):
        orders = list(permutations(range(4)))
        paths = c.projections(2,orders)
        for x,y in product(product((0,1),repeat=4),repeat=2):
            reference = oracle.minimum(x,y)
            result = c.estimates(2,paths,(x,y))
            self.assertTrue(all(v==reference for v in result.values()))
            by_local = {}
            for path in paths:
                k = tuple(map(tuple,path[1]))
                by_local.setdefault(k,[]).append(path)
            for subset in by_local.values():
                # Recalculate every interleaving of the first path's local orders.
                known = c.estimates(2,subset,(x,y))["plain"]
                one = c.estimates(2,subset[:1],(x,y))
                self.assertEqual(known,one["interleaved"])
                self.assertEqual(known,one["crossed"])

    def test_independent_two_path_means_and_risk(self):
        order = list(permutations(range(4)))
        x,y = [0,1,0,0],[0,1,0,0]
        truth = oracle.minimum(x,y)
        outcomes = [c.estimates(2,c.projections(2,p),(x,y)) for p in product(order,repeat=2)]
        risk = []
        for method in c.METHODS:
            rows = [v[method] for v in outcomes]
            self.assertEqual(average(rows),truth)
            risk.append(sum((a-b)**2 for row in rows for a,b in zip(row,truth,strict=True)))
        self.assertGreater(risk[0],risk[1])
        self.assertGreater(risk[1],risk[2])
        self.assertTrue(any(sum((a-b)**2 for a,b in zip(v["crossed"],truth,strict=True))
                         > sum((a-b)**2 for a,b in zip(v["plain"],truth,strict=True)) for v in outcomes))

    def test_correlated_pairing_is_not_uniform(self):
        x,y = [0,1,0,0],[0,1,0,0]
        tied = [(0,1,2,3),(1,0,3,2)]
        results = [c.estimates(2,c.projections(2,p),(x,y))["crossed"] for p in product(tied,repeat=2)]
        self.assertEqual(average(results)[0],F(1,8))
        self.assertEqual(oracle.minimum(x,y)[0],F(1,12))

    def test_no_improvement_for_one_active_domain(self):
        x,y = [0,2,1,3],[4,4,5,4]
        values = c.estimates(2,c.projections(2,[(0,1,2,3),(3,0,1,2)]),(x,y))
        self.assertEqual(len(set(values.values())),1)
        self.assertEqual(values["crossed"][2:],(0,0))

    def test_budget_and_order_profile(self):
        self.assertEqual(list(c.orders(12,0)),list(source.sampler.orders(24,0)))
        long,short,lengths = source.plan()
        self.assertEqual((len(long),len(short),len(set(long)&set(short))),(1847,128,45))
        self.assertEqual(lengths[4:6],[113,132])
        self.assertGreater(sum(F(10**i,factorial(i)) for i in range(36)),40*c.K)
        for wrong in ([],[(0,1,1,2)],[(0,1,3,True)]):
            with self.assertRaises(ValueError):
                c.projections(2,wrong)


class Sparse(unittest.TestCase):
    def test_bounds_all_binary_cases(self):
        for x,y in product(product((0,1),repeat=4),repeat=2):
            active = [(i,j) for i in range(4) for j in range(4) if x[i]>y[j]]
            p = hits(4,{i+(j<<2) for i,j in active})
            goal = [a-b for a,b in zip(oracle.minimum(x,y),oracle.local(x)+(0,0),strict=True)]
            for support in (set(),set(active[::2]),set(active)):
                intervals = c.sparse(2,support,(x,y),len(active),int(bool(active)),p)
                self.assertTrue(all(a<=v<=b for (a,b),v in zip(intervals,goal,strict=True)))
                if len(support)==len(active):
                    self.assertTrue(all(a==b for a,b in intervals))

    def test_same_visible_rows_opposite_signs(self):
        x = [0,1,0,0,0,0,0,0]
        a,b = [1]*8,[1]*8
        a[2] = b[4] = 0
        paths = c.projections(3,[(0,3,1,4,2,5)])
        signals = c.support(3,paths)
        self.assertEqual(signals[2][1],{0,1,3,7})
        for y in (a,b):
            self.assertFalse(c.rare_support(signals,(x,y))[0])
        self.assertEqual(c.estimates(3,paths,(x,a)), c.estimates(3,paths,(x,b)))
        self.assertEqual(hits(6,{1+2*8}),hits(6,{1+4*8}))
        self.assertEqual(hits(6,{1+2*8}),F(1,comb(6,2)))
        self.assertLess(oracle.minimum(x,a)[4]*oracle.minimum(x,b)[4],0)

    def test_impossible_support_rejected(self):
        for args in (({(0,0)},0,1,1), ({(0,0)},1,0,1), (set(),1,1,0)):
            pairs,n,h,p = args
            with self.assertRaises(ValueError):
                c.sparse(1,pairs,([1,0],[0,0]),n,h,p)

    def test_full_support_recovers_hidden_signs(self):
        x,y = [0,3,2,0],[3,1,3,3]
        known = {(1,1),(2,1)}
        truth = oracle.minimum(x,y)
        intervals = c.sparse(2,known,(x,y),2,2,F(1,3))
        self.assertEqual(intervals[2:],tuple((v,v) for v in truth[2:]))
        self.assertTrue(any(a for a,_ in intervals[2:]))


class Saved(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((audit.HERE/"public_conditional_results.json").read_bytes())

    def test_scope_and_implementation(self):
        d = self.data
        old = source.validate()
        self.assertEqual((d["plan"],d["protocol_sha256"],d["prior"]),(source.PLAN,source.PROTOCOL,source.PRIOR))
        self.assertEqual(d["version_locks"],old["version_locks"])
        self.assertEqual(d["work"]["binary"],old["work"]["binary"])
        self.assertEqual(d["historical_decision"],"Aborted")
        self.assertEqual(d["historical_excluded"],423)
        self.assertIs(d["issued_receipt"],False)
        self.assertEqual(d["costs"],dict.fromkeys(source.native.observed.gate.COST_FIELDS))
        for key in ("new_attempts","fresh_groups","additional_alpha_ppm","real_users"):
            self.assertEqual(d[key],0)
        for key,value in source.native.observed.prior._scope().items():
            if key!="schema":
                self.assertEqual(d[key],value)
        self.assertEqual(set(d["sources"]),set(audit.SOURCES))
        for k,v in d["sources"].items():
            self.assertEqual(source.native.cpu.digest(audit.HERE/k),v)

    def test_costs_and_prefixes(self):
        d = self.data
        for name,count in (("twelve",128),("twenty_four",1847)):
            v = d["work"][name]
            self.assertEqual(v["evaluations"],count)
            self.assertEqual(v["replay_calls"],3*count)
            self.assertEqual(v["cpu_ns"],v["analyst_ns"]+1000*v["children_us"])
            self.assertEqual(v["pipe_bytes"],v["stdin_bytes"]+v["stdout_bytes"])
        for p,expected in zip(d["prefixes"],([0,0,0],[0,5,154]),strict=True):
            single = p["models"]["reference"]
            self.assertFalse(single["individual_accuracy_known"])
            self.assertEqual([single["methods"][k]["rare_masks"] for k in c.METHODS],expected)
            self.assertEqual(p["models"]["candidate"]["residual_retail_bound"]["exact_zeros"],12)
            for role in audit.ROLES:
                for method in p["models"][role]["methods"].values():
                    self.assertEqual(method["simultaneous"],dict(strict_signs=0,strict_pairs=0))
        main = d["prefixes"][1]["models"]["reference"]
        self.assertEqual([main["methods"][k]["retail_nonzero_estimates"] for k in c.METHODS],[0,5,12])

    def test_exact_calibration_and_no_signal_control(self):
        d = self.data["calibration"]
        self.assertEqual((d["repeats"],d["paths"],d["all_regional_evaluations"]),(256,128,128))
        self.assertEqual(d["full_coverage_repeats"],233)
        for role in audit.ROLES:
            real = d["games"][role+"_actual"]
            self.assertEqual(real["rare"],0)
            self.assertTrue(all(m==real["methods"]["plain"] for m in real["methods"].values()))
            stress = d["games"][role+"_stress"]
            self.assertEqual(stress["gap_ppm"],1000)
            self.assertGreaterEqual(stress["oracle_rare_support_complete"],d["full_coverage_repeats"])
            self.assertLess(stress["methods"]["crossed"]["retail_rmse_ppm"],
                            stress["methods"]["plain"]["retail_rmse_ppm"])


if __name__ == "__main__":
    unittest.main()
