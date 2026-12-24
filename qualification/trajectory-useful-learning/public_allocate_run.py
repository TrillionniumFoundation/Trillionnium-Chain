"""Historical two-way allocation audit. Workload counters and aggregates only."""
import argparse
from collections import Counter
from contextlib import ExitStack
import ctypes
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

import public_allocate as allocation
import public_prefix_run as harness
from public_prefix_run import bench, check, cpu, game, prior, replay, rule

HERE = Path(__file__).resolve().parent
PINS = {
    "public_allocate_protocol.md": allocation.PROTOCOL,
    "public_prefix.py": "0f2c75e8561c9b0a705897aa11e468ca1d882ba3eeb30d79119611fdd4d3b455",
    "public_prefix_run.py": "caeecf5dec8b1065e7fa432d8527cc71685bac660e8b6ddc5709001ea100ea79",
}
# Declared retrospective costs only. These are excluded from the future schedule.
HISTORICAL = {3590448:"q880",3629680:"q896",3657856:"q912"}


def pins():
    check(all(cpu.digest(HERE/f) == d for f,d in PINS.items()),"wrong procedure")
    return {**harness.pins(),**PINS,**{f:cpu.digest(HERE/f)
            for f in ("public_allocate.py","public_allocate_run.py")}}


class ScorerTimes:
    """Read CPU consumption only for our two own live workers before they are reaped."""
    def __init__(self):
        self.spawn = subprocess.Popen
        self.lib = ctypes.CDLL(None)
        self.pids = []

    def child(self,*args,**kwargs):
        process = self.spawn(*args,**kwargs)
        self.pids.append(process.pid)
        return process

    def now(self):
        check(len(self.pids) == 2,"expected two readers")
        total = 0
        for pid in self.pids:
            clock = ctypes.c_int()
            check(self.lib.clock_getcpuclockid(pid,ctypes.byref(clock)) == 0, "worker clock unavailable")
            total += time.clock_gettime_ns(clock.value)
        return total


def profile(exe,pipes,weights,panels,controls,unit,domain,role,method,retrospective=False):
    start = pipes.now()
    wire = Counter()
    clocks = ScorerTimes()
    with ExitStack() as stack:
        with patch.object(subprocess,"Popen",clocks.child):
            readers = [stack.enter_context(replay.stream(exe,d,weights[d],panels[d],wire)) for d in (0,1)]
        states = [game.Prefix.initial(bench.SIZE,t["bounds"],c)
                  for t,c in zip(panels,controls,strict=True)]
        target,other = states[domain],states[1-domain]
        harness.advance(other,readers[1-domain],role,other.width)
        check(other.lower == other.upper,"incomplete opposite domain")
        x = other.lower
        cut = max(x)
        p = allocation.pivot(target.width)
        harness.advance(target,readers[domain],role,p,cut)
        caps = allocation.schedule(target,cut)
        if retrospective:
            check(domain == 1 and role == 0, "retrospective protocol")
            for k,name in HISTORICAL.items():
                check(min(caps) <= k <= max(caps),"changed historical workload")
                caps.setdefault(k,[]).append(name)
        tick = time.process_time_ns()
        queue = allocation.ordering(target,x,method)
        ordering = time.process_time_ns()-tick
        trace,boxes = [],[]
        previous = None

        def send(ids,l,h):
            return readers[domain](role,ids,l,h)

        for cap,levels in sorted(caps.items()):
            allocation.advance(target,send,cut,queue,method,cap)
            tick = time.process_time_ns()
            projection,stats = allocation.measure(target,x,unit)
            duration = time.process_time_ns()-tick
            if previous is not None:
                rule.nested(previous,projection)
            previous = projection
            boxes.append((tuple(target.lower),tuple(target.upper),projection))
            check(wire["scored"] == target.rows+other.rows and
                  wire["stdout_bytes"] == wire["scored"]+4, "wrong billing scope")
            worker = clocks.now()
            projection_cpu = time.process_time_ns()-start.analyst_ns
            trace.append(dict(cap=cap,levels=levels,**stats,scored=wire["scored"],
                              pipe_bytes_if_stopped=wire["stdin_bytes"]+wire["stdout_bytes"]+2,
                              cpu_ns=projection_cpu+worker,wall_ns=time.monotonic_ns()-start.wall_ns,
                              projection_cpu_ns=duration,workers_cpu_ns=worker))
        check(trace[-1]["remaining"] == 0,"incomplete final budget")
    costs = dict(**prior.elapsed(start,pipes),**wire,pipe_bytes=wire["stdin_bytes"]+wire["stdout_bytes"])
    check(trace[-1]["pipe_bytes_if_stopped"] == costs["pipe_bytes"]
          and trace[-1]["cpu_ns"] <= costs["cpu_ns"]+2000,"missing child time")
    summary = dict(pivot=p,height=target.width,open_at_pivot=len(queue),ordering_cpu_ns=ordering,
                   last_complete_cap_by_cpu_second=allocation.classify_cpu(trace),trace=trace,work=costs)
    return states,boxes,summary


