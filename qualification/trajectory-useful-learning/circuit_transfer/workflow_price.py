"""Audit the no-execution counterfactual using only frozen public aggregate receipts."""
from collections import Counter
from itertools import combinations
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

from growth_audit import pinned, require

SCORE = "9bd197f40838d9f99d4a60b7966e772e8a0d72233107cd2ef1887dab8098a392"
PILOTS = ("claude","mini")
INCIDENTS = ("mms_issue","mobile_data_issue","service_issue")
TARGETS = ("gpt","o4")
METHODS = ("soft","local","raw","flat","reply","tool","frozen","pooled")
CONTROLS = ("flat","local","raw","reply")
RATES = ("full","binary","tools","gate_tools","reply")
COUNTS = ("hits","binary_hits","right_tool","false_tool","wrong_name","miss")
PANELS = ("ordinary_128","ordinary_all","workflow_128","workflow_all")


def tally(m,n,t):
    require(all(type(x) is int and x>=0 for x in (n,t)) and 0<t<n,"support")
    require(set(m)==set(COUNTS+RATES) and all(type(m[x]) is int and m[x]>=0 for x in COUNTS),"counts")
    for k in RATES:
        require(0<=Q(m[k])<=1,"rate")
    require(Q(m["tools"])<=Q(m["gate_tools"]) and Q(m["full"])<=Q(m["binary"]),"names")
    h,b,r,f,w,d = (m[k] for k in COUNTS)
    require(f<=n-t and r+w+d==t and h==n-t-f+r and b==h+w==n-f-d,"partition")
    return dict(right=r,wrong=w,unneeded=f,missed=d,exact=h,calls=f+r+w)


def regret(v,expert,n,t):
    # A perfect gate paired with the existing expert can still miss tool names.
    unavoidable = t-expert["right"]
    missed_chances = expert["right"]-v["right"]
    require(expert["calls"]==n and expert["missed"]==0 and expert["unneeded"]==n-t,"all calls")
    require(0<=missed_chances<=v["missed"] and v["wrong"]<=unavoidable,"fixed expert")
    rejected_errors = v["missed"]-missed_chances
    require(unavoidable==v["wrong"]+rejected_errors and
            n-v["exact"]==unavoidable+missed_chances+v["unneeded"],"exact regret")
    return dict(uncorrectable=unavoidable,lost_correct=missed_chances,unnecessary=v["unneeded"],
                rejected_wrong=rejected_errors,ceiling=n-unavoidable,exact=v["exact"])


def window(v,others):
    """Strict inequalities r-r' > price*(f-f') for every baseline, including price zero."""
    lo,hi,zero = Q(),None,True
    for ref in others:
        a,b = v["right"]-ref["right"],v["unneeded"]-ref["unneeded"]
        zero = zero and a>0
        if not b:
            if a<=0:
                return None
            continue
        cut = Q(a,b)
        if b>0:
            hi = cut if hi is None else min(cut,hi)
        else:
            lo = max(lo,cut)
    if hi is not None and hi<=lo:
        return None
    return dict(lower=lo,upper=hi,allow_zero=zero)


def dominates(v,a,b,x,y):
    require(type(x) is type(y) is int and y>0 and 0<=x<=y,"mix")
    axes = ("right","unneeded","wrong","calls")
    d = [x*a[k]+(y-x)*b[k]-y*v[k] for k in axes]
    if d[0]>0 and max(d[1:])<0:
        return {k:Q(n,y) for k,n in zip(axes,d,strict=True)}
    return None


def certificate(totals):
    # Post hoc witnesses only. Absence of a small witness is not an optimality proof.
    pairs=tuple(combinations((*CONTROLS,"tool"),2))
    for y in range(1,33):
        for x in (range(2) if y==1 else range(1,y)):
            for a,b in pairs:
                gains=dominates(totals["soft"],totals[a],totals[b],x,y)
                if gains is not None:
                    return dict(a=a,b=b,p=Q(x,y),delta=gains)
    return None


def price(totals):
    v=totals["soft"]
    return dict(dominated_by=certificate(totals),win_all=window(v,[totals[k] for k in CONTROLS]),
                win_flat=window(v,[totals["flat"]]), win_reply=window(v,[totals["reply"]]),
                win_including_always_tool=window(v,[totals[k] for k in (*CONTROLS,"tool")]))


