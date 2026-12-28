"""Bounded local continuity accounting. Not a WAN runner, signature check, grant or release."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

import pn5_paired as P
from pn5_intervals import gap_stats, union_stats, restoration

R, W, H = P.R, P.R.W, P.R.H
S, E = R.START, R.END
LIMIT = 32 << 20
MAX_OBJECT = 1 << 20
MAX_EPOCHS, MAX_SLOTS, MAX_GROUPS, MAX_TICKS = 16, 16_384, 16_384, 262_144
KINDS = ("cell_retrieval", "replica_repair")
DENIED = dict(R.C.DISABLED, arithmetic_only=True, authenticated_acknowledgments=False,
              physical_replica_independence_verified=False, continuous_service_verified=False,
              storage_renewal_verified=False, final_use=False, raw_receipts_cryptographically_verified=False,
              author_and_provider_loss_verified=False, complete_byte_readback_verified=False,
              actual_inference_verified=False, payment_or_expiry_verified=False)
INPUTS = {"observations", "monitoring", "pressure_observations", "journal", "acknowledgments"}


def require(ok, name):
    if not ok:
        raise ValueError(name)


def blob(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def bounded(path, limit=LIMIT):
    with path.open("rb") as f:
        data = f.read(limit + 1)
    require(len(data) <= limit, "CONTINUITY_BYTES")
    return data


class Cache:
    """Cap unique metadata and evidence bytes. No remote or payload access."""
    def __init__(self, fetch):
        self.fetch = fetch
        self.data = {}
        self.bytes = self.ticks = 0

    def __call__(self, ref):
        W.digest(ref, "OBJECT_ID")
        if ref not in self.data:
            try:
                value = self.fetch(ref)
            except OSError:
                value = None
            except ValueError as exc:
                raise OverflowError("OBJECT_READ_BOUND") from exc
            if value is not None:
                if type(value) is not bytes or len(value)>MAX_OBJECT:
                    raise OverflowError("OBJECT_BYTES")
                self.bytes += len(value)
            if self.bytes > LIMIT or len(self.data) >= 131_072:
                raise OverflowError("OBJECT_LIMIT")
            self.data[ref] = value
        return self.data[ref]


def receipt_status(packet, root, config, series_pin, ops, windows, cache):
    rows = {row["id"]:row for row in packet["observations"]}
    acks = {}
    failures = []
    used = set()
    for ref in packet["acknowledgments"]:
        R.C.unique_digest(ref, used, "ACK_RECEIPT")
        raw = cache(ref)
        if not raw or sha256(raw).hexdigest() != ref:
            failures.append(ref)
            continue
        ack = W.decode(raw)
        W.exact_keys(ack, {"schema","series_sha256","registration_sha256","collector_sha256","id",
                           "row_sha256","operation_sha256","raw_receipt_sha256","ack_unix_ms"}, "ACK")
        key = W.v2_name(ack["id"], "ACK_ID")
        require(key in ops and key in rows and key not in acks, "ACK_SCHEDULE")
        row = rows[key]
        require(ack["schema"] == "local-pn5-collector-v1" and ack["series_sha256"] == series_pin
                and ack["registration_sha256"] == root and ack["collector_sha256"] == config["collector_sha256"]
                and ack["row_sha256"] == H(row) and ack["operation_sha256"] == ops[key]["operation_sha256"]
                and ack["raw_receipt_sha256"] == row["raw_receipt_sha256"], "ACK_BINDING")
        acks[key] = W.v2_integer(ack["ack_unix_ms"],"ACK_CLOCK",row["recorded_unix_ms"])
    counts = Counter({name:0 for name in ("missing_row","unsupported_row","missing_ack",
                                         "late_ack","acknowledged")})
    supported = set()
    acknowledged = set()
    for key, task in ops.items():
        if key not in rows:
            counts["missing_row"] += 1
            continue
        source = rows[key]["raw_receipt_sha256"]
        body = cache(source)
        if not body or sha256(body).hexdigest()!=source:
            counts["unsupported_row"] += 1
            continue
        supported.add(key)
        if key not in acks:
            counts["missing_ack"] += 1
        elif acks[key] > windows[task["window"]]["report_by_unix_ms"]:
            counts["late_ack"] += 1
        else:
            acknowledged.add(key)
            counts["acknowledged"] += 1
    require(sum(counts.values())==len(ops),"ACK_DENOMINATOR")
    return dict(scheduled=len(ops), submitted=len(used), invalid_objects=len(failures),
                verified_shape=len(acks), classification=dict(sorted(counts.items()))), supported, acknowledged


def split_campaign(manifest, observations, sidecar, registration, journal, root, pairs, pairs_pin, acks):
    """Map existing reader arguments to the two envelopes. No receipt is created or signed."""
    require(H(registration)==W.digest(root,"REGISTRATION_PIN") and
            H(pairs)==W.digest(pairs_pin,"PAIRS_PIN"),"INPUT_PINS")
    W.exact_keys(sidecar,{"schema","profile","monitoring","pressure_observations"},"SIDECAR")
    require(sidecar["schema"]==R.C.SIDECAR,"SIDECAR_SCHEMA")
    return (dict(manifest=manifest,profile=sidecar["profile"],registration=registration,pairs=pairs),
            dict(registration_sha256=root,observations=observations,journal=journal,
                 monitoring=sidecar["monitoring"],pressure_observations=sidecar["pressure_observations"],
                 acknowledgments=acks))


def run_epoch(item, packet, config, pin, cache, tokens):
    manifest,profile,reg,pair = (item[k] for k in ("manifest","profile","registration","pairs"))
    root = H(reg)
    side = dict(schema=R.C.SIDECAR,profile=profile,monitoring=packet["monitoring"],
                pressure_observations=packet["pressure_observations"])
    for task in manifest["schedule"]:
        R.C.unique_digest(task["operation_sha256"],tokens["operations"],"SERIES_OP")
    for w in profile["pressure_windows"]:
        for ident in w["operations"]:
            R.C.unique_digest(ident,tokens["operations"],"SERIES_OP")
    for field in ("observations","pressure_observations","monitoring"):
        key = "receipt_sha256" if field=="monitoring" else "raw_receipt_sha256"
        for row in packet[field]:
            R.C.unique_digest(row[key],tokens["receipts"],"SERIES_RECEIPT")
    for field in ("journal","acknowledgments"):
        for ref in packet[field]:
            R.C.unique_digest(ref,tokens["receipts"],"SERIES_RECEIPT")
    # The unchanged, candidate PN5 reader owns all V4, paired and interrupted operations.
    evidence = P.paired(manifest,packet["observations"],side,reg,packet["journal"],root,cache,pair,H(pair))
    base = evidence["base"]
    reasons = set(base["failure_codes"])
    if not evidence["local_checks_met"]:
        reasons.add("PAIRED_CHECKS_UNMET")
    support = base["receipt_present"]
    chosen = set(base["fixed_operators"])
    windows = {r["id"]:r for r in manifest["windows"]}
    cohorts = {r["id"]:r for r in manifest["cohorts"]}
    schedule = {r["id"]:r for r in manifest["schedule"]}
    ack, present, acknowledged = receipt_status(packet,root,config,pin,schedule,windows,cache)
    if len(acknowledged)!=len(schedule) or ack["invalid_objects"]:
        reasons.add("COLLECTOR_INCOMPLETE")
    rows = {r["id"]:r for r in packet["observations"] if r["id"] in present}
    require(len(rows)==base["receipt_present_totals"]["terminal"],"SUPPORTED_DISAGREEMENT")
    storage = config["storage"]
    versions = {r["manifest_sha256"]:r for r in storage["versions"]}
    ref = profile["qualification_refs"].get("two_version_storage_plan")
    if ref is None or not cache(ref) or W.decode(cache(ref))!=storage or sha256(cache(ref)).hexdigest()!=ref:
        reasons.add("STORAGE_BINDING_UNAVAILABLE")
    timely,_,_ = R.deadlines(manifest,rows,chosen,versions,reasons)
    require(len(timely)==base["receipt_present_totals"]["timely"],"TIMELY_DISAGREEMENT")
    supported_timely = timely & acknowledged
    tick_sets = defaultdict(list)
    bad = set(base["monitor_sampling"]["discarded"])
    for segment in side["monitoring"]:
        if segment["receipt_sha256"] in bad:
            continue
        ticks = W.decode(cache(segment["receipt_sha256"]))["ticks_unix_ms"]
        cache.ticks += len(ticks)
        require(cache.ticks<=MAX_TICKS,"TICK_LIMIT")
        if segment["operator"] in chosen:
            tick_sets[segment["operator"]].extend(ticks)
    # Every V4 group is retained. Split the release-specific denominators a second time.
    window_groups = {}
    for op in sorted(chosen):
        for version in sorted(versions):
            for kind in KINDS:
                for window in windows:
                    window_groups[op,version,kind,window]=Counter()
    samples = defaultdict(list)
    others=Counter()
    eligible=0
    for key,task in schedule.items():
        op=task["operator"]
        policy=cohorts[task["cohort"]]
        kind=policy["kind"]
        if op not in chosen or kind not in KINDS:
            others["not_fixed_cell"]+=1
            continue
        expected=task["expected"]
        version=expected["manifest_sha256"]
        if version not in versions or any(expected[k]!=versions[version][k] for k in R.CELL):
            others["unmatched_version"]+=1
            reasons.add("UNREGISTERED_CELL_VERSION")
            continue
        row=rows.get(key)
        observed=key in supported_timely and (kind!="replica_repair" or
                     chosen<=set(row["result"]["complete_replica_operators"]))
        at=task["scheduled_unix_ms"]
        samples[op,version,kind].append(dict(scheduled=at,deadline=at+policy["max_completion_ms"],
                     started=row["started_unix_ms"] if row else None,
                     terminal=row["terminal_unix_ms"] if row else None,supported=observed))
        bucket=window_groups[op,version,kind,task["window"]]
        bucket.update(dict(scheduled=1,recorded=int(row is not None),timely=int(key in timely),
                           acknowledged=int(key in acknowledged),supported=int(observed)))
        eligible+=1
    require(eligible+sum(others.values())==len(schedule),"SCHEDULE_PARTITION")
    by_window=[]
    for (op,version,kind,w),counter in sorted(window_groups.items()):
        by_window.append(dict(operator=op,version=version,kind=kind,window=w,
                **{k:counter[k] for k in ("scheduled","recorded","timely","acknowledged","supported")}))
        if not counter["supported"]:
            reasons.add("NO_SUPPORTED_VERSION_SAMPLE_IN_WINDOW")
    # An interruption is not retroactively successful when its separate recovery is observed.
    reconciled=set(base["repair"]["reconciled"])
    confirmed=sum(a in reconciled and a in acknowledged and b in supported_timely
                  for a,b in base["repair"]["registered_pairs"].items())
    if confirmed!=len(base["repair"]["registered_pairs"]):
        reasons.add("ACK_RECONCILIATION_OPEN")
    pressure = support["pressure_phases"]
    require(len(pressure)==3 and all(sum(p[k] for k in ("timely","missing","late","failed"))
                                    ==p["scheduled"]==3 for p in pressure),"PHASE_PARTITION")
    counted = len(evidence["measured"])
    phase = dict(required=6,measured=counted,unmeasured=6-counted,
                 met=evidence["satisfied"],measured_not_met=counted-evidence["satisfied"])
    measure=dict(registration_sha256=root,native_report_sha256=H(evidence),
                 native_local_checks_met=evidence["local_checks_met"],
                 declared=base["declared_totals"],receipt_present=base["receipt_present_totals"],
                 declared_v4_cohorts=base["declared"]["v4"]["cohorts"],supported_v4_cohorts=support["v4"]["cohorts"],
                 pressure_declared=base["declared"]["pressure_phases"],pressure_supported=pressure,
                 paired=phase,interruption=base["repair"],acknowledged_reconciliations=confirmed,
                 acknowledgments=ack,supported_timely=len(supported_timely),other_scheduled=dict(others),
                 fixed_version_groups=by_window,monitor_sampling=base["monitor_sampling"],
                 failure_codes=sorted(reasons))
    names={r["id"]:r for r in manifest["operators"]}
    roster={op:[manifest["operator_subjects"][op],names[op]["administrator"],names[op]["endpoint"],
                names[op]["failure_domain"],profile["hosting_providers"].get(op),
                support["v4"]["candidate_operator_control_groups"][op]] for op in sorted(chosen)}
    for op in roster:
        grant = reg["grants"][op]
        data = cache(grant)
        if not data or sha256(data).hexdigest()!=grant:
            reasons.add("CUSTODIAN_UNOBSERVED")
        else:
            measure.setdefault("custodian_pins",{})[op]=H(W.decode(data)["custodian"])
    measure["failure_codes"]=sorted(reasons)
    return measure,roster,samples,tick_sets,support["monitoring"]


def review(config, packets, pin, fetch):
    """Closed series. A predeclared episode absent from packets gets zero observations."""
    W.exact_keys(config,{"schema","storage","collector_sha256","epochs","max_probe_gap_ms",
                         "max_restore_ms"},"SERIES")
    require(config["schema"]=="local-pn5-continuity-v1" and H(config)==W.digest(pin,"PIN"),"SERIES_PIN")
    require(len(blob(config))<=LIMIT and len(blob(packets))<=LIMIT,"INPUT_BYTES")
    W.digest(config["collector_sha256"],"COLLECTOR")
    gap=W.v2_integer(config["max_probe_gap_ms"],"PROBE_GAP",1)
    restore=W.v2_integer(config["max_restore_ms"],"RESTORE_MS",1)
    storage=config["storage"]
    W.exact_keys(storage,{"schema","shared_base_sha256","versions"},"STORAGE")
    require(storage["schema"]=="local-pn5-storage-v1","STORAGE_SCHEMA")
    W.digest(storage["shared_base_sha256"],"SHARED_BASE")
    ids=W.indexed(storage["versions"],R.CELL|{"id","dependency_sha256"},"VERSIONS",2)
    for v in ids.values():
        W.cell_fields(v)
        W.digest(v["dependency_sha256"],"DEPENDENCY")
    require(len(ids)==len({v["manifest_sha256"] for v in ids.values()})
            ==len({v["dependency_sha256"] for v in ids.values()})==2,"TWO_VERSIONS")
    epochs=R.C.array(config["epochs"],"EPISODES",MAX_EPOCHS)
    require(epochs,"EMPTY_SERIES")
    packets_by_root={}
    for packet in R.C.array(packets,"PACKETS",MAX_EPOCHS):
        W.exact_keys(packet,INPUTS|{"registration_sha256"},"PACKET_FIELDS")
        root=W.digest(packet["registration_sha256"],"PACKET_ROOT")
        require(root not in packets_by_root,"DUPLICATE_PACKET")
        for key in INPUTS:
            R.C.array(packet[key],key,MAX_SLOTS)
        packets_by_root[root]=packet
    gaps=defaultdict(list)
    ticks=defaultdict(list)
    all_samples=defaultdict(list)
    tokens=defaultdict(set)
    reports=[]
    cache=Cache(fetch)
    reasons=set()
    previous=first=reference=cadence=None
    custodians={}
    slots=groups=0
    for index,entry in enumerate(epochs):
        W.exact_keys(entry,{"manifest","profile","registration","pairs"},"EPISODE")
        manifest=entry["manifest"]
        registered=entry["registration"]
        root=H(registered)
        R.C.unique_digest(root,tokens["roots"],"REGISTRATION")
        present=root in packets_by_root
        packet=packets_by_root.pop(root,{key:[] for key in INPUTS})
        slots+=len(manifest["schedule"])
        groups+=(len(manifest["operators"])*len(manifest["cohorts"])+12)*len(manifest["windows"])
        require(slots<=MAX_SLOTS and groups<=MAX_GROUPS and len(manifest["operators"])<=12,
                "SERIES_LIMIT")
        start=W.v2_integer(manifest[S],"EPOCH_START",previous or 1)
        stop=W.v2_integer(manifest[E],"EPOCH_END",start+1)
        record,roster,samples,epoch_ticks,monitor=run_epoch(entry,packet,config,pin,cache,tokens)
        record.update(generation=index+1,packet_present=present)
        reports.append(record)
        reasons.update(record["failure_codes"])
        for op,value in record.get("custodian_pins",{}).items():
            if custodians.setdefault(op,value)!=value:
                reasons.add("CUSTODIAN_CHANGED")
        if not present:
            reasons.add("ABSENT_EPOCH")
        if first is None:
            first=start
            reference=roster
            cadence=registered["body"]["max_sample_gap_ms"]
        require(roster==reference and registered["body"]["max_sample_gap_ms"]==cadence,
                "FIXED_ROSTER_OR_CADENCE")
        for op in roster:
            if previous is not None and start>previous:
                gaps[op].append([previous,start])
            gaps[op].extend(monitor[op]["gaps_unix_ms"])
            ticks[op].extend(epoch_ticks[op])
        previous=stop
        for identity,rows in samples.items():
            all_samples[identity].extend(rows)
    require(not packets_by_root,"UNEXPECTED_CAMPAIGN")
    by_operator={}
    streams=[]
    for op in reference:
        coverage=union_stats(first,previous,gaps[op])
        sampled=gap_stats(first,previous,ticks[op])
        by_operator[op]=dict(coverage=coverage,ticks=sampled)
        if coverage["missing_ms"] or not sampled["points"] or sampled["largest_ms"]>cadence:
            reasons.add("MONITOR_GAP")
        for v in ids.values():
            for kind in KINDS:
                stream=all_samples[op,v["manifest_sha256"],kind]
                success=[r["terminal"] for r in stream if r["supported"]]
                plan=gap_stats(first,previous,[r["scheduled"] for r in stream])
                observed=gap_stats(first,previous,success)
                debt=restoration(stream,previous,restore)
                require(len(stream)==len(success)+debt["unsuccessful"],"STREAM_PARTITION")
                if not success or max(plan["largest_ms"],observed["largest_ms"])>gap:
                    reasons.add("VERSION_PROBE_GAP")
                if debt["open"] or debt["restored_late"]:
                    reasons.add("LATE_OR_OPEN_REOBSERVATION")
                streams.append(dict(operator=op,version=v["id"],kind=kind,scheduled=plan,
                                    successful=observed,return_after_non_success=debt))
    simultaneous=union_stats(first,previous,[g for spans in gaps.values() for g in spans])
    n_success=sum(x["successful"]["points"] for x in streams)
    n_fixed=sum(x["scheduled"]["points"] for x in streams)
    extras=sum(sum(r["other_scheduled"].values()) for r in reports)
    require(n_fixed+extras==slots,"SERIES_PARTITION")
    totals=dict(scheduled=slots,other_scheduled=extras,fixed_version_slots=n_fixed,
                supported_fixed_version_slots=n_success,recorded=sum(r["declared"]["terminal"] for r in reports),
                raw_present=sum(r["receipt_present"]["terminal"] for r in reports),
                ack_by_cutoff=sum(r["acknowledgments"]["classification"].get("acknowledged",0)
                                  for r in reports),ack_and_timely=sum(r["supported_timely"] for r in reports),
                pressure_scheduled=9*len(reports),pairs_required=6*len(reports),
                pairs_met=sum(r["paired"]["met"] for r in reports),
                pairs_unmeasured=sum(r["paired"]["unmeasured"] for r in reports),
                pairs_measured_not_met=sum(r["paired"]["measured_not_met"] for r in reports))
    require(totals["pairs_required"]==sum(totals[k] for k in
            ("pairs_met","pairs_unmeasured","pairs_measured_not_met")),"PAIR_DENOMINATOR")
    for key in ("missing","timely","late","failed"):
        totals["pressure_"+key]=sum(p[key] for r in reports for p in r["pressure_supported"])
    require(slots>=totals["recorded"]>=totals["raw_present"]>=totals["ack_by_cutoff"]
            >=totals["ack_and_timely"]>=n_success,"REPORT_DENOMINATOR")
    return dict(DENIED,schema="local-pn5-continuity-report-v1",series_sha256=pin,local_checks_met=not reasons,
                failure_codes=sorted(reasons),start_unix_ms=first,end_unix_ms=previous,totals=totals,
                observed_generations=sum(r["packet_present"] for r in reports),registered_generations=len(epochs),
                simultaneous_monitor=simultaneous,operators=by_operator,streams=streams,epochs=reports,
                unique_object_bytes=cache.bytes,monitor_ticks=cache.ticks)


def checkpoint(path, config, packets, pin, fetch, through, previous):
    """Close one further episode or exactly replay a checkpoint. No evidence bytes are stored."""
    W.digest(previous,"PREVIOUS_CHECKPOINT")
    require(type(through) is int and 1<=through<=len(config["epochs"]),"CLOSED_PREFIX")
    allowed={H(e["registration"]) for e in config["epochs"][:through]}
    require(all(p["registration_sha256"] in allowed for p in packets),"FUTURE_PACKET")
    report=review(config,packets,pin,fetch)
    submitted={p["registration_sha256"]:p for p in packets}
    chain=[]
    parent=pin
    for number,r in enumerate(report["epochs"][:through],1):
        digest=H(dict(schema="local-pn5-checkpoint-v1",series=pin,previous=parent,number=number,
                      packet=H(submitted.get(r["registration_sha256"])),epoch=H(r)))
        chain.append((number,digest))
        parent=digest
    db=sqlite3.connect(path,timeout=5)
    try:
        with db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS pn5_local_v1 (seq INTEGER PRIMARY KEY, pin TEXT NOT NULL)")
            old=db.execute("SELECT seq,pin FROM pn5_local_v1 ORDER BY seq LIMIT 17").fetchall()
            require(len(old) in (through-1,through) and old==chain[:len(old)],"CHANGED_PREFIX")
            expected=old[-1][1] if old else pin
            require(previous==expected,"STALE_CHECKPOINT")
            if len(old)==through-1:
                db.execute("INSERT INTO pn5_local_v1 VALUES(?,?)",chain[-1])
    finally:
        db.close()
    final=through==len(config["epochs"])
    if not final:
        return dict(DENIED,schema="local-pn5-prefix-v1",closed=through,series_sha256=pin,
                    head_sha256=parent,local_checks_met=False,complete=False)
    return dict(report,closed=through,head_sha256=parent,complete=True)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("series",type=Path)
    cli.add_argument("packets",type=Path)
    cli.add_argument("--series-sha256",required=True)
    cli.add_argument("--objects",type=Path,required=True)
    cli.add_argument("--journal",type=Path)
    cli.add_argument("--through",type=int)
    cli.add_argument("--previous")
    args=cli.parse_args()
    try:
        config=W.decode(bounded(args.series))
        packets=W.decode(bounded(args.packets))
        def get(key):
            return bounded(args.objects/W.digest(key,"OBJECT_ID"),MAX_OBJECT)
        if args.journal is not None:
            result=checkpoint(args.journal,config,packets,args.series_sha256,get,args.through,args.previous)
        else:
            require(args.through is None and args.previous is None,"JOURNAL_REQUIRED")
            result=review(config,packets,args.series_sha256,get)
    except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError,OverflowError,RecursionError,
            sqlite3.Error) as exc:
        result=dict(DENIED,local_checks_met=False,input_error=type(exc).__name__)
    print(json.dumps(result,ensure_ascii=True,sort_keys=True,indent=2))
    return 0 if result["local_checks_met"] else 2


if __name__=="__main__":
    raise SystemExit(main())
