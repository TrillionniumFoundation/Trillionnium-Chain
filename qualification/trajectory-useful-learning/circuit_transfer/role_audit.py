"""Independent exact arithmetic on per-role counts. No import of producer code."""
from fractions import Fraction as Q
from itertools import product
import json
from pathlib import Path
import sys

from growth_audit import pinned,require
from workflow_price import PILOTS,INCIDENTS,TARGETS,PANELS
from role_tariff import separate

MAIN="80c6a45b2d9b1385d7fe38434710eda164811824e6027335fca2a3ab0c378c0e"
PLAN="b6eb1a59cd1e64323204a84f5a2430d3c4d32d7b680a5b3413bdc04e7266d667"
CODE="UTPG"
ROUTES=tuple(a+b for a,b in product(CODE,repeat=2))
COUNTS=("n","targets","hits","right_tool","false_tool","wrong_name","miss")
RATES=("full","tools","reply","binary")
METRICS=(*RATES,*COUNTS[2:])
PAIRS=("vs_flat","vs_learned")
LABELS=("gains","losses","lost_name","fixed_name")


def train_record(record,amount):
    tasks,n=record["tasks"],record["rows"]
    require(2<=tasks<=n and (n==128 if amount=="128" else n>128),"size")
    require(record["search"]==4*tasks and record["study_refits"]==6,"fits")
    roles=record["selection"]
    require(len(roles)==2 and sum(a["n"] for a in roles)==n,"coverage")
    selection=""
    for data in roles:
        scores=data["scores"]
        require(0<data["tasks"]<=min(tasks,data["n"]) and set(scores)==set(CODE)
                and all(0<=Q(r)<=1 for r in scores.values()),"selection")
        selection+=max(CODE,key=lambda k:Q(scores[k]))
    heads=len(set(selection))
    require(selection==record["route"] and heads==record["refit_required"] and
            record["retained_weights"]==heads*129*14 and record["per_row_weights"]==129*14,"head count")
    return selection


def rows(m,flat,self_choice):
    require(set(m)==set(COUNTS+RATES+PAIRS),"fields")
    require(all(type(m[k]) is int and m[k]>=0 for k in COUNTS),"counts")
    n,t,h,r,f,w,l=(m[k] for k in COUNTS)
    require(0<=t<=n and r+w+l==t and f<=n-t and h==r+n-t-f,"labels")
    out={k:m[k] for k in COUNTS}
    for k in RATES:
        out[k]=Q(m[k])
        require(0<=out[k]<=1,"rate")
    require(out["full"]<=out["binary"],"binary")
    for k,old in zip(PAIRS,(flat,self_choice),strict=True):
        a=m[k]
        require(len(a)==4 and all(type(x) is int and x>=0 for x in a),"changes")
        gain,loss,lost_name,fixed_name=a
        require(gain-loss==h-old["hits"] and gain<=min(h,n-old["hits"])
                and loss<=min(old["hits"],n-h) and lost_name<=min(loss,old["right_tool"],w)
                and fixed_name<=min(gain,r,old["wrong_name"]),"paired counts")
        if m is old:
            require(not any(a),"self")
        out.update({k+"_"+j:v for j,v in zip(LABELS,a,strict=True)})
    return out


def combine(a,b,sign=1):
    require(set(a)==set(b),"keys")
    return {k:a[k]+sign*b[k] for k in a}


def pool(items):
    values=list(items)
    require(len(values)>0 and all(set(v)==set(values[0]) for v in values),"panels")
    return {k:sum(v[k] for v in values) for k in values[0]}


def mean(items):
    values=list(items)
    return {k:Q(v,len(values)) for k,v in pool(values).items()}


def match(computed,target):
    require(set(target)==set(METRICS) and all(computed[k]==Q(target[k]) for k in METRICS),"agreement")


def rebuild(x,y):
    routes={a+b:combine(x[a],y[b]) for a,b in product(CODE,repeat=2)}
    # Seven routes suffice for additive data. Validate all nine reconstructions exactly.
    star={k:r for k,r in routes.items() if "U" in k}
    require(len(star)==7,"basis")
    for a,b in product(CODE,repeat=2):
        require(combine(combine(star[a+"U"],star["U"+b]),star["UU"],-1)==routes[a+b],"rectangle")
    return routes


