"""Retain the exact time optimum, then reduce the number of charged lanes."""
from itertools import combinations
from pathlib import Path
import runpy

g=runpy.run_path(str(Path(__file__).resolve().with_name("grouped_delivery.py")))
require=g["require"]


def summarize(result, overhead):
    if result is None:
        return None
    t,masks=result
    active=0
    for mask in masks:active|=mask
    return dict(ns=t,roles=active.bit_count(),active=active,control_bytes=active.bit_count()*overhead)


def minimize_roles(share, overhead, lanes, stripes, *, budget=None):
    """Exact for unrestricted subset enumeration. A budget returns the original optimum if unfinished.

    Every failed candidate mask is excluded by total capacity, availability
    or a flow computation. No byte or duration assumptions change between passes.
    """
    require(budget is None or type(budget) is int and budget>=0,"budget")
    stripes=list(stripes)
    baseline=g["schedule"](share,overhead,lanes,stripes)
    report=dict(baseline=summarize(baseline,overhead),tested=0,network_checks=0,certified=False)
    if baseline is None:
        report["reason"]="infeasible"
        return None,report
    deadline,original=baseline
    if not deadline:
        report.update(reason="empty",certified=True)
        return baseline,report
    groups={}
    union=need=0
    for j,(mask,q) in enumerate(stripes):
        if q:
            groups.setdefault((mask,q),[]).append(j)
            need+=q
            union|=mask
    classes=sorted(groups.items())
    used=report["baseline"]["roles"]
    caps=g["capacities"](lanes,share,overhead,len(stripes),deadline)
    relevant=[j for j,c in enumerate(caps) if c and union&(1<<j)]
    forced=0
    maximum=0
    mask_cap=sum(1<<j for j in relevant)
    for (mask,q),ids in classes:
        valid=mask&mask_cap
        if valid.bit_count()==q:forced|=valid
        maximum=max(maximum,q)
    lower=max(maximum,forced.bit_count())
    capacity=0
    for k,c in enumerate(sorted((caps[j] for j in relevant),reverse=True),1):
        capacity+=c
        if capacity>=need:
            lower=max(lower,k)
            break
    report.update(lower=lower,forced=forced)
    optional=[j for j in relevant if not forced&(1<<j)]
    for count in range(lower,used):
        for subset in combinations(optional,count-forced.bit_count()):
            if budget is not None and report["tested"]>=budget:
                report["reason"]="budget"
                return baseline,report
            report["tested"]+=1
            bits=forced | sum(1<<j for j in subset)
            cap=[c if bits&(1<<j) else 0 for j,c in enumerate(caps)]
            if sum(cap)<need or any((a&bits).bit_count()<q for (a,q),_ in classes):
                continue
            report["network_checks"]+=1
            alloc=g["feasible"](classes,cap,need)
            if alloc is None:continue
            masks=[0]*len(stripes)
            for ((a,q),ids),assignment in zip(classes,alloc):
                i=0
                for lane,amt in assignment:
                    require(0<=amt<=len(ids),"class capacity")
                    for _ in range(amt):
                        masks[ids[i%len(ids)]]|=1<<lane
                        i+=1
                require(i==q*len(ids),"class expansion")
            result=(deadline,masks)
            require(summarize(result,overhead)["active"]==bits,"minimum support")
            report.update(certified=True,reason="improved")
            return result,report
    report.update(certified=True,reason="already_minimal")
    return baseline,report
