from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction as F
from math import comb
import unittest

import dev_fixed_mean_benefit_v1 as m


def plan(n=20, **changes):
    k=changes.get('comparison_count',4)
    return replace(m.FrozenMeanPlan(
        parent_sha256="01"*32, candidate_sha256="02"*32,
        cluster_rule_sha256="03"*32, complete_cost_rule_sha256="04"*32,
        risk_allocation_sha256="05"*32, candidate_ordinal=1, look_ordinal=1,
        comparison_count=4, planned_clusters=n, maximum_clusters=4096,
        cost_weight=F(0), cost_cap=F(1),
        comparison_roster=tuple((f'{i:064x}',"02"*32) for i in [int("01"*32,16)]+list(range(6,6+k-1))),
        cluster_roster=tuple(f'{i+1:064x}' for i in range(n))), **changes)


def rows(gains, candidate_cost=F(0), parent_cost=F(0)):
    result = []
    for i, gain in enumerate(gains):
        gain = F(gain)
        parent, candidate = max(gain, 0), max(-gain, 0)
        result.append(m.ClusterObservation(f"{i+1:064x}", (parent,parent),
            (candidate,candidate), (parent_cost,parent_cost), (candidate_cost,candidate_cost)))
    return tuple(result)


class ExactNumericBounds(unittest.TestCase):
    def test_log_upper_against_high_precision_independent_decimal(self):
        values = [F(1),F(1_000_001,1_000_000),F(3,2),F(2),F(80),F(320),
                  F(10**35+13,7),F(10**48+5,10**15+1)]
        with localcontext() as ctx:
            ctx.prec=120
            for value in values:
                bound=m.log_upper(value)
                actual=(Decimal(value.numerator)/Decimal(value.denominator)).ln()
                upper=Decimal(bound.numerator)/Decimal(bound.denominator)
                self.assertGreaterEqual(upper,actual)
                self.assertLess(upper-actual,Decimal("1e-17"))

    def test_sqrt_is_upward_and_minimal_on_grid(self):
        for value in [F(0),F(1),F(2),F(1,3),F(123456789,177),F(10**25,9)]:
            upper=m.sqrt_upper(value)
            self.assertGreaterEqual(upper**2,value)
            if upper:
                self.assertLess((upper-F(1,m.SQRT_SCALE))**2,value)

    def test_float_nan_boolean_and_unbounded_inputs_refuse(self):
        for value in [0.05,float("nan"),True,10**13]:
            with self.assertRaises(ValueError):
                m.assess_mean(plan(total_alpha=value),rows([1]*20))


