"""Recompute costs from publisher byte assignments. No client parser is imported."""
from pathlib import Path
import argparse
import json
import lzma
from choose_local import costs,quote,intervals
from placement import Profile,Planner,KINDS,EPOCHS,KEYS,STATIC,need,sha

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"cell_matrix_weight_profiles"/"records"
PAGE=8*16384


def read(p):
    return json.loads(p.read_bytes())


def location(planner,name):
    unit=16384 if name.startswith("16") else 1024
    modes=name[-1]*6 if name in STATIC else name
    point={}
    decode={}
    for v,m in zip(EPOCHS,modes):
        bank=planner.bank[unit,v,m]
        point.update(bank.addresses)
        for a in set(x[:3] for x in bank.addresses.values()):
            _,pos,n=a
            decode[a]=lzma.decompress(bank.lane[2*pos:2*(pos+n)])
    views={}
    costs={}
    for g,files in planner.p.gens.items():
        raw={}
        for member,body in enumerate(files):
            for p in range(0,len(body),1024):
                start=p//unit*unit
                v,j,n,k=point[body[start:start+unit]]
                k+=p-start
                actual=body[p:p+1024]
                need(actual==decode[v,j,n][k:k+len(actual)],"published extent")
                raw[member,p]=(v,j,n,k)
                costs[v,j,n,k]=len(actual)
        views[g]=raw
    return views,costs,{k:len(x) for k,x in decode.items()}


