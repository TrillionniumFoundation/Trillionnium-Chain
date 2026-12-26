"""Reconcile fixed-policy counts, feedback accounts, native totals and tariff sensitivity."""
from collections import Counter
from fractions import Fraction as Q
from itertools import product
import json
from pathlib import Path
import sys

from growth_audit import pinned,require
from reserve_price import static,selective
from workflow_price import INCIDENTS,TARGETS

BASE="b40f84ff99d0085de2233c0879b165f2274d2c5e1b056219f1a4889a06aad98e"
ADAPT="aeeb070d3033beb7bfcd0f90fe2ed8c24818ff735342f068a036fafc5aa55369"
LIVE="8c545184a5d7dc230a62365c93637322072e6de2fde9bbaccfcccbff2382a406"
PRIMARY="workflow_op_128"
FOLDS={t+"_"+k:(t,k) for t,k in product(INCIDENTS,TARGETS)}
VARIANTS=tuple(a+"_"+b for a,b in product(("ordinary","workflow"),("op","no-user","no-user-op")))
STATIC=tuple(a+b for a,b in product("UTPG",repeat=2))+("flat","reply","all","learned")
RATES=("full","tools","reply","binary")
PLAN=("limit","reset","role","name","single")
ONLINE=(*PLAN,"ut","both","reply","learn")
HISTORY=("reset","role","name","single","both","learn")
CAPPED=(*PLAN,"both")
FROZEN=("limit","reset","ut","reply")
FIELDS=("fifths","calls","correct","false","wrong","miss","hits","episodes","losing","positive",
        "floor","gap","oracle","foregone","foregone_hits")
SAVED=("n","blocked","updates","crossings","addresses","zero_balance","subtractions")
ORDERS=("forward","reverse")


def require_int(row,negative=()):
    require(all(type(v) is int and (k in negative or v>=0) for k,v in row.items()),"integer counts")


def count(row):
    return {k:Q(v) if k in RATES else v for k,v in row.items()}


def measures(m,n,t,outside):
    require(set(m)==set(RATES+("hits","right_tool","wrong_name","false_tool","miss","called","fifths")),
            "static keys")
    require_int({k:v for k,v in m.items() if k not in RATES},("fifths",))
    c,w,f,l=m["right_tool"],m["wrong_name"],m["false_tool"],m["miss"]
    require(c+w+l==t and c<=t-outside and f<=n-t and m["hits"]==n-t-f+c,"support")
    require(c+f+w==m["called"] and m["fifths"]==5*c-m["called"],"call billing")
    require(all(0<=Q(m[k])<=1 for k in RATES) and Q(m["full"])<=Q(m["binary"]),"rate")


