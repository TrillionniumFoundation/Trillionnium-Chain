"""Recover two full live receipts from a separately tagged tmpfs pair."""
import argparse
import json
from pathlib import Path
import sys

import run_tmpfs as harness
from run_tmpfs import a,check,compact,vp,HERE,ORDER
import analyze_lease as costs
import reconcile
import lease_counts
import test_lease as source

PIN="89f8c37e858f9593c59fc27262134abdadffb9bf9c83af13a91b9debb1191c16"
DRIVER="042a5a5211375b16be76228c53decfa31a145f381655ea7d11bc0f87bc32e611"


def chunks(x):
    rows=x["tail"]["trace"]
    panels=x["tail"]["meters"]
    index=vp.v.prior.FIELDS.index("verify_history_wall_ns")
    due=[z[0] for z,c in x["tail"]["bookings"]]
    out=[]
    for start in range(0,320,80):
        window=rows[start:start+80]
        m=panels[start:start+80]
        history=sum(z[3][index]+z[4][index] for z in m)
        owner=sum(r[12]-r[10] for r in window)
        check(history<=owner,"nested time")
        late=sum(r[14]-due[start+i]>6*costs.SECOND for i,r in enumerate(window))
        out.append(dict(first=window[0][0],last=window[-1][0],history_ns=history,
                        admission_and_activation_ns=owner,late_due=late))
    return out


NAMES=("rejected_a","rejected_b","wait4")
EXTRA={
    "WAIT4.md":"ec76310a121b4d8ee13b5e77dbb6faae18eecea5b0083673a273fd5e3d3d5a89",
    "pair_wait4.py":"af2e0530e4952bdc39f8761db392e292701661353d57c05f21379820f0de498f",
    "run_wait4.py":"42d88138d5cbd1aaf88dca6f5e82024c618531adfd4003a71953d2ea4df8f88e",
    "PLAN.md":PIN,
    "run_tmpfs.py":DRIVER,
}


def install(raw,dest):
    import rejected
    rejected.pack(raw,dest)
    for name in ORDER:
        (dest/(name+"-usage.json")).write_bytes((raw/name/"usage.json").read_bytes())


def main():
    import diagnostic
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    parser.add_argument("--pack",type=Path)
    parser.add_argument("--dest",type=Path,default=HERE/"wait4")
    args=parser.parse_args()
    source.source(args.source)
    for name,expected in EXTRA.items():
        check(a.digest((HERE/name).read_bytes())==expected,"plan and launcher "+name)
    if args.pack:
        install(args.pack,args.dest)
        summary,mix=diagnostic.tables(args.dest)
        print(summary.decode())
        return
    binaries=set()
    for trial in NAMES:
        summary,mix=diagnostic.tables(HERE/trial)
        check((HERE/(trial+".json")).read_bytes()==summary,"fresh summary "+trial)
        check((HERE/(trial+"-mix.json")).read_bytes()==mix,"fresh reconciliation "+trial)
        for name in ORDER:
            meta=vp.v.prior.packed(HERE/trial/(name+".json"))
            binaries.add(compact(meta["build"]))
        result=json.loads(summary)
        print(trial,"original pair accepted",result["original_pair_accepted"],
              "wait4",result["wait4_observed"])
    check(len(binaries)==1,"the exact executable and libraries across all attempts")


if __name__=="__main__":
    main()