def legacy(p,name,maps,data):
    unit=16384 if name.startswith("16") else 1024
    mode="page" if name[-1]=="P" else "bundle"
    orig=read(OLD/f"{p.kind}-{unit}-{mode}.json")
    for v,fields in zip(EPOCHS,orig["pub"],strict=True):
        need([len(data[v])//2,len(maps[v])]==[fields["lane"],fields["view"][1]],"earlier counters")
        need(orig["versions"][v-2]==sha(b"".join(p.gens[v])),"earlier outputs")


def holders(v,phase):
    if phase=="bench":
        return [0,1,2]
    if v==4:
        return [1] if phase=="save" else [2]
    return [(v+1)%3,v%3]


def simulate(obs,phase,policy,g,request,price,cache,half,outputs,p,merged=True):
    views,raw,decoded,maps=price
    files=p.gens[g]
    full=views[g]
    by_request={"one":[(0,PAGE)],"all":list(full),
                "mixed":[(0,PAGE),(0,PAGE+2048),(1,PAGE),(2,PAGE),(3,0),(4,0)],
                "matrix":[k for k in full if k[0] not in (1,2)]}
    keys=by_request[request]
    wants={full[k] for k in keys}
    new=wants-cache
    if phase in ("fresh","save"):
        delay={k for k in new if k[0]==4}
    else:
        delay=set()
    complete=new-delay
    sources=[0]*3
    count=roles=0
    starts=set()
    ends=set()
    for v,j,n in set(k[:3] for k in new):
        for site in sorted(holders(v,phase))[:2]:
            sources[site]+=n
            starts.add((site,v,j))
            ends.add((site,v,j+n))
            count+=1
            roles|=1<<(3*(v-2)+(site+v)%3)
        if phase=="resume" and v==4:
            need((v,j,n) in half,"prior lane")
            half.remove((v,j,n))
    calls=len(starts-ends) if merged else count
    half.update(k[:3] for k in delay)
    cache.update(complete)
    if policy=="none":
        cache.clear()
    if policy=="one":
        cache.intersection_update([full[0,PAGE]])
    if policy=="last":
        cache.intersection_update(wants)
    tag=None
    if not delay:
        tag=f"{g}-{request}"
        output=b"".join(files[m][k:k+1024] for m,k in keys)
        need(sha(output)==outputs[tag],"exact output")
    total=sum(decoded[a] for a in set(k[:3] for k in complete))
    expected=[g,request,168,len(maps[g]),*sources,count,calls,roles,total,len(wants)-len(new),
              len(delay),sum(raw[k] for k in cache),sum(k[2] for k in half),len(cache),len(half),tag]
    need(obs[:-2]==expected and min(obs[-2:])>0,(obs,expected))


def ledger(r,name,plan):
    p=plan.p
    need(r["kind"]==p.kind and r["name"]==name,"layout")
    _,(_,_,views,data)=plan.plan(name)
    if name in STATIC:
        legacy(p,name,views,data)
    price=(*location(plan,name),views)
    for phase in ("bench","save","fresh","resume"):
        if phase!="resume":
            used=168+sum(3*len(views[g])+len(holders(g,phase))*len(data[g])//2 for g in EPOCHS)
            amount,allocated=r[phase+"sites"]
            need(used==amount and allocated>=amount,"site capacity")
        cpu,wall,outer=r[phase]["time"]
        need(min(cpu,wall)>0 and outer>=wall,"clock")
    for method in ("one","last","union","none"):
        cache=set()
        for row,g in zip(r["bench"][method],(2,3,4,5,6,7,5,2),strict=True):
            simulate(row,"bench",method,g,"all",price,cache,set(),r["outputs"],p)
    demands=[(g,t) for g in (5,7) for t in ("one","matrix","mixed")]
    for row,(g,ask) in zip(r["bench"]["sub"],demands,strict=True):
        simulate(row,"bench","none",g,ask,price,set(),set(),r["outputs"],p)
    for row,g in zip(r["bench"]["calls"],(5,7),strict=True):
        simulate(row,"bench","none",g,"all",price,set(),set(),r["outputs"],p,False)
    for phase in ("fresh","save","resume"):
        if phase!="resume":
            cache,half=set(),set()
        goals=(4,) if phase!="resume" else (4,5,7,4)
        for row,g in zip(r[phase]["jobs"],goals,strict=True):
            simulate(row,phase,"union",g,"all",price,cache,half,r["outputs"],p)
        if phase=="save":
            file,allocated=r[phase]["write"]
            length=12+sum(price[1][k]+15 for k in cache)+sum(k[2]+10 for k in half)
            need(length==file==r["resume"]["read"] and allocated>=file,"checkpoint bytes")
    need(not half and len(r["outputs"])==12,"all recovered")
    # The two partial requests together load exactly the two-lane total for G4.
    pair=[r[phase]["jobs"][0] for phase in ("save","resume")]
    need(sum(sum(t[4:7]) for t in pair)==sum(r["bench"]["none"][2][4:7]),"no repeat lane")


def verify(p,cal,records):
    pp=Planner(p)
    cards=read(cal/f"{p.kind}.json")
    selection,options=pp.calibrate()
    need(tuple(cards["cards"])==KEYS and cards["cards"]==options and cards["selected"]==selection,
         "all publisher candidates")
    need(cards["scale"]==pp.den and min(cards["ns"])>0,"calibration")
    def objective(k):
        a,b,c=options[k]
        return pp.den*a+pp.den*b+c
    need(all(objective(selection)<=objective(k) for k in options),"minimized")
    lines=costs(cards)
    need(quote(lines,1,1)[0]==selection,"default selector")
    last=0
    for lo,hi,name in intervals(lines):
        need(lo==last and (hi is None or hi>lo),"complete partition")
        for point in (lo,(lo+hi)/2 if hi else lo+1,hi if hi else lo+2):
            t,x,y=lines[name]
            need(quote(lines,point,point)[1]==t+point*(x+y),"candidate boundary")
        last=hi
    need(last is None,"unbounded workload")
    rows=list(dict.fromkeys((*STATIC,selection)))
    for name in rows:
        r=read(records/f"{p.kind}-{name}.json")
        ledger(r,name,pp)
        need(sum(sum(x[2:7]) for x in r["bench"]["none"][:6])==options[name][1],
             "full calibration matches reads")
    print(p.kind,selection,round(objective(selection)/pp.den,2),len(rows),"layouts",flush=True)
    return len(rows)


if __name__=="__main__":
    q=argparse.ArgumentParser()
    q.add_argument("--records",type=Path,default=HERE/"records")
    q.add_argument("--cal",type=Path,default=HERE/"calibration")
    a=q.parse_args()
    total=sum(verify(Profile(kind),a.cal,a.records) for kind in KINDS)
    print("PASS",total,"layouts",total*46,"requests",total*2,"deferrals",total,"reopens")