class MeanEvidence(unittest.TestCase):
    def test_small_wins_do_not_become_positive_mean_evidence(self):
        result=m.assess_mean(plan(),rows([F(1,1000)]*20))
        self.assertFalse(result["mean_gate"])
        self.assertEqual(result["directional_sign_tail_only"],["1","1048576"])
        self.assertLess(F(*map(int,result["mean_net_gain_lower_bound"])),0)

    def test_large_consistent_gain_can_pass(self):
        result=m.assess_mean(plan(),rows([1]*20))
        self.assertTrue(result["mean_gate"])
        for field in ["risk_budget_consumed","useful_work_authorized","adoption_authorized",
                      "settlement_authorized","sampling_authenticity_verified"]:
            self.assertIs(result[field],False)

    def test_full_cost_difference_changes_decision(self):
        result=m.assess_mean(plan(cost_weight=F(1)),rows([1]*20,candidate_cost=F(1)))
        self.assertEqual(result["mean_net_gain_interval"],[["0","1"],["0","1"]])
        self.assertFalse(result["mean_gate"])

    def test_unknown_cost_is_an_interval_not_zero(self):
        data=tuple(replace(row,candidate_cost=(F(0),F(1))) for row in rows([1]*20))
        result=m.assess_mean(plan(cost_weight=F(1)),data)
        self.assertFalse(result["mean_gate"])
        self.assertIsNone(result["directional_sign_tail_only"])

    def test_frozen_horizon_missing_cost_and_duplicate_cluster_refuse(self):
        valid=rows([1]*20)
        cases=[valid[:-1],valid+(valid[0],),tuple([valid[0]]*20),
               (replace(valid[0],candidate_cost=None),)+valid[1:]]
        for data in cases:
            with self.assertRaises(ValueError):m.assess_mean(plan(),data)

    def test_alpha_spending_candidate_look_comparisons(self):
        p=plan(candidate_ordinal=3,look_ordinal=7,comparison_count=5)
        self.assertEqual(p.checked()[-1],F(1,20)/(5*3*4*7*8))
        jmax,tmax,k=1000,1000,5
        candidate_mass=sum((F(1,j*(j+1)) for j in range(1,jmax+1)),F(0))
        look_mass=sum((F(1,t*(t+1)) for t in range(1,tmax+1)),F(0))
        self.assertEqual(candidate_mass,F(jmax,jmax+1))
        self.assertEqual(look_mass,F(tmax,tmax+1))
        spent=k*(F(1,20)/k)*candidate_mass*look_mass
        self.assertLess(spent,F(1,20))

    def test_exact_null_binomial_families_respect_per_test_budget(self):
        # Fixed two-point iid nulls with EXACT zero expected gain. Evaluate all
        # possible counts, summing their exact probabilities, without simulation.
        for n in [20,40,80]:
            for positive in [F(1,4),F(1,2),F(1)]:
                probability=1/(1+positive)
                accepted_mass=F(0)
                p=plan(n)
                for wins in range(n+1):
                    sample=rows([positive]*wins+[F(-1)]*(n-wins))
                    if m.assess_mean(p,sample)["mean_gate"]:
                        accepted_mass+=comb(n,wins)*probability**wins*(1-probability)**(n-wins)
                self.assertLessEqual(accepted_mass,p.checked()[-1])

    def test_positive_cost_interval_is_conservative(self):
        data=rows([F(1,2)]*20,candidate_cost=F(1,10),parent_cost=F(1,20))
        result=m.assess_mean(plan(cost_weight=F(2)),data)
        self.assertEqual(result["mean_net_gain_interval"],[["2","5"],["2","5"]])

    def test_declared_risk_and_sampling_metadata_are_bound_to_result(self):
        p=plan(candidate_ordinal=2,look_ordinal=3)
        result=m.assess_mean(p,rows([1]*20))
        self.assertEqual(result["candidate_sha256"],p.candidate_sha256)
        self.assertEqual(result["cluster_rule_sha256"],p.cluster_rule_sha256)
        self.assertEqual(result["risk_allocation_sha256"],p.risk_allocation_sha256)
        self.assertEqual(result['frozen_plan']['total_alpha'],['1','20'])
        self.assertEqual(result['frozen_plan']['cost_weight'],['0','1'])
        self.assertEqual(result['frozen_plan']['cluster_roster'],list(p.cluster_roster))
        self.assertTrue(result['quality_only'])

    def test_comparison_and_cluster_rosters_are_frozen(self):
        p=plan();data=rows([1]*20)
        for invalid in [replace(p,comparison_roster=p.comparison_roster[:-1]),
                        replace(p,comparison_roster=(p.comparison_roster[0],)*4),
                        replace(p,comparison_roster=tuple((f'{i:064x}',f'{i+100:064x}')for i in range(4))),
                        replace(p,cluster_roster=p.cluster_roster[::-1])]:
            with self.assertRaises(ValueError):m.assess_mean(invalid,data)

    def test_plan_and_observation_digests_change_with_exact_input(self):
        p=plan();data=rows([1]*20)
        original=m.assess_mean(p,data)
        changed=m.assess_mean(replace(p,total_alpha=F(1,40)),data)
        self.assertNotEqual(original['plan_sha256'],changed['plan_sha256'])
        changed=m.assess_mean(p,(replace(data[0],parent_loss=(F(1,2),F(1,2))),)+data[1:])
        self.assertNotEqual(original['observation_sha256'],changed['observation_sha256'])


if __name__=="__main__":unittest.main(verbosity=2)
