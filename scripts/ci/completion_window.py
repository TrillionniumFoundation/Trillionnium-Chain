"""Count linked, prevalidated service observations in a fixed admission cohort."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path

OUTCOMES = dict(D="delivered", R="replayed", Q="quality_passed",
                F="finalized", U="independent_first_use")
KEY = ("job_id", "generation", "artifact_sha256", "policy_id", "consumer_id")


def require(value, field):
    if not value:
        raise ValueError(field)


def natural(x):
    require(type(x) is int and x >= 0, "expected nonnegative integer")
    return x


def label(x):
    require(type(x) is str and x.strip() == x and x, "expected nonempty identifier")
    return x


def digest(x):
    require(len(label(x)) == 64 and all(c in "0123456789abcdef" for c in x), "SHA-256")
    return x


def identity(row):
    require(set(row) == set(KEY), "exact service identity")
    return (label(row["job_id"]), natural(row["generation"]), digest(row["artifact_sha256"]),
            label(row["policy_id"]), label(row["consumer_id"]))


def check_source(root, pin, path, statement, cache):
    if pin not in cache:
        raw = (root/(pin+".json")).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == pin, "source bytes")
        cache[pin] = json.loads(raw)
    value = cache[pin]
    for step in path:
        value = value[step]
    require(json.dumps(value, sort_keys=True) == json.dumps(statement, sort_keys=True),
            "source statement")


def collect(plan, entries, sources):
    jobs = {}
    start, end, until, cutoff = [natural(plan[k]) for k in
                                  ("start_ns","end_ns","complete_before_ns","as_of_ns")]
    require(plan["schema"] == "service-window-v1" and start < end and
            start <= until <= cutoff and type(plan["roster_complete"]) is bool, "window")
    clock = label(plan["clock"])
    for job in plan["jobs"]:
        key = identity(job["identity"])
        t = natural(job["submitted_ns"])
        require(start <= t < end and key[0] not in jobs, "one admission per job in cohort")
        jobs[key[0]] = (key,t)
    stats = Counter()
    grouped = defaultdict(list)
    receipts, locations, cache = {}, {}, {}
    for envelope in entries:
        stats["lines"] += 1
        seen = natural(envelope["seen_ns"])
        if seen >= cutoff:
            stats["after_snapshot"] += 1
            continue
        row = envelope["statement"]
        path = envelope["path"]
        require(type(path) is list and all(type(i) is str or type(i) is int and i>=0 for i in path),
                "source location")
        where = (digest(envelope["source_sha256"]), tuple(path))
        if sources is not None:
            check_source(sources, *where, row, cache)
        rid = label(row["receipt_id"])
        require(locations.setdefault(where,rid) == rid, "one statement per source location")
        need = {"identity","clock","event_ns","receipt_id","kind","outcome"}
        kind = row["kind"]
        require(kind in OUTCOMES, "D, R, Q, F or U")
        if kind != "D":
            label(row["delivery_id"])
            need.add("delivery_id")
        if kind not in ("D","R"):
            label(row["replay_id"])
            need.add("replay_id")
        require(set(row) == need, "statement fields")
        identity(row["identity"])
        label(row["clock"])
        label(row["outcome"])
        natural(row["event_ns"])
        if rid in receipts:
            earlier, old = receipts[rid]
            require(row == old, "immutable receipt")
            seen = min(earlier,seen)
            stats["duplicate_lines"] += 1
        receipts[rid] = seen,row
    for seen,row in receipts.values():
        key = identity(row["identity"])
        job = jobs.get(key[0])
        if not job or job[0] != key or row["clock"] != clock:
            stats["outside_binding"] += 1
            continue
        t = row["event_ns"]
        require(t <= seen, "event and observation clock")
        if t < job[1]:
            stats["before_admission"] += 1
            continue
        if OUTCOMES[row["kind"]] != row["outcome"]:
            stats["other_outcomes"] += 1
            continue
        if t >= end:
            stats["outside_deadline"] += 1
        elif seen >= end:
            stats["delayed_observations"] += 1
        grouped[key[0]].append(dict(row, seen_ns=seen))
    return jobs, grouped, dict(stats)


def trace(rows, deadline):
    """One path must have both D and R. Q, F and U may follow R in any order."""
    items = sorted((x for x in rows if x["event_ns"] < deadline),
                   key=lambda x:(x["event_ns"], x["receipt_id"]))
    deliveries = {x["receipt_id"]:x for x in items if x["kind"]=="D"}
    paths = {}
    for r in items:
        if r["kind"] == "R":
            d = deliveries.get(r["delivery_id"])
            if d and d["event_ns"] <= r["event_ns"]:
                paths[d["receipt_id"],r["receipt_id"]] = {"D":d, "R":r}
    for r in items:
        if r["kind"] in ("Q","F","U"):
            path = paths.get((r["delivery_id"],r["replay_id"]))
            if path and path["R"]["event_ns"] <= r["event_ns"]:
                path.setdefault(r["kind"],r)
    candidates = list(paths.values()) or [{"D":x} for x in deliveries.values()] or [{}]

    def priority(path):
        return (-len(path), max((x["event_ns"] for x in path.values()), default=0),
                tuple(path[k]["receipt_id"] for k in sorted(path)))

    best = min(candidates, key=priority)
    last = max(x["event_ns"] for x in best.values()) if len(best) == len(OUTCOMES) else None
    return dict(completion_ns=last,
                selected_path_seen_ns=max(x["seen_ns"] for x in best.values()) if last is not None else None,
                stages={k:best[k]["receipt_id"] for k in OUTCOMES if k in best},
                missing_on_selected_path=[k for k in OUTCOMES if k not in best],
                complete_paths=sum(len(p) == len(OUTCOMES) for p in candidates))


def evaluate(plan, entries, sources=None):
    jobs, grouped, stats = collect(plan, entries, sources)
    end = plan["end_ns"]
    full = plan["complete_before_ns"] >= end
    closed = full and plan["roster_complete"]
    by_job, states = {}, Counter()
    for name in sorted(jobs):
        detail = trace(grouped[name],end)
        observed = trace(grouped[name],plan["as_of_ns"])["completion_ns"]
        if detail["completion_ns"] is not None:
            state = "complete"
        elif not full:
            state = "censored"
        else:
            state = "late" if observed is not None else "incomplete"
        states[state] += 1
        by_job[name] = dict(detail, state=state, earliest_complete_event_ns_as_of=observed)
    duration = end - plan["start_ns"]
    total = states["complete"]
    hi = total if closed else (len(jobs) if plan["roster_complete"] else None)
    rate = lambda n: str(Fraction(n*1_000_000_000, duration)) if n is not None else None
    return dict(schema="service-window-observation-v1", diagnostic_only=True,
                production_activation=False, qualified_useful_throughput=None,
                independent_evidence_verified=False, source_bytes_checked=sources is not None,
                clock=plan["clock"], start_ns=plan["start_ns"], end_ns=end,
                as_of_ns=plan["as_of_ns"], complete_before_ns=plan["complete_before_ns"],
                roster_complete=plan["roster_complete"], registered_jobs=len(jobs),
                observed_complete=total, count_bounds=[total,hi], exact_count=total if closed else None,
                cohort_jobs_per_second=rate(total) if closed else None,
                rate_bounds_per_second=[rate(total),rate(hi)], states=dict(states),
                receipts=stats, jobs=by_job)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort",type=Path)
    parser.add_argument("receipts",type=Path)
    parser.add_argument("--sources",type=Path)
    args = parser.parse_args()
    plan = json.loads(args.cohort.read_bytes())
    with args.receipts.open(encoding="utf-8") as lines:
        report = evaluate(plan,(json.loads(line) for line in lines if line.strip()),args.sources)
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__ == "__main__":
    main()