def average(rows):
    return {k:sum(Q(r[k]) for r in rows)/len(rows) for k in RATES+COUNTS}


def verify_fold(item):
    n,t = item["n"],item["tools"]
    require(set(item["by_pilot"])==set(PILOTS) and item["outside"]==0,"pilot dimensions")
    aggregate = {k:Counter() for k in METHODS}
    losses = Counter()
    for values in item["by_pilot"].values():
        require(set(values)==set(METHODS),"heads")
        parts = {k:tally(v,n,t) for k,v in values.items()}
        require(parts["reply"]["calls"]==0 and Q(values["reply"]["reply"])==1,"reply only")
        for k,v in parts.items():
            aggregate[k].update(v)
            if k!="flat":
                loss=regret(v,parts["tool"],n,t)
                if k=="soft":
                    losses.update(loss)
    means = {k:average([p[k] for p in item["by_pilot"].values()]) for k in METHODS}
    require(means=={k:{j:Q(x) for j,x in v.items()} for k,v in item["means"].items()},"pilot average")
    flags = {k:means["soft"]["full"]>means[k]["full"] for k in CONTROLS}
    flags["tools"]=means["soft"]["tools"]>=means["flat"]["tools"]
    flags["joint"]=all(flags.values())
    require(flags==item["flags"],"fold claims")
    return means,flags,losses,aggregate


def verify_panel(files,name,summary,scope):
    dataset,amount = name.split("_")
    stored = summary["panels"][name]
    totals = {k:Counter() for k in METHODS}
    wins,regrets,census = Counter(),Counter(),Counter()
    folds,means = {},[]
    for incident in INCIDENTS:
        for teacher in TARGETS:
            tag = incident+"_"+teacher
            entry = files[tag][name]
            require(entry["n"]==scope["splits"][incident]["panels"][teacher][int(dataset=="workflow")],
                    "aligned panel")
            av,flags,losses,aggregate = verify_fold(entry)
            means.append(av)
            for k in METHODS:
                totals[k].update(aggregate[k])
            regrets.update(losses)
            wins.update(flags)
            census.update({k:entry[k] for k in ("n","tools","outside")})
            folds[tag] = dict(prices=price(aggregate),loss=losses)
    require(dict(wins)==stored["wins"] and dict(census)==stored["census"],"census")
    for k in METHODS:
        require(average([v[k] for v in means])=={j:Q(x) for j,x in stored["means"][k].items()},"fold mean")
    for k,d in stored["transfer"].items():
        diffs = [(m["soft"]["binary"]-m[k]["binary"],m["soft"]["full"]-m[k]["full"]) for m in means]
        require(d==dict(gate_up=sum(a>0 for a,b in diffs),both_up=sum(a>0 and b>0 for a,b in diffs),
                        up_but_exact_lower=sum(a>0>b for a,b in diffs)),"direction")
    return dict(folds=folds,totals=totals,prices=price(totals),loss=regrets,wins=wins,
                positions=census["n"],scored_predictions=census["n"]*len(PILOTS),
                any_price_folds=sum(v["prices"]["win_all"] is not None for v in folds.values()))


def audit(folder):
    summary = json.loads(pinned(folder,"workflow_score.json",SCORE))
    lock = json.loads(pinned(folder,"workflow_lock.json",summary["lock"]))
    scope = json.loads(pinned(folder,"workflow_scope.json",summary["scope"]))
    for k,h in summary["code"].items():
        pinned(folder,k,h)
    require(tuple(lock["pilots"])==PILOTS and tuple(lock["targets"])==TARGETS and
            set(PILOTS).isdisjoint(TARGETS) and scope["matched_task_keys"]==114 and
            scope["matched_episodes"]==912,"assignments")
    require(set(summary["panels"])==set(PANELS) and len(summary["files"])==6,"files")
    files = {}
    for incident in INCIDENTS:
        for teacher in TARGETS:
            tag = incident+"_"+teacher
            path = "workflow_"+tag+".json"
            files[tag]=json.loads(pinned(folder,path,summary["files"][path]))
            require(set(files[tag])==set(PANELS),"panels")
    reports = {label:verify_panel(files,label,summary,scope) for label in PANELS}
    passed = reports["workflow_128"]["wins"]["joint"]==6
    require(passed is summary["passed"],"pass")
    return dict(panels=reports,score=SCORE,model_gate=passed,payment=False)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),indent=2,default=str,sort_keys=True))
