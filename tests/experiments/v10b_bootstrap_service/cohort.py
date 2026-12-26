"""Project successful finite service schedules into the original V10b cohort checker."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

import bootstrap as b

FORMAL="formal/pon-nakamoto-v1/"
DYNAMIC=FORMAL+"dynamic_participation_v1.py"
DOC="docs/protocol/pon-nakamoto-v1/details/DYNAMIC_PARTICIPATION_V1.md"
SOURCES={
    DYNAMIC:"ae72e36594267501b9b308198dafdc9f9acf80ce2f35f9e14ad56b48a4483bc9",
    "scripts/ci/pq_source_reader.py":"b3eb3f23b42c012dc1a5a07daa479db5e2982b2a20006f047552c9f13e1a65cb",
    "config/pon/devnet-v1.json":"4491b96ead11a020e8d71f27713368b65e663eef5cfc6fd0800a166b0c2a20d4",
    FORMAL+"joint_consensus_qualification.py":"14c6a9eef9da884bed2d24d4b07980b5ce8146760c162ec1b9827287b735f4ec",
    FORMAL+"NATIVE_FORK_MAPPING_V1.md":"aeaf1d009f123d5525d502cb079b4efd806569b3639501ab0da5f240b2d3e6f9",
    DOC:"f0ff1503c7ce5a9b19cb265f3f327862de50a879ea51642179845b7cb85c74c1"}


def load(root):
    for path,stamp in SOURCES.items():
        b.check(sha256((root/path).read_bytes()).hexdigest()==stamp,"V10b source "+path)
    cfg=json.loads((root/"config/pon/devnet-v1.json").read_bytes())
    b.check(cfg["not_mainnet"] is True and cfg["target_spacing_seconds"]*b.SECOND==b.SPACING,
            "development scope")
    spec=importlib.util.spec_from_file_location("bootstrap_participation_v10b",root/DYNAMIC)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module.audit_dynamic_participation


def trace(p,backlog,rate,delta,at_deadline):
    jobs,service,q=p.trial(backlog,rate,delta)
    cut=jobs[backlog-1].due
    b.check(q<=cut,"project only schedules meeting the announced entry objective")
    qualify=cut if at_deadline else q
    connect=jobs[backlog-1].ready+p.setup
    # Genesis has score 1 in this model. The native increment is 2 for this fixture.
    events=[dict(time=connect,kind="join",node="follower",generation=1,view_score=1)]
    for h,(job,times) in enumerate(zip(jobs,service,strict=True),1):
        task=f"h{h}"
        events.extend([
            dict(time=job.ready-b.GAMMA,kind="bind",task=task,node="producer",generation=1,
                 parent_score=1+2*(h-1),resource_units=1),
            dict(time=job.ready,kind="ready",task=task,weight=2,
                 provider_available=True,resource_units=0),
            dict(time=job.ready,kind="view",node="producer",generation=1,view_score=1+2*h),
            dict(time=times[2],kind="view",node="follower",generation=1,view_score=1+2*h)])
    events.append(dict(time=qualify,kind="qualify",node="follower",generation=1))
    # Stable order places same-tick completed views before qualification. The
    # original checker resolves that tick's maturities only after all events.
    events.sort(key=lambda row:row["time"])
    for i,e in enumerate(events,1):
        e["seq"]=i
    return {"schema":"pon-dynamic-participation-v1","source_commit":b.REV,
            "clock_domain":"declared_model_ticks",
            "window":{"start":0,"end":jobs[-1].due,"complete_events_as_declared":True},
            "bounds":{"delta_pub":delta,"gamma":b.GAMMA,"maximum_weight":2},
            "initial":{"reference_score":1,
                       "active":[{"node":"producer","generation":1,"view_score":1}],
                       "carry_in_tasks":[],"resource_units":0},
            "events":events}


def validate(report,document,backlog):
    n=128
    b.check(report["qualification"]=="HOLD_NO_GO" and not report["production_activation"] and
            not report["native_chain_growth_qualified"] and not report["native_common_prefix_qualified"]
            and not report["native_chain_quality_qualified"] and not report["physical_resource_cost_authenticated"],
            "qualification unchanged")
    b.check(report["declared_contract_holds"] and report["admissions"]==1 and
            not report["violations"] and not report["unknowns"] and not report["uncompleted_tasks"] and
            report["events_checked"]==len(document["events"])==4*n+2,"declared model")
    b.check(report["paced_progress_credit"]==report["total_ready_credit"]==2*n and
            report["credit_partition_exact"] and report["final_score_floor"]==1+2*n and
            report["entry_or_carryover_credit_debt"]==0 and len(report["floor_updates"])==n,
            "model scores and counts")
    for h,row in enumerate(report["floor_updates"],1):
        expected=["producer"] if h<backlog else ["follower","producer"]
        b.check(row["active_nodes"]==expected and row["score_floor"]==1+2*h and
                row["time"]==h*b.SPACING+document["bounds"]["delta_pub"],"all original deadlines")


def report(root):
    checker=load(root)
    observations=[]
    for batch,p,_ in b.profiles():
        for delta in b.BUDGETS:
            for lag in b.COUNTS:
                rate=p.minimum(lag,delta)
                if rate is None:
                    continue
                for mode in ("earliest","deadline"):
                    doc=trace(p,lag,rate,delta,mode=="deadline")
                    obj=checker(doc)
                    validate(obj,doc,lag)
                    observations.append([batch,delta,lag,rate,mode,obj["input_sha256"],
                                         sha256(b.v.compact(obj)).hexdigest()])
    return b.v.compact(dict(revision=b.REV,inputs=SOURCES,qualification="HOLD_NO_GO",
                            records=observations))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    sys.stdout.buffer.write(report(parser.parse_args().root.resolve()))
