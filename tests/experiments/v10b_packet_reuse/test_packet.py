"""Pin the isolated source, independently check the transfer shape and reject inconsistent logs."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import prepare_packet as setup
import copy_budget
import feasible_pairs
import service_mix as z
from service_mix import p,a,check

PLAN="8207628a71f57c4f4cb9fafe62a652a48931292e8b9188eae0205b4601de7b7d"


def source(root):
    check(p.digest((a.HERE/"PLAN.md").read_bytes())==PLAN,"original order")
    check(p.digest(a.generate())==a.PIN,"observer")
    if not root:
        return
    original,change=setup.audit(root.resolve(),False)
    check({setup.PATH:p.digest(change)}==a.PATCHED,"isolated patch")
    now=change.decode()
    old=original.decode()
    lib=(root/setup.LIB).read_text()
    # Removing the experimental match branch and appended helper must
    # recover the whole original reader, including all later checks.
    start=now.index("            None if cache.is_some() && PACKET_MODE")
    end=now.index("            None => {\n                let packet = Packet::decode(&raw)?;",start)
    check(now[:start]+now[end:end+len(old)-start]==old,"recover original source exactly")
    # Independently undo the ownership changes, preserving the order of
    # every length, header, envelope, proof and identity operation.
    anchor=now.index("    pub(super) fn decode(")
    code=now[anchor:now.index("\n}",anchor)+2]
    code=code.replace("pub(super) fn ","pub fn ").replace("bytes: &'a [u8]","bytes: &[u8]")
    code=code.replace("Packet::transaction_wire","Self::transaction_wire")
    code=code.replace("push(tx);","push(tx.to_vec());").replace("&bytes[pos..],","bytes[pos..].to_vec(),")
    check(lib.count(code)==1,"same original grammar, checks and ID")
    anchor=now.index("pub(super) fn projected_root(")
    body=now[anchor:now.index("\n}",anchor)+2]
    code="\n".join(r for r in body.splitlines() if not r.strip().startswith(("let leaf_tag =","let node_tag =")))
    code=code.replace("pub(super) fn projected_root","pub fn sequence_root").replace("&[&[u8]]","&[Vec<u8>]")
    code=code.replace("leaf_tag.as_bytes()", 'format!("{tag}-leaf").as_bytes()')
    code=code.replace("node_tag.as_bytes()", 'format!("{tag}-node").as_bytes()')
    check(lib.count(code)==1,"same root traversal and every original arithmetic call")
    check('format!("{tag}-leaf")' in body and 'format!("{tag}-node")' in body,"same labels")
    pool=(root/setup.PATH).parent/"native_authenticated/history_arithmetic.rs"
    check("const ENTRY_OVERHEAD: usize = 1024;" in pool.read_text(),"software charge term")


def tag_schedule():
    # Only count deterministic formatting uses. No cryptographic model.
    for n in range(257):
        levels=[]
        size=n
        while size>1:
            size=(size+1)//2
            levels.append(size)
        original=["transactions-leaf" for _ in range(n)]
        projected=["transactions-leaf"]*n
        for width in levels:
            original.extend("transactions-node" for _ in range(width))
            projected.extend(["transactions-node"]*width)
        if not n:
            original.append("transactions-empty")
            projected.append("transactions-empty")
        check(projected==original,"same label positions")
        saved=len(original)-len(set(projected))
        if n in (0,256):
            check(saved==(509 if n else 0),"loaded or empty fixture count")


def inconsistent():
    directory=a.HERE/"observations"
    raw,_,meta=p.recover(directory,"shadow")
    for i in range(9):
        original=json.loads(raw)
        tail=original["joining"]["tail"]
        if i<5:
            tail["meters"][0][0][i]+=1
        elif i==5:
            tail["peak"]=2*1024*1024
        elif i==6:
            tail["meters"][5][2]=2*1024*1024
        elif i==7:
            tail["meters"][6][4][z.FIELDS.index("verify_history_calls")]-=1
        elif i==8:
            tail["progress"][1]["before"][1][3]=True
        transformed=p.compact(original)
        manifest=deepcopy(meta)
        manifest["runs"][0]["stdout"]=p.digest(transformed)
        try:
            p.case("shadow",transformed,manifest)
        except ValueError:
            continue
        raise ValueError("accepted an inconsistent log")
    print("rejected nine altered observations")


def tables(folder):
    results=z.reports(folder)
    results["coverage"]=copy_budget.report(folder)
    results["regions"]=feasible_pairs.report(folder)
    return results


def verify():
    folder=a.HERE/"observations"
    data=tables(folder)
    for k,raw in data.items():
        check(raw==(a.HERE/(k+".json")).read_bytes(),"reconstruct "+k)
    t={k:json.loads(v) for k,v in data.items()}
    old=t["starting_point"]
    check(old["prior_sha256"]=="07b68629ca909d07b3a55fb9c7eb994031c506c533013ff2b7b979c894eda17b",
          "exact prior witness process")
    for name,(x,m) in p.read(folder).items():
        row=t["summary"][name]
        total=row["total"]
        detail=t["coverage"][name]
        elapsed=row["timing"]
        controls=t["clocks"][name]
        actual=t["projections"][name]["zero_cost"]["observed"]
        check(elapsed["offered"]==elapsed["realized"]==len(x["tail"]["trace"]),"retain all arrivals")
        check(controls["transfers"]==elapsed["all_positive"]==actual["timely"]+actual["late_positive"],
              "settlement denominator")
        check(controls["clocks"]["confirming_plan"]["within"]["6"]==elapsed["on_time_positive"]==actual["timely"],
              "both timing reconstructions")
        check(controls["clocks"]["including_plan"]["p95_ns"]==
              controls["clocks"]["confirming_plan"]["p95_ns"]+6*x["cadence"],"inclusion wait")
        check(elapsed["late_plan"]=={"6":actual["over6"],"8":actual["over8"]},"deadline clocks")
        for k,region in t["regions"][name].items():
            zero=t["projections"][name]["zero_cost"]
            pair={"record_packet":"record+packet","delta_packet":"packet+delta","commit_packet":"commit+packet"}[k]
            if pair in zero:
                check((not zero[pair]["over6"])==bool(region["vertices"]),"zero duration consistency")
            check((not actual["over6"])==feasible_pairs.contains(region["vertices"],(1,1,1)),"joint region")
        n=len(x["tail"]["trace"])
        check(total["counts"]["verify_history_calls"]==3*n,"same walks")
        if n==320:
            check(total["counts"]==dict(old["prior"]["counts"],
                  verify_history_wall_ns=total["counts"]["verify_history_wall_ns"]),"same non-time workload")
        if row["mode"]:
            counts=row["view_total"]
            check(counts["packets"]==detail["misses"] and
                  counts["loaded"]==detail["observed_loaded_misses"],"actual original calls")
            check(counts["proof_bytes"]+counts["payload_bytes"]==detail["projected_payload_bytes"]>=
                  detail["minimum_payload_exposure"],"all bytes")
            if row["mode"]==1:
                check(counts["omitted_label_formats"]==509*counts["loaded"] and
                      counts["omitted_payload_copies"]==counts["transactions"]+counts["packets"],
                      "skipped allocations")
    for group,rows in t["contrasts"].items():
        for key,c in t["allocation"][group].items():
            target=rows[-1][key]-rows[0][key]
            parts=c["components"].values()
            check(c["orders"]==24 and c["full_difference"]==target and
                  sum(v["sum_over_orders"] for v in parts)==24*target,"all substitution orders")
        check(len(rows)==16 and sum(q["measured"] for q in rows)==2,"complete crossed table")
        for q in rows:
            if q["measured"]:
                name=group+("_view" if q["start"] else "_plain")
                recorded=t["projections"][name]["zero_cost"]["observed"]
                check(all(q[k]==v for k,v in recorded.items()),"measured diagonal")
    print("read back",len(t["summary"]),"processes and",len(data),"tables")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    args=parser.parse_args()
    source(args.source)
    tag_schedule()
    print("label positions",257)
    print("bounded charge examples",copy_budget.finite())
    print("bounded service examples",feasible_pairs.finite())
    verify()
    inconsistent()
