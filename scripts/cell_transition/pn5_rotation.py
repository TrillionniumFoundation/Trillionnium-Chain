"""Retrospective, offline PN5 A+B to B+C accounting. Never changes CURRENT or release rights."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

import pn5_continuity as T

W, H, require = T.W, T.H, T.require
SIDES = ("old", "new")
DENIED = dict(T.DENIED, switch_authorized=False, current_changed=False,
              old_release_authorized=False, independent_clock_verified=False,
              live_handoff_verified=False, registration_time_proved=False)


def overlap(start, end, windows):
    """Partition a half-open time range by simultaneous old/new monitor coverage."""
    require(start < end, "TIME_RANGE")
    events = {start: 0, end: 0}
    for bit, (a,b,gaps) in enumerate(windows):
        require(start <= a < b <= end, "WINDOW_RANGE")
        spans = T.union_stats(a,b,gaps)["gaps"]
        for edge in (a,b,*(k for gap in spans for k in gap)):
            events[edge] = events.get(edge,0) ^ (1 << bit)
    require(len(windows)==2, "TWO_WINDOWS")
    counts = [0]*4
    mask = 0
    cursor = start
    for at,delta in sorted(events.items()):
        counts[mask] += at - cursor
        mask ^= delta
        cursor = at
    require(not mask and sum(counts)==end-start,"PARTITION")
    neither,left,right,both = counts
    return dict(neither_ms=neither,old_only_ms=left,new_only_ms=right,both_ms=both,
                union_ms=end-start-neither,elapsed_ms=end-start)


def split(samples, first, cut, stop, maximum):
    """A sample and its collector acknowledgment belong to exactly one interval."""
    pre, post = [], []
    for planned, started, terminal, ack in samples:
        require(planned <= started <= terminal <= ack, "CLOCK_ORDER")
        if first <= planned and ack < cut:
            pre.append(terminal)
        elif cut <= planned and ack < stop:
            post.append(terminal)
    gap = T.gap_stats(first,stop,pre+post)["largest_ms"]
    return dict(pre=len(pre),post=len(post),largest_gap_ms=gap,
                satisfied=bool(pre and post and gap<=maximum))


def identities(left, right):
    require(left["shared_base_sha256"]==right["shared_base_sha256"], "SHARED_BASE")
    a,b = left["versions"]
    again,c = right["versions"]
    require(b==again, "NOT_SAME_MIDDLE_VERSION")
    for field in ("id","manifest_sha256"):
        require(len({v[field] for v in (a,b,c)})==3,"NOT_THREE_DISTINCT_VERSIONS")
    return [v["id"] for v in (a,b,c)]


def _replay(config,packets,report,cut,cache,tokens):
    """Use the exact original reader twice, once for T.review and once for sample detail."""
    submitted = {p["registration_sha256"]:p for p in packets}
    versions = {v["manifest_sha256"]:v for v in config["storage"]["versions"]}
    observations = defaultdict(list)
    counts = Counter()
    roster = {}
    custodians = defaultdict(set)
    for epoch, sealed in zip(config["epochs"],report["epochs"],strict=True):
        root = H(epoch["registration"])
        T.R.C.unique_digest(root,tokens["roots"],"ROTATION_REGISTRATION")
        packet = submitted.get(root,{k:[] for k in T.INPUTS})
        record, roster, samples, _, _ = T.run_epoch(
            epoch,packet,config,report["series_sha256"],cache,tokens)
        require(dict(record,packet_present=root in submitted,generation=sealed["generation"])==sealed,
                "PN5_REPLAY")
        for op, value in record.get("custodian_pins",{}).items():
            custodians[op].add(value)
        # run_epoch has already checked each nonmissing object's schema and binding.
        acks = {}
        for ref in packet["acknowledgments"]:
            data = cache(ref)
            if data and sha256(data).hexdigest()==ref:
                ack = W.decode(data)
                acks[ack["id"]] = ack["ack_unix_ms"]
        manifest = epoch["manifest"]
        cohorts = {x["id"]:x["kind"] for x in manifest["cohorts"]}
        rows = {row["id"]:row for row in packet["observations"]}
        indexes = Counter()
        planned = {task["id"]:task["scheduled_unix_ms"] for task in manifest["schedule"]}
        for key,when in planned.items():
            if when < cut:
                counts["scheduled_before"] += 1
                if acks.get(key,cut) < cut:
                    counts["ack_before"] += 1
        repair = record["interruption"]
        for src,dst in repair["registered_pairs"].items():
            if planned[src] < cut:
                counts["interrupted_before"] += 1
                if src in repair["reconciled"] and acks.get(src,cut)<cut and acks.get(dst,cut)<cut:
                    counts["reconciled_before"] += 1
        # run_epoch appends exactly one entry per matched task in manifest order.
        for task in manifest["schedule"]:
            op,kind,key = task["operator"],cohorts[task["cohort"]],task["id"]
            if op not in roster or kind not in T.KINDS:
                continue
            expected = task["expected"]
            digest = expected["manifest_sha256"]
            if digest not in versions or any(expected[k]!=versions[digest][k] for k in T.R.CELL):
                continue
            stream = op,digest,kind
            sample = samples[stream][indexes[stream]]
            indexes[stream] += 1
            require(sample["scheduled"]==planned[key],"SAMPLE_ORDER")
            if sample["supported"]:
                require(rows[key]["started_unix_ms"]==sample["started"] and
                        rows[key]["terminal_unix_ms"]==sample["terminal"],"SAMPLE_CLOCK")
                observations[op,versions[digest]["id"],kind].append(
                    (planned[key],sample["started"],sample["terminal"],acks[key]))
        require(sum(indexes.values())==sum(map(len,samples.values())),"SLOT_REPLAY")
    require(sum(map(len,observations.values()))==report["totals"]["supported_fixed_version_slots"],
            "SUPPORTED_REPLAY")
    return observations,roster,dict(custodians),{k:counts[k] for k in (
        "scheduled_before","ack_before","interrupted_before","reconciled_before")}


def review(plan,packets,pin,fetch):
    W.exact_keys(plan,{"schema","old","new","switch_unix_ms","retain_until_unix_ms",
                       "min_overlap_ms","max_handoff_gap_ms"},"ROTATION")
    W.exact_keys(packets,set(SIDES),"ROTATION_PACKETS")
    require(len(T.blob(plan))<=T.LIMIT and len(T.blob(packets))<=T.LIMIT,"INPUT_BYTES")
    require(plan["schema"]=="local-pn5-rotation-v1" and H(plan)==W.digest(pin,"ROTATION_PIN"),
            "ROTATION_PIN")
    cut,stop,minimum,maximum = (W.v2_integer(plan[k],k,1) for k in (
        "switch_unix_ms","retain_until_unix_ms","min_overlap_ms","max_handoff_gap_ms"))
    cache = T.Cache(fetch)
    reports = {k:T.review(plan[k],packets[k],H(plan[k]),cache) for k in SIDES}
    old,new = (reports[k] for k in SIDES)
    roles = identities(plan["old"]["storage"],plan["new"]["storage"])
    require(plan["old"]["collector_sha256"]==plan["new"]["collector_sha256"],"SAME_COLLECTOR")
    windows = [(r[T.S],r[T.E],r["simultaneous_monitor"]["gaps"]) for r in (old,new)]
    first = new[T.S]
    clock = overlap(min(old[T.S],first),max(old[T.E],new[T.E]),windows)
    reasons = {k.upper()+"_CONTINUITY" for k,r in reports.items() if not r["local_checks_met"]}
    geometric = old[T.S] < first < cut < stop <= old[T.E] < new[T.E]
    if not geometric:
        reasons.add("RETENTION_GEOMETRY")
    if stop-first < minimum or clock["both_ms"] < minimum:
        reasons.add("DUAL_INTERVAL_SHORT")
    if clock["both_ms"] != max(0,min(old[T.E],new[T.E])-max(old[T.S],first)):
        reasons.add("DUAL_MONITOR_GAP")
    tokens = defaultdict(set)
    groups = []
    before = {}
    identities_seen = []
    for side in SIDES:
        r = reports[side]
        obs,roster,custodians,prior = _replay(plan[side],packets[side],r,cut,cache,tokens)
        identities_seen.append((roster,custodians,plan[side]["epochs"][0]["registration"]["body"]["max_sample_gap_ms"]))
        if prior["scheduled_before"]!=prior["ack_before"]:
            reasons.add("PENDING_AT_SWITCH")
        if prior["interrupted_before"]!=prior["reconciled_before"]:
            reasons.add("RECONCILED_AFTER_SWITCH_OR_OPEN")
        before[side] = prior
        for op in sorted(roster):
            for v in plan[side]["storage"]["versions"]:
                for kind in T.KINDS:
                    key = op,v["id"],kind
                    check = split(obs[key],first,cut,stop,maximum) if geometric else dict(
                        pre=0,post=0,largest_gap_ms=None,satisfied=False)
                    groups.append(dict(side=side,operator=op,version=v["id"],kind=kind,**check))
    if identities_seen[0]!=identities_seen[1]:
        reasons.add("CONTROL_OR_CADENCE_CHANGED")
    require(len(groups)==24,"TWO_FIXED_TRIPLES")
    if any(not g["satisfied"] for g in groups):
        reasons.add("DUAL_SAMPLE_OR_GAP")
    total = {key:old["totals"][key]+new["totals"][key] for key in old["totals"]}
    phases = dict(required=48,pre=sum(g["pre"]>0 for g in groups),
                  post=sum(g["post"]>0 for g in groups),streams_required=24,
                  streams_met=sum(g["satisfied"] for g in groups))
    return dict(DENIED,schema="local-pn5-rotation-report-v1",rotation_sha256=pin,
                local_checks_met=not reasons,failure_codes=sorted(reasons),
                versions=roles,switch_unix_ms=cut,retain_until_unix_ms=stop,
                monitor_partition=clock,prior=before,phases=phases,groups=groups,
                campaigns=reports,totals=total,object_bytes=cache.bytes)


def checkpoint(path,plan,packets,pin,fetch,previous):
    """One frozen retrospective decision. Reopening requires both original histories."""
    W.digest(previous,"PREVIOUS")
    result = review(plan,packets,pin,fetch)
    old,new = (H(result["campaigns"][k]) for k in SIDES)
    head = H(dict(schema="local-pn5-rotation-checkpoint-v1",plan=pin,inputs=H(packets),
                  old=old,new=new,report=H(result)))
    db = sqlite3.connect(path,timeout=5)
    try:
        with db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS pn5_rotation_v1 "
                       "(id INTEGER PRIMARY KEY CHECK(id=1), plan TEXT, ab TEXT, bc TEXT, head TEXT)")
            row = db.execute("SELECT plan,ab,bc,head FROM pn5_rotation_v1 WHERE id=1").fetchone()
            frozen = pin,old,new,head
            if row is None:
                require(previous==pin,"INITIAL_PIN")
                db.execute("INSERT INTO pn5_rotation_v1 VALUES(1,?,?,?,?)",frozen)
            else:
                require(previous==row[-1],"PREVIOUS_HEAD")
                require(row==frozen,"REPLAY_CHANGED")
    finally:
        db.close()
    return dict(result,head_sha256=head,reopened=row is not None)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("plan",type=Path)
    cli.add_argument("packets",type=Path)
    cli.add_argument("--pin",required=True)
    cli.add_argument("--objects",required=True,type=Path)
    cli.add_argument("--journal",type=Path)
    cli.add_argument("--previous")
    args = cli.parse_args()
    try:
        plan,packets = (W.decode(T.bounded(p)) for p in (args.plan,args.packets))
        def get(ref):
            return T.bounded(args.objects/W.digest(ref,"OBJECT_ID"),T.MAX_OBJECT)
        if args.journal is None:
            require(args.previous is None,"JOURNAL_REQUIRED")
            result = review(plan,packets,args.pin,get)
        else:
            result = checkpoint(args.journal,plan,packets,args.pin,get,args.previous)
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,RecursionError,
            OSError,sqlite3.Error,OverflowError) as exc:
        result = dict(DENIED,local_checks_met=False,input_error=type(exc).__name__)
    print(json.dumps(result,sort_keys=True,indent=2))
    return 0 if result["local_checks_met"] else 2


if __name__=="__main__":
    raise SystemExit(main())
