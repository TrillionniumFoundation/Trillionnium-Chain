"""Independently reconstruct every budget prefix, repair and terminal state."""
import argparse
import json
from pathlib import Path
import re

from build import HERE, LIBS, require, sha
from run import BACKENDS, MARKS, provenance

SIZES = [234,200,217]
NORMAL = "0101010133334444"


def valid_id(s):
    return isinstance(s,str) and re.fullmatch("[0-9a-f]{64}",s)


def strict(got,want):
    return json.dumps(got,sort_keys=True)==json.dumps(want,sort_keys=True)


def status(k):
    """Number of physical copies, recorded member receipts and native intents."""
    return (sum(k>=i for i in [15,17,19]), sum(k>=i for i in [16,18,20]),
            sum(k>=i for i in [11,12,13,14]))


def prefix(k):
    copied,completed,intents = status(k)
    return ("01"*4)[:max(0,min(k-1,8))] + "3"*intents + "4"*(completed+int(k==25))


def counts(k, restored=0):
    copies,completed,intents=status(k)
    versions=int(k>=10)
    active=int(k>=21)
    claims=sum(k>=i for i in [3,5,7,9])
    slots=sum(k>=i for i in [2,4,6,8])
    items=SIZES[:claims]
    total=sum(items)
    repair=sum(SIZES[3-restored:])
    return dict(sequence=len(prefix(k))+4*restored, catalog=versions+active,
                active=active,incomplete=versions-active, height=4+restored,
                claims=claims+restored,budgets=slots+restored,
                money=sum([200,200,200,400][:claims])+200*restored,
                storage=total+651*int(claims==4),byte_blocks=15*total+7161*int(claims==4),
                pending=intents-completed-int(k==25),slots=12288*versions,
                copied=sum(SIZES[:min(copies,3-restored)]),
                repair_limit=repair, repaired=repair)


def compare_native(actual, expected, tip=None):
    require(strict({k:v for k,v in actual.items() if k not in ("tip","journal")},expected),
            ("native accounting",actual,expected))
    require(valid_id(actual["journal"]) and valid_id(actual["tip"]), "identities")
    if tip is not None:
        require(actual["tip"]==tip,"unexpected chain change")


def compare_copy(snap,native,events,objects,repairs):
    require(strict(snap,dict(sequence=len(events),events=events,journal=native["journal"],
                generation=native["catalog"],objects=objects,repairs=sorted(repairs))),
            ("independent database observations",snap))
    require(len(events)==native["sequence"] and
            sum(x[1] for x in objects)==native["copied"] and
            sum(x[2] for x in objects)==native["repaired"] and
            sum(x[3] for x in objects)==native["slots"], "physical counts")


def validate(row, backend, cut):
    setup = row["setup"]
    require(row["backend"]==backend and row["cut"]==cut, "case")
    require(setup["sizes"]==SIZES and setup["tasks"]==4 and setup["height"]==4 and
            valid_id(setup["commitment"]) and valid_id(setup["tip"]), "funded fixture")
    retry = row["retry"]
    tip = setup["tip"]
    k = cut or 25
    n, completed, _ = status(k)
    failed = 11 <= k < 19
    required = SIZES[n:] if failed else []
    keys={"cut","backend","setup","persisted","final","retry","offline",
          "exit" if cut else "direct"}
    if failed:
        keys.update(["restored_retry","repair"])
    require(set(row)==keys, "operations")
    if cut:
        require(strict(row["exit"],dict(index=cut,stage=MARKS[cut-1],exit=91)), "exit")
    else:
        direct=row["direct"]
        compare_native(direct["before"],counts(0),tip)
        require(direct["after"]==retry["before"] and direct["source"] is True and
                direct["repairs"]==[] and direct["outcome"]["replay"]=="New" and
                direct["outcome"]["receipt"]==retry["outcome"]["receipt"] and
                direct["outcome"]["read"]==651, "clean copy")
    compare_native(retry["before"],counts(k),tip)
    original = [[int(i<n),size if i<n else 0,0,4096] for i,size in enumerate(SIZES)]
    compare_copy(row["persisted"], retry["before"], prefix(k), original if k>=10 else [],[])
    require(retry["source"]==(k<=10) and retry["repairs"]==[], "source")
    if failed:
        stopped=dict(error="NATIVE_CELL_OWNER: cell: chunk digest",read=0)
        restored=row["restored_retry"]
        require(retry["outcome"]==restored["outcome"]==stopped and restored["source"] is True and
                restored["repairs"]==[], "expected incomplete target")
        compare_native(retry["after"],counts(max(k,14)),tip)
        require(restored["before"]==retry["after"]==restored["after"]==row["repair"]["before"],
                "unfunded retry")
        finish=row["repair"]
        require(finish["source"] is True and finish["repairs"]==required, "repair subset")
    else:
        finish=retry
    after=finish["after"]
    compare_native(after,counts(25,len(required)),None if failed else tip)
    state="New" if k <= 10 else ("Done" if k == 25 else "Pending")
    receipt=finish["outcome"]["receipt"]
    require(valid_id(receipt) and strict(finish["outcome"],dict(receipt=receipt,read=651,replay=state)),
            "version receipt")
    offline=row["offline"]
    require(offline["before"]==after==offline["after"] and offline["source"] is False and
            offline["repairs"]==[] and strict(offline["outcome"],dict(receipt=receipt,read=651,replay="Done")),
            "disconnected recovery")
    final_rows=[[1,0,size,4096] if size in required else [1,size,0,4096] for size in SIZES]
    events=NORMAL[:12+completed]+"0134"*len(required)+NORMAL[12+completed:]
    compare_copy(row["final"],after,events,final_rows,required)
    return receipt