class TwoWay:
    def __init__(self):
        self.calls = 0
        self.private = []
        self.report = {}
        self.historical = {}

    def measure(self,exe,pipes,weights,panels,controls,screen):
        self.calls += 1
        check(self.calls in (1,2) and screen is (self.calls == 1),"invalid sequence")
        if not screen:
            states,work,spots = harness.BASE(exe,pipes,weights,panels,controls,False)
            self.checks = self.audit(states,pipes)
            return states,work,spots
        scales = [sum(map(sum,p["hist"])) for p in panels]
        check(scales[0] == scales[1] and type(scales[0]) is int,"wrong mass")
        self.unit = scales[0]
        start = pipes.now()
        selected = []
        debit = Counter()
        for domain in (1,0):
            name = bench.DOMAINS[domain]
            self.report[name] = {}
            for j,role in enumerate(bench.ROLES):
                models = self.report[name][role] = {}
                order = allocation.METHODS if (domain+j)%2 else allocation.METHODS[::-1]
                for method in order:
                    states,boxes,summary = profile(exe,pipes,weights,panels,controls,self.unit,domain,j,method)
                    models[method] = summary
                    self.private.append((domain,j,states,boxes))
                    if domain == 1 and method == "width":
                        selected.append(states)
                    for k in ("scored","coordinates","pipe_bytes"):
                        debit[k] += summary["work"][k]
                left,right = [models[k]["trace"] for k in allocation.METHODS]
                check(all(l["cap"] == r["cap"] and l["levels"] == r["levels"]
                          for l,r in zip(left,right,strict=True)), "incomparable caps")
                check(left[0]["width_ppm"] == right[0]["width_ppm"] and
                      left[-1]["width_ppm"] == right[-1]["width_ppm"] == 0,"wrong endpoints")
        # Old checkpoints can split a 16-row block. Run them on brand-new processes only
        # after all primary decisions and measurements have already been recorded.
        for method in allocation.METHODS:
            states,boxes,summary = profile(exe,pipes,weights,panels,controls,self.unit,1,0,method,True)
            self.historical[method] = summary
            self.private.append((1,0,states,boxes))
            for k in ("scored","coordinates","pipe_bytes"):
                debit[k] += summary["work"][k]
        return selected,dict(**prior.elapsed(start,pipes),**debit),None

    def audit(self,complete,pipes):
        start = pipes.now()
        check(len(self.private)==10,"missing profiles")
        truth = [rule.oracle.minimum(a.lower,b.lower) for a,b in complete]
        counts = Counter()
        for d,j,states,boxes in self.private:
            full = complete[j]
            check(states[1-d].lower == full[1-d].lower, "opposite scores changed")
            expected = truth[j][d*bench.SIZE:(d+1)*bench.SIZE]
            for low,high,projection in boxes:
                check(all(a<=v<=b for a,b,v in zip(low,high,full[d].lower,strict=True)),
                      "missed local completion")
                rule.audit(projection,expected,self.unit)
                counts.update(profiles_checked=1,local_bounds=len(low),directions=len(expected),
                              magnitudes=3*len(expected),pair_bounds=len(projection[1]))
        return dict(**counts,**prior.elapsed(start,pipes))


def run(**args):
    meter = cpu.Pipes(None)
    start = meter.now()
    binding = pins()
    adapter = TwoWay()
    with TemporaryDirectory() as folder,patch.object(prior,"measure",adapter.measure):
        info = prior.run(**args,folder=Path(folder))
    check(adapter.calls == 2 and prior.measure is harness.BASE and pins() == binding,"incomplete run")
    info.update(schema="public-allocate-v1",plan=allocation.PLAN,base_plan=info["plan"],
                sources=binding,allocation=adapter.report,retrospective=adapter.historical)
    work = info["work"]
    work["policies"] = work.pop("screen")
    work["checks"] = adapter.checks
    work["program"] = dict(**prior.elapsed(start,meter),
                           model_pipe_bytes=sum(r.get("pipe_bytes",0) for r in work.values()))
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source","archive","binaries","shadow"):
        parser.add_argument(name,type=Path)
    print(json.dumps(run(**vars(parser.parse_args())),sort_keys=True,indent=2))
