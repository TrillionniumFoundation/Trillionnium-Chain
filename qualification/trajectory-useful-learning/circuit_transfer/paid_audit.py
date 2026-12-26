"""Verify paid feedback receipts, reprice sealed outcomes and bound validation costs."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from growth_audit import pinned,require
from paid_sampling import budget
from price import envelope
from reserve_price import prices

RESULT="4eb4821b8b1f4f50143675a0befbd0a073772e8ff0b3b30664f8ed659d7a8fcc"
NATIVE="74cffd9cb54b3077a635034835b49fb4deccf3b21fb907a0f289f6c83883d77e"
PLAN="cefc556926dd37fbd36f1ed06d3a289b0b1fe49309f1c3f2b32eb88151879750"
FIXED=("stop","always","bucket","cut","cold","audit")
SAMPLE=("sample","serve","hide")
BASE=("stop","always","sample","bucket","cut")
FIELDS=("n","ok","mandatory","opportunities","improvable","chosen","probes","feedback",
        "learned","delivered","hits","probe_hits","served_hits","calls","fifths","reference")


def receipt(v,k,n):
    require(all(type(v[x]) is int and v[x]>=0 for x in FIELDS),"integer counts")
    a,b=v["opportunities"],v["improvable"]
    c,p,t=v["chosen"],v["probes"],v["feedback"]
    h,d,s=v["hits"],v["probe_hits"],v["served_hits"]
    show=k in ("sample","serve")
    require(v["n"]==n==a+v["mandatory"] and b<=a and v["reference"]==2*n,"support")
    require(t==c+p<=a and v["calls"]==2*n-a+t,"billing")
    require(h<=c and d<=p and h+d<=b and b-h-d<=a-t,"observable improvements")
    require(v["delivered"]==c+show*p and s==h+show*d and
            v["learned"]==t*int(k in ("cold","audit","serve","hide")),"feedback")
    require(v["ok"]==n-b+s and v["fifths"]==5*v["ok"]-v["calls"],"terminal")
    if k in ("stop","cold"):
        require(t==0,"no continuation")
    if k in ("always","audit"):
        require(t==a,"full observations")
    if k=="sample":
        require(c==0,"no trained actions")
    if k not in ("sample","serve","hide","audit"):
        require(p==0,"no probes")


def validate(all_rows):
    for k,m in all_rows.items():
        require(len(m["parts"])==4 and m["worst"]==min(x["fifths"] for x in m["parts"]),"four cells")
        for x in m["parts"]:
            receipt(x,k,1320)
        receipt(m["total"],k,5280)
        require(m["total"]=={j:sum(x[j] for x in m["parts"]) for j in FIELDS},"total")


def segment(rows):
    for k in ("mandatory","opportunities","improvable"):
        require(len({r[k] for r in rows.values()})==1,"common support")
    a,b=rows["serve"],rows["hide"]
    for k in FIELDS:
        if k not in ("delivered","served_hits","fifths","ok"):
            require(a[k]==b[k],"same training")
    require(a["ok"]-b["ok"]==a["probe_hits"] and a["fifths"]-b["fifths"]==5*a["probe_hits"],
            "probe pass-through")
    require(rows["cold"]==rows["stop"],"absorbing state")
    limits=prices([(k,a["ok"]-rows[k]["ok"],a["calls"]-rows[k]["calls"]) for k in BASE])
    delta=a["fifths"]-max(rows[k]["fifths"] for k in BASE)
    require((delta>0)==limits["fifth"],"tariff")
    return limits,delta


def review(folder):
    result=json.loads(pinned(folder,"paid_result.json",RESULT))
    native=json.loads(pinned(folder,"observed_result.json",NATIVE))
    require(result["plan"]==PLAN and len(result["files"])==18,"plan")
    receipt(result["calibration"]["source"],"always",2640)
    def get(name,expected):
        v=json.loads(pinned(folder,name,result["files"][name]))
        require(set(v)==set(expected),"coverage")
        validate(v)
        return v
    billed=Counter()
    hia=Counter()
    panels={}
    for order in ("forward","reverse"):
        fixed=get("paid_"+order+"_fixed.json",FIXED)
        for r in fixed.values():
            billed.update(r["total"])
        for seed in range(8):
            key=order+"_"+str(seed)
            name="paid_"+key+".json"
            trials=get(name,SAMPLE)
            for r in trials.values():
                billed.update(r["total"])
            combined={**fixed,**trials}
            total={k:v["total"] for k,v in combined.items()}
            block=trials["serve"]
            payload=(json.dumps(block["parts"],sort_keys=True,separators=(",",":"))+"\n").encode()
            require(native["parts"][name]==sha256(payload).hexdigest(),"native outcomes")
            m=total["serve"]
            hia.update({k:m[k] for k in ("n","calls","reference","chosen","probes","ok","fifths")})
            hia.update(dict(streams=4,decisions=m["opportunities"],updates=m["feedback"],
                       missing=m["opportunities"]-m["feedback"],requests=4*m["opportunities"]+4))
            main,delta=segment(total)
            limits=[]
            gaps=[]
            for i in range(4):
                rows={k:v["parts"][i] for k,v in combined.items()}
                require(rows["serve"]["path"]==rows["hide"]["path"],"path match")
                bound,d=segment(rows)
                limits.append(bound)
                gaps.append(d)
            gate=dict(total=delta,parts=gaps,passed=min(delta,*gaps)>0)
            require(gate==result["gates"][key],"decision")
            panels[key]=dict(prices=main,eligible_shards=sum(x["feasible"] for x in limits),
                gap=gate,envelope=envelope({k:(total[k]["ok"],total[k]["calls"]) for k in (*BASE,"serve")}),
                released=m["probe_hits"])
            if key=="forward_0":
                checks={k:budget(total[k]) for k in ("serve","cut","bucket")}
    require({k:billed[k] for k in ("n","reference","calls")}==result["evaluation"] and
            billed["calls"]+5280==result["simulator_calls"],"live work")
    require(dict(hia)==native["totals"] and len(native["parts"])==16,"HIA aggregate")
    return dict(result=RESULT,native=NATIVE,plan=PLAN,files=20,panels=panels,validation=checks,
                evaluation=result["evaluation"],native_work=dict(hia))


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1])),default=str,sort_keys=True,separators=(",",":")))
