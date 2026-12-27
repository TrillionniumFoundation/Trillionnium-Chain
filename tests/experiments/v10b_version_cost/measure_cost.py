"""Same public inputs and original Python prediction contract in every arm."""
import argparse
from hashlib import sha256
import inspect
import platform
from pathlib import Path
import sys
from time import perf_counter_ns as now,process_time_ns as cpu

from cost_plan import ARMS,ORIGINAL,choose,encode,pins,reference,require,schedule,winner


def restore(repo):
    pins()
    sys.path.insert(0,str(ORIGINAL))
    from replay_net import run,compact
    from serving_net import batched
    captured=[]
    def accept(evo,models,inputs,key,groups,reference):
        if next(iter(models))=="old72" and key=="full":
            captured.append((evo,models,inputs,groups,reference,batched))
    result=run(repo,service=accept)
    require(compact(result)==(ORIGINAL/"evidence.json").read_bytes(),"prior replay")
    require(len(captured)==1,"one population")
    return captured[0]


def copied(predict):
    # Insert clock statements only. The same global constants and original helpers remain in use.
    original=inspect.getsource(predict)
    extra={
        1:["_tick = _clock()"],
        3:["_cost[_offset+1] += _clock()-_tick","_tick = _clock()"],
        6:["_cost[_offset+2] += _clock()-_tick"],
        7:["_tick = _clock()"],
        9:["_cost[_offset+3] += _clock()-_tick","_tick = _clock()"],
        16:["    _cost[_offset+4] += _clock()-_tick"],
    }
    augmented=[]
    for i,line in enumerate(original.splitlines(keepends=True)):
        indent=line[:len(line)-len(line.lstrip())]
        for marker in extra.get(i,[]):
            augmented.append(indent+marker+"  # TIMING\n")
        augmented.append(line)
    require(len(augmented)==len(original.splitlines())+8,"clock insertion count")
    require("".join(s for s in augmented if not s.endswith("# TIMING\n"))==original,"exact removal")
    scope=dict(predict.__globals__,_clock=now)
    exec(compile("".join(augmented),"<observed-predictions>","exec"),scope)
    return scope["predictions"],scope,sha256("".join(augmented).encode()).hexdigest()


def workload(population,arm,predict,scope):
    evo,models,inputs,groups,answers,original=population
    phases=[0]*15 if scope is not None else None
    if phases is not None:
        scope["_cost"]=phases

    def request(name,i,count,offset):
        if phases is not None:
            start=now()
        args=(*models[name],[inputs[index]["x"] for index in ids[i:i+count]])
        sequence.append(count)
        if phases is None:
            return predict(*args)
        scope["_offset"]=offset
        roles=phases[offset+1:offset+5]
        entered=now()
        result=predict(*args)
        ended=now()
        phases[offset]+=entered-start
        phases[offset+5]+=ended-entered-(sum(phases[offset+1:offset+5])-sum(roles))
        return result

    def fetch(i,count):
        return request("new72",i,count,6)

    flags=bytearray()
    outputs=bytearray()
    shapes=[]
    for ids in groups:
        sequence=[]
        prior=request("old72",0,len(ids),0)
        if phases is not None:
            baseline=sum(phases[6:12])
            begin=now()
        take,result,count=choose(prior,fetch,arm,original)
        if phases is not None:
            end=now()
            phases[12]+=end-begin-(sum(phases[6:12])-baseline)
            begin=now()
        flags.append(take)
        outputs.extend(result)
        if phases is not None:
            phases[13]+=now()-begin
        shapes.append(sequence)
    return flags,outputs,shapes,phases


def reference_outputs(population):
    evo,models,inputs,groups,answers,original=population
    both=bytearray()
    only=bytearray()
    decisions=bytearray()
    for ids in groups:
        a,b=([answers[name][j] for j in ids] for name in ("old72","new72"))
        use=min(b.count(c)-a.count(c) for c in (0,2))>0
        both.extend(b if use else a)
        only.extend(a)
        decisions.append(use)
    require(sum(decisions)==9 and len(both)==390 and
            sha256(both).hexdigest()==reference()["answers_sha256"],"known answers")
    return (bytearray(len(decisions)),only),(decisions,both)


class Experiment:
    def __init__(self,population):
        self.source=population
        predict=population[0].predictions
        alternate,scope,self.augmented=copied(predict)
        self.profiles=[(predict,None),(alternate,scope)]
        self.outputs=reference_outputs(population)
        self.shapes={}

    def once(self,arm,timed):
        args=self.source,arm,*self.profiles[timed]
        begin_cpu=cpu()
        begin=now()
        flags,answers,shapes,cost=workload(*args)
        wall=now()-begin
        consumed=cpu()-begin_cpu
        require((flags,answers)==self.outputs[int(arm!="parent")],"every returned byte")
        require(self.shapes.setdefault(arm,shapes)==shapes,"same shape for both timer configurations")
        if timed:
            cost[-1]=wall-sum(cost)
            require(all(x>=0 for x in cost) and sum(cost)==wall,"exclusive timing")
        return [wall,consumed]+(cost or [])

    def warmup(self):
        for arm,timed in schedule(0,0):
            self.once(arm,timed)
        original=reference()
        lengths=[v[0] for v in original["traces"]]
        require(all([seq[0] for seq in trial]==lengths for trial in self.shapes.values()),"parent order")
        require(self.shapes["full"]==[[n,n] for n in lengths],"full")
        require([x[1:] for x in self.shapes["batch1"]]==original["batches"],"exact prefix order")
        return dict(arms=ARMS,pins=pins(),augmented_sha256=self.augmented,
                    source="old72-new72",python=platform.python_version(),
                    clocks=["perf_counter_ns","process_time_ns"],shapes=self.shapes,
                    flags=list(self.outputs[1][0]),
                    outputs=[sha256(x[1]).hexdigest() for x in self.outputs])

    def measure(self,which):
        results={k:[[],[]] for k in ARMS}
        for block in range(8):
            for arm,timed in schedule(which,block):
                results[arm][timed].append(self.once(arm,timed))
            print("set",which,"rotation",block,"complete",flush=True)
        return results


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    trial=Experiment(restore(args.repo.resolve()))
    meta=trial.warmup()
    if not args.out:
        print("warmup verified")
        return
    args.out.mkdir(parents=False,exist_ok=False)
    (args.out/"profile.json").write_bytes(encode(meta))
    first=trial.measure(0)
    raw=encode(first)
    (args.out/"first.json").write_bytes(raw)
    decision=dict(arm=winner(first),first_sha256=sha256(raw).hexdigest())
    (args.out/"selection.json").write_bytes(encode(decision))
    print("selection frozen",decision["arm"],flush=True)
    final=trial.measure(1)
    (args.out/"reverse.json").write_bytes(encode(final))


if __name__=="__main__":
    main()