def student(records,ref,route,n,targets,users):
    require(len(records)==2 and route in ROUTES,"two triggers")
    plain=("flat","reply","all")
    tables=[]
    for index,group in enumerate(records):
        require(set(group)==set(CODE)|set(plain),"roster")
        side={k:rows(v,group["flat"],group[route[index]]) for k,v in group.items()}
        require(all(v["n"]==(users if index==0 else n-users) and
                    v["targets"]==side["flat"]["targets"] for v in side.values()),"support")
        tables.append(side)
    x,y=tables
    require(x["flat"]["targets"]+y["flat"]["targets"]==targets,"target coverage")
    z=rebuild(x,y)
    z.update({k:combine(x[k],y[k]) for k in plain})
    z.update(learned=z[route],typed=z["UT"],change_user=z["U"+route[1]],change_tool=z[route[0]+"T"])
    require(combine(z["change_user"],z["change_tool"])==combine(z["learned"],z["UT"]),"margins")
    z["uniform"]=mean(z[k] for k in ROUTES)
    z["matched"]=mean(z[k] for k in ROUTES if len(set(k))==len(set(route)))
    require(z["matched"]==z["uniform"],"matched")
    for k in CODE:
        z[k]=z[k+k]
    require(set(ref)==set(CODE)|set(plain)|{"matched","uniform","typed","learned"},"controls")
    for k,r in ref.items():
        match(z[k],r)
    return z


def fold(items,ref):
    v={k:mean(d[k] for d in items) for k in items[0]}
    for k,r in ref["means"].items():
        match(v[k],r)
    win={k:v["learned"]["full"]>v[k]["full"] for k in ("flat","reply","typed","uniform","matched")}
    win["tools"]=v["learned"]["tools"]>=v["flat"]["tools"]
    win["joint"]=all(win.values())
    require(win==ref["flags"],"decision")
    return v,win


def frontier(data):
    def objectives(item):
        return item["right_tool"],-item["false_tool"],-item["wrong_name"],-item["miss"],item["full"]
    metrics={k:objectives(data[k]) for k in ROUTES}
    return sorted(k for k,v in metrics.items() if not any(
        u!=v and all(a>=b for a,b in zip(u,v,strict=True)) for u in metrics.values()))


def summarize(results,panel,ref):
    require(len(results)==6,"folds")
    folds=[v for v,w in results]
    wins={k:sum(w[k] for v,w in results) for k in results[0][1]}
    require(wins==ref["wins"] and sum(v["flat"]["n"] for v in folds)==ref["n"],"summary")
    table={}
    for k in folds[0]:
        # Aggregate integer counts for both pilots. Retain the original six-fold rate.
        total=pool(v[k] for v in folds)
        if k in ref["means"]:
            match(mean(v[k] for v in folds),ref["means"][k])
            require(total["hits"]==Q(ref["hits"][k]),"hits")
        table[k]={f:(z/6 if f in RATES else z*2) for f,z in total.items()}
    fixed={k:table[k] for k in ROUTES}
    require(all(v[j].denominator==1 for v in fixed.values() for j in COUNTS),"arity")
    peak=max(ROUTES,key=lambda k:fixed[k]["full"])
    best_folds=[max(ROUTES,key=lambda k:v[k]["full"]) for v in folds]
    best=sum(v[k]["full"] for k,v in zip(best_folds,folds,strict=True))/6
    require(best>=fixed[peak]["full"],"oracle")
    delta=[v["learned"]["full"]-v["UT"]["full"] for v in folds]
    diff={k:table[k]["full"]-table["learned"]["full"] for k in ("UT","change_user","change_tool")}
    require(diff["UT"]==diff["change_user"]+diff["change_tool"] and sum(delta)==-6*diff["UT"],"linear")
    prices={}
    for k in ("learned","UT","flat"):
        rivals={j:v for j,v in fixed.items() if j!=k}
        if k!="flat":
            prices[k+"_vs_flat"]=separate(table[k],{"flat":table["flat"]})
        prices[k+"_vs_fixed"]=separate(table[k],rivals)
    prices["learned_vs_UT"]=separate(table["learned"],{"UT":table["UT"]})
    show=(*ROUTES,"learned","flat","reply","all","change_user","change_tool")
    stats={k:{j:int(table[k][j]) for j in COUNTS} | {"full":table[k]["full"],"tools":table[k]["tools"]}
           for k in show}
    change={k:{p:[int(table[k][p+"_"+v]) for v in LABELS] for p in PAIRS}
            for k in ("UT","learned","flat","change_user","change_tool")}
    return dict(panel=panel,counts=stats,paired=change,prices=prices,frontier=frontier(fixed),
                best=peak,by_fold=best_folds,oracle=best,wins=wins,learned_minus_fixed=delta,
                worst=min(delta),replacement=diff)


