"""Independent receipt and data accounting. No Rust or database operations needed."""
import argparse
import base64
import hashlib
import json
import itertools
import math
from pathlib import Path
import statistics
import zlib

HERE = Path(__file__).resolve().parent
PIN = "4f16bc3f30dc244baa3dd1bd1ec9e58de63e50c1b0fa7eed07d60cc0c6d697ed"
BUNDLE = "1f869f0d9cb99e9f31aa45fdb3db1d93d51a254fd94c5c642ae662836c943956"
SOURCE = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
LOCK = "b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc"
ORDER = [(base,t) for t,seq in enumerate((("ram","disk","tmp"),("tmp","disk","ram"))) for base in seq]


def check(test, reason):
    if not test:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inventory(inbox):
    owner = (inbox/"owner.json").read_bytes()
    check(sha(owner)==PIN, "roster")
    doc = json.loads(owner)
    sizes = []
    raw = {}
    for name,facts in doc["inventory"].items():
        b = (inbox/"objects"/(name+".txt")).read_bytes()
        packed = base64.b64decode(b,validate=True)
        r = zlib.decompress(packed)
        check([len(r),sha(r),len(packed),sha(packed),len(b),sha(b)]==facts, name)
        raw[name] = r
    check(set(raw)=={"s"+str(i) for i in range(6)} | {"parent","packed","plan-7.crp1"}, "nine inputs")
    ref = None
    for s in range(6):
        data = raw["s"+str(s)]
        desc = []
        k = 0
        for j in range(13):
            check(data[k:k+4]==b"CRS1" and data[k+76]==s,"shard identity")
            n = int.from_bytes(data[k+77:k+81],"big")
            source = int.from_bytes(data[k+40:k+44],"big")
            check(n==(source+3)//4, "4+2 stripe length")
            desc.append((data[k+4:k+76],source))
            sizes.append(81+n)
            k += 81+n
        if s==0:
            ref = desc
        check(desc==ref and k==len(data)==33874, "same 13 source bindings")
    check(sum(x[1] for x in ref)==131278 and len(set(x[0] for x in ref))==13, "source totals")
    return sizes, [4,20,doc["retained"],doc["lineage"],2,14,131312]


def check_run(run, sizes, lineage, cohort=False, projected=None):
    steps = run["steps"]
    cursor = 0
    def take(action, digits, operations, flush=False):
        nonlocal cursor
        e = steps[cursor]
        cursor += 1
        check((e["action"],e["selected"])==(action,digits), "fixed sequence")
        check(("sync" in e)==flush, "flush coverage")
        if flush:
            physical, elapsed = e["sync"]
            check(elapsed>=0 and all(n>=0 for n in physical)
                  and (e["code"] or (1<=len(physical)<=2 and physical[0]>0)), "flush evidence")
        notes = e["events"]
        check(e["us"]>0 and sum(y[2] for y in notes)<=e["us"], "elapsed")
        previous = 110_000_000
        for j,(stage,i,elapsed,left,kind) in enumerate(notes):
            check(j<len(operations) and operations[j]==(stage,i), "call prefix")
            check(elapsed>=0 and 0<=left<=previous and kind in
                  {"ok","CacheWriterBusy","Deadline","other"}, "call evidence")
            previous = left
            check(kind=="ok" or (j==len(notes)-1 and e["code"] and kind==e["error"]), "terminal error")
        if e["code"]:
            check(e["error"] in {"CacheWriterBusy","Deadline","other","process timeout"} and
                  e["row"] is None, "uncounted admission")
        else:
            check(e["error"] is None and len(operations)==len(notes) and e["row"] is not None,
                  "full operation list")
        return e

    def usage():
        # 275-byte shard manifest, two 32-byte keys, then the bound CRS1.
        logical = sum(339+sizes[i] for i in present) + 307*len(partial)
        return [logical,len(present),len(present)+len(partial)]

    present, partial = set(), set()
    def stage(action, digits):
        old = usage()
        ids = [13*int(x)+j for x in digits for j in range(13)]
        events = [("cache",0)] + [("reuse" if action=="resume" and i in present else "copy",i) for i in ids]
        put = take(action,digits,events,True)
        view = take("inspect","",[])
        check(view["code"]==0,"expected readable inventory")
        row = view["row"]
        done, pending = set(row["verified"]),set(row["partial"])
        successes = {i for stage,i,*_,kind in put["events"] if stage=="copy" and kind=="ok"}
        attempted = {i for stage,i,*_ in put["events"] if stage=="copy"}
        check((present | successes)<=done and (present|partial)<=done|pending
              and (done|pending)<=(present|partial|attempted) and not done&pending, "persistent prefix")
        present.clear()
        present.update(done)
        partial.clear()
        partial.update(pending)
        check(row==dict(verified=sorted(present),partial=sorted(partial),usage=usage()), "exact usage")
        if put["code"]:
            return False
        check(set(ids)<=present and put["row"]==dict(before=old,after=usage(),
              incoming=[[int(x),sum(sizes[int(x)*13:(int(x)+1)*13])] for x in digits]), "cache receipt")
        return True

    def read(digits):
        chosen = [int(x) for x in digits]
        available = [sum(i//13==s for i in present) for s in range(6)]
        check(all(available[s]==13 for s in chosen), "no implicit source")
        expected = dict(available=available,chosen=chosen,held=usage(),lineage=None)
        if len(chosen)<4:
            hold = take("restore",digits,[])
            check(hold["row"]==expected, "three-slot hold")
            return True
        calls = [("receiver",0)] + [("metadata",i) for i in range(7)]
        calls += [("rebuild",i) for i in range(13)] + [("lineage",0)]
        restore = take("restore",digits,calls,True)
        if restore["code"]:
            return False
        n = len(chosen)
        codec = [131278,(6-n)*13,13,33874*n,334522,262556]
        expected.update(lineage=lineage,receiver=[84661,8,7])
        check(restore["row"]==dict(expected,codec=codec), "materialized receipt")
        again = take("reopen",digits,[("lineage",0)])
        if again["code"]:
            return False
        check(again["row"]==expected, "new-process retained lineage")
        return True

    def replay():
        if projected is not None:
            return stage('ingest',projected) and read(projected)
        if cohort:
            for digit in '0145':
                if not stage('ingest',digit):
                    return False
                if digit=='4' and not read('014'):
                    return False
            return read('0145')
        for digits,loads in [("014",["014"]),("5",["0145"]),("23",["0123","012345"])]:
            if not stage("ingest",digits) and not stage("resume",digits):
                return False
            if not all(read(s) for s in loads):
                return False
        check(len(present)==78 and not partial, "all CAS objects")
        return stage("resume","012345") and read("012345")

    check(run["complete"] is replay() and cursor==len(steps), "no skipped requests")
    copies = [event[2] for e in steps for event in e["events"] if event[0]=="copy" and event[4]=="ok"]
    stats = dict(base=run["base"],trial=run["trial"],fs=run["filesystem"],complete=run["complete"],
                 actions=cursor,successful_copies=len(copies),verified=len(present),partial=len(partial),
                 hits=sum(y[0]=="reuse" and y[4]=="ok" for e in steps for y in e["events"]),
                 reopens=sum(e["action"]=="reopen" and not e["code"] for e in steps),
                 process_us=sum(e["us"] for e in steps),sync_us=sum(e["sync"][1] for e in steps if "sync" in e),
                 copy_us=[statistics.median(copies),sorted(copies)[math.ceil(len(copies)*.95)-1],
                          max(copies)] if copies else [],
                 errors=[[e["action"],e["selected"],e["error"],e["us"],e["events"][-1:]]
                         for e in steps if e["code"]])
    return stats


def unpack(file):
    body = file.read_bytes()
    if file.suffix==".txt":
        body = zlib.decompress(base64.b64decode(body.strip(),validate=True))
    return json.loads(body)


def verify(file, sizes, lineage):
    obj = unpack(file)
    b = obj["build"]
    check(b["source"]==SOURCE and b["projection"]==BUNDLE and b["count"]==382 and b["lock"]==LOCK
          and b["compiler"].startswith("rustc 1.95.0 "), "source identity")
    check(sha((HERE/"inspector.rs").read_bytes())==b["driver"] and obj["owner"]==PIN
          and sha((HERE/"disk.py").read_bytes())==obj["controller"], "driver identity")
    check({*b["libs"]}=={"trnm_data_availability","serde_json","hex"} and
          all(len(bytes.fromhex(x))==32 for x in [b["binary"],*b["libs"].values()]), "artifact ids")
    cohort = "cohort" in obj
    if cohort:
        check(obj["cohort"]==sha((HERE/"cohort.py").read_bytes()), "follow-up identity")
    order = [("disk",0)] if cohort else ORDER
    matrix = "matrix" in obj
    selections = ["".join(t) for t in itertools.combinations("012345",4)]
    if matrix:
        check(not cohort and obj["matrix"]==sha((HERE/"matrix.py").read_bytes()), "matrix identity")
        order = [("disk",i) for i in range(len(selections))]
    check([(r["base"],r["trial"]) for r in obj["runs"]]==order,"fixed full schedule")
    print(file.name,b["binary"],obj["paths"])
    for run in obj["runs"]:
        base = run["base"]
        kind, group = obj["paths"][base]
        check(kind==run["filesystem"] and base in group and
              all(obj["paths"][k]==[kind,group] for k in group), "shared filesystem")
        result = check_run(run,sizes,lineage,cohort,selections[run["trial"]] if matrix else None)
        print(json.dumps(result,sort_keys=True))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--replica", type=Path, default=HERE.parent/"cell_v10b_passive_replica")
    p.add_argument("files",nargs="*",type=Path)
    args = p.parse_args()
    inputs = inventory(args.replica)
    files = args.files
    if not files:
        store = HERE/"records"
        files = [store/f"{k}{label}.txt" for k in ("ai395","desktop") for label in ("","-cohort")]
        files.append(store/"ai395-matrix.txt")
        manifest = json.loads((store/"meta.json").read_bytes())
        check(set(manifest)=={f.name for f in files},"pairs")
        for full,split in zip(files[::2],files[1::2]):
            check("cohort" not in unpack(full) and "cohort" in unpack(split) and
                  unpack(full)["build"]==unpack(split)["build"], "same native build across controls")
        check("matrix" in unpack(files[-1]) and unpack(files[-1])["build"]==unpack(files[0])["build"],
              "local projection build")
        for f in files:
            check(sha(f.read_bytes())==manifest[f.name], "published record")
    for file in files:
        verify(file,*inputs)
    print("PASS receipt consistency",len(files),"complete schedules (including recorded failures)")


if __name__=="__main__":
    main()
