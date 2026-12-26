"""Count complete simulated transfers for fixed-input per-owner aggregation and retraction."""
from hashlib import sha256
import json
import sys

import public_transport_batch as b
import public_transport_fit as fit
import public_transport_native as native
import public_transport_receiver as rx
import public_transport_run as previous
from public_transport_source import HERE, PARTS, digest, require


SOURCE = "8176888ea160c52b8b52c407ffa940c582205346c00b7e5dfb159a67a6dfed93"


def pins():
    paths = ("public_transport_batch.py", "public_transport_batch_run.py",
             "public_transport_batch_protocol.md", "public_transport_results.json")
    source = {p:digest((HERE/p).read_bytes()) for p in paths}
    require(source[paths[2]]==b.PLAN and source[paths[3]]==SOURCE,"plan or prior data changed")
    return source


def panel(stream,base,name,cache,build,prior):
    files,inventory = stream.take(base,name)
    raw,rows = [],[]
    for file in files:
        data = native.compact(native.moments(build,"visibility",file.rows))
        if data in cache:
            continue
        raw.append(data)
        rows.append(file.rows)
        cache.add(data)
    inventory.update(matrix_duplicates=len(files)-len(raw), transported=len(raw),
                     retained_rows=sum(map(len,rows)),matrices=digest(b"".join(raw)))
    require(inventory==prior["inventory"],"panel drift")
    return raw,rows


