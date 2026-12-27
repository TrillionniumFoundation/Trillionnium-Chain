"""Rebuild native receipts, derive all comparison inputs, enforce the decision matrix."""
import argparse
import base64
from collections import Counter
from contextlib import redirect_stdout
import io
import itertools
import json
from pathlib import Path
import zlib

from sample import (OP,HERE,prev,require,sha,short,catalog,steps,inputs,merge,V)
import check_open as prior
from equivalence import compare

# Independently specify the set of selected heights. All 23 blocks are admitted.
HOPS={"units":[1]*23,"four":[4]*5+[3],"three":[3]+[4]*5,"bulk":[23],
      "early":[1]*23,"reverse":[1]*23,"replica":[4]*5+[3]}


def pad(base):
    if "blocks" in base:
        return base
    return dict(base,appends=None,history=None,live=None)


def compact(a):
    # Storage-only pass on the already verified raw archive.
    from sample import baseline,ref,delta
    m=json.loads((a.records/"metadata.json").read_bytes())
    require("original_pack" not in m,"original archive required")
    patches=json.loads(zlib.decompress(base64.b64decode((a.records/"responses.txt").read_bytes())))
    old=baseline()
    compacted={}
    for key,patch in patches.items():
        base=old[ref(key.split(".")[1])]
        target=merge(base,patch)
        require(prior.digest(target)==m["trace"][key][3],"raw digest")
        small=delta(pad(base),target)
        require(merge(pad(base),small)==target,"lossless delta")
        compacted[key]=small
    blob=base64.b64encode(zlib.compress(short(compacted).encode(),9))+b"\n"
    m["original_pack"]=m["pack"]
    m["pack"]=[len(blob),sha(blob)]
    a.compact.mkdir(mode=0o700)
    (a.compact/"metadata.json").write_text(short(m)+"\n")
    (a.compact/"responses.txt").write_bytes(blob)
    print("repacked",m["original_pack"][0],len(blob))


def complete(a):
    arg=argparse.Namespace(records=OP/"records",candidate=a.candidate,work=None,deps=None,cargo=None)
    data=prior.unpack(arg)
    m,d,old,plan,tips,history,_=data
    initial=prior.setup(*data)
    prior.first_copy(m,d)
    identity=prior.material(plan,old["fund"]["tasks"])
    require(identity[2]==m["ack"],"archived target acknowledgements")
    proof=json.loads((a.records/"metadata.json").read_bytes())
    require(proof["revision"]==V and proof["source"]==sha((OP/"records/metadata.json").read_bytes())
            and proof["driver"]==sha((HERE/"sample.py").read_bytes())
            and proof["read"]["inputs"]["detail.rs"]==sha((HERE/"detail.rs").read_bytes())
            and proof["rustc"].startswith("rustc 1.95.0 ") and proof["candidate"]==m["candidate"]
            and set(proof["rlibs"])==set(catalog.ARTIFACTS),"candidate and input pins")
    if a.candidate:
        require(proof["read"]["inputs"]=={n:sha(b) for n,b in inputs(a.candidate).items()},
                "generated observer")
    if a.deps:
        require(proof["rlibs"]=={n:sha(b.read_bytes()) for n,b in
                                 prev.artifacts(a.deps.resolve(),a.cargo).items()},"native dependency pins")
    if a.work:
        loc=a.work/"read"
        require(sha((loc/"test").read_bytes())==proof["read"]["binary"] and
                all(Path(k).name==k and sha((loc/k).read_bytes())==v for k,v in
                    proof["read"]["inputs"].items()),"pinned observer binary and inputs")
        for arm in HOPS:
            require(sha((a.work/arm/"ack.bin").read_bytes())==m["ack"][1] and
                    not any((a.work/arm/n).exists() for n in prev.follow.ABSENT),"archive without application lists")
    require(set(proof["copies"])==set(HOPS) and len({short(v) for v in proof["copies"].values()})==1
            and "events.sqlite" in proof["copies"]["units"][1],"copies of closed source group")
    payload=(a.records/"responses.txt").read_bytes()
    require([len(payload),sha(payload)]==proof["pack"],"response archive")
    patch=json.loads(zlib.decompress(base64.b64decode(payload)))
    required={arm+"."+stage for arm in HOPS for stage in steps(arm)}
    require(required==set(proof["trace"])==set(patch),"full trace")
    rows={}
    for key in required:
        action=key.split(".")[1]
        ref={"start":"inspect","recover":"inspect","inspect":"settle"}.get(action,action)
        parent=d["straight-"+ref]
        row=merge(pad(parent) if "original_pack" in proof else parent,patch[key])
        wall,cpu,status,digest,size=proof["trace"][key]
        require(wall>0 and len(cpu)==2 and min(cpu)>=0 and status==0 and min(size)>0 and
                digest==prior.digest(row),"native response "+key)
        rows[key]=row
    return proof,d,old,plan,history,identity,initial,rows


