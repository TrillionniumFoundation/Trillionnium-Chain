"""Post-readback sensitivity. Preserve the original choices, arms and bounds."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
EVIDENCE="432742cd119593a9b325f8759c88a9acbfa1194a770fdeeace246438272669a5"


def require(x):
    if not x:
        raise ValueError("inconsistent certificate")


def frozen():
    raw=(HERE/"evidence.json").read_bytes()
    require(sha256(raw).hexdigest()==EVIDENCE)
    return json.loads(raw)


def contamination(deltas):
    """Per-file gains for classes 0,1,2. Allow up to m files outside the claimed support."""
    if not deltas:
        raise ValueError("empty")
    base=F()
    drops=[]
    for row in deltas:
        require(len(row)==3 and sum(row)==0 and max(map(abs,row))<=1)
        supported=min(row[0],row[2])
        base+=supported
        drops.append(supported-min(row))
    sequence=[base]
    for loss in sorted(drops,reverse=True):
        base-=loss
        sequence.append(base)
    return sequence


def guard(parent,child):
    result=[]
    for old,new in zip(parent,child,strict=True):
        d=[p-q for p,q in zip(new,old,strict=True)]
        result.append(d if min(d[0],d[2])>0 else [F()]*3)
    return result


def allowance(gain,n):
    """Assume equal per-file value. Positive gain must strictly exceed every incremental cost."""
    if gain<=0:
        return None
    return dict(cost_per_cohort=n*gain,outside_fraction=gain/(1+gain))


def observed_projection(original,captures):
    results={}
    for path,parent in (("chain","first"),("windows","old72")):
        data=original[path]["observed"]
        records={}
        for name,old in data["old"].items():
            # B is the current panel in windows. A and B are external to chain.
            outcomes=[r[2]-r[3] for r in old]
            losses=sum(row[3] for row in old[:1 if path=="chain" else 2])
            entry=dict(known_correct_change=outcomes,historical_losses=losses)
            for scope in ("minimum","full"):
                lengths,models=captures[parent,scope]
                n=len(lengths)
                static=data["target"][scope]["policies"]
                require(n==original["files"] and sum(lengths)==original["rows"])
                panels={}
                for rule in (False,True):
                    diff=guard(models[parent],models[name]) if rule else [
                        [p-q for p,q in zip(after,before,strict=True)]
                        for before,after in zip(models[parent],models[name],strict=True)]
                    evidence=static[name+("_known" if rule else "")]
                    bounds=contamination(diff)
                    require(bounds[0]==n*F(*evidence["gain"][1][0]))
                    require(bounds[-1]==n*F(*evidence["gain"][0][0]))
                    needed=0
                    if bounds[0]>0:
                        needed=next(j for j,z in enumerate(bounds) if z<=0)
                    if rule:
                        switched=[i for i,d in enumerate(diff) if any(d)]
                        require(len(switched)==evidence["selected"])
                    else:
                        switched=list(range(n))
                    allowances=[allowance(F(*v[0]),n) for v in evidence["gain"]]
                    panels["filter" if rule else "whole"]=dict(
                        child_rows_used=sum((lengths[i] if scope=="full" else 1) for i in switched),
                        first_nonpositive=needed,
                        floor_through_first_nonpositive=bounds[:needed+1],
                        allowance=allowances)
                entry[scope]=panels
            records[name]=entry
        results[path]=records
    return results


def regenerate(repo):
    from replay_net import run,compact,encode
    from serving_net import Service
    service=Service()
    captures={}
    def collect(key,n,tables):
        k=next(iter(tables)),key
        require(k not in captures)
        captures[k]=n,tables
    original=frozen()
    observed=run(repo,collect,service)
    require(compact(observed)==(HERE/"evidence.json").read_bytes())
    require(len(captures)==4)
    return compact(encode(dict(evidence=EVIDENCE,
                               sensitivity=observed_projection(original,captures),
                               reads=service.verify(original),
                               independent_files_observed=0,net_gain_in_service=None)))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    args=p.parse_args()
    sys.stdout.buffer.write(regenerate(args.repo.resolve()))
