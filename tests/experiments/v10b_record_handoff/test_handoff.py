"""Reproduce the isolated observation, source boundaries and bounded codec examples."""
import argparse
from copy import deepcopy
from itertools import product
import json
from pathlib import Path

import settlement
import frontier
import effects as z
import prepare_handoff as setup
from effects import check,p,b

PLAN="b5bac36d26233320af61b5aa647a1cadbea0801d3defd92b1d8ef044210c4b78"
STORAGE="66a5f4b788f974a1022ad2f6bf0dcedb4df563ccd9617a10e20c38616063fe98"
FAILURE="c642e7f87d4782f9ac29a44ddbea6671355850d61d1eb69110edea875ae22850"


def prior():
    directory=p.HERE/"prior"
    meta=p.v.prior.packed(directory/"smoke.json")
    raw=b"".join(p.v.prior.decode((directory/f"smoke-{i}.z64").read_bytes()) for i in range(2))
    first=p.case("smoke",raw,meta)["joining"]
    log=(directory/"shadow.json").read_bytes()
    why=json.loads(log)
    check(p.digest(log)==FAILURE and p.digest(raw)==why["prior_smoke_stdout"] and
          why["extended_code"]==778 and why["receipt"] is None,"separate failed storage series")
    src=p.a.generate().decode().splitlines()
    check("node.admit(&packet,now).unwrap()" in src[537] and
          not any("dev_adjacent_read_mode" in r for r in src[:538]),"initial catchup before test route")
    _,second,control=p.recover(p.HERE/"observations","smoke")
    check(p.p.same(first)==p.p.same(second) and p.series(first,2)==p.series(second,2) and
          meta["build"]==control["build"],"same independent short control")


def source_check(source):
    check(setup.digest((p.HERE/"PLAN.md").read_bytes())==PLAN and
          setup.digest((p.HERE/"STORAGE.md").read_bytes())==STORAGE,"original trial order and venue change")
    current=(p.HERE/"verify_records.py").read_text()
    former=current.replace('check(0<peak<2*1024*1024 and 0<tail["peak"]<2*1024*1024,"sampled RSS")','check(0<peak<=tail["peak"]<2*1024*1024,"sampled RSS")')
    check(p.digest(former.encode())=="f5b111063168b31cfbce0fdbc3b2b3527c0ce604f2c35331a9acada5de34974d",
          "reproduce original readback assumption")
    if not source:
        return
    old,new=setup.audit(source.resolve(),False)
    check({setup.PATH:setup.digest(new)}==p.a.PATCHED,"one isolated modified input")
    def body(raw,name):
        s=raw.decode()
        i=s.index("fn "+name+"(")
        return s[i:s.index("\n}",i)+2]
    for first,second in [("load_observed","adjacent_load"),("verify_record","adjacent_parent"),
                         ("verify_history_with_readback","adjacent_history")]:
        o=body(old,first)
        n=body(new,second)
        for token in ["progress()?", "stored_delta_root_observed(", "native_block_with_cache(",
                      "verify_state_with_readback(", "history.observe(", "history.record(",
                      "history.retain_record(", "prepare_cached(", "query_row(", "readback:"]:
            check(o.count(token)==n.count(token),token)
        check([r for r in o.splitlines() if '"SELECT ' in r]==
              [r for r in n.splitlines() if '"SELECT ' in r],"fresh SQL")
    pool=(source/setup.PATH).parent/"native_authenticated/history_arithmetic.rs"
    cache=pool.read_text()
    check(f"const MAX_ENTRIES: usize = {z.bound.CAPACITY};" in cache and
          "self.records.can_retain(key)" in cache and "entry.value.bytes.as_ref() == bytes" in cache,
          "immutable pool and exact lookup")
    load=body(new,"adjacent_load")
    flow=[".query_row(","bytes.len() <= MAX_RECORD_BYTES","history.record(","match offered",
          "canonical(&previous).ok().as_deref() == Some(bytes.as_slice())","record.schema == RECORD_SCHEMA",
          "record.id == record.digest()?", "history.retain_record("]
    check([load.index(k) for k in flow]==sorted(load.index(k) for k in flow),"original order")
    check(body(old,"load_observed").split("record.schema == RECORD_SCHEMA")[1]==
          load.split("record.schema == RECORD_SCHEMA")[1],"all record postchecks")
    check("mode != 0 && cache.is_some() && !db.is_autocommit()" in body(new,"verify_history_with_readback"),
          "only synchronous scoped walks")
    check(body(old,"verify_history_with_readback").split("expected_height.is_none_or")[1]==
          body(new,"adjacent_history").split("expected_height.is_none_or")[1],"genesis and state comparison")


def bounded_codec():
    # Small ordinary values only. This checks branch selection separately
    # from the Rust dual-read measurements of the actual record type.
    values=[dict(block=i,parent=None if i==0 else i-1,tag=t)
            for i in range(4) for t in ("alpha","beta")]
    cases=0
    equal=other=0
    for current,prior,cancelled,cached,mode,serializable in product(
            values,[None]+values,(False,True),(False,True),(0,1,2),(False,True)):
        blob=p.compact(current)
        def read(route):
            steps=["progress"]
            if cancelled:
                return None,steps,False
            steps+=["read","size","cache"]
            if cached:
                return current,steps,False
            take=bool(route and prior is not None and serializable and p.compact(prior)==blob)
            if take:
                result=prior
                if route==2:
                    check(json.loads(blob)==prior,"full shadow")
            else:
                result=json.loads(blob)
            check(p.compact(result)==blob,"canonical")
            steps+=["postchecks","retain"]
            return result,steps,take
        x,steps,taken=read(mode)
        check((x,steps)==read(0)[:2],"consistent steps")
        if taken:
            equal+=1
        if x and prior is not None and prior!=current and not cached:
            check(not taken,"different legitimate input falls back")
            other+=1
        cases+=1
    check(equal>0 and other>0,"branch coverage")
    print("bounded ordinary codec examples",cases,"matched",equal,"alternate",other)


