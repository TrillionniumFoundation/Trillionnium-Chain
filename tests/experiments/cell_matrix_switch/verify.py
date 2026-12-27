"""Recompute geometry, traffic and selected tensor outputs from the public geometry."""
import argparse
from hashlib import sha256, sha512
import json
from pathlib import Path
import struct

from catalog import HERE, PUB, catalog
from native import source

HASHES = {
    "identity": "6e4b06b3e7168cd0708e26e12fc8c2432374a600daaa90c6ae9424b33be6ec7f",
    "left": "eb6bd52771bc6deb7b7d7632eac024642928a61de069e426b66907562772500d",
    "right": "fe6ef3449a6d88ff83f332344bcacb250659e12840940bbb120416afe033da63",
    "both": "bfcaffd85121675463d08b62a1a1ffa36343b3d25e9b59f80cd92cd682385c8b",
    "left-first": "c96cb3ec08b781701f38386fe840ba81d612fb227020f1f99dded8d932e9e2f0",
    "right-first": "61b770cbf9bfdfb0f92cfc7ad441bfc2d19274503ffc37d753f3de9753dbb024",
}
# Only the bundled records have fixed hashes. Replays carry new observations.
SOURCE = "b432fe0ec7df9db4bf6626a339a3d4364d264ca88f200fac45f103486108de06"
BASELINE = "bf2873ff65eaa2ed9a7bed74c5baa842dc18ec7b3ba9db482599b9699e22d6b6"
EDIT = {"P":(), "I":(), "L":(1,), "R":(2,), "D":(1,2)}


def check(condition, what):
    if not condition:
        raise ValueError(what)


def digest(data):
    return sha256(data).hexdigest()


def size(data):
    return len(json.dumps(data, separators=(",",":")).encode("ascii"))


def numeric(cases, v):
    files, spec = cases[v]
    vec = [0]*128
    hashes = []
    modified = 0
    for i, f in enumerate(files[:3]):
        raw = f["data"][88:]
        old = cases["P"][0][i]["data"][88:]
        modified += sum(x!=y for x,y in zip(old,raw,strict=True))
        # One byte stream per tensor. Value in 1/32 units, with the 88-byte
        # safetensors header counted in the file's 16 KiB piece coordinates.
        for j,(actual,) in enumerate(struct.iter_unpack("<f",raw)):
            piece, lane = divmod(j + 22, 4096)
            base = 100*(i+1)+piece
            scaled = (base+500*(i in EDIT[v] and 8<=piece<24))*32 + lane % 17
            check(actual*32==scaled,"value mismatch")
            row,col = divmod(j,1024)
            vec[row] += (1+col%7)*(i+1)*scaled
        hashes.append(sha512(raw).hexdigest())
    check(modified==len(EDIT[v])*195644, "literal differing bytes")
    typed = dict(values=393216,tensors=hashes,selected=spec["cts1"],revision=1,
                 pool=[1573202,101,101,2])
    return typed, digest(struct.pack("<128q",*vec))


def plan(k):
    cold = ("P",(0,1,2,3,4),True,41376)
    parent = ("P",(),True,41367)
    if k in ("left-first","right-first"):
        a,b = (1,2) if k=="left-first" else (2,1)
        return [cold,("D",(4,3,0,a),False,53689),parent,
                ("D",(b,),True,53682),("D",(),True,53681),parent]
    v = {"identity":"I","left":"L","right":"R","both":"D"}[k]
    return [cold,(v,(0,1,2,3,4),True,53690),(v,(),True,53681),parent]


def state(chunks, manifests):
    return [sum(chunks.values())+sum(manifests.values())+32*(len(chunks)+len(manifests)),
            len(chunks),len(manifests)]


def receive(cases, v, idx, chunks, manifests):
    members = []
    requests = []
    for i in idx:
        f = cases[v][0][i]
        manifests[f["key"]] = len(f["wire"])
        raw = f["data"]
        parts = [raw[j:j+16384] for j in range(0,len(raw),16384)]
        missing = [j for j,x in enumerate(parts) if digest(x) not in chunks]
        count = sum(len(parts[j]) for j in missing)
        for j in missing:
            chunks[digest(parts[j])] = len(parts[j])
        if missing:
            requests.append([i,missing,39+2*len(missing),4+count])
        members.append([i,len(parts)-len(missing),len(missing),count])
    return members, requests


def original():
    data = (PUB/"records/cycle-1.json").read_bytes()
    check(digest(data)==BASELINE, "public original")
    audit = json.loads(data)
    direct, = [r for r in audit["tests"] if r["mode"]=="direct" and r["warm"]]
    return {"P":audit["origin"],"D":direct}


