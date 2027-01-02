"""Run the exact retained legacy assessor, V3 ledger, and new mean bound.

This is a controlled mathematical counterexample and positive control. It
does not run model training, measure users, or create chain rewards.
"""
from __future__ import annotations
import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys
import tempfile

import dev_fixed_mean_benefit_v1 as mean


def pin(text):return hashlib.sha256(text.encode()).hexdigest()
def pair(x):return [str(x.numerator),str(x.denominator)]
def number(x):return float(x)


def mean_plan(n=20):
    return mean.FrozenMeanPlan(pin("parent"),pin("candidate"),pin("fixed-groups"),
        pin("complete-cost-fixture"),pin("separately-budgeted-research-fixture"),
        1,1,4,n,4096,F(0),F(1),
        tuple((pin(label),pin('candidate')) for label in ['parent','baseline:1','baseline:2','baseline:3']),
        tuple(pin('group:'+str(i))for i in range(n)))


def observations(gain,n=20,cost=F(0)):
    gain=F(gain)
    pl,cl=max(gain,0),max(-gain,0)
    return tuple(mean.ClusterObservation(pin("group:"+str(i)),(pl,pl),(cl,cl),
        (F(0),F(0)),(cost,cost))for i in range(n))


def probe(repo):
    sys.path.insert(0,str(repo/'formal/pon-nakamoto-v1'))
    sys.path.insert(0,str(repo/'scripts'))
    import evaluation as legacy
    import dev_clustered_usefulness as sequential

    rows=[];candidate=[];reference=[]
    for group in range(20):
        for item in range(1000):
            rows.append(dict(id=f'{group}:{item}',label=1,source_group=f'group:{group}'))
            candidate.append(1)
            reference.append(int(item!=0))
    original=legacy.assess(rows,candidate,reference)
    trial_results={}
    sources=sorted((pin('source:a'),pin('source:b')))
    categories=sorted((pin('category:a'),pin('category:b')))
    strata=tuple((s,c)for s in sources for c in categories)
    for name,gain,rho,cost in [('small_wins',F(1,1000),F(0),F(0)),
                               ('large_wins',F(1),F(0),F(0)),
                               ('cost_removes_gain',F(1),F(1),F(1))]:
        with tempfile.TemporaryDirectory()as temporary:
            ledger=sequential.StratifiedEvidenceLedger.create(Path(temporary)/'ledger.sqlite')
            try:
                terms=sequential.StratifiedTerms(pin('parent'),pin('candidate:'+name),
                    pin('fixed-2x2-group-rule'),pin('complete-cost-fixture'),cost_weight=rho,
                    cost_cap=F(1),minimum_clusters=20,maximum_clusters=80,strata=strata)
                trial=ledger.reserve(terms)
                for stratum_index,stratum in enumerate(strata):
                    for index in range(20):
                        cid=pin(f'{name}:cluster:{stratum_index}:{index}')
                        mid=pin(f'{name}:member:{stratum_index}:{index}')
                        ledger.commit_cluster(trial,cid,(mid,),stratum=stratum)
                        measured=sequential.Measurement(mid,sequential.Interval(gain,gain),
                            sequential.Interval(F(0),F(0)),sequential.Interval(F(0),F(0)),
                            sequential.Interval(cost,cost))
                        observation=ledger.complete_cluster(trial,cid,(measured,))
                budget=ledger.budget_observation()
            finally:ledger.close()
            trial_results[name]=dict(status=observation['conditional_status'],
                all_strata_crossed=observation['all_strata_crossed'],
                closed_clusters=observation['closed_clusters'],alpha_hex=observation['alpha'],
                per_stratum_wealth=[number(sequential.unpair(x['exact_wealth']))
                                    for x in observation['stratum_results']],
                budget=budget,authority=False)

    new_small=mean.assess_mean(mean_plan(),observations(F(1,1000)))
    new_large=mean.assess_mean(mean_plan(),observations(F(1)))
    new_cost=mean.assess_mean(replace(mean_plan(),cost_weight=F(1)),observations(F(1),cost=F(1)))
    expected=F(9,10)*F(1,1000)+F(1,10)*F(-1)
    all_positive_probability=F(9,10)**20
    sources=['formal/pon-nakamoto-v1/evaluation.py','formal/pon-nakamoto-v1/contract_wire.py',
        'scripts/dev_clustered_usefulness.py','config/pon/ledger-v1.json',
        'config/pon/work-profile-v1.json','config/pon/model-family-v1.json','config/pon/devnet-v1.json']
    return dict(schema='trnm-fixed-mean-benefit-executed-probe-v1',python=platform.python_version(),
        upstream_reference_snapshot='f47dd87a23cb8ab9793c5afcb94f21e2d468a70f',
        source_sha256={path:hashlib.sha256((repo/path).read_bytes()).hexdigest()for path in sources},
        new_source_sha256=hashlib.sha256(Path(mean.__file__).read_bytes()).hexdigest(),
        fixture_only=True,real_training=False,real_users=False,payment_authorized=False,
        legacy_actual=dict(rows=len(rows),result=original),
        mathematical_null=dict(positive=pair(F(1,1000)),positive_probability=pair(F(9,10)),
            negative=pair(F(-1)),negative_probability=pair(F(1,10)),true_mean=pair(expected),
            exact_legacy_false_positive_probability=pair(all_positive_probability),
            probability_decimal=number(all_positive_probability),
            family_alpha=pair(F(1,20)),per_comparison_alpha=pair(F(1,80)),
            justification='For n=20 any negative group makes the sample mean negative; '
                'all positive groups pass the exact legacy sign gate.'),
        existing_v3=trial_results,new_fixed_window=dict(small_wins=new_small,
            large_wins=new_large,cost_removes_gain=new_cost))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root','--repo-root',dest='repo_root',type=Path,
                        default=Path(__file__).resolve().parents[1],
                        help='Repository root containing scripts, formal, and config; defaults to this script\'s repository.')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=probe(args.repo_root)
    with args.output.open('x')as stream:json.dump(result,stream,indent=2,sort_keys=True);stream.write('\n')
    print(json.dumps(dict(output=args.output.name,legacy_pass=result['legacy_actual']['result']['cluster_gate'],
        null_probability=result['mathematical_null']['probability_decimal'],
        existing_v3={k:v['status']for k,v in result['existing_v3'].items()},
        new_mean={k:v['mean_gate']for k,v in result['new_fixed_window'].items()})))
