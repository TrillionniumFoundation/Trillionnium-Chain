"""Open, score, close, compare. No trained state survives a close."""
import argparse
from hashlib import sha256
import inspect
import json
from pathlib import Path
import platform
import sys
import tempfile
from time import perf_counter_ns as now,process_time_ns as cpu

from model_reader import Binding,Reader,_score,COLUMNS,ROWS
from reader_plan import COST,PRIOR,CASES,NAMES,check,pins,encode,expected,schedule,totals

pins()
sys.path.insert(0,str(COST))
from measure_cost import restore,reference_outputs
from cost_plan import choose


def materialize(repo,population,temp):
    from replay_net import Corpus,read,VECTORS
    evo,models,inputs,groups,answers,original=population
    family=bytes.fromhex(json.loads((repo/VECTORS/"model-evolution-v5.json").read_bytes())["context"]["family"])
    evidence=json.loads((PRIOR/"evidence.json").read_bytes())["windows"]["receipts"]
    source=Corpus(repo)
    pairs=[]
    producers=set()
    for i in range(6):
        trial=read(source,"retention","observations/trial-"+str(i))
        if trial["strategy"]!="new72":
            continue
        producers.add(trial["producer"])
        a,b=trial["rounds"]
        check(a["release"]==b["parent"] and b["release"]==evidence["artifacts"]["new72"]["release"],
              "paired confirmed releases")
        check(evidence["network"]==trial["network"] and
              all(m["observations"][-1][-4:]==[6,12,12,True] for m in (a,b)),"local prior confirmations")
        pairs.append(tuple(Binding(bytes.fromhex(trial["network"]),family,
                                   bytes.fromhex(item["release"]),bytes.fromhex(item["artifact"]))
                           for item in (a,b)))
    check(producers=={"legacy","authenticated_v1"} and len(pairs)==2 and pairs[0]==pairs[1],"two producer orders")
    refs=pairs[0]
    paths=[]
    for i,key in enumerate(refs):
        data=evo.encode_model(family,*models[NAMES[i]])
        check(len(data)==7758 and key.artifact.hex()==evidence["artifacts"][NAMES[i]]["artifact"],
              "original model")
        path=temp/(NAMES[i]+".ilm3")
        path.write_bytes(data)
        paths.append(path)
    return refs,tuple(paths)


def same_body(evo):
    bodies=[]
    for f in (evo.predictions,_score):
        src=inspect.getsource(f)
        bodies.append(src[src.index("    result = []"):])
    check(bodies[0]==bodies[1] and (COLUMNS,ROWS)==(evo.COLUMNS,evo.ROWS),"unaltered row checks and math")
    return sha256(bodies[0].encode()).hexdigest()


class Counter:
    """Setup-only observer of public entry points. Direct timed calls use the original module."""
    def __init__(self,evo):
        self.evo=evo
        self.reads=self.matches=self.calls=self.checks=0
    def decode_model(self,*args):
        self.reads+=1
        return self.evo.decode_model(*args)
    def artifact(self,*args):
        self.matches+=1
        return self.evo.artifact(*args)
    def predictions(self,*args):
        self.calls+=1
        return self.evo.predictions(*args)
    def require(self,ok,why):
        self.checks+=1
        return self.evo.require(ok,why)
    def record(self):
        return [self.reads,self.matches,self.calls,self.checks]


def serve(reader,refs,inputs,groups,mode,original,outputs,flags,trace):
    for ids in groups:
        def request(role,i,n):
            chosen=ids[i:i+n]
            values=reader.predict(refs[role],[inputs[j]["x"] for j in chosen])
            trace.append((role,chosen,values))
            return values
        if mode=="row":
            old=[request(0,k,1)[0] for k in range(len(ids))]
            def fetch(i,n):
                return [request(1,k,1)[0] for k in range(i,i+n)]
        else:
            old=request(0,0,len(ids))
            def fetch(i,n):
                return request(1,i,n)
        take,result,count=choose(old,fetch,"full" if mode=="row" else mode,original)
        flags.append(take)
        outputs.extend(result)