def records():
    folder=p.HERE/"observations"
    blob=z.report(folder)
    check(blob==(p.HERE/"summary.json").read_bytes(),"regenerate summary")
    check(z.report(folder,periods=True)==(p.HERE/"periods.json").read_bytes(),"regenerate period table")
    check(frontier.report(folder)==(p.HERE/"frontier.json").read_bytes(),"replay conditional thresholds")
    batch=settlement.report(folder)
    check(batch==(p.HERE/"settlement.json").read_bytes(),"grouped settlement")
    summary=json.loads(blob)
    groups=p.read(folder)
    for name,(x,m) in groups.items():
        s=summary["stages"][name]
        t=x["tail"]
        samples=[m[2] for m in t["meters"]]+[t["peak"]]
        check(s["peak_rss_kib"]==max(samples)<2*1024*1024 and min(samples)>0,
              "every RSS observation under the original limit")
        if name=="wider_carry":
            check(samples[299]==180712>samples[-1]==180608 and s["hwm_over_final_kib"]==104,
                  "initial offline terminal-maximum assumption failed")
        r=t["trace"]
        due=[k[0] for k,tick in t["bookings"]]
        expected=0
        for i,row in enumerate(r):
            if i%16>=6:
                check(row[16][-1][3],"full original depth")
                expected+=256*(row[14]<=due[i]+b.D)
        check(expected==s["totals"]["on_time_positive"],"planned positives")
        clocks=json.loads(batch)[name]["clocks"]
        check(clocks["confirming_plan"]["within"]["6"]==expected,"same service counts")
        check(clocks["including_plan"]["p95_ns"]==clocks["confirming_plan"]["p95_ns"]+6*x["cadence"],
              "fixed inclusion gap")
        check(len(r)==s["totals"]["offered"]==s["totals"]["realized"],"no discarded work")
        lower=len(x["rows"])
        n=len(r)
        triangles=n*(2*lower+n+1)//2
        step=s["overall"]
        owner=step["owner"]
        check(step["adjacent_positions"]==3*triangles-n and owner["record_calls"]==6*triangles+21*n,
              "sum of all heights")
        check(owner["record_computations"]-step["saved_parses"]==step["remaining_parses"] and
              step["saved_parses"]==step["exact_misses"]-step["shadow_reparses"],"codec conservation")
        if lower==128 and s["mode"]:
            cov=step["pairing"]
            check(cov["unpaired_calls"]==23*n and step["saturated"] and
                  2*step["exact_misses"]+cov["unpaired_misses"]==owner["record_computations"],
                  "full-pool miss conservation")
            lo,hi=cov["eligible_rate_limits"]
            check(lo<=step["exact_misses"]/owner["record_computations"]<=hi,"eligible interval")
        check(sum(row[12]-row[10] for row in r)==step["admit_activate_ns"],"external clock")
        check(owner["record_wall_ns"]<=step["admit_activate_ns"],"nested clock")
        check(len(t["progress"])==4 and owner["verify_history_calls"]==3*n,"all checks retained")
    for group,cases in summary["counterfactuals"].items():
        check(len(cases)==8 and sum(q["measured"] for q in cases)==2,"full three-factor comparison")
        for q in cases:
            if q["measured"]:
                name=group+("_carry" if q["arrivals"] else "_plain")
                actual=summary["stages"][name]["totals"]
                check(q["late"]==actual["late_plan"] and q["timely_rate"]==actual["planned_on_time_rate"],
                      "actual diagonal")
    print("verified",len(groups),"disk runs and previous short observation")


def changes():
    raw,_,meta=p.recover(p.HERE/"observations","shadow")
    for i in range(8):
        obj=json.loads(raw)
        t=obj["joining"]["tail"]
        if i==0:
            t["meters"][0][0][0]+=1
        if i==1:
            t["meters"][6][1][1]+=1
        if i==2:
            t["meters"][7][0][2]+=1
        if i==3:
            t["meters"][8][0][4]+=1
        if i==4:
            t["meters"][9][2]=2*1024*1024
        if i==5:
            t["progress"][1]["before"][1][3]=True
        if i==6:
            t["meters"][0][4][p.v.prior.FIELDS.index("record_calls")]-=1
        if i==7:
            t["peak"]=2*1024*1024
        body=p.compact(obj)
        m=deepcopy(meta)
        m["runs"][0]["stdout"]=p.digest(body)
        try:
            p.case("shadow",body,m)
        except ValueError:
            continue
        raise ValueError("accepted altered measurement")
    print("rejected eight altered observations")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    args=parser.parse_args()
    source_check(args.source)
    bounded_codec()
    print("bounded static pools",z.bound.finite())
    print("finite service thresholds",frontier.finite())
    prior()
    records()
    changes()
