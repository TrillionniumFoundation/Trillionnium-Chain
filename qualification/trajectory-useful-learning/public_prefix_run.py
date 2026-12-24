"""Run ordered projections in the same local historical harness. Linux, no individual outputs."""
import argparse
from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import process_time_ns
from unittest.mock import patch

import public_extreme_run as prior
from public_extreme_run import bench, check, cpu, game, native, replay
import public_prefix as rule

HERE = Path(__file__).resolve().parent
FROZEN = {
    "public_prefix_protocol.md": rule.PROTOCOL,
    "public_extreme.py": "3571863285225c2fae1ea157cbbe05b553c8e9d25d7d31956d30b3adfb0977cc",
    "public_extreme_native.py": "9ae4f4fc6c998ebe77663d7727210bd3ea6b886d915848f0ea6503545fac6170",
    "public_extreme_run.py": "6e323121d0f9c748f4ef751fa161d9afe6253c385b6fe66761a298c8233d8cf5",
}
BASE = prior.measure


def pins():
    check(all(cpu.digest(HERE/n) == v for n,v in FROZEN.items()), "wrong harness")
    return {**prior.pins(),**FROZEN,
            **{n:cpu.digest(HERE/n) for n in ("public_prefix.py","public_prefix_run.py")}}


def advance(state,reader,role,cap,cut=None):
    """Read only prefixes. Above the largest airline score min(x,y) is fixed."""
    check(type(cap) is int and 0 <= cap <= state.width and cap >= max(state.offsets)
          and (cap == state.width or cap % game.CHUNK == 0), "bad prefix budget")
    while True:
        ids = [i for i,k in enumerate(state.offsets) if k < cap and (cut is None or state.lower[i] < cut)]
        if not ids:
            break
        start = state.offsets[ids[0]]
        end = min(start+game.CHUNK,cap)
        state.add(ids,start,end,reader(role,ids,start,end))
    state.verify()


def budget(exe,pipes,weights,panels,controls,levels,unit):
    check(levels == rule.LEVELS or (len(levels) == 1 and levels[0] in rule.STANDALONE),
          "unregistered observation")
    start = pipes.now()
    wire = Counter()
    states = [tuple(game.Prefix.initial(bench.SIZE,t["bounds"],c)
                    for t,c in zip(panels,controls,strict=True)) for _ in bench.ROLES]
    track,trace,boxes = {},{},{}
    with ExitStack() as stack:
        readers = [stack.enter_context(replay.stream(exe,d,weights[d],panels[d],wire))
                   for d in (0,1)]
        for j,(a,b) in enumerate(states):
            advance(a,readers[0],j,a.width)
            check(a.lower == a.upper and b.width == rule.LEVELS[-1],"airline must be exact")
        for q in levels:
            current = []
            counts = {}
            for j,(a,b) in enumerate(states):
                advance(b,readers[1],j,q,max(a.lower))
                tick = process_time_ns()
                projection = rule.project(a.lower,b.lower,b.upper)
                info = rule.summary(projection,unit)
                compute = process_time_ns()-tick
                if track:
                    rule.nested(track[prev][j],projection)
                current.append(projection)
                counts[bench.ROLES[j]] = dict(**info,retail_rows=b.rows,
                    completed=b.offsets.count(b.width),remaining=len(game.active(a,b,True)[1]),
                    projection_cpu_ns=compute)
            prev = q
            track[q] = current
            # In-memory interval snapshots only for later containment checks.
            boxes[q] = [(tuple(b.lower),tuple(b.upper)) for _,b in states]
            check(wire["scored"] == sum(a.rows+b.rows for a,b in states)
                  and wire["stdout_bytes"] == wire["scored"]+4, "incomplete accounting")
            trace[q] = dict(scored=wire["scored"],coordinates=wire["coordinates"],
                            bytes_if_stopped=wire["stdin_bytes"]+wire["stdout_bytes"]+2,
                            models=counts)
    costs = dict(**prior.elapsed(start,pipes),**wire,
                 pipe_bytes=wire["stdin_bytes"]+wire["stdout_bytes"])
    check(trace[levels[-1]]["bytes_if_stopped"] == costs["pipe_bytes"],"incorrect pipe charge")
    return states,track,boxes,trace,costs


