"""Recheck frozen public likelihood-free utility counts without importing the trainer."""
from fractions import Fraction as Q
from hashlib import sha1
from pathlib import Path
import json
import sys

BLOBS = {"expand_lock.json":"fad08edc7f3abac983f79c709164fc3380f92c0d",
         "expand_score.json":"c5e82c5f20a990b06be3f6a600b855401bdb2c27"}
FIELDS = ("balanced","hits","out_hits","out_known","false_tool","missed","changed",
          "lost","fixed","invoked")
METHODS = ("old","reply","frequent","plain","permuted","declared","history","forced")
GROUPS = ("own","other","mixed")
BUDGETS = (2,8,32,128)


def check(value):
    if not value:
        raise ValueError("invalid study input")


def read(folder,name):
    raw = (folder/name).read_bytes()
    check(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==BLOBS[name])
    return json.loads(raw)


def slots(lock):
    check(len(lock)==96)
    summary = {}
    for b in BUDGETS:
        counts = {}
        for recipe in ("own","other","even","odd"):
            items = [v for k,v in lock.items() if k.endswith("/%d/%s"%(b,recipe))]
            check(len(items)==6)
            for r in items:
                check(sum(r["per_teacher"])==r["count"] and r["new"]==r["vocabulary"]-14
                      and 0<r["bins"]<=r["new"]<=r["outside"]<=r["count"])
            counts[recipe] = sum(r["count"] for r in items)
        check(len(set(counts.values()))==1)
        summary[str(b)] = counts["own"]
    return summary


def reconcile(record):
    check(record["fields"]==list(FIELDS) and not record["production"])
    check(len(record["sets"])==8)
    groups = {"legacy":[],"new":[]}
    rows = 0
    for key,p in record["sets"].items():
        sup = p["support"]
        live = sup["active"]
        check(live==("no-user" in key))
        checked = {}
        for n in BUDGETS:
            for g in GROUPS:
                setup = str(n)+"/"+g
                source = p["values"][setup]
                check(set(source)==set(METHODS))
                vals = {m:dict(zip(FIELDS,map(Q,v),strict=True)) for m,v in source.items()}
                old = vals["old"]
                check(vals["declared"]==vals["forced" if live else "old"])
                check(old["changed"]==old["invoked"]==old["out_hits"]==0)
                check(vals["history"]["invoked"]==sup["after"])
                for m,v in vals.items():
                    check(v["hits"]-old["hits"]==v["fixed"]-v["lost"])
                    check(0<=v["out_hits"]<=v["out_known"]<=sup["unknown"])
                    check(0<=v["lost"]+v["fixed"]<=v["changed"]<=v["invoked"]<=sup["n"])
                    check(-v["fixed"]<=v["false_tool"]-old["false_tool"]<=v["lost"])
                    check(v["missed"]+v["false_tool"]+v["hits"]<=sup["n"])
                    if not live and m in ("history","declared"):
                        check(v==old)
                    rows += 1
                checked[setup] = vals
        groups["new" if live else "legacy"].append((key,sup["n"],checked))
    for name,panel in groups.items():
        check(len(panel)==4)
        for setup,values in record[name].items():
            for method,values2 in values.items():
                for metric,x in values2.items():
                    check(Q(x)==sum(m[setup][method][metric] for _,_,m in panel)/
                          (4 if metric=="balanced" else 1))
    return groups,rows


def net(stats,old,a,c):
    return (stats["hits"]-old["hits"]-a*(stats["false_tool"]-old["false_tool"])
            -c*stats["invoked"])


def gain(group,policy,a,c,worst):
    values = [(net(x[policy],x["old"],a,c),n) for _,n,x in group]
    if worst:
        return min(z/n for z,n in values)
    return sum(z for z,_ in values)/sum(n for _,n in values)


def threshold(new,old,share):
    check(0<share<1 and old<0)
    if new<0:
        return None
    return min(Q(1),share*new/(-(1-share)*old))


def vulnerable(panel):
    # A newly caused false tool request necessarily spoils a correct reply.
    # Let u and v be spoiled and repaired replies. Then u-v = delta false.
    spoiled = extra = Q()
    for _,_,m in panel:
        new,old = m["forced"],m["old"]
        delta = new["false_tool"]-old["false_tool"]
        h = min(new["lost"],delta+min(new["fixed"],old["false_tool"]))
        check(0<=h<=new["lost"])
        spoiled += new["lost"]
        extra += h
    return sum(n for _,n,_ in panel),spoiled,extra


def concentration(legacy,new_gain,a,c,share):
    if new_gain<0:
        return None
    n,l,h = legacy
    def lower(m):
        loss = min(m,l)+a*min(m,h)+c*m
        return share*new_gain-(1-share)*loss/n
    left,right = 0,n+1
    while right-left>1:
        mid = (left+right)//2
        if lower(mid)>=0:
            left = mid
        else:
            right = mid
    check(lower(left)>=0 and (right==n+1 or lower(right)<0))
    return left


def show(x):
    if isinstance(x,list):
        return [show(v) for v in x]
    if isinstance(x,dict):
        return {k:show(v) for k,v in x.items()}
    return str(x) if isinstance(x,Q) else x


def price(groups):
    old,new = ([(tag,n,variants["32/mixed"]) for tag,n,variants in groups[k]]
               for k in ("legacy","new"))
    adverse = vulnerable(old)
    check(gain(old,"history",Q(2),Q(1),True)==0)
    costs = []
    for a in map(Q,("0","1/2","1","2")):
        for c in map(Q,("0","1/100")):
            g = gain(new,"declared",a,c,False)
            gmin = gain(new,"declared",a,c,True)
            b = gain(old,"forced",a,c,False)
            bmin = gain(old,"forced",a,c,True)
            hist = gain(new,"history",a,c,False)
            hmin = gain(new,"history",a,c,True)
            points = []
            for r in map(Q,("1/2","1/10","1/100")):
                points.append(dict(share=r,random=threshold(g,b,r),any_mode=threshold(gmin,bmin,r),
                                   concentrated_slots=concentration(adverse,g,a,c,r)))
            costs.append(dict(a=a,c=c,declared=g,declared_min=gmin,old=b,old_min=bmin,history=hist,
                              history_min=hmin,thresholds=points))
    return dict(n_old=adverse[0],spoil=adverse[1],new_false_cap=adverse[2],prices=costs)


def run(folder):
    n = slots(read(folder,"expand_lock.json"))
    values,count = reconcile(read(folder,"expand_score.json"))
    return show(dict(training=n,verified=count,public=True,payment=False,**price(values)))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