def roster():
    return [k for k in (*ROUTES,"flat","all","learned","reply") if k!="UT"]


def terms(table):
    from role_tariff import diff,payoff
    v=payoff(table["UT"])
    return {k:diff(v,payoff(table[k])) for k in roster()}


def survey(summaries,panels):
    # Exploratory follow-up. Include abstention, require one common call fee.
    c=Q(1,5)
    intervals={}
    bounds=[]
    records={}
    for key,a in summaries.items():
        d=terms(a["counts"])
        require(all(row[3] or row[0]>0 for row in d.values()),"zero-slope tie")
        lo=max((-Q(r,t),name) for name,(r,f,w,t) in d.items() if t>0)
        hi=min((-Q(r,t),name) for name,(r,f,w,t) in d.items() if t<0)
        require(0<=lo[0]<c<hi[0],"witness")
        intervals[key]=dict(low=lo,high=hi)
        # For both error penalties between zero and h, charge the worst corner independently.
        for name,(r,f,w,t) in d.items():
            b=r+c*t
            require(b>0,"base tariff")
            z=min(0,f)+min(0,w)
            if z<0:
                bounds.append((-b/z,key,name))
        records[key]=[]
        for v,flags in panels[key]:
            gap=terms(v)
            m,k=min(((r+c*t)*2,name) for name,(r,f,w,t) in gap.items())
            records[key].append(dict(margin=m,rival=k,beats_none=gap["reply"][0]+c*gap["reply"][3]>0))
    h,weak,rival=min(bounds)
    low=max(v["low"][0] for v in intervals.values())
    high=min(v["high"][0] for v in intervals.values())
    for a in summaries.values():
        for r,f,w,t in terms(a["counts"]).values():
            require(all(r+c*t+f*i+w*j>=0 for i,j in product((0,h),repeat=2)),"corner")
    return dict(panels=intervals,common=[low,high],fee=c,supremum=h,tie=[weak,rival],folds=records)


def review(folder):
    pinned(Path(__file__).resolve().parent,"ROLE_PLAN.md",PLAN)
    index=json.loads(pinned(folder,"parts_index.json",MAIN))
    score=json.loads(pinned(folder,"roles_score.json",index["parent"]))
    require(index["lock"]==score["lock"],"lock")
    lock=json.loads(pinned(folder,"roles_lock.json",index["lock"]))
    for name in ("roles_eval.py","roles_input.py","roles_fit.py"):
        pinned(folder,name,lock["code"][name])
    pinned(folder,"roles_parts.py",index["script"])
    selected={k:train_record(v,k.rsplit("_",1)[-1]) for k,v in lock["records"].items()}
    require(len(selected)==12 and len(score["files"])==len(index["files"])==6,"size")
    panels={k:[] for k in PANELS}
    for topic,teacher in product(INCIDENTS,TARGETS):
        tail=topic+"_"+teacher+".json"
        prior="roles_"+tail
        released="parts_"+tail
        ref=json.loads(pinned(folder,prior,score["files"][prior]))
        parts=json.loads(pinned(folder,released,index["files"][released]))
        require(set(parts)==set(ref)==set(PANELS),"panels")
        for panel in PANELS:
            size=panel.rsplit("_",1)[-1]
            r=ref[panel]
            require(set(r["by_pilot"])==set(parts[panel])==set(PILOTS),"pilots")
            agents=[student(parts[panel][pilot],r["by_pilot"][pilot],selected[topic+"_"+pilot+"_"+size],
                            r["n"],r["tools"],r["user"]) for pilot in PILOTS]
            panels[panel].append(fold(agents,r))
    summaries={k:summarize(v,k,score["panels"][k]) for k,v in panels.items()}
    require((summaries["workflow_128"]["wins"]["joint"]==6)==score["passed"],"main result")
    cost={amount:{k:sum(v[k] for label,v in lock["records"].items() if label.endswith("_"+amount))
                  for k in ("search","refit_required","retained_weights","study_refits")}
          for amount in ("128","all")}
    return dict(panels=summaries,followup=survey(summaries,panels),source=MAIN,plan=PLAN,selection=selected,training=cost,
                rectangles=4*6*2*9,lock=score["lock"],fetched=19)


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1])),default=str,sort_keys=True,separators=(",",":")))
