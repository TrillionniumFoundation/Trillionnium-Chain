"""Review complete prefixes of a local, finite, whole-job event trace. Python 3.11+."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys
from bounds import Stage, bounds, require, required_burst, required_slack, prefix

NS = 10**9
TERMINAL_FAILURE = {"failed", "refused", "cancelled", "timeout"}
INCOMPLETE = {"pending", "unknown"} | TERMINAL_FAILURE


def fraction(x):
    require(type(x) in (str, int), "represent rational numbers as strings or integers")
    return F(x)


def review(data):
    """All jobs require every stage. No clock joining, dropping losses or fitting future service."""
    require(data["schema"] == "local-prefix-v1" and data["unit"] and data["clock"], "trace type")
    stages = data["parents"]
    require(stages and all(isinstance(p, list) and len(p) == len(set(p)) and
            all(type(q) is int and 0 <= q < i for q in p) for i,p in enumerate(stages)),
            "predecessors must be distinct earlier stage indices")
    rows = data["jobs"]
    require(rows and all(type(x["id"]) is str and x["id"] for x in rows) and
            len(rows) == len({r["id"] for r in rows}), "a nonempty list of unique job IDs")
    n = len(rows)
    a = [r["arrival_ns"] for r in rows]
    w = [r["weight"] for r in rows]
    horizon = data["horizon_ns"]
    require(type(horizon) is int and all(type(x) is int and 0 <= x <= horizon for x in a) and
            a == prefix(a), "declared order must break ties, monotone arrival times required")
    require(all(type(x) is int and x > 0 for x in w), "whole positive weights")
    events = {}
    status = Counter()
    final = []
    for j, row in enumerate(rows):
        ends, label = row["ends_ns"], row["status"]
        require(len(ends) == len(stages) and label in INCOMPLETE | {"complete"} and
                ((None not in ends) == (label == "complete")), "status and endpoint completeness")
        for i, t in enumerate(ends):
            if t is not None:
                require(type(t) is int and a[j] <= t <= horizon and
                        all(ends[k] is not None and ends[k] <= t for k in stages[i]), "causality")
        status[label] += 1
        events[a[j]] = events.get(a[j],0) + w[j]
        if label == "complete":
            d = max(ends)
            events[d] = events.get(d,0) - w[j]
            final.append(d)
        else:
            final.append(None)
    peak = pending = 0
    for t in sorted(events):
        pending += events[t]
        peak = max(peak,pending)
    require(pending == sum(x for x,d in zip(w,final) if d is None), "outstanding work")
    k = final.index(None) if None in final else n
    completed = prefix(final[:k])
    gaps = any(i in status for i in TERMINAL_FAILURE)
    observations = []
    for i, pred in enumerate(stages):
        col = [r["ends_ns"][i] for r in rows]
        m = col.index(None) if None in col else n
        left = [max((r["ends_ns"][q] for q in pred), default=r["arrival_ns"]) for r in rows[:m]]
        observations.append((m,left,col[:m]))

    probes = []
    require(data["contracts"],"one or more service-contract probes required")
    for test in data["contracts"]:
        sigma, rho, limit = map(fraction, (test["burst"], test["rate_per_second"], test["max_weight"]))
        rho /= NS
        graph = [Stage(tuple(p),fraction(c),fraction(t)) for p,c,t in
                 zip(stages,test["cost_ns"],test["slack_ns"],strict=True)]
        theory = bounds(graph,limit,sigma,rho)
        burst = required_burst(a,w,rho)
        slacks = [required_slack(left,ends,w[:m],v.c) if m else None for
                  (m,left,ends),v in zip(observations,graph,strict=True)]
        reason = []
        if gaps:
            reason.append("terminal service failure")
        if max(w) > limit or burst > sigma:
            reason.append("observed arrivals outside envelope")
        if any(t is not None and t > v.t for t,v in zip(slacks,graph)):
            reason.append("observed stage prefix exceeds slack")
        if any(d is not None and d-x > theory.delay for d,x in zip(final,a)):
            reason.append("completed job exceeds delay bound")
        if any(r["status"] == "pending" and horizon-x > theory.delay for r,x in zip(rows,a)):
            reason.append("pending job already past bound")
        verdict = "incompatible" if reason else ("unresolved" if k<n else "sample-compatible")
        if verdict == "sample-compatible":
            require(peak <= theory.pending, "pending consistency")
        probes.append(dict(name=test["name"], verdict=verdict, reasons=reason,
                           minimum_burst=burst, minimum_prefix_slack_ns=slacks,
                           conditional_delay_ns=theory.delay, conditional_outstanding_work=theory.pending))
    return dict(unit=data["unit"], clock=data["clock"], counts=dict(status), jobs=n,
                completed_prefix_length=k, completed_prefix_work=sum(w[:k]),
                completed_prefix_ends_ns=completed,
                overtaken_within_prefix=sum(d > e for d,e in zip(completed,final[:k])),
                completed_stage_prefix_lengths=[m for m,_,_ in observations],
                outstanding_obligations_peak_work=peak, obligations_still_unmet_work=pending,
                max_delay_ns_if_complete=max((d-x for d,x in zip(final,a)),default=None) if k==n else None,
                contracts=probes, qualification="finite local observations only")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 -B review.py trace.json")
    print(json.dumps(review(json.loads(Path(sys.argv[1]).read_bytes())), indent=2, default=str))