def verify(folder):
    m=json.loads((folder/"metadata.json").read_bytes())
    require(m["provenance"]==provenance() and m["schema"]==1 and m["production"] is False, "pins")
    require(set(m["binaries"])=={"instrumented","control"} and
            all(valid_id(x) for x in m["binaries"].values()) and len(set(m["binaries"].values()))==2,
            "binary identities")
    a,b=(m["metadata"][n] for n in ["control","instrumented"])
    require(set(a)==set(b)==set(LIBS), "libraries")
    for name in LIBS:
        require(a[name]["profile"]==b[name]["profile"] and a[name]["features"]==b[name]["features"] and
                valid_id(a[name]["sha256"]) and valid_id(b[name]["sha256"]), name)
        require((a[name]!=b[name]) == (name=="trnm_pon_node"),"unrelated build changed")
    profile=a["trnm_pon_node"]["profile"]
    require(profile["opt_level"]=="0" and profile["overflow_checks"] and profile["debug_assertions"]
            and not profile["test"], "node library")
    filenames={f"{b}-{k}.jsonl" for b in BACKENDS for k in range(6)}
    require(set(m["files"])==filenames=={p.name for p in folder.glob("*.jsonl")},"file set")
    rows=[]
    for backend in BACKENDS:
        for part in range(6):
            f=folder/f"{backend}-{part}.jsonl"
            require(sha(f.read_bytes())==m["files"][f.name],f.name)
            records=[json.loads(line) for line in f.read_text().splitlines()]
            require([r["cut"] for r in records]==list(range(part*5,min(26,part*5+5))), "cuts")
            for i,r in enumerate(records):
                validate(r,backend,part*5+i)
                rows.append(r)
    require(len(rows)==52 and len({r["offline"]["outcome"]["receipt"] for r in rows})==1, "common receipt")
    for backend in BACKENDS:
        group=[r for r in rows if r["backend"]==backend]
        require(all(r["setup"]==group[0]["setup"] for r in group),"genesis to funding")
        require(all(r["final"]==group[0]["final"] for r in group if "repair" not in r), "same clean journal")
    runs=[r for r in rows if r["cut"]]
    repairs=[r["repair"]["repairs"] for r in runs if "repair" in r]
    return dict(interruptions=len(runs), ordinary_recoveries=len(runs)-len(repairs),
                separate_sponsorship=len(repairs), repair_tasks=sum(map(len,repairs)),
                repaired=sum(map(sum,repairs)), disconnected_reads=len(runs),
                initial_copy=sum(r["offline"]["after"]["copied"] for r in runs),
                local_holds=sum(r["offline"]["after"]["money"] for r in runs),
                payments=0, production=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(verify(parser.parse_args().folder),indent=2))