def check_static(folds,report,scope):
    require(set(folds)==set(FOLDS) and set(scope)==set(TARGETS),"six folds")
    for name,(incident,target) in FOLDS.items():
        case=folds[name]
        s=case["support"]
        require(s==scope[target]["held"][incident],"scope")
        require_int(s)
        n,t,o=s["n"],s["tools"],s["outside"]
        cap=case["upper"]
        require(0<=o<=t<=n and s["user"]<=n and s["supported"]<=s["tasks"] and
                cap["hits"]==n-o and cap["fifths"]==4*(t-o),"upper")
        require(set(case["scores"])==set(STATIC),"static policies")
        rows={k:count(v) for k,v in case["scores"].items()}
        for key,v in rows.items():
            measures(v,2*n,2*t,2*o)
            require(v["hits"]<=2*cap["hits"] and v["fifths"]<=2*cap["fifths"]
                    and v["full"]<=Q(cap["full"]) and v["tools"]<=Q(cap["tools"]),"ceiling")
            if len(key)==2:
                a,b=key
                require(all(v[k]+rows["UU"][k]==rows[a+"U"][k]+rows["U"+b][k] for k in v),"role sums")
                if not s["user"]:
                    require(v==rows["U"+b],"unsupported branch")
        require(rows["reply"]["called"]==0,"no calls")
    sums={k:sum(d["support"][k] for d in folds.values()) for k in report["support"]}
    require(sums==report["support"],"aggregate support")
    scores={k:count(v) for k,v in report["scores"].items()}
    require(set(scores)==set(STATIC),"policies")
    for name,row in scores.items():
        measures(row,2*sums["n"],2*sums["tools"],2*sums["outside"])
        for k,v in row.items():
            require(sum(Q(d["scores"][name][k]) for d in folds.values())==v*(6 if k in RATES else 1),
                    "aggregate scores")
    for k,v in report["upper"].items():
        require(sum(Q(d["upper"][k]) for d in folds.values())==Q(v)*(6 if k in RATES else Q(1,2)),"cap")
    best=max((m for m in STATIC if m!="UT"),key=lambda k:scores[k]["fifths"])
    gap=scores["UT"]["fifths"]-scores[best]["fifths"]
    wins={k:sum(d["scores"]["UT"]["fifths"]>d["scores"][k]["fifths"] for d in folds.values())
          for k in ("flat","reply","learned","all")}
    rates={k:sum(Q(d["scores"]["UT"][k])>=Q(d["scores"]["flat"][k]) for d in folds.values())
           for k in ("full","tools")}
    numeric=gap>0 and wins["flat"]==wins["reply"]==6 and all(
        scores["UT"][k]>=scores["flat"][k] for k in rates)
    compatible=all(d["roles"].get("user",0)>0 and d["outside_names"]==0 for d in scope.values())
    compatible=compatible and sums["tasks"]==sums["supported"]
    require((best,gap,wins,rates,numeric,compatible,numeric and compatible)==tuple(report[k] for k in
            ("rival","gap","wins","noninferior","numeric","observed_compatible","qualified_on_record")),
            "static qualification")
    q=static(folds,scores)
    require(q["joint"]["fifth"]==(gap>0 and wins["flat"]==wins["reply"]==6),"static repricing")
    return q


def verify_history(row,policy,n,t,episodes):
    require(set(row)==set(FIELDS) or set(row)==set(FIELDS+SAVED),"history keys")
    require_int(row,("floor","foregone","fifths"))
    r,w,f,l=row["correct"],row["wrong"],row["false"],row["miss"]
    require(r+w+l==t and f<=n-t and n-t-f+r==row["hits"],"history labels")
    require(r+w+f==row["calls"] and row["fifths"]==5*r-row["calls"],"history calls")
    require(episodes==row["episodes"] and row["losing"]+row["positive"]<=episodes and
            -row["calls"]<=row["floor"]<=0,"episodes")
    if policy in CAPPED:
        require(row["floor"]>=-2 and row["fifths"]>=-2*row["losing"]+row["positive"],"floor")
    if policy in HISTORY:
        require(row["oracle"]==row["fifths"]+row["gap"]+row["foregone"],"telescoping")
    else:
        require(row["oracle"]==0 and row["gap"]==0,"stateless")
    if policy not in CAPPED:
        require(row["foregone"]==row["foregone_hits"]==0,"no reserve")
    if "n" in row:
        require(n==row["n"] and row["zero_balance"]<=episodes and
                row["foregone"]==5*row["foregone_hits"]-row["blocked"]
                and row["foregone_hits"]<=row["blocked"],"blocked accounting")
        require(row["crossings"]<=row["gap"]<=4*row["crossings"] and
                row["crossings"]<=row["updates"],"gap bounds")
        if policy in HISTORY:
            require(row["subtractions"]==(episodes if policy=="reset" else 48) and
                    row["addresses"]<=min(row["updates"],26*row["subtractions"]),"erasure counts")
        else:
            require(not any(row[k] for k in ("updates","addresses","subtractions")),"updates")


def compatible(rows):
    a,b,c,d=(rows[k] for k in ("ut","limit","learn","both"))
    for x,y in ((a,b),(c,d)):
        require(x["correct"]==y["correct"]+y["foregone_hits"] and
                x["fifths"]==y["fifths"]+y["foregone"] and
                x["oracle"]==y["oracle"] and x["gap"]==y["gap"],"limited vs unlimited")
    for k,v in rows.items():
        require(v["correct"]<=a["correct"] and v["false"]<=a["false"] and v["wrong"]<=a["wrong"],
                "subsequence")
        if k in HISTORY and "updates" in v:
            require(v["updates"]==a["calls"],"all proposals labelled")
    require(rows["reply"]["calls"]==0,"always reply")


