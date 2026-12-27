"""Independent geometry, compressed size, cold/warm and crossover accounting."""
from pathlib import Path
from fractions import Fraction
import argparse
import json
import lzma
import math
import struct
import zlib

from samples import KINDS,EPOCHS,Profile,need,sha

HERE=Path(__file__).resolve().parent
CHOICES=((16384,"bundle"),(16384,"page"),(1024,"page"),(1024,"bundle"))


def pinned():
    paths=[HERE/f for f in ("measure.py","samples.py","timings.py")]+sorted((HERE/"records").glob("*.json"))
    listing="".join(f"{sha(p.read_bytes())}  {p.relative_to(HERE)}\n" for p in paths)
    need(sha(listing.encode())=="179c07fa590bbc6ca5042e6c736a53f6baa7f126825edc8493f156fb58bf9378","capture")
    need(sha((HERE/"timings.json").read_bytes())==
         "a1c825d5cfd2d287dda92d81186fe668f14c83aa4d777aade49b5229c9202894","timings")


def reference(p):
    if p.kind=="fixture":
        return
    # Jump exactly twelve steps per value and derive each internal sample
    # independently by a modular power. Test the two sets of three matrices.
    mult=[pow(48271,k,2147483647) for k in range(1,13)]
    letter="e" if p.width==2 else "f"
    total=total2=0
    for changed,matrices in enumerate((p.old,p.new)):
        for i,blob in enumerate(matrices):
            state=16427+59323*i+700001*changed
            numbers=[]
            for _ in range(131072):
                s=sum(((m*state)%2147483647)//128 for m in mult)
                state=mult[-1]*state%2147483647
                numbers.append((s-100663290)*2.0**-30)
            need(blob[88:]==struct.pack("<131072"+letter,*numbers),"fixed generated values")
            if changed==0:
                rounded=struct.unpack("<131072"+letter,blob[88:])
                total+=sum(rounded)
                total2+=sum(q*q for q in rounded)
    mu=total/393216
    sigma=math.sqrt(total2/393216-mu**2)
    need(abs(mu)<0.0003 and 0.015<sigma<0.016,"finite profile")
    print(p.kind,"rounded parent mean and standard deviation",mu,sigma,flush=True)


def calculate(files,unit,mode,g,width,ids):
    pages=[f[q:q+unit] for f in files for q in range(0,len(f),unit)]
    novel=list(dict.fromkeys(p for p in pages if p not in ids))
    parts=[novel] if mode=="bundle" else [[p] for p in novel]
    off=wide=0
    for group in parts:
        raw=b"".join(group)
        size=len(lzma.compress(raw,preset=1))//2
        wide+=int(size>65535)
        start=0
        for p in group:
            ids[p]=(g,off,size,start,len(raw))
            start+=len(p)
        off+=size
    table=[ids[p] for p in pages]
    # Recover maximal consecutive decoded intervals from immutable source coordinates.
    intervals=[]
    for (origin,pos,n,offset,_),page in zip(table,pages):
        key=origin,pos,n
        if intervals and intervals[-1][0]==key and intervals[-1][2]==offset:
            intervals[-1][2]+=len(page)
            intervals[-1][3]+=1
        else:
            intervals.append([key,offset,offset+len(page),1])
    b=b"MGS2"+bytes([g,width,unit//1024,int(mode=="page")])+len(pages).to_bytes(4,"big")
    b+=b"".join(struct.pack(">HB7I",n,v,*([pos,z]*3),offset)
                for (v,pos,z),offset,_,n in intervals)
    cost=dict(raw=sum(map(len,novel)),refs=len(pages),pages=len(novel),groups=len(parts),wide=wide,
              lane=off,view=[len(b),len(zlib.compress(b,9))])
    return cost,table


def budget(table,control):
    groups={(v,pos,length,decoded) for v,pos,length,_,decoded in table}
    return [control,sum(2*n for _,_,n,_ in groups),len(groups)*2,sum(q for _,_,_,q in groups)]


def geometry(p,u,mode,r):
    need((r["kind"],r["unit"],r["mode"],r["width"])==(p.kind,u,mode,p.width),"configuration")
    need(r["versions"]==[sha(b"".join(x)) for x in p.gens.values()],"complete releases")
    ids={}
    persistent=[]
    for v,bill in zip(EPOCHS,r["pub"],strict=True):
        expected,table=calculate(p.gens[v],u,mode,v,p.width,ids)
        need(all(expected[k]==bill[k] for k in expected) and min(bill["elapsed"],bill["cpu"])>0,
             "encoded sizes")
        need(bill["blocks"]>=expected["lane"]*3+expected["view"][1],"allocation")
        if v==2:
            initial=table
            fresh=ids.copy()
        control=expected["view"][1]
        cold=r["cold"][v-2]
        need(cold[:4]==budget(table,control) and min(cold[4:])>0,"cold read")
        persistent.append([control,2*expected["lane"],2*expected["groups"],expected["raw"]])
    for got,want in zip(r["retained"],persistent+[[0]*4]*6,strict=True):
        need(got[:4]==want and min(got[4:])>0,"retained transition")
    for k,item in enumerate(r["variants"],1):
        cost,_=calculate(p.variant(k),u,mode,3,p.width,fresh.copy())
        expected=[cost["raw"],cost["pages"],cost["lane"],cost["view"][1]]
        need(item[:4]==expected and item[0]==30+8192*(k if u==1024 else 16),"density cost")
        need(all(x>0 for x in item[4:]),"density timing")
    need(len(r["variants"])==16,"all density profiles")
    meter=[r["pub"][0]["view"][1],0,0,0]
    sizes=[meter[:]]
    stride=(len(p.old[0])+u-1)//u
    seen=set()
    for i,x in p.order:
        v,pos,z,_,n=initial[i*stride+x//u]
        if pos not in seen:
            meter[1]+=2*z
            meter[2]+=2
            meter[3]+=n
            seen.add(pos)
        sizes.append(meter[:])
    for k,obs in r["scatter"]["marks"].items():
        need(obs==sizes[int(k)] and r["repeat"]["marks"][k]==[0]*4,"scalar counter")
    return sizes


def verify(kind,base,timing):
    p=Profile(kind)
    reference(p)
    expected=[]
    traffic=[]
    updates={}
    threshold=None
    markers={1,16,64,len(p.order)}
    for u,mode in CHOICES:
        r=json.loads((base/f"{kind}-{u}-{mode}.json").read_bytes())
        sizes=geometry(p,u,mode,r)
        traffic.append(tuple(sum(sum(x[:2]) for x in r[key]) for key in ("cold","retained")))
        updates[u,mode]=[2*item[2]+item[3] for item in r["variants"]]
        expected.append(sizes)
        if threshold is None:
            threshold=sum(sizes[1][:2])
        cross=None
        if mode=="page":
            costs=[sum(x[:2]) for x in sizes]
            index=next((i for i,v in enumerate(costs) if v>=threshold),None)
            if index is not None:
                cross=[index,costs[max(0,index-1)],costs[index]]
                if index>1:
                    markers.update([index-1,index])
        need(r["scatter"]["cross"]==cross,"first byte crossing")
        print(kind,u,mode,"generation 2 map plus bytes",sum(r["cold"][0][:2]),"cross",cross,flush=True)
    cutoffs=(10,0) if kind=="fixture" else (15,13)
    for mode,limit in zip(("bundle","page"),cutoffs):
        pair=zip(updates[1024,mode],updates[16384,mode],strict=True)
        for k,(fine,coarse) in enumerate(pair,1):
            need(fine<coarse if k<=limit else fine>coarse,"edit density reversal")
        print("last k saving bytes",kind,mode,limit)
    i=min(range(4),key=lambda j:traffic[j][0])
    j=min(range(4),key=lambda j:traffic[j][1])
    a=traffic[j][0]-traffic[i][0]
    b=traffic[i][1]-traffic[j][1]
    q=Fraction(a,a+b)
    need(a>0 and b>0,"opposite endpoints")
    at=[x*(1-q)+y*q for x,y in traffic]
    need(at[i]==at[j]==min(at),"no third candidate dominates the crossing")
    print("six-version mix",kind,CHOICES[i],CHOICES[j],q,float(q),flush=True)
    schedule=[(n,turn,(offset+turn)%3) for n in sorted(markers) for turn in range(3) for offset in range(3)]
    for obs,plan in zip(timing,schedule,strict=True):
        n,turn,slot=plan
        need(tuple(obs[:3])==plan and obs[3:7]==expected[slot][n] and len(obs)==11 and
             min(obs[7:])>0,"paired timing and bytes")


if __name__=="__main__":
    q=argparse.ArgumentParser()
    q.add_argument("--records",type=Path,default=HERE/"records")
    q.add_argument("--timings",type=Path,default=HERE/"timings.json")
    args=q.parse_args()
    pinned()
    samples=json.loads(args.timings.read_bytes())
    for kind in KINDS:
        verify(kind,args.records,samples[kind])
    print("PASS 12 layouts, 192 update alternatives,",sum(map(len,samples.values())),"warm/cold pairs")
