"""Fresh native invocations for both methods. Exact query transcripts compared in memory only."""
import argparse
from array import array
from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import public_allocate_run as old
from public_allocate_run import bench,check,cpu,harness,prior,replay,rule
import public_delta as delta

HERE = Path(__file__).resolve().parent
SEQUENCE = ("original","delta","delta","original")
LOCKS = {
    "public_delta_protocol.md":delta.PROTOCOL,
    "public_allocate.py":"6dd235ef348f1fd8598695197303d5693b13157d5dda2f4a9abcfd5b264dfbe2",
    "public_allocate_run.py":"d78d4580a74b701f2c15517643d2fc7fcc60f9de9fccbdbbe00b76e9eaba7228",
}
ORIGINAL = (old.allocation.ordering,old.allocation.measure,replay.stream)


def pins():
    check(all(cpu.digest(HERE/f)==v for f,v in LOCKS.items()),"changed baseline")
    return {**old.pins(),**LOCKS,**{f:cpu.digest(HERE/f)
           for f in ("public_delta.py","public_delta_run.py")}}


class Record:
    def __init__(self,role,unit,mode):
        check(mode in SEQUENCE and role in (0,1),"wrong method")
        self.role = role
        self.order = None
        self.log = []
        self.seen = set()
        self.controller = delta.Controller(unit) if mode=="delta" else None
        self.target = self.controller.measure if self.controller else ORIGINAL[1]

    @contextmanager
    def stream(self,exe,d,w,t,charges):
        check(d in (0,1) and d not in self.seen,"reopened scorer")
        self.seen.add(d)
        with ORIGINAL[2](exe,d,w,t,charges) as native:
            def call(j,ids,l,h):
                check(j == self.role,"unrelated role")
                result = native(j,ids,l,h)
                self.log.append((d,j,array("H",ids).tobytes(),l,h,tuple(result)))
                return result
            yield call

    def ordering(self,p,x,method):
        check(self.order is None,"repeated ranking")
        command = self.controller.ordering if self.controller else ORIGINAL[0]
        queue = command(p,x,method)
        self.order = tuple(queue)
        return queue

    def validate(self,states,work):
        check(len(self.seen)==2 and len(self.log)==work["batches"] and self.order is not None,
              "unobserved query")
        offsets = [[0]*len(s.lower) for s in states]
        rows = coords = 0
        for d,j,raw,l,h,answers in self.log:
            ids = array("H",raw)
            check(self.role==j and 0 < len(ids)==len(answers) and 0<=l<h<=states[d].width
                  and h-l<=16,"malformed block")
            for i in ids:
                check(offsets[d][i]==l,"repeated or missing inputs")
                offsets[d][i] = h
            rows += (h-l)*len(ids)
            coords += (h-l)*len(ids)*replay.CLASSES[d]
        check(work["scored"]==rows and work["coordinates"]==coords and
              work["stdout_bytes"]==rows+4 and work["pipe_bytes"]==work["stdin_bytes"]+rows+4
              and all(row == s.offsets for row,s in zip(offsets,states)),"unbilled coverage")


def invoke(args,mode):
    session = Record(args[7],args[5],mode)
    with patch.object(replay,"stream",session.stream),patch.object(old.allocation,"ordering",session.ordering),\
            patch.object(old.allocation,"measure",session.target):
        states,boxes,result = old.profile(*args)
    work = result["work"]
    session.validate(states,work)
    trace = result["trace"]
    check([v["levels"] for v in trace]==[[str(k)] for k in old.allocation.LEVELS],
          "unregistered observation")
    timing = dict(method=mode,**work,ordering_cpu_ns=result["ordering_cpu_ns"],
                  projection_cpu_ns=[v["projection_cpu_ns"] for v in trace],
                  cap_cpu_ns=[v["cpu_ns"] for v in trace],
                  last_complete_cap_by_cpu_second=result["last_complete_cap_by_cpu_second"])
    timing["analysis_cpu_ns"] = timing["ordering_cpu_ns"]+sum(timing["projection_cpu_ns"])
    if session.controller:
        engine = session.controller.engine
        timing["changes"] = dict(engine.counts,suffix_entries=sum(len(t)-1 for t in engine.index.prefix))
    non_time = [{k:v for k,v in row.items() if not k.endswith("_ns")} for row in trace]
    identity = (session.order,session.log,boxes,non_time,
                [(s.offsets,s.lower,s.upper) for s in states],
                tuple(work[k] for k in ("pipe_bytes","batches","scored","coordinates")))
    return states,identity,timing