def grow(row,old,hops,ledger):
    require(row["seed"]==row["start"][:2] and len(row["blocks"])==sum(hops)==23
            and row["root"]==ledger["journal_root"] and row["sequence"]==ledger["sequence"],
            "growth input and read-only ledger")
    height,head,generation,_=row["start"]
    intent={110+n:n for n in itertools.accumulate(hops)}
    for r,b in zip(row["blocks"],old["blocks"],strict=True):
        require(r[:4]==b[:4],"identical packet IDs, ancestry and sizes")
        counts=[0,0,0,0]
        if r[0] in intent:
            n=r[0]-height
            height,head=r[:2]
            generation+=1
            counts=[n,n,2*n+3,1]
        require(r[4:]==[head,generation,counts],"active branch and callbacks "+str(r))
    require(row["end"]==[height,head,generation,old["end"][3]],"terminal active state")


def verify_detail(r,chain,old,initial,arm,roots,events):
    live=r["live"]
    h,b,g,_=r["start"]
    require(live==[chain[k] for k in ("network","parameters","genesis")]+[b,live[4],h,g]
            and len(bytes.fromhex(live[4]))==32 and roots.setdefault(b,live[4])==live[4],
            "owner snapshot and state root")
    order=sorted(range(87),key=lambda i:old["fund"]["tasks"][i])
    expected=[]
    actual={q[0]:q for q in r["history"]}
    indexes=[]
    for z,_,action,at in r["decisions"]:
        if action not in ("record","confirmed"):
            continue
        if action=="record":
            indexes.append(z)
        i=order[z]
        if i in initial:
            require(at==initial[i],"recorded before source exit")
        else:
            require(at[0]==(110 if arm=="early" else 133),"new recording height")
        state=actual[z][-1][2]
        require(len(bytes.fromhex(state))==32 and roots.setdefault(at[1],state)==state,
                "same state root at each exact historical block")
        version=at[0] if at[0]<=110 else g
        w=r["evidence"][z][2]
        expected.append([z,r["evidence"][z][4],"task:"+r["sources"][z],r["effects"][z],
                         chain["parties"][prior.slot(i)],w,w,at+[state,version]])
    require(r["history"]==expected,"historical payment IDs, amounts, recipients, anchors and generations")
    if arm=="reverse":
        indexes.reverse()
    start=r["ledger"]["sequence"]
    for j,(z,stamp) in enumerate(zip(indexes,r["appends"],strict=True),1):
        require(stamp[:3]==[z,r["bindings"][z][0],start+j] and len(bytes.fromhex(stamp[3]))==32,
                "successful append sequence")
        events.append(["payment",stamp,live])
    if r["closures"]:
        for _,budget,_ in r["bindings"]:
            events.append(["close",budget,live])
    elif r["appends"]:
        require(r["after"]["journal_root"]==r["appends"][-1][-1],"observed head after append")
    require(r["after"]["sequence"]==start+len(indexes)+r["closures"],"journal accounting")


def derive(a):
    m,d,old,p,hist,material,initial,rows=complete(a)
    control=hist["direct-finish"]
    chain=old["fund"]["chain"]
    prefix=[q for q in control["route"] if q[0]<=110]
    require(prefix==d["straight-inspect"]["route"] and
            prior.grow(d["straight-advance"],prefix,prefix[0][:2],133,110)==d["straight-check"]["route"],
            "direct control ancestry to the same height-100 anchor")
    require(hist["resume-short"]["status"]=="incomplete" and hist["resume-short"]["volume"][0]==8,
            "independent short walk control")
    views={"first-copy":{"reason":"sequence 435 disagrees with the producer at 442"},
           "short":{"reason":"earlier eight-block walk did not reach its checkpoint"}}
    roots={}
    for arm,hops in HOPS.items():
        start=d["straight-inspect"]["start"]
        ledger=d["straight-inspect"]["ledger"]
        path=d["straight-inspect"]["route"]
        noted=initial.copy()
        events=[]
        transitions=[]
        for stage in steps(arm):
            key=arm+"."+stage
            r=rows[key]
            require(r["start"]==start,"continuous owner snapshots")
            if stage=="advance":
                grow(r,d["straight-advance"],hops,ledger)
                path=d["straight-check"]["route"]
                transitions=r["blocks"]
                views[key]={"reason":"activation trace without a joint recovery snapshot"}
            else:
                require(r["ledger"]==ledger,"journal continuity across process exits")
                mode="inspect" if stage=="start" else stage
                prior.scan(r,old,control,p,material,path,noted,mode,110)
                verify_detail(r,chain,old,initial,arm,roots,events)
                if r["ledger"]==r["after"]:
                    views[key]=dict(row=r,activations=transitions,events=events.copy())
                else:
                    views[key]={"reason":"mutation step; require a fresh joint readback"}
                ledger=r["after"]
            start=r["end"]
        require(ledger["sequence"]==536 and len(events)==94,"seven observations plus 87 closures")
    require(rows["units.check"]["after"]==d["straight-check"]["after"],
            "unmodified control journal")
    return views,m