def verify(args):
    cases = catalog()
    outputs = {v:numeric(cases,v) for v in EDIT}
    check(outputs["P"][1]==outputs["I"][1] and len({x[1] for x in outputs.values()})==4,
          "composition identities")
    for key in ("tcv1","tcv2","cts1"):
        check(len({s[key] for _,s in cases.values()})==5,"distinct "+key)
    for v in "ILRD":
        check(not set(cases[v][1]["keys"]) & set(cases["P"][1]["keys"]),"new context")
    baseline = original()
    paths = [HERE/name for name in ("catalog.py","local.py","trial.py")]
    paths += [PUB/"materials.py",PUB.parent/"cell_dht_pinned_retrieval/fixture.py"]
    sources = {p.name:digest(p.read_bytes()) for p in paths}
    check(digest(source().encode())==SOURCE,"native reader source")
    rust = None
    if args.native:
        if args.native.resolve()==HERE/"run-v10b.json":
            check(digest(args.native.read_bytes())==
                  "360de3a6bc6638899cf71bdcd22b9a4f3c286411fa20d80a789b4b669b10d7b8",
                  "native record")
            check(digest((HERE/"libs-v10b.json").read_bytes())==
                  "37a16a2080af091c433367dc383f7f0fbc7ff1b8378b6ea77707e399e4577e90",
                  "native inputs")
        receipts = json.loads(args.native.read_bytes())
        check(receipts["probe"]==SOURCE and len(bytes.fromhex(receipts["binary"]))==32,"reader")
        rust = receipts["runs"]
        check(set(rust)==set(HASHES),"reader coverage")
    full = partial = frames = 0
    total = [0]*4
    for k, expected_hash in HASHES.items():
        raw = (args.records/(k+".json")).read_bytes()
        if args.records.resolve()==HERE/"records":
            check(digest(raw)==expected_hash, k+" original")
        trial = json.loads(raw)
        check(trial["code"]==sources and trial["profile"]==k, k+" scripts")
        check(len(plan(k))==len(trial["rows"]), k+" cases")
        if rust is not None:
            check(len(plan(k))==len(rust[k]),k+" reader count")
        chunks, manifests = {}, {}
        payload = delivery = all_bytes = 0
        for j,(v,idx,complete,control) in enumerate(plan(k)):
            got,length,log,ack,wall,report = trial["rows"][j]
            check((got,length)==(v,control) and wall>0 and report["cpu"]>0, k+" control")
            check(size(report)+5==ack,"report length")
            before = state(chunks,manifests)
            members, expected = receive(cases,v,idx,chunks,manifests)
            check(log==expected,k+" requests")
            after = state(chunks,manifests)
            spec = cases[v][1]
            ready = all(f["key"] in manifests and all(
                digest(f["data"][p:p+16384]) in chunks for p in range(0,len(f["data"]),16384)
            ) for f in cases[v][0])
            check(ready==complete,"all selected files present")
            typed,out = outputs[v] if complete else (None,None)
            want = dict(before=before,after=after,members=members,pin=spec["tcv2"],
                        scan=[1,1573202,101] if complete else None,typed=typed)
            check(report==dict(want,composition=out,cpu=report["cpu"]),k+" readback")
            if rust is not None:
                label,stdin,stdout,elapsed,result = rust[k][j]
                check((label,stdin,stdout)==(v,control-4,size(result)+1) and elapsed>0,
                      k+" native framing")
                check(result==want,k+" native readback")
            if k=="both" and j<2:
                ref = baseline[v]["report"]
                check((ref["content"],ref["version"])==(spec["tcv2"],spec["tcv1"]),"archived pins")
                check(ref["typed"]==typed==baseline[v]["reopen"]["typed"],"archived typed")
                check([before,after]==ref["state"] and after==baseline[v]["reopen"]["state"],
                      "archived cache")
                check([[s["i"],*s["pieces"]] for s in ref["sessions"]]==members,
                      "archived source pieces")
            full += int(complete)
            partial += int(not complete)
            frames += len(log)
            data = sum(x[3] for x in members)
            charge = control+sum(q+s for _,_,q,s in log)
            for n,val in enumerate([data,charge,ack,charge+ack]):
                total[n]+=val
            if v!="P" and idx:
                payload += data
                delivery += charge
                all_bytes += charge+ack
        edits = len(EDIT[plan(k)[1][0]])
        useful = edits*262144
        check(payload==useful+30,"no extra raw bytes")
        check(delivery==53765+edits*262219+53681*int(k.endswith("-first")),"delivery")
        print(k,"payload",payload,"delivery",delivery,"incl_receipts",all_bytes,
              "changed_F32_pct",round(100*useful/delivery,4))
    check((full,partial,frames)==(26,2,44),"coverage")
    print("PASS full",full,"partial",partial,"piece_requests",frames,"all_counts",total,
          "rust_receipts",full+partial if rust is not None else 0)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--records",type=Path,default=HERE/"records")
    p.add_argument("--native",type=Path)
    verify(p.parse_args())