def paired(args):
    metrics = []
    for i,kind in enumerate(SEQUENCE):
        states,actual,timing = invoke(args,kind)
        if i == 0:
            saved,reference = states,actual
        else:
            check(reference == actual,"query, answer, budget or exact endpoint disagreement")
        metrics.append(timing)
    pairs = []
    for j,k in ((0,1),(3,2)):
        pairs.append({f:metrics[j][f]-metrics[k][f] for f in ("cpu_ns","analysis_cpu_ns","wall_ns")})
    return saved,reference[2],dict(runs=metrics,saved=pairs,
                                  matching_batches=len(reference[1]),complete_agreement=True)


class Study:
    def __init__(self):
        self.calls = 0
        self.results = []
        self.checked = []

    def measure(self,exe,pipes,weights,panels,controls,screen):
        self.calls += 1
        check(self.calls in (1,2) and screen is (self.calls == 1),"wrong observation order")
        if not screen:
            states,work,spots = harness.BASE(exe,pipes,weights,panels,controls,False)
            self.audit(states,pipes)
            return states,work,spots
        start = pipes.now()
        scales = [sum(map(sum,t["hist"])) for t in panels]
        check(scales[0]==scales[1] and type(scales[0]) is int,"tick scale")
        self.unit = scales[0]
        selected,debit = [],Counter()
        for d in (1,0):
            for j,role in enumerate(bench.ROLES):
                for method in old.allocation.METHODS:
                    args = (exe,pipes,weights,panels,controls,self.unit,d,j,method)
                    states,boxes,item = paired(args)
                    self.checked.append((d,j,states,boxes))
                    if d==1 and method=="width":
                        selected.append(states)
                    self.results.append(dict(domain=bench.DOMAINS[d],role=role,policy=method,**item))
                    for r in item["runs"]:
                        for field in ("pipe_bytes","coordinates","scored","batches"):
                            debit[field] += r[field]
                    print(bench.DOMAINS[d],role,method,"complete",file=sys.stderr,flush=True)
        check(len(self.checked)==8,"missing method")
        return selected,dict(**prior.elapsed(start,pipes),**debit),None

    def audit(self,full,pipes):
        start = pipes.now()
        counts = Counter()
        truth = [rule.oracle.minimum(a.lower,b.lower) for a,b in full]
        for d,j,states,boxes in self.checked:
            check(states[1-d].lower == full[j][1-d].lower,"opposite domain mismatch")
            expected = truth[j][d*bench.SIZE:(d+1)*bench.SIZE]
            for low,high,bounds in boxes:
                check(all(l<=v<=h for l,h,v in zip(low,high,full[j][d].lower,strict=True)),
                      "missed local completion")
                rule.audit(bounds,expected,self.unit)
                counts.update(representative_points=1,local_masks=len(low),
                              directions=bench.SIZE,pairs=len(bounds[1]))
        self.validation = dict(**counts,**prior.elapsed(start,pipes))


def run(**args):
    meter = cpu.Pipes(None)
    start = meter.now()
    binding = pins()
    study = Study()
    with TemporaryDirectory() as folder,patch.object(prior,"measure",study.measure):
        record = prior.run(**args,folder=Path(folder))
    check(study.calls==2 and prior.measure is harness.BASE and pins()==binding and
          ORIGINAL == (old.allocation.ordering,old.allocation.measure,replay.stream),"scope drift")
    record.update(schema="public-delta-v1",plan=delta.PLAN,previous_plan=record["plan"],
                  sources=binding,paired=study.results)
    work = record["work"]
    work["paired_experiment"] = work.pop("screen")
    work["paired_validation"] = study.validation
    work["program"] = dict(**prior.elapsed(start,meter),
                           model_pipe_bytes=sum(v.get("pipe_bytes",0) for v in work.values()))
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("source","archive","binaries","shadow"):
        parser.add_argument(field,type=Path)
    print(json.dumps(run(**vars(parser.parse_args())),sort_keys=True,indent=2))
