"""Frozen cross-package transport evaluation. No admission or payment side effects."""
from fractions import Fraction
from hashlib import sha256
import json
from math import comb
import subprocess
import sys

import public_transport_fit as fit
import public_transport_native as native
import public_transport_receiver as rx
from public_transport_source import HERE, PARTS, digest, require

FIT_COMMIT = "83557b89c5c242167816a8d86efc76bdf202d17c"


def sign(delta):
    n = len(delta)
    wins = sum(x>0 for x in delta)
    losses = sum(x<0 for x in delta)
    total = wins + losses
    tail = Fraction(sum(comb(total,i) for i in range(wins,total+1)),1<<total)
    gate = n>=20 and sum(delta)>0 and wins>losses and 80*tail<=1
    return dict(wins=wins,losses=losses,ties=n-total,net=sum(delta),mean=str(Fraction(sum(delta),n)),
                one_sided=str(tail),gate=gate)


def frozen(args):
    raw = (HERE/"public_transport_lock.json").read_bytes()
    require(digest(raw)==rx.LOCK,"unsealed model")
    lock,head,rule,stream,cache,times = fit.setup(args.inputs,args.build,args.toolchain,args.compiler)
    require(fit.show(lock).encode()==raw, "training drift")
    return lock,head,rule,stream,cache,times


def transfer(mode, batch, head, rule, build):
    raw = batch.raw
    begin = fit.now()
    model = rx.policy(mode,head,rule)
    if mode=="oracle":
        catalog = [[fit.encode(x,k) for k in range(3)] for x in raw]
        picks = [fit.shortest(tuple(map(len,c))) for c in catalog]
        payloads = [row[k] for row,k in zip(catalog,picks,strict=True)]
        logits = None
    else:
        picks,logits = fit.predict(raw,mode,head,rule,build)
        payloads = [fit.encode(x,k) for x,k in zip(raw,picks,strict=True)]
    times = dict(choice_and_compression=fit.elapsed(begin))
    start = fit.now()
    control = rx.expected(model,raw,picks)
    identity = sha256(control).digest()
    frames = [rx.frame(identity,i,k,v) for i,(k,v) in enumerate(zip(picks,payloads,strict=True))]
    data = control + b"".join(frames)
    times["control_and_framing"] = fit.elapsed(start)
    start = fit.now()
    result = subprocess.run([sys.executable,"-I","-B",rx.__file__],input=data,
                            capture_output=True,timeout=60,check=True)
    times["receiver_with_startup"] = fit.elapsed(start)
    times["inside_receiver"] = json.loads(result.stderr)
    return dict(picks=picks,logits=logits,sizes=list(map(len,payloads)),wire=list(map(len,frames)),
                deployment=len(model),control=len(control),reply=result.stdout,identity=identity,
                trace_bytes=len(result.stderr), request=digest(data)),times


def observe(mode, result, costs, central, target, batch, build):
    picks = result["picks"]
    metric = fit.summary(costs,picks)
    payloads = [c[k] for c,k in zip(costs,picks,strict=True)]
    require(result["sizes"]==payloads and metric["bytes"]==sum(payloads),"different payload sizes")
    expected = rx.response(result["identity"],len(costs),central,target)
    returned = rx.readback(result["reply"],expected)
    # Consume the receiver's actual quantized words, after comparing both matrices and heads.
    decisions,logits = native.replay(build,"visibility",returned,[x for x,y in batch.rows])
    require(len(decisions)==len(batch.rows),"incomplete replay")
    same = sum(a==y for a,(_,y) in zip(decisions,batch.rows,strict=True))
    overhead = {k:result[k] for k in ("deployment","control","request")}
    overhead.update(reply=len(expected),frames=sum(result["wire"]))
    overhead["total"] = sum(overhead[k] for k in ("deployment","control","reply","frames"))
    used = dict(rows=len(batch.rows),correct=same,score_digest=logits,head=digest(expected[-rx.HEAD.size:]))
    return dict(method=mode,**metric,selector_scores=result["logits"],cost=overhead,consumer=used), returned