def make_owners(task,mode,raw,step):
    require(step in (0,4),"fresh start")
    owners,starts = {},{}
    count = len(raw)
    for i in b.recipients(count,step):
        starts[i] = b.startup(b.profile(task,mode),i,mode,count)
        local = {k//8:raw[k] for k in range(i,count,8) if b.active(k,step)}
        owners[i] = b.Owner(task,mode,i,count,local,starts[i],approved=True)
    return owners,starts


def cost(starts,control,commands,acks,frames,response,models):
    def size(items):
        return sum(map(len,items.values()))
    framing = len(frames)*(b.FRAME.size+32)
    weights = len(models)*rx.HEAD.size
    charges = dict(startup=size(starts), directory=len(control), commands=size(commands),
                   acknowledgements=size(acks), frame_overhead=framing,
                   payload=sum(map(len,frames))-framing, return_metadata=rx.RESULT.size,
                   return_statistics=rx.MATRIX.size, return_head=rx.HEAD.size,
                   model_versions=size(models)-weights, model_weights=weights)
    total = sum(charges.values())
    require(total==size(starts)+len(control)+size(commands)+size(acks)+sum(map(len,frames))
            +len(response)+size(models),"cost")
    return dict(total=total,**charges)


def transact(task,mode,step,raw,matrix,head,state):
    begin = fit.now()
    starts = {}
    if step in (0,4):
        receiver = b.Receiver(task,mode,len(raw))
        owners,starts = make_owners(task,mode,raw,step)
    else:
        receiver,owners = state
    auth = b.registration(task,mode,step,receiver.previous,raw)
    keys = receiver.stage(auth)
    control = auth.wire()
    commands = auth.commands(len(raw))
    clocks = dict(prepare=fit.elapsed(begin))
    begin = fit.now()
    acks = {i:owners[i].advance(cmd) for i,cmd in commands.items()}
    frames = [owners[key[0]].frame(key) for key in keys]
    clocks["send"] = fit.elapsed(begin)
    begin = fit.now()
    response,models = receiver.commit(control,acks,frames)
    clocks["receive_and_solve"] = fit.elapsed(begin)
    begin = fit.now()
    root = sha256(control).digest()
    expected = rx.response(root,len(auth.entries),matrix,head)
    returned = rx.readback(response,expected)
    require(sorted(models)==[i for i in range(8) if b.allowed_mask(len(raw),i,step)],"recipients")
    weights = response[-rx.HEAD.size:]
    for i,model in models.items():
        expected_model = b.MODEL.pack(b"BAM1",root,i,step,sha256(weights).digest())+weights
        require(model==expected_model and receiver.read(i,model)==owners[i].consume(model)==weights,"publication")
    for i,owner in owners.items():
        require((i in models)==(not owner.dead) and
                sum(1<<k for k in owner.records)==b.allowed_mask(len(raw),i,step),"revoked inputs")
    clocks["check"] = fit.elapsed(begin)
    report = dict(cost=cost(starts,control,commands,acks,frames,response,models),
                  active=len(models), received_groups=len(frames), live_groups=len(auth.entries),
                  control=digest(control), response=digest(response), head=digest(weights))
    return report,clocks,returned,(receiver,owners)


def totals(data):
    sizes = [data[s]["cost"]["total"] for s in b.STEPS]
    return dict(initial=sizes[0],incremental=sum(sizes[:4]),rebuild=sizes[4])


def run(args):
    before = pins()
    ref = json.loads((HERE/"public_transport_results.json").read_bytes())
    require(previous.sources()==ref["pins"],"prior method drift")
    lock,_,_,stream,cache,training = previous.frozen(args)
    out,times,cases = {},dict(training=training),{}
    for name in PARTS[2:]:
        begin = fit.now()
        prior = ref["panels"][name]
        raw,files = panel(stream,args.inputs,name,cache,args.build,prior)
        times[name] = dict(source=fit.elapsed(begin))
        states = {}
        methods = {mode:{} for mode in b.MODES}
        consumers = {}
        for step,event in enumerate(b.STEPS):
            start = fit.now()
            rows = [r for i,file in enumerate(files) if b.active(i,step) for r in file]
            matrix = native.moments(args.build,"visibility",rows)
            head = native.solve(matrix)
            clocks = dict(central=fit.elapsed(start))
            for mode in b.MODES:
                entry,elapsed,returned,states[mode] = transact(
                    name,mode,step,raw,matrix,head,states.get(mode))
                methods[mode][event] = entry
                clocks[mode] = elapsed
                require(returned==head,"quantization")
            start = fit.now()
            decisions,logits = native.replay(args.build,"visibility",returned,[x for x,_ in rows])
            correct = sum(p==y for p,(_,y) in zip(decisions,rows,strict=True))
            consumers[event] = dict(rows=len(rows),correct=correct,score_digest=logits,head=entry["head"])
            if step==0:
                require(consumers[event]==prior["policies"]["zlib9"]["consumer"],"first head drift")
            clocks["replay"] = fit.elapsed(start)
            times[name][event] = clocks
            cases[name+"-"+event] = (matrix,returned)
        require(consumers["seventh_out"]==consumers["rebuild"],"rebuild drift")
        charges = {mode:totals(data) for mode,data in methods.items()}
        delta = {key:n-charges["owner_sum"][key] for key,n in charges["file"].items()}
        out[name] = dict(files=len(raw),exact=True,consumer=consumers,methods=methods,totals=charges,
                         primary_savings=delta,smaller=all(v>0 for v in delta.values()))
        print(name,delta,file=sys.stderr,flush=True)
    start = fit.now()
    proof,elapsed = native.verify_hia(args.toolchain,args.compiler,cases)
    times["verification"] = fit.elapsed(start)
    times["hia_native_call_ns"] = elapsed
    require(before==pins() and fit.pins()==lock["sources"] and
            previous.sources()==ref["pins"],"source drift")
    return dict(schema=native.SCHEMA+"/batch",pins=before,training=rx.LOCK,
                reference="file",primary="owner_sum",panels=out,receiving_heads=proof,
                all_smaller=all(x["smaller"] for x in out.values()),
                real_users=0,network=False,payment=False,consensus=False),times


if __name__=="__main__":
    args = fit.arguments()
    report,times = run(args)
    with args.times.open("x") as dest:
        dest.write(fit.show(times))
    print(fit.show(report),end="")
