"""Paired and crossed conditional estimates from a trusted temporary projection."""
import argparse
from fractions import Fraction as F
from itertools import combinations
import json
from math import sqrt
from pathlib import Path
from time import process_time_ns

import public_budget_exact as oracle
from public_budget_run import private_read
import public_conditional as study
import public_conditional_native as source
from public_group import check


HERE = Path(__file__).resolve().parent
ROLES = source.bench.ROLES
SOURCES = ("public_conditional.py","public_conditional_native.py","public_conditional_run.py")


def ppm(x,unit):
    return round(float(x/unit)*1e6,6)


def table_queries(row):
    first,coarse,lengths = source.plan()
    check(row["plan"] == source.PLAN and row["implementation"] == source.native.cpu.digest(HERE/SOURCES[1]),
          "changed experiment")
    check(type(row["unit"]) is int and row["unit"]>0 and row["unit"] % 1000 == 0, "wrong ticks")
    layers = []
    for keys,name in ((first,"twenty_four"),(coarse,"twelve")):
        regional = [{},{}]
        costs = row["work"][name]
        check(costs["evaluations"] == len(keys) and costs["replay_calls"] == 3*len(keys), "missing calls")
        for (d,m),scores in zip(keys,row["tables"][name],strict=True):
            check(len(scores)==2 and all(type(t) is int and 0 <= t <= row["unit"] for t in scores),
                  "invalid score")
            regional[d][m if name == "twenty_four" else m//65] = scores
        layers.append(regional)
    for d in (0,1):
        check(all(layers[0][d][i*65]==v for i,v in layers[1][d].items() if i*65 in layers[0][d]),
              "overlapping masks differ")
    return layers,lengths


def actual(layers,controls,role):
    return tuple({m:v[role]-threshold for m,v in side.items()}
                 for side,threshold in zip(layers,controls,strict=True))


def gain_check(layers,unit,old,controls):
    for j,role in enumerate(ROLES):
        x,y = actual(layers,controls,j)
        for mask,endpoint in ((0,"base_ppm"),(4095,"full_ppm")):
            scores = (min(x[mask],y[mask]),x[mask]+controls[0],y[mask]+controls[1])
            for k,t in zip(("joint_margin","airline","retail"),scores,strict=True):
                check(round(F(t,unit)*10**9)/1000 == old["models"][role][k][endpoint],
                      "published endpoint mismatch")


def sparse_bounds(old,j,unit):
    count = old["supplementary_explicit_audit"]["limiting_domains"][j]["retail"]
    facts = old["supplementary_sparse_paths"][j]
    check(count == facts["rare_coalitions"],"inconsistent support count")
    if not count:
        return count,F(),F()
    # The old gap was reported at 0.000001 ppm and the probability as binary64.
    # Add outward slack before using these as historical assumptions.
    gap = -F(str(old["supplementary_explicit_audit"]["limiting_domains"][j]["gap_ppm"]))
    upper = F(str(facts["independent"]["unit_hit_probability"]))+F(1,10**9)
    return count,(gap+F(1,1000))*unit/10**6,upper


def partial(layers,length,unit,old,controls):
    paths = study.projections(12,list(study.orders(12,0,length)))
    direct,inter,visited = view = study.support(12,paths)
    result = dict(length=length,charged_evaluations=sum(map(len,visited)),
                  joint_masks_seen=[len(direct),len(inter),len(visited[0])*len(visited[1])])
    scores = {}
    for j,role in enumerate(ROLES):
        x,y = values = actual(layers,controls,j)
        truth_count,H,p = sparse_bounds(old,j,unit)
        pairs,hits = study.rare_support(view,values)
        interval = study.sparse(12,pairs,values,truth_count,H,p)
        estimates = study.estimates(12,paths,values)
        air_only = study.estimates(12,paths,(x,{m:unit*2 for m in y}))
        estimates_report = {}
        for k,method in enumerate(study.METHODS):
            signed = estimates[method]
            retail = signed[12:]
            check(all(z == 0 for z in air_only[method][12:]), "air-only dummy")
            check(hits[k] or not any(retail), "nonzero estimate without rare support")
            estimates_report[method] = dict(
                rare_masks=hits[k],retail_nonzero_estimates=sum(z!=0 for z in retail),
                retail_mean_absolute_ppm=ppm(sum(map(abs,retail))/12,unit),
                simultaneous=study.simultaneous(signed,12,length,unit,H))
            if method == "plain" and length == 128:
                frozen = old["estimates"]["24"]["independent"]["fixed"]["128"]["first"]
                check(frozen["evaluations"] == result["charged_evaluations"], "budget mismatch")
                for metric,delta in enumerate((signed,air_only[method],
                        study.estimates(12,paths,({m:unit*2 for m in x},y))[method])):
                    known = frozen["metrics"][3*j+metric]
                    limit = 2*source.sampler.LOG_BOUND*unit**2
                    check(sum(z*z*length>limit for z in delta) == known["certified_signs"] and
                          sum((a-b)**2*length>4*limit for a,b in combinations(delta,2))
                          == known["certified_pairs"], "historic confidence count")
        scores[role] = dict(assumed_total_rare=truth_count,upper_rare_hit=float(p),
                            assumed_gap_ppm=ppm(H,unit),global_residual_cap_ppm=ppm(H*p,unit),
                            residual_retail_bound=study.certification(interval[12:],unit),
                            methods=estimates_report,individual_accuracy_known=False)
    return dict(result,models=scores)


def describe(values,truth,unit):
    errors = [float((x-y)/unit) for x,y in zip(values,truth,strict=True)]
    return dict(sq=sum(e*e for e in errors)/len(errors),
                retail_sq=sum(e*e for e in errors[6:])/6,
                nonzero_sign_hits=sum(x*y>0 for x,y in zip(values,truth,strict=True)),
                strict_pair_hits=sum((values[i]-values[j])*(truth[i]-truth[j])>0
                                     for i,j in combinations(range(12),2)),
                all_retail_estimates_zero=int(not any(values[6:])))


def aggregate(rows):
    n = len(rows)
    def mean(key):
        return sum(r[key] for r in rows)/n
    return dict(rmse_ppm=round(sqrt(mean("sq"))*1e6,6),retail_rmse_ppm=round(sqrt(mean("retail_sq"))*1e6,6),
                mean_nonzero_sign_hits=mean("nonzero_sign_hits"),mean_strict_pair_hits=mean("strict_pair_hits"),
                all_retail_estimates_zero=sum(r["all_retail_estimates_zero"] for r in rows))


def calibration(layers,unit,controls):
    games, output, observations, rare_cases = {},{},{},{}
    for j,role in enumerate(ROLES):
        x,y = actual(layers,controls,j)
        for shift in (False,True):
            offset = max(x.values())-min(y.values())-unit//1000 if shift else 0
            a,b = list(x.values()), [z+offset for z in y.values()]
            check(list(x) == list(y) == list(range(64)), "coarse order")
            truth = oracle.minimum(a,b)
            # Additional direct scalar enumeration. No additional model calls.
            check(truth == oracle.local([min(u,v) for v in b for u in a]), "exact 12-person value")
            name = role+("_stress" if shift else "_actual")
            events = {(i,k) for i,u in enumerate(a) for k,v in enumerate(b) if u>v}
            rare_cases[name] = events
            games[name] = (a,b),truth
            observations[name] = {k:[] for k in study.METHODS}
            output[name] = dict(offset_ppm=ppm(offset,unit),rare=len(events),
                oracle_rare_support_complete=0,gap_ppm=ppm(max(a)-min(b),unit),truth_nonzero=sum(x!=0 for x in truth),
                truth_retail_nonzero=sum(x!=0 for x in truth[6:]),
                truth_strict_pairs=sum(x!=y for x,y in combinations(truth,2)))
    counts = []
    for r in range(256):
        paths = study.projections(6,list(study.orders(6,r)))
        visible = [{mask for _,_,pair in paths for mask in pair[d]} for d in (0,1)]
        counts.append(sum(map(len,visible)))
        for name,(values,truth) in games.items():
            if all(i in visible[0] and j in visible[1] for i,j in rare_cases[name]):
                output[name]["oracle_rare_support_complete"] += 1
            for method,result in study.estimates(6,paths,values).items():
                observations[name][method].append(describe(result,truth,unit))
    for name in games:
        output[name]["methods"] = {m:aggregate(rows) for m,rows in observations[name].items()}
    return dict(players=12,repeats=256,paths=128,all_regional_evaluations=128,
                mean_visited=sum(counts)/256,first_visited=counts[0],
                full_coverage_repeats=counts.count(128),games=output)


def run(temp):
    old = source.validate()
    row = private_read(temp)
    check(row["work"]["binary"] == old["work"]["binary"], "profile drift")
    (long,short),lengths = table_queries(row)
    unit,controls = row["unit"],row["controls"]
    ancestor = source.bench.validate()
    gain_check(long,unit,ancestor,controls)
    start = process_time_ns()
    prefixes = [partial(long,n,unit,old,controls) for n in (5,128)]
    check([p["charged_evaluations"] for p in prefixes]==[113,1847] and lengths[5]==132, "cost drift")
    projection_cpu = process_time_ns()-start
    start = process_time_ns()
    simulated = calibration(short,unit,controls)
    calibration_cpu = process_time_ns()-start
    report = source.native.observed.prior._scope()
    report.update(schema="trajectory-useful-learning/public-conditional-v1",plan=source.PLAN,
                  protocol_sha256=source.PROTOCOL,prior=source.PRIOR,
                  sources={k:source.native.cpu.digest(HERE/k) for k in SOURCES},
                  historical_decision="Aborted",historical_excluded=423,version_locks=old["version_locks"],
                  costs=dict.fromkeys(source.native.observed.gate.COST_FIELDS),real_users=0,
                  issued_receipt=False,new_attempts=0,fresh_groups=0,additional_alpha_ppm=0,
                  whole_cross_match=45,verified_endpoints=12,strict_sixth_cost=lengths[5],
                  projection_cpu_ns=projection_cpu,calibration_cpu_ns=calibration_cpu,work=row["work"],
                  prefixes=prefixes,calibration=simulated)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("temp",type=Path)
    print(json.dumps(run(parser.parse_args().temp),sort_keys=True,indent=2,allow_nan=False))