def check_adaptive(folds,online,native,gate):
    groups,total=online["folds"],online["summary"]
    require(set(groups)==set(FOLDS) and set(total)==set(ONLINE),"online policies")
    n=t=episodes=0
    for name,segment in groups.items():
        info=folds[name]["support"]
        dn,dt,de=2*info["n"],2*info["tools"],8*info["tasks"]
        n+=dn
        t+=dt
        episodes+=de
        require(set(segment)==set(ONLINE),"online keys")
        for k,row in segment.items():
            require(set(row)==set(FIELDS),"fold keys")
            verify_history(row,k,dn,dt,de)
        compatible(segment)
        fixed=folds[name]["scores"]["UT"]
        require(all(segment["ut"][k]==fixed[j] for k,j in zip(
            ("correct","wrong","false","miss","hits","calls","fifths"),
            ("right_tool","wrong_name","false_tool","miss","hits","called","fifths"),strict=True)),
            "fixed anchor")
    for k,row in total.items():
        require(set(row)==set(FIELDS+SAVED),"total keys")
        verify_history(row,k,n,t,episodes)
        for field in FIELDS:
            require((min if field=="floor" else sum)(d[k][field] for d in groups.values())==row[field],
                    "fold aggregations")
    compatible(total)
    require(native["n"]==n and native["episodes"]==episodes and native["streams"]==48 and
            native["requests"]==2*(n+episodes)+48 and native["updates"]==total["ut"]["calls"] and
            native["fifths"]==total["both"]["fifths"],"native aggregation")
    wins={k:sum(g["both"]["fifths"]>g[k]["fifths"] for g in groups.values()) for k in ("ut","reply")}
    overall={k:total["both"]["fifths"]>total[k]["fifths"] for k in PLAN}
    kept=2*total["both"]["correct"]>=total["ut"]["correct"]
    passed=kept and min(wins.values())==6 and all(overall.values())
    require(online["gate"]==gate==dict(by_fold=wins,overall=overall,retained=kept,passed=passed),"gate")
    q=selective(groups,total)
    require((kept and q["joint"]["fifth"])==passed,"adaptive repricing")
    return q


def review(folder):
    def get(path,pin):
        return json.loads(pinned(folder,path,pin))
    mode=get("mode_score.json",BASE)
    scope=get("mode_scope.json",mode["scope"])
    reserve=get("reserve_score.json",ADAPT)
    live=get("live_result.json",LIVE)
    require(mode["primary"]==reserve["primary"]==PRIMARY and
            mode["lock"]==reserve["frozen"]==scope["previous"] and reserve["base"]==BASE
            and live["previous"]==ADAPT,"chain")
    out={}
    totals=Counter()
    for variant,amount in product(VARIANTS,("128","all")):
        key=variant+"_"+amount
        def read(kind,manifest=mode):
            name=kind+"_"+key+".json"
            return get(name,manifest["files"][name])
        folds=read("mode")
        summary=read("outcome")
        require({k:v for k,v in summary.items() if k!="scores"}==mode["results"][key],"static index")
        out[key]=dict(static=check_static(folds,summary,scope["reports"][variant]))
        rec=read("reserve",reserve)
        for order in ORDERS:
            native=live["panels"][key][order]
            totals.update({k:native[k] for k in live["totals"]})
            out[key][order]=check_adaptive(folds,rec[order],native,reserve["gates"][key][order])
        for group in [None,*FOLDS]:
            a,b=(rec[o]["folds"][group] if group else rec[o]["summary"] for o in ORDERS)
            require(all(a[k]==b[k] for k in FROZEN),"order stability")
            require(all(a[k]["oracle"]==b[k]["oracle"] for k in HISTORY),"order oracle")
    require(dict(totals)==live["totals"] and len(live["panels"])==12,"total native work")
    require(mode["qualified"]==mode["results"][PRIMARY]["qualified_on_record"] and
            reserve["passed"]==reserve["gates"][PRIMARY]["forward"]["passed"],"main verdicts")
    return dict(pins=dict(mode=BASE,reserve=ADAPT,live=LIVE),panels=out,main=PRIMARY,
                totals=dict(totals),files=40,static_rows=12*6*20,online_rows=12*2*6*9,
                fixed_passed=mode["qualified"],history_passed=reserve["passed"])


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1])),default=str,sort_keys=True,separators=(",",":")))
