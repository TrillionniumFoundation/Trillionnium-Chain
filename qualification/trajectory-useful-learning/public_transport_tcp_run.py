"""Cold, withdrawal and rebuild costs over actual isolated application sockets."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import public_transport_batch as b
import public_transport_batch_run as local
import public_transport_fit as fit
import public_transport_ledger as durable
import public_transport_native as native
import public_transport_receiver as rx
import public_transport_run as prior
import public_transport_session as process
from public_transport_source import HERE, PARTS, digest, require


MODES = ("file","owner_sum")
NOTICES = (None,"first","owner3","owner7",None)


def inputs():
    record = (HERE/"public_transport_batch_results.json").read_bytes()
    require(digest(record)==durable.BASE and
            digest((HERE/"public_transport_tcp_protocol.md").read_bytes())==durable.PLAN,"scope")
    base = json.loads(record)
    require(local.pins()==base["pins"],"batch method")
    original = json.loads((HERE/"public_transport_results.json").read_bytes())
    require(prior.sources()==original["pins"],"initial method")
    return base,original


def pins():
    return {name:digest((HERE/name).read_bytes()) for name in
            ("public_transport_peer.py","public_transport_ledger.py",
             "public_transport_session.py","public_transport_tcp_run.py")}


def check_local(entry, cost, matrix, head):
    require(entry["cost"] == cost["base"], "protocol cost drift")
    old = rx.response(bytes.fromhex(entry["control"]),entry["live_groups"],matrix,head)
    require(digest(old)==entry["response"] and digest(old[-rx.HEAD.size:])==entry["head"],
            "earlier numerical payload")


def experiment(root, mode, name, raw, cases, base):
    journal_path = root/(mode+"-"+name)
    profile = b.profile(name,mode)
    journal = durable.Journal(journal_path,profile,len(raw),create=True)
    received,statistics,times = {},{},{}
    for stages in ((0,1,2,3),(4,)):
        if stages[0]==4:
            journal = durable.Journal(journal_path,profile,len(raw))
        with process.Session(journal,name,mode,raw) as session:
            for step in stages:
                event = b.STEPS[step]
                matrix,head = cases[event]
                start = fit.now()
                if NOTICES[step]:
                    journal.withdraw(NOTICES[step])
                session.prepare(step,matrix,head)
                prepare = fit.elapsed(start)
                start = fit.now()
                session.collect()
                transfer = fit.elapsed(start)
                start = fit.now()
                returned = session.commit()
                require(returned==head, "changed solve")
                received[event] = returned
                final = step==stages[-1]
                cost = session.account(final)
                times[event] = dict(prepare=prepare,transfer=transfer,publish=fit.elapsed(start))
                check_local(base[event],cost,matrix,returned)
                current = journal.snapshot()
                statistics[event] = dict(cost=cost,height=current.height,chain=current.head,
                                         receipt=current.accepted,grants=len(current.models))
    require(received["seventh_out"]==received["rebuild"],"rebuild")
    return received,statistics,times


def totals(events):
    out = {}
    for stage,steps in (("initial",(0,)),("cumulative",(0,1,2,3)),("rebuild",(4,))):
        out[stage] = {key:sum(events[b.STEPS[step]]["cost"][key] for step in steps)
                      for key in ("tcp","application_total")}
    return out


def run(args):
    pinned = pins()
    base,original = inputs()
    lock,_,_,stream,cache,training = prior.frozen(args)
    panels,checks,timing = {},{},dict(training=training)
    with TemporaryDirectory() as work:
        for name in PARTS[2:]:
            start = fit.now()
            panel = base["panels"][name]
            raw,files = local.panel(stream,args.inputs,name,cache,args.build,original["panels"][name])
            cases,features = {},{}
            for step,event in enumerate(b.STEPS):
                rows = [row for i,file in enumerate(files) if b.active(i,step) for row in file]
                features[event] = [f for f,_ in rows]
                matrix = native.moments(args.build,"visibility",rows)
                cases[event] = (matrix,native.solve(matrix))
            timing[name] = dict(reference=fit.elapsed(start))
            methods,summary = {},{}
            for mode in MODES:
                received,methods[mode],timing[name][mode] = experiment(
                    Path(work),mode,name,raw,cases,panel["methods"][mode])
                summary[mode] = totals(methods[mode])
                print(name,mode,summary[mode],file=sys.stderr,flush=True)
            start = fit.now()
            scores = {}
            for event,head in received.items():
                _,logits = native.replay(args.build,"visibility",head,features[event])
                require(logits==panel["consumer"][event]["score_digest"],"consumer scores")
                scores[event] = logits
                checks[name+"-"+event] = (cases[event][0],head)
            timing[name]["replay"] = fit.elapsed(start)
            savings = {}
            for phase,values in summary["file"].items():
                savings[phase] = {k:v-summary["owner_sum"][phase][k] for k,v in values.items()}
            panels[name] = dict(methods=methods,summary=summary,savings=savings,scores=scores)
    start = fit.now()
    verified,elapsed = native.verify_hia(args.toolchain,args.compiler,checks)
    require(verified==base["receiving_heads"], "HRV1 proof drift")
    timing["verification"] = fit.elapsed(start)
    timing["hia_ns"] = elapsed
    require(pinned==pins() and lock["sources"]==fit.pins() and inputs()[0]==base,"source drift")
    return dict(schema=native.SCHEMA+"/tcp",base=durable.BASE,protocol=durable.PLAN,pins=pinned,
                panels=panels,hia_reproduced=len(verified["results"]),
                real_users=0,external_network=False,payment=False,consensus=False),timing


if __name__=="__main__":
    args = fit.arguments()
    report,timing = run(args)
    with args.times.open("x") as dest:
        dest.write(fit.show(timing))
    print(fit.show(report),end="")
