"""Local application adapter. Only the offline policy receives the future site label."""
from itertools import product
from pathlib import Path
import json
import os
import struct
import sys
from time import process_time_ns

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/"cell_v10b_pipe_handoff"
sys.path.insert(0,str(OLD))
from pipes import send,take,require,compact,store
from consumer import controls,members,raw_path,held,piece,verify,rebuild,load

S = 4223
D = 8399
PIECE = 4177
CAP = (8399,4223,4300)
LATE = 8399
RATE = (0,S,D)
ITEM = 9


def choices(caps,budget,reserve):
    for x in product(range(3),repeat=3):
        fee = sum(RATE[i] for i in x)
        if fee>budget or sum(x)*PIECE>reserve:
            continue
        if all(RATE[n]<=caps[i] for i,n in enumerate(x)):
            yield x,fee


def stage(policy,caps,budget,reserve,advice):
    plans = list(choices(caps,budget,reserve))
    if policy=="pair":
        plans = [(x,f) for x,f in plans if 1 not in x]
    if policy in ("pair","cheap"):
        return min(plans,key=lambda p:(-sum(p[0]),p[1],p[0]))[0]
    require(policy in ("coverage","offline"),"policy")
    futures = [advice] if policy=="offline" else range(3)
    def score(plan):
        x,fee = plan
        costs = []
        need = 4-sum(x)
        for future in futures:
            if need<=2-x[future] and RATE[need]<=LATE:
                costs.append(fee+RATE[need])
        return -len(costs),max(costs,default=0),fee,x
    return min(plans,key=score)[0]


def actor(site):
    key = Path("id").read_bytes()
    if site==3:
        history = json.loads(Path("views").read_bytes())
        final = int(Path("later").read_text())
    sys.stdout.buffer.write(b"+")
    sys.stdout.buffer.flush()
    while True:
        body = take(sys.stdin.buffer)
        if body is None:
            break
        require(body[3:35]==key and body[35]==site,"known destination")
        kind,t = chr(body[0]),int.from_bytes(body[1:3],"big")
        if kind=="V":
            reply = compact(history[str(t)][0])
        elif kind=="L":
            if t==21:
                reply = bytes([0,1])
            else:
                avail = list(enumerate(CAP)) if t==32 else [(final,LATE)]
                reply = b"".join(struct.pack(">BH",*entry) for entry in avail)
        elif kind=="M":
            reply = Path("lane").read_bytes()
        elif kind=="D":
            reply = b"".join(Path(f"job{j}").read_bytes() for j in body[36:])
        else:
            require(kind=="S" and len(body)==38 and body[36]==ITEM,"single extension")
            lane = body[37]-2*site
            require(lane in (0,1),"offered label")
            reply = Path("job9").read_bytes()[lane*PIECE:(lane+1)*PIECE]
        send(sys.stdout.buffer,reply)


def request(key,t,policy,budget,reserve,advice):
    def rpc(kind,site=3,tail=()):
        msg = kind.encode()+t.to_bytes(2,"big")+key+bytes([site])+bytes(tail)
        send(sys.stdout.buffer,msg)
        return take(sys.stdin.buffer)
    current = json.loads(rpc("V"))
    require(current["key"]==key.hex() and current["at"]==t and
            current["current"]==["current","current"],"recorded observation")
    owner,objects,parts = controls(key)
    target = members("C",owner,objects,parts)
    absent = [j for _,group in target for j,_ in group if not raw_path(parts[j]).exists()]
    require(absent==[ITEM],"first chunk changed")
    offers = dict(struct.iter_unpack(">BH",rpc("L")))
    prior = held(ITEM)
    if t==32:
        require(not prior and len(offers)==3,"initial reachability")
        wanted = stage(policy,[offers[i] for i in range(3)],budget,reserve,advice)
    else:
        (i,cap), = offers.items()
        need = 4-len(prior)
        free = 2-len([p for p in prior if p//2==i])
        ok = need<=free and RATE[need]<=cap and (policy!="pair" or need==2)
        wanted = [need if i==s and ok else 0 for s in range(3)]
    for s,n in enumerate(wanted):
        if n==0:
            continue
        labels = [k for k in (2*s,2*s+1) if k not in prior][:n]
        require(len(labels)==n and RATE[n]<=offers[s],"reachable")
        data = rpc("D",s,[ITEM]) if n==2 else rpc("S",s,[ITEM,labels[0]])
        require(len(data)==PIECE*n,"response size")
        for k,j in enumerate(labels):
            body = data[k*PIECE:(k+1)*PIECE]
            verify(body,parts[ITEM],j)
            store(piece(ITEM,j),body)
    after = held(ITEM)
    if t==32:
        require(sum(RATE[n] for n in wanted)<=budget and len(after)*PIECE<=reserve,"first contact")
    if len(after)<4:
        return ["pending" if t==32 else "late",list(after)]
    store(raw_path(parts[ITEM]),rebuild(ITEM,parts[ITEM]))
    return ["loaded",list(after),*load("C",target,parts)]


if __name__=="__main__":
    if sys.argv[1]=="actor":
        actor(int(sys.argv[2]))
    else:
        key,t,policy,b,r,a = sys.argv[1:]
        start = process_time_ns()
        result = request(bytes.fromhex(key),int(t),policy,int(b),int(r),int(a))
        fd = os.open(".",os.O_RDONLY)
        os.fsync(fd)
        os.close(fd)
        send(sys.stdout.buffer,b"X"+compact([result,process_time_ns()-start]))