def compare(name,stats,results,costs):
    learned = results["learned"]["picks"]
    baseline = results[name]["picks"]
    delta = [int(a==fit.shortest(c))-int(b==fit.shortest(c))
             for a,b,c in zip(learned,baseline,costs,strict=True)]
    improvements = [x-y for x,y in zip(results[name]["wire"],results["learned"]["wire"],strict=True)]
    accuracy,bytes_test = sign(delta),sign(improvements)
    gap = stats[name]["cost"]["total"]-stats["learned"]["cost"]["total"]
    extra = stats["learned"]["cost"]["deployment"]-stats[name]["cost"]["deployment"]
    ceiling = stats[name]["cost"]["frames"]-stats["oracle"]["cost"]["frames"]
    require(bytes_test["net"]==gap+extra and bytes_test["net"]<=ceiling,"byte accounting")
    return dict(reference=name,accuracy=accuracy,wire_bytes=bytes_test,net_after_deployment=gap,
                extra_deployment=extra,maximum_variable_saving=ceiling,maximum_net_saving=ceiling-extra,
                pass_both=accuracy["gate"] and bytes_test["gate"] and gap>0)


def measure(batch,head,rule,build,refs):
    start = fit.now()
    central = native.moments(build,"visibility",batch.rows)
    target = native.solve(central)
    times = dict(central=fit.elapsed(start))
    begin = fit.now()
    costs = [fit.sizes(data) for data in batch.raw]
    times["independent_lengths"] = fit.elapsed(begin)
    stats,results = {},{}
    for mode in fit.POLICIES:
        result,meter = transfer(mode,batch,head,rule,build)
        results[mode] = result
        start = fit.now()
        stats[mode],returned = observe(mode,result,costs,central,target,batch,build)
        meter["readback_and_replay"] = fit.elapsed(start)
        meter["instrumentation_bytes"] = result["trace_bytes"]
        times[mode] = meter
    require(all(s["consumer"]==stats["learned"]["consumer"] for s in stats.values()),"readback drift")
    comparisons = {name:compare(baseline,stats,results,costs) for name,baseline in refs.items()}
    return dict(policies=stats,versus=comparisons,joint=all(row["pass_both"] for row in comparisons.values())),times,(central,returned)


def sources():
    return {key:digest((HERE/key).read_bytes()) for key in ("public_transport_receiver.py","public_transport_run.py")}


def run(args):
    before = sources()
    lock,head,rule,stream,cache,training = frozen(args)
    cases,panels,times = {},{},dict(training=training)
    for name in PARTS[2:]:
        batch,summary,clocks = fit.partition(stream,args.inputs,name,cache,args.build)
        result,measures,cases[name] = measure(batch,head,rule,args.build,lock["references"])
        panels[name] = dict(inventory=summary,**result)
        times[name] = dict(**clocks,measurements=measures)
        print(name,len(batch.raw),"files complete",file=sys.stderr,flush=True)
    start = fit.now()
    proof,elapsed = native.verify_hia(args.toolchain,args.compiler,cases)
    times["verification"] = fit.elapsed(start)
    times["hia_native_call_ns"] = elapsed
    require(sources()==before and fit.pins()==lock["sources"] and
            digest((HERE/"public_transport_lock.json").read_bytes())==rx.LOCK,"source drift")
    ok = all(panel["joint"] for panel in panels.values())
    return dict(schema=native.SCHEMA+"/observations",fit_commit=FIT_COMMIT,training=rx.LOCK,
                pins=before,panels=panels,all_panels_passed=ok,receiving_heads=proof,
                real_users=0,admission=False,payment=False,consensus=False),times


if __name__=="__main__":
    args = fit.arguments()
    report,times = run(args)
    with args.times.open("x") as dest:
        dest.write(fit.show(times))
    print(fit.show(report),end="")
