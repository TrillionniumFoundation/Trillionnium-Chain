"""Read-only, standard-library check of tensors, learning, selection, bytes and capacity."""
import argparse
from collections import Counter
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics
import struct

from model import BASE,compact,inventory,pieces,release

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
NATIVE=("pq/content.rs","version_retention/owner.rs","version_retention/inventory.rs",
        "residency.rs","residency/release_selection.rs","release_snapshot.rs",
        "residency/tensor.rs","tensor.rs","bep52.rs","bep52_peer.rs","bep52_peer/dht.rs",
        "bep52_peer/dht/lookup.rs","version.rs","version_content.rs")


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tensor(file,rows,cols):
    blob=file["data"]
    length,=struct.unpack_from("<Q",blob,0)
    header=json.loads(blob[8:8+length])
    count=rows*cols
    check(header=={"weight":{"dtype":"F32","shape":[rows,cols],"data_offsets":[0,4*count]}},
          "dense shape or type")
    values=struct.unpack(f"<{count}f",blob[8+length:])
    return [values[j:j+cols] for j in range(0,count,cols)]


def dot(x,y):
    return math.fsum(a*b for a,b in zip(x,y,strict=True))


def predictions(files,generation,training=False):
    rules=json.loads(files[3]["data"])
    env=json.loads(files[4]["data"])
    check(rules==dict(profile="dense-relu-v1",encoder=0,old=1,new=2),"task routing")
    check(env==dict(generation=generation,divisor=1024,dtype="F32"),"version-specific environment")
    layer=tensor(files[0],4,1024)
    heads=[tensor(f,1,4)[0] for f in files[1:3]]
    values=(-1,1) if training else (-4,-3,3,4)
    for a,b in itertools.product(values,repeat=2):
        # Independently construct the sixteen-column periodic design and repeat it.
        period=[a*(-1)**i + b*(-1)**(i//2) + (-1)**(i//4) + 2*(-1)**(i//8)
                for i in range(16)]
        inputs=period*64
        hidden=[max(0.,dot(row,inputs)/env["divisor"]) for row in layer]
        check(hidden==[max(0,t) for t in (a,-a,b,-b)],"orthogonal projection")
        yield a,b,hidden,[dot(h,hidden) for h in heads]


def evaluation(files,generation):
    hidden,scores,correct=[],[],[0,0]
    for a,b,features,outputs in predictions(files,generation):
        hidden.append(features)
        scores.append(outputs)
        for k,label in enumerate([a,b]):
            correct[k]+=int((outputs[k]>0)==(label>0))
    return dict(hidden=hidden,scores=scores,correct=correct)


def update(files,rate):
    rows=[[a,b,h,out[1],out[1]-b] for a,b,h,out in predictions(files,2,True)]
    grad=[statistics.mean(row[2][j]*row[4] for row in rows) for j in range(4)]
    initial=list(tensor(files[2],1,4)[0])
    result=[w-rate*g for w,g in zip(initial,grad)]
    check(initial!=result,"real parameter change")
    return dict(initial=initial,gradient=grad,step=rate,update=result,training=rows)


def state(files):
    size,unique,_=inventory(files)
    return [size+32*unique+sum(len(f["wire"])+32 for f in files),unique,len(files)]


def authorization(g,now):
    return [g,now,1,16732,6]


def transfer(row,files,owner,existing,totals):
    mode=row["mode"]
    count=2 if mode=="reuse" else 5
    route,seeds,events=row["udp"],row["seeds"],row["events"]
    ports=route+[s["port"] for s in seeds.values()]
    check(len(route)==2 and len(seeds)==count and len(set(ports))==count+2
          and all(0<p<=65535 for p in ports), "distinct closed endpoints")
    check([len(e) for e in events]==[count,count],"bounded UDP and TCP participants")
    check(row["owner_json_bytes"]==len(compact(owner)),"out-of-band owner size")
    receipt=row["report"]
    generation=owner["generation"]
    check([receipt[k] for k in ("n","tcv2","cts1")]==[generation,owner["tcv2"],owner["cts1"]],
          "release pins")
    check(receipt["authorized"]==authorization(generation,120 if mode=="origin" else 122),
          "CPV4 authorization on reception")
    check((receipt["before"],receipt["after"])==(state(existing),state(existing+files)),
          "cache accounting")
    seen={part for f in existing for part in pieces(f["data"])}
    sessions=[[0]*5 for _ in range(3)]
    members=[]
    event=0
    for index,f in sorted(enumerate(files),key=lambda x:x[1]["key"]):
        slot=[0,1,1,0,2][index]
        session=sessions[slot]
        session[4]+=1
        chunks=pieces(f["data"])
        need=[p for p in chunks if p not in seen]
        payload=sum(map(len,need))
        seen.update(chunks)
        endpoint=None
        if need:
            topic=f["magnet"][-64:-24]
            seed=seeds[topic]
            check(seed["magnet"]==f["magnet"] and seed["id"]==f["key"].hex(),"supplied object")
            size,n,_=state([f])
            check(seed["cas"]==dict(files=1,logical=size,chunks=n),"separate source CAS")
            endpoint=seed["port"]
            for hop,target in enumerate([route[1],endpoint]):
                reply=(109,90)[hop]
                check(events[hop][event]==[topic,target,108,reply],"topic and route")
                session[0]+=1
                session[2]+=reply
                session[3]+=108
            event+=1
            opposite=seed["usage"]
            check([opposite[k] for k in ("tcp","udp","complete","rx_msg","tx_msg")]==
                  [1,0,0,5+len(need),4+len(need)],"TCP frames including seed EOF")
            check(opposite["tx"]>payload and opposite["rx"]>0,"TCP byte framing")
            session[1]+=1
            session[2]+=opposite["tx"]
            session[3]+=opposite["rx"]
        members.append([slot,f["key"].hex(),route if need else [],endpoint,
                        len(chunks)-len(need),len(need),payload])
    check(receipt["members"]==members and receipt["sessions"]==sessions and event==count,
          "component reports vs opposite socket totals")
    check(all(r[0]+r[1]<=cap for r,cap in zip(sessions,[6,6,3])),"original component budgets")
    parts=[sum(m[-1] for m in members)]+[sum(s[i] for s in sessions) for i in range(4)]
    check(parts==([131,4,2,1209,744] if mode=="reuse" else [16732,10,5,19443,1877]),
          "payload, UDP, TCP, received and sent bytes")
    totals.update(dict(zip(("payload","udp","tcp","rx","tx"),parts)))
    check(0<receipt["elapsed_ns"]<20_000_000_000,"bounded transfer")
    return receipt["elapsed_ns"]


def compare(record,owners,base,child,clock,hot):
    improved=child["correct"][1]>base["correct"][1]
    check(all(a[0]==b[0] for a,b in zip(base["scores"],child["scores"])),"legacy scores unchanged")
    selected=owners[int(improved)]
    expected={"before":base,"held":base,"proposed":child,"selected":child if improved else base,
              "generation":selected["generation"],"snapshot":selected["cts1"],"changed":improved,
              "revision":1+int(improved),"pool":[[16732,6,6,2],[16863,8,12,4],[16732,6,6,2]],
              "authorization":[authorization(x["generation"],clock) for x in owners]}
    check({k:v for k,v in record.items() if k!="hot"}==expected,
          "every held/current logit, hidden vector, selection and resident limit")
    perf=record["hot"]
    check([perf[k] for k in ("batches","inputs","outputs")]==[8,128,256]
          and 0<perf["elapsed_ns"]<20_000_000_000,"hot inference window")
    hot.append(perf["elapsed_ns"])


def trial(row,arm,order,totals,hot,paired):
    gen,rate=(3,2.) if arm=="normal" else (4,.125)
    check(row["arm"]==arm and row["issued"]==[{"issued":2},{"issued":gen}],"issuance")
    a,parent=release(2)
    learning=update(a,rate)
    b,child=release(gen,learning["update"],bytes.fromhex(parent["root"]))
    base_eval,child_eval=evaluation(a,2),evaluation(b,gen)
    check(base_eval["correct"]==[16,8] and child_eval["correct"]==
          ([16,16] if arm=="normal" else [16,8]),"synthetic task outcomes")
    check(row["training"]==dict(authorized=authorization(2,121),before=base_eval,training=learning,
                                pool=[*inventory(a),2],revision=1),"gradient, update and original logits")
    check([i for i,(x,y) in enumerate(zip(a,b)) if x["data"]!=y["data"]]==[2,4],
          "only the new head and runtime change")
    check(inventory(a+b)==[16863,8,12] and state(a+b)==[20201,8,10],"union accounting")
    check(row["origin"]["mode"]=="origin","first release")
    transfer(row["origin"],a,parent,[],totals)
    check([x["mode"] for x in row["paired"]]==order, "paired scheduling")
    durations={x["mode"]:transfer(x,b,child,a if x["mode"]=="reuse" else [],totals)
               for x in row["paired"]}
    paired.append(durations)
    check(row["cold"]==dict(authorized=authorization(gen,123),result=child_eval,pool=[*inventory(b),2]),
          "independent cold candidate forward")
    compare(row["live"],[parent,child],base_eval,child_eval,124,hot)
    per_release=sum((len(f["data"])+4095)//4096*4096 for f in a)
    check(per_release==36864,"aligned object slots")
    history=[[2,1,0,36864,0,16732,5],[4,2,0,73728,0,33464,10]]
    check(row["retention"]==dict(inventory=history,authorized=[authorization(n,125) for n in (2,gen)]),
          "retention inventory and checks")
    restored=row["restored"]
    check(restored["empty"]==[0,0,0] and restored["after"]==state(a+b)
          and restored["inventory"]==history[-1],"empty-cache restart")
    compare(restored["evaluation"],[parent,child],base_eval,child_eval,126,hot)
    totals.update(trials=1,switched=int(row["live"]["changed"]),held=int(not row["live"]["changed"]),
                  # Four reports per comparison plus baseline and matched cold reports.
                  checked_activation_values=10*16*4,checked_scores=10*16*2,
                  cpv4_scans=11,cpv4_reserved_bytes=11*16732)


def verify(directory):
    meta=json.loads((directory/"metadata.json").read_text())
    check(meta["source"]=="660e56ddb933c9a30740599d86ea932d07dc6f5e","source revision")
    check(meta["lock"]=="86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e","lock")
    if meta["libraries"] is not None:
        check(meta["libraries"]["trnm_data_availability"]==
              "54e5b0d859e35b72c23244274600e5eb227f395e12481e00b2b30ccb0dd0dbf4","baseline")
    check(meta["probe"]=={f:digest(HERE/f) for f in ("run.py","model.py","inference.rs","forward.rs")},
          "probe digest")
    check(meta["previous"]=={f:digest(BASE/f) for f in ("run.py","fixture.py","retrieve.rs")},
          "peer digest")
    if (ROOT/"trillionnium").exists():
        src=ROOT/"trillionnium/crates/trnm-data-availability/src/cell"
        check(meta["native"]=={n:digest(src/n) for n in NATIVE}
              and digest(ROOT/"trillionnium/Cargo.lock")==meta["lock"],"native source comparison")
    check(set(meta["records"])=={f"pair-{i}.jsonl" for i in range(1,5)},"four pairs")
    totals,hot,paired=Counter(),[],[]
    for i,(name,fingerprint) in enumerate(sorted(meta["records"].items())):
        path=directory/name
        check(digest(path)==fingerprint,"record fingerprint")
        order=("normal","small") if i%2==0 else ("small","normal")
        for raw,arm in zip(path.read_text().splitlines(),order,strict=True):
            steps=["cold","reuse"] if (i<2)==(arm=="normal") else ["reuse","cold"]
            trial(json.loads(raw),arm,steps,totals,hot,paired)
    metrics={"median_hot_inputs_s":round(statistics.median(128e9/n for n in hot),1),
             "hot_windows":len(hot),"hot_inputs":len(hot)*128,
             "paired_reuse_faster":sum(d["reuse"]<d["cold"] for d in paired)}
    for name in ("cold","reuse"):
        metrics[name+"_median_ms"]=round(statistics.median(d[name] for d in paired)/1e6,3)
    print(json.dumps(dict(status="PASS",**totals,**metrics),sort_keys=True))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path,nargs="?",default=HERE/"records")
    verify(parser.parse_args().directory)
