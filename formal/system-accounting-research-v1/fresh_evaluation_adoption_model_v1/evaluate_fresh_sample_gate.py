#!/usr/bin/env python3
"""Conditional design calculations only; no model data, network, training or adoption.
Finite null probabilities use exact integer/Fraction enumeration, not Monte Carlo.
"""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal as D, localcontext, ROUND_CEILING
from math import ceil, log, comb
import csv, hashlib, json, time

OUT=Path(__file__).resolve().parent
def dec(x): return D(x.numerator)/D(x.denominator)
def binomial_prefix(n,p):
    a,b=p.numerator,p.denominator; total=0; values=[]
    for j in range(n+1):
        total+=comb(n,j)*a**j*(b-a)**(n-j)
        values.append(F(total,b**n))
    assert values[-1]==1
    return values
def paired_sum_counts(n,p):
    minus,zero,plus,den=p
    assert minus+zero+plus==den and plus<=minus
    counts={0:1}
    for _ in range(n):
        after={}
        for s,c in counts.items():
            for delta,w in ((-1,minus),(0,zero),(1,plus)):
                if w: after[s+delta]=after.get(s+delta,0)+c*w
        counts=after
    assert sum(counts.values())==den**n
    return counts,den**n
def main():
    began=time.monotonic(); alpha=F(1,100); cap=F(1,1000); width=F(1,100)
    scenarios=[]; regression=[]; gain=[]
    with localcontext() as ctx:
        ctx.prec=90
        for m in (1,4,16):
            for k in (1,10,100,1000):
                delta=alpha/(2*m*k*(k+1))
                nr=int((dec(delta).ln()/(1-dec(cap)).ln()).to_integral_value(rounding=ROUND_CEILING))
                assert (1-cap)**nr<=delta and (1-cap)**(nr-1)>delta
                ng=int((2*(-dec(delta).ln())/dec(width)**2).to_integral_value(rounding=ROUND_CEILING))
                assert ng==ceil(2*log(1/float(delta))/float(width)**2)
                assert nr==ceil(log(float(delta))/log(1-float(cap)))
                scenarios.append({'strata':m,'attempt_index':k,'family_error_budget':'1/100',
                    'per_metric_delta':str(delta),'population_regression_cap':'1/1000',
                    'min_fixed_n_if_zero_regressions':nr,'gain_radius_target':'1/100',
                    'min_fixed_n_for_gain_radius':ng,'paired_model_scores_per_stratum':2*ng,
                    'total_examples_all_strata':m*ng,'hypothetical_true_regression_rate':'1/10000',
                    'probability_zero_regressions_at_gain_n':format((D(1)-D('0.0001'))**ng,'.15E')})
        for n in (25,50,100,200):
            for r0 in (F(1,50),F(1,20),F(1,10)):
                prefix=binomial_prefix(n,r0)
                for delta in (F(1,100),F(1,20)):
                    critical=max((j for j,v in enumerate(prefix) if v<=delta),default=-1)
                    for p in (r0,r0*F(6,5),r0*2):
                        mass=F(0) if critical<0 else binomial_prefix(n,p)[critical]
                        assert mass<=delta
                        regression.append({'n':n,'null_rate':str(r0),'delta':str(delta),'true_rate':str(p),
                            'largest_accepted_count':critical,'exact_false_acceptance_mass':str(mass)})
        for p in ((10,0,10,20),(2,16,2,20),(4,15,1,20),(1,19,0,20),(0,20,0,20)):
            for n in (16,32,64):
                counts,den=paired_sum_counts(n,p)
                for delta in (F(1,100),F(1,20)):
                    radius=(2*(-dec(delta).ln())/n).sqrt()
                    mass=F(sum(c for s,c in counts.items() if D(s)/n>radius),den)
                    assert mass<=delta
                    gain.append({'minus_zero_plus_denominator':p,'n':n,'delta':str(delta),
                        'exact_false_positive_mass':str(mass)})
    budgets=[]
    for count in (1,2,10,100,1000):
        total=sum((alpha/F(k*(k+1)) for k in range(1,count+1)),F(0))
        assert total==alpha*F(count,count+1)
        budgets.append({'attempts':count,'exact_total_budget':str(total)})
    for name,obj in [('finite_regression.json',regression),('finite_gain.json',gain),('partial_error_budget.json',budgets)]:
        (OUT/name).write_text(json.dumps(obj,indent=2)+'\n')
    with (OUT/'sample_size_scenarios.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(scenarios[0]));w.writeheader();w.writerows(scenarios)
    result={'schema':'trnm-fresh-evaluation-conditional-design-observation-v1',
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'elapsed_seconds':time.monotonic()-began,'sample_size_scenarios':len(scenarios),
        'exact_binomial_null_probability_cases':len(regression),'exact_paired_gain_null_probability_cases':len(gain),
        'finite_partial_error_budget_cases':len(budgets),'mismatches':0,
        'representative_four_strata_rows':[r for r in scenarios if r['strata']==4],
        'fresh_model_or_training_data_evaluated':False,'independent_holdout_acquired':False,
        'on_chain_or_Hepta_consumer_implemented':False,'existing_zero_regression_policy_changed':False,
        'finite_enumeration_is_not_general_proof':True,'B08_or_B13_closed':False}
    (OUT/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))
if __name__=='__main__': main()