def checked(a):
    with redirect_stdout(io.StringIO()):
        return derive(a)


def main(a):
    views,m=checked(a)
    ready=[k for k,v in views.items() if "row" in v]
    require(len(ready)==21 and len(views)==38,"comparison population")
    require(all(views[k]["row"]["owner_checks"]==14 for k in ready),"current owner queries")
    for arm in HOPS:
        start=views[arm+".start"]["row"]
        end=views[arm+".check"]["row"]
        require(start["volume"]==[10,509973,64] and end["volume"]==[33,1656005,64] and
                start["money"]==[12922,0,6769,0] and end["money"]==[12922,0,0,0] and
                Counter(r[1] for r in end["evidence"])=={"expired":66,"settled":14,"cancelled":7},
                "bounded direct reads and terminal native payment totals")
    final=[arm+".check" for arm in HOPS]
    exemplar={
        ("four.check","replica.check"):"same_measured_history",
        ("four.check","three.check"):"same_owner_and_journal_different_activation",
        ("units.check","bulk.check"):"business_only",
        ("units.check","early.check"):"business_only",
        ("units.check","reverse.check"):"business_only",
        ("units.inspect","bulk.inspect"):"business_only",
        ("units.inspect","early.inspect"):"different_business_state",
        ("early.inspect","early.check"):"different_business_state",
        ("units.start","units.inspect"):"different_owner_head",
        ("units.start","short"):"insufficient",
        ("first-copy","units.start"):"insufficient",
        ("units.settle","units.check"):"insufficient"}
    for pair,category in exemplar.items():
        result=compare(views,*pair)
        require(result["verdict"]==category,"comparison "+str(pair)+" "+str(result))
    reverse=compare(views,"units.check","reverse.check")
    require(reverse["same_recorded_anchors"] and reverse["same_activation_trace"]
            and not reverse["same_observed_event_trace"] and not reverse["same_journal_report"],
            "reordering changed the journal without changing the anchors")
    batch=compare(views,"units.inspect","bulk.inspect")
    require(batch["same_journal_report"] and batch["same_recorded_anchors"] and
            not batch["same_owner_generation"],"generation changed without new journal entry")
    require(len({views[k]["row"]["after"]["journal_root"] for k in final})==5,
            "five terminal journal roots")
    matrix={(x,y):compare(views,x,y) for x in views for y in views}
    for (x,y),v in matrix.items():
        require(v==matrix[y,x],"symmetric comparison")
        if x not in ready or y not in ready:
            require(v["verdict"]=="insufficient","missing evidence remains outside the relation")
    levels=[{"same_measured_history"},{"same_measured_history","same_owner_and_journal_different_activation"},
            {"same_measured_history","same_owner_and_journal_different_activation","business_only"}]
    for level in levels:
        groups={x:{y for y in ready if matrix[x,y]["verdict"] in level} for x in ready}
        require(all(x in group and all(groups[y]==group for y in group) for x,group in groups.items()),
                "reflexivity and transitivity")
    for name,sub in [("all",views),("qualified",ready),("terminal",final)]:
        counts=Counter(matrix[i,j]["verdict"] for i,j in itertools.combinations(sub,2))
        print(name,len(sub),sum(counts.values()),dict(sorted(counts.items())))
    print("native processes",len(m["trace"]),"wall us",sum(t[0] for t in m["trace"].values()),
          "CPU us",sum(sum(t[1]) for t in m["trace"].values()))
    for k in final:
        row=views[k]["row"]
        print(k,row["end"][2],row["after"]["journal_root"])
    print("PASS full owner and chain readbacks, payment history, categorical comparisons")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("candidate","work","deps","cargo"):
        parser.add_argument("--"+key,type=Path)
    parser.add_argument("--records",type=Path,default=HERE/"records")
    parser.add_argument("--compact",type=Path,help="write an equivalent smaller archive in a new directory")
    args=parser.parse_args()
    main(args)
    if args.compact:
        compact(args)