def compare_budget(current,standalone):
    check(current["bytes_if_stopped"] == standalone["pipe_bytes"]
          and current["scored"] == standalone["scored"]
          and current["coordinates"] == standalone["coordinates"], "independent budget mismatch")


def audit(full,states,boxes,track,unit,truth):
    checked = Counter()
    for j,((a,b),(A,B)) in enumerate(zip(states,full,strict=True)):
        check(a.lower == a.upper == A.lower == A.upper and B.lower == B.upper, "airline disagreement")
        for q in rule.LEVELS:
            lo,hi = boxes[q][j]
            check(all(l <= y <= h for l,y,h in zip(lo,B.lower,hi,strict=True)), "lost completion")
            rule.audit(track[q][j],truth[j],unit)
            checked.update(retail_masks=len(lo),signs=bench.SIZE,pairs=bench.SIZE*(bench.SIZE-1)//2,
                           magnitude_checks=bench.SIZE*len(rule.TENTHS))
    return dict(checked)


class Experiment:
    """Replace just the scheduled readout in an isolated invocation of the pinned harness."""
    def __init__(self):
        self.steps = 0

    def measure(self,exe,pipes,weights,panels,controls,screen):
        self.steps += 1
        check(self.steps in (1,2) and screen is (self.steps == 1),"wrong study order")
        if screen:
            masses = [sum(map(sum,t["hist"])) for t in panels]
            check(masses[0] == masses[1] and type(masses[0]) is int, "tick scale")
            self.unit = masses[0]
            args = (exe,pipes,weights,panels,controls)
            result = budget(*args,rule.LEVELS,self.unit)
            self.states,self.track,self.boxes,self.trace,work = result
            self.first = {name: rule.first({q:t["models"][name] for q,t in self.trace.items()})
                          for name in bench.ROLES}
            self.fixed = {}
            for q in rule.STANDALONE:
                _,track,boxes,trace,costs = budget(*args,(q,),self.unit)
                compare_budget(self.trace[q],costs)
                check(track[q] == self.track[q] and boxes[q] == self.boxes[q],"independent scores differ")
                costs["projection_cpu_ns"] = sum(v["projection_cpu_ns"] for v in trace[q]["models"].values())
                self.fixed[q] = costs
            return self.states,work,None
        # All reports on partial data are sealed in memory before independent full readout.
        states,work,spots = BASE(exe,pipes,weights,panels,controls,False)
        start = pipes.now()
        truth = [rule.oracle.minimum(a.lower,b.lower)[bench.SIZE:] for a,b in states]
        self.full_projection = prior.elapsed(start,pipes)
        start = pipes.now()
        self.checks = audit(states,self.states,self.boxes,self.track,self.unit,truth)
        self.checks.update(**prior.elapsed(start,pipes))
        return states,work,spots


def run(**args):
    meter = cpu.Pipes(None)
    start = meter.now()
    bindings = pins()
    experiment = Experiment()
    # The old run checks inputs, the roster, compiled binaries, old full and spot models,
    # then the complete sparse projection against the historical aggregates.
    with TemporaryDirectory() as temp,patch.object(prior,"measure",experiment.measure):
        report = prior.run(**args,folder=Path(temp))
    check(experiment.steps == 2 and prior.measure is BASE and pins() == bindings,
          "changed source or unfinished run")
    work = report["work"]
    work["grid"] = work.pop("screen")
    work["full_retail_truth"] = experiment.full_projection
    work["verification"] = experiment.checks
    work["fixed_caps"] = experiment.fixed
    debit = sum(x.get("pipe_bytes",0) for x in work.values())
    debit += sum(x["pipe_bytes"] for x in experiment.fixed.values())
    report.update(schema="public-prefix-v1",plan=rule.PLAN,previous_plan=report["plan"],
                  sources=bindings,first=experiment.first,trace=experiment.trace)
    work["program"] = dict(**prior.elapsed(start,meter),model_pipe_bytes=debit)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source","archive","binaries","shadow"):
        parser.add_argument(name,type=Path)
    print(json.dumps(run(**vars(parser.parse_args())),indent=2,sort_keys=True))