class Replay:
    def __init__(self,repo,temp):
        pop=restore(repo)
        self.evo,models,self.inputs,self.groups,self.answers,self.original=pop
        self.result=reference_outputs(pop)[1]
        self.refs,self.paths=materialize(repo,pop,temp)
        self.body=same_body(self.evo)
        self.responses={}
        for mode in ("row","full","initial","batch1"):
            entries=[]
            for ids,batches in zip(self.groups,expected(mode),strict=True):
                for role,sizes in enumerate(batches):
                    offset=0
                    for count in sizes:
                        chosen=ids[offset:offset+count]
                        entries.append((role,chosen,[self.answers[NAMES[role]][i] for i in chosen]))
                        offset+=count
            self.responses[mode]=entries

    def execute(self,idx,prepared,observe=False):
        mode,cap=CASES[idx]
        source=Counter(self.evo) if observe else self.evo
        trace=[]
        flags=bytearray()
        outputs=bytearray()
        stages=[0]*6
        start_cpu=cpu()
        start=now()
        for cursor in range(0,len(self.groups),cap):
            reader=Reader(source,self.refs,self.paths,prepared)
            begin=now()
            serve(reader,self.refs,self.inputs,self.groups[cursor:cursor+cap],mode,self.original,outputs,flags,trace)
            end=now()
            reader.close()
            closed=now()
            for i,v in enumerate(reader.times):
                stages[i]+=v
            stages[3]+=end-begin
            stages[4]+=closed-end
            check(reader.closed,"reader lifetime")
        wall=now()-start
        used=cpu()-start_cpu
        stages[5]=wall-sum(stages)
        check(min(stages)>=0 and wall>0 and used>0,"measured intervals")
        check((flags,outputs)==self.result,"all decisions and outputs")
        check(trace==self.responses[mode],"every role, request ID position and prediction")
        if observe:
            n=(len(self.groups)+cap-1)//cap
            calls,rows=totals(mode)
            check(source.record()==[2*n,2*n,0 if prepared else calls,rows if prepared else 0],
                  "fresh validation on every open")
            return source.record()
        return [wall,used,*stages]

    def startup(self):
        counters=[]
        for idx in range(len(CASES)):
            counters.append([self.execute(idx,p,True) for p in (False,True)])
        return dict(python=platform.python_version(),pins=pins(),body=self.body,
                    network=self.refs[0].network.hex(),family=self.refs[0].family.hex(),
                    releases=[key.release.hex() for key in self.refs],
                    artifacts=[key.artifact.hex() for key in self.refs],
                    outcomes=sha256(self.result[1]).hexdigest(),flags=list(self.result[0]),
                    counters=counters,cases=CASES,
                    intermediate={m:sha256(encode(tr)).hexdigest() for m,tr in self.responses.items()})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--verify",type=Path)
    args=parser.parse_args()
    check(not (args.out and args.verify),"one mode")
    with tempfile.TemporaryDirectory(prefix="version-reader-") as d:
        test=Replay(args.repo.resolve(),Path(d))
        baseline=test.startup()
        print("open, request and reopen verification passed",flush=True)
        if args.verify:
            saved=json.loads((args.verify/"profile.json").read_bytes())
            check(set(baseline)==set(saved) and all(json.loads(encode(baseline[k]))==saved[k] for k in saved if k!="python"),
                  "reopened fixture regeneration")
            print("identical setup",flush=True)
        if args.out:
            args.out.mkdir(exist_ok=False)
            (args.out/"profile.json").write_bytes(encode(baseline))
            for rot in range(8):
                rows=[]
                for idx,order in schedule(rot):
                    values=[test.execute(idx,x=="B") for x in order]
                    rows.append([idx,order,values])
                (args.out/("rotation-"+str(rot)+".json")).write_bytes(encode(rows))
                print("rotation",rot,"complete",flush=True)


if __name__=="__main__":
    main()
