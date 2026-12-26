"""Offline validation of native samples and paired scaling ratios."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

HERE=Path(__file__).resolve().parent
REV="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
PIN="0298c5a2d3b9da7636dae3cfcae6dd1adeb7970868dea6cb728c4e0cac87ca5a"
LIBS=("trnm_mvcc_fee","trnm_protocol","trnm_crypto_primitives","hex","serde_json")
CASES=("two","sixty_four","all_shared","matched_shared","matched_distinct")
ORDERS=((1,2,8,4),(2,4,1,8),(4,8,2,1),(8,1,4,2))


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(p):
    with p.open("rb") as f:
        return sha256_stream(f)


def sha256_stream(f):
    h=sha256()
    while chunk:=f.read(1<<20):
        h.update(chunk)
    return h.hexdigest()


def valid_hash(s):
    return isinstance(s,str) and len(s)==64 and len(bytes.fromhex(s))==32


def verify_trial(raw, record, has_cpu):
    process=record["process"]
    check(record["exit"]==record["stderr_bytes"]==0 and
          sha256(raw).hexdigest()==record["stdout"], "successful process binding")
    block=list(map(json.loads,raw.splitlines()))
    check(len(block)==5 and process in range(5),"five cohorts")
    fixed={}
    samples={}
    wall=0
    for position, item in enumerate(block):
        c=(process+position)%5
        check((item["process"],item["case"])==(process,c), "cohort order")
        keys=[4,66,258,514,514][c]
        check(item["state_keys"]==[keys,keys+(2 if c<3 else 1)] and item["fees"]==76544,
              "issued accounts, destinations, reward and fees")
        fixed[c]=tuple(item[k] for k in ("parent","input","root","receipts"))
        check(all(valid_hash(v) for v in fixed[c]),"digests")
        check(len(item["samples"])==36, "complete warm and measured rotations")
        rows=[]
        for i,row in enumerate(item["samples"]):
            r,w,elapsed,transition,root,cpu,*counters=row
            check(r==i//4 and w==ORDERS[(process+c+r)%4][i%4], "rotation")
            check(all(type(x) is int for x in [r,w,elapsed,transition,root,*counters])
                  and elapsed>=transition+root and min(transition,root)>0, "nested elapsed times")
            check((type(cpu) is int and cpu>0) if has_cpu else cpu is None, "CPU accounting")
            predicted=0 if w==1 else 256 if c==4 else 1
            check(counters==[256,predicted,0,256,w,int(w>1 and c!=4),0 if w==1 else w],
                  "complete native work")
            wall+=elapsed
            if r:
                rows.append(row)
        samples[c]=[{row[1]:row for row in rows[j:j+4]} for j in range(0,32,4)]
    check(fixed[2][1]==fixed[3][1] and fixed[2][3]==fixed[3][3],"unchanged common transfers")
    check(fixed[3][0]==fixed[4][0] and all(fixed[3][i]!=fixed[4][i] for i in (1,2,3)),
          "matched parent, distinct outputs")
    check(record["wall_ns"]>=wall>0 and record["process_cpu_ns"]>0, "outer process")
    return fixed,samples


def summarize(trials):
    groups={}
    for c,case in enumerate(CASES):
        pairs=[p for t in trials for p in t[c]]
        check(len(pairs)==40, "paired sample count")
        group={}
        for w in (1,2,4,8):
            times=[p[w][2] for p in pairs]
            cpu=[p[w][5] for p in pairs]
            ratios=[p[1][2]/p[w][2] for p in pairs]
            group[str(w)]=dict(wall_ms=round(median(times)/1e6,4),
                transition_ms=round(median(p[w][3] for p in pairs)/1e6,4),
                root_ms=round(median(p[w][4] for p in pairs)/1e6,4),
                cpu_ms=round(median(cpu)/1e6,4) if cpu[0] is not None else None,
                paired_speedup=round(median(ratios),4),
                faster_pairs=sum(x>1 for x in ratios),
                process_medians=[round(median(ratios[i:i+8]),4) for i in range(0,40,8)])
        groups[case]=group
    return groups


def verify_folder(folder):
    meta=json.loads((folder/"receipt.json").read_bytes())
    check(meta["revision"]==REV and meta["rustc"].startswith("rustc 1.95.0 ")
          and sha(HERE/"pins.json")==PIN and meta["profile"]["opt_level"]=="3"
          and meta["profile"]["test"] is False,"release configuration")
    check(meta["scripts"]=={k:sha(HERE/k) for k in ("run.py","pins.json","observer.rs","verify.py")},
          "caller sources")
    check(set(meta["linked"]) in (set(LIBS),set(LIBS)|{"rustix"}),"native libraries")
    check(all(valid_hash(v) for v in [meta["binary"],meta["helpers"],meta["cargo_json"],
                                     *meta["linked"].values()]),"compiler inputs")
    check(len(meta["runs"])==5,"five independent processes")
    trials=[]
    reference=None
    for i,r in enumerate(meta["runs"]):
        check(r["process"]==i,"process order")
        fixed,trial=verify_trial((folder/f"run-{i}.jsonl").read_bytes(),r,"rustix" in meta["linked"])
        if reference is None:
            reference=fixed
        check(reference==fixed,"cross-process inputs, state roots and receipt order")
        trials.append(trial)
    return summarize(trials)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    print(json.dumps(verify_folder(cli.parse_args().folder),sort_keys=True,indent=2))
