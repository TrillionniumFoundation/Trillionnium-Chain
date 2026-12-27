"""Fixed service evidence on twenty individually verified development records."""
import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

from schedule import Record, causal, check, expand, hindsight, offline

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "v10b_pacer_delivery"
for p, expected in (
    (HERE / "PLAN.md", "2aa2f5a0bfad9a8d7272fcf7cc6eec548a1c28a7d25e6b1cecfb9db280b3ecda"),
    (PRIOR / "intervals.py", "456f9724767419c0440063f7a23332981a5fa462acde89624534368ca46de54e"),
    (PRIOR / "evidence.py", "fa7e7c4c15bf0f80549dd4327e6a8352e87a52cf93e31702ddc026a2c11bdd7c"),
):
    check(sha256(p.read_bytes()).hexdigest() == expected, "fixed input " + p.name)
sys.path.insert(0, str(PRIOR))
import evidence as old

CAP = 16
D = (6*old.S, 8*old.S)
ANCHOR = D[1]
GAMMA = old.G
SPACING = ANCHOR + GAMMA
LABELS = ("planned6", "planned8", "ready6", "ready8")


def stamp(body):
    return sha256(old.compact(body)).hexdigest()


def inputs(x):
    raw = x["tail"]["trace"]
    prefix = len(x["rows"])
    check(prefix == 128, "ordinary prefix")
    schedule = []
    seen = set()
    claims = []

    def deadlines(i):
        check(0 <= i < len(raw), "inclusion")
        t = 10*old.S + i*x["cadence"]
        check(t <= raw[i][6] < raw[i][8], "scheduled release")
        return tuple(start+delta for start in (t, raw[i][8]) for delta in D)

    for i, line in enumerate(raw):
        check(line[0] == prefix+1+i, "complete height order")
        group = None
        clocks = deadlines(i)
        for answer in line[16]:
            if not answer[3]:
                continue
            h, current, _, _, size, _, _ = answer
            check(current == line[0] == h+6 and h not in seen and size == 256, "first confirmation")
            check(group is None, "single cohort per step")
            seen.add(h)
            group = size
            clocks += deadlines(h-prefix-1)
        schedule.append(Record(line[14], clocks))
        claims.append(group or 0)
    check(sum(claims) == raw[-1][15] == len(raw)//16*2560, "full live denominator")
    check(seen == {z[0] for z in raw if (z[0]-1)%16 < 10}, "every loaded origin")
    return schedule, claims


def segments(x):
    tail = x["tail"]
    raw = tail["trace"]
    marks = tail.get("switches", [dict(height=135, times=tail["progress"]["times"])])
    start = 0
    epochs = []
    gaps = []
    for turn in marks:
        i = turn["height"] - 129
        trigger = raw[i][13]
        enter, leave, close, reopen, qualify = turn["times"]
        check(start < i and raw[i-1][14] < trigger < enter < leave < close < reopen < qualify < raw[i][14],
              "observed handover order")
        epochs.append((start, i, trigger))
        gaps.append((leave, qualify))
        start = i
    epochs.append((start, len(raw), raw[-1][14]))
    return epochs, gaps


def emit(x, schedule, epochs, cap):
    raw = x["tail"]["trace"]
    events = []
    baseline = []
    blind = []
    minimum = 0
    optimal_wait = 0
    plan = []
    for epoch, (a, b, end) in enumerate(epochs, 1):
        part = schedule[a:b]
        groups = causal(part, end, cap)
        online = expand(part, end, cap, groups)
        opt, hold, reference = offline(part, end, cap)
        check(len(groups) == opt, "minimum report count")
        minimum += opt
        optimal_wait += hold
        events.extend(online)
        baseline.extend(expand(part, end, cap, reference))
        blind.extend(expand(part, end, cap, causal(part, end, cap, timer=False), require_labels=False))
        for start, stop, when in groups:
            plan.append([epoch, 129+a+start, 129+a+stop-1, when])
    check(len(events) == len(baseline) == len(blind) == len(raw), "every completion charged")
    check(all(a <= b for a,b in zip(events, events[1:])), "global order")
    waits = [when-row.done for when,row in zip(events, schedule, strict=True)]
    check(sum(waits) >= optimal_wait == sum(t-r.done for t,r in zip(baseline, schedule)), "hold ordering")
    # Recover every raw record and all response tuples from its original position.
    rebuilt = [raw[h-129] for _,start,end,_ in plan for h in range(start, end+1)]
    check(old.compact(rebuilt) == old.compact(raw), "unmodified entire receipt stream")
    counts = dict(timer=minimum, immediate=len(raw), count_only=sum((b-a+cap-1)//cap for a,b,_ in epochs),
                  timer_wait_ns=sum(waits), max_timer_wait_ns=max(waits), hindsight_wait_ns=optimal_wait,
                  steps_delayed=sum(t > 0 for t in waits))
    return events, blind, counts, plan


def score(schedule, claims, at):
    check(len(schedule) == len(claims) == len(at), "one observation per height")
    out = [0]*8
    for row, n, observed in zip(schedule, claims, at):
        check(row.done <= observed and len(row.deadlines) == 4+4*bool(n), "observed event")
        for i, ok in enumerate(row.labels(observed)):
            out[i] += int(ok)*(n if i >= 4 else 1)
    return out


def coverage(x, project, checker, events, gaps):
    raw = x["tail"]["trace"]
    ready = [z[8] for z in raw]
    startup = x["rows"][-1][-1]
    stop = raw[-1][14]
    info = dict(ready_before_start=sum(t < startup for t in ready),
                ready_in_gap=sum(any(a <= t < b for a,b in gaps) for t in ready),
                original_due_in_gap=sum(any(a <= t+ANCHOR < b for a,b in gaps) for t in ready))
    gamma = max(z[8]-z[7] for z in raw)
    info["binding_ns"] = gamma
    if gamma > GAMMA:
        return dict(**info, decision="binding_exceeded")
    # Use the requested openings as observed, without fitting entry to future service.
    doc, selected, last = project(x, ANCHOR, True, True)
    audit = checker(doc)
    check(audit["qualification"] == "HOLD_NO_GO" and not audit["production_activation"] and
          not audit["native_chain_growth_qualified"] and not audit["native_common_prefix_qualified"] and
          not audit["native_chain_quality_qualified"] and not audit["physical_resource_cost_authenticated"]
          and audit["credit_partition_exact"] and audit["finite_trace_well_formed"] and
          not audit["unknowns"] and not audit["uncompleted_tasks"], "finite declaration only")
    info["checker"] = [audit["input_sha256"], old.switches.overlap.digest_report(audit)]
    slots = old.greedy(ready, GAMMA, ANCHOR)
    fixed = [129+i for i in slots]
    check(fixed == [h for h,d in selected[128:]], "anchor never changes")
    info["selected"] = fixed
    if not audit["declared_contract_holds"]:
        return dict(**info, decision="opening_or_floor_deficit",
                    reasons=sorted({v["code"] for v in audit["violations"]}))
    check(not audit["violations"] and audit["admissions"] == 1+len(gaps), "every stated opening")
    statuses = []
    for t in ready:
        due = t + ANCHOR
        key = ("before_open" if due < startup else
               "owner_gap" if any(a <= due < b for a,b in gaps) else
               "after_window" if due > stop else "present")
        statuses.append(key)
    for i, event in zip(slots, audit["floor_updates"][128:], strict=True):
        check(event["task"] == "h"+str(i+129) and event["time"] == 128*old.membership.T+ready[i]+ANCHOR,
              "same target at the same maturity")
        present = "reader" in event["active_nodes"]
        check(present == (statuses[i] in ("present", "after_window")), "official attendance")
    scorecard = []
    for delay in D:
        # Attendance is always evaluated at the fixed original maturity.
        good = [statuses[i] == "present" and t <= ready[i]+delay for i,t in enumerate(events)]
        fixed_hits = sum(good[i] for i in slots)
        best = hindsight(ready, SPACING, good, len(slots))
        picked = min(len(slots), sum(good))
        check(fixed_hits <= best <= picked, "hindsight bounds")
        scorecard.append([fixed_hits, best, picked, sum(good)])
    return dict(**info, decision="finite_floor_only",
                slot_presence=dict(Counter(statuses[i] for i in slots)),
                all_presence=dict(Counter(statuses)), coverage=scorecard,
                assumed_extension_ns=doc["window"]["end"]-last)


def one(checker, name, x, project):
    schedule, claims = inputs(x)
    epochs, gaps = segments(x)
    timer, blind, charges, plan = emit(x, schedule, epochs, CAP)
    immediate = [r.done for r in schedule]
    good = score(schedule, claims, timer)
    check(good == score(schedule, claims, immediate), "unchanged immediate grades")
    other = score(schedule, claims, blind)
    check(all(i >= j for i,j in zip(good,other)), "count batching cannot improve immediate")
    return dict(name=name, claims=sum(claims), epochs=len(epochs), reports=charges,
                raw_trace_sha256=stamp(x["tail"]["trace"]), plan=plan, achieved=good, count_only=other,
                anchor=coverage(x, project, checker, timer, gaps))


def aggregate(rows):
    durations = Counter()
    coverage_sum = [[0]*4 for _ in D]
    elig = []
    all_presence = Counter()
    slot_presence = Counter()
    for row in rows:
        durations.update({k:v for k,v in row["reports"].items() if k != "max_timer_wait_ns"})
        a = row["anchor"]
        if "coverage" in a:
            elig.append(row["name"])
            all_presence.update(a["all_presence"])
            slot_presence.update(a["slot_presence"])
            for i,item in enumerate(a["coverage"]):
                for j,n in enumerate(item):
                    coverage_sum[i][j] += n
    return dict(trials=len(rows), claims=sum(r["claims"] for r in rows), totals=dict(durations),
                achieved=list(map(sum, zip(*(r["achieved"] for r in rows)))),
                count_only=list(map(sum, zip(*(r["count_only"] for r in rows)))),
                prospective=elig, decisions=dict(Counter(r["anchor"]["decision"] for r in rows)),
                all_presence=dict(all_presence), slot_presence=dict(slot_presence), coverage=coverage_sum,
                prestart=sum(r["anchor"]["ready_before_start"] for r in rows),
                ready_in_gap=sum(r["anchor"]["ready_in_gap"] for r in rows),
                original_due_in_gap=sum(r["anchor"]["original_due_in_gap"] for r in rows))


def assemble(checker, items):
    rows = [one(checker, *item) for item in items]
    check(len(rows) == 20, "fixed sample")
    return dict(source=old.membership.cohort.b.REV, evidence="20cdfdda42d4e3f8d89980a192fb24e3458fb3fd",
                qualification="HOLD_NO_GO", production=False, cap=CAP, delays_ns=D, anchor_ns=ANCHOR,
                labels=LABELS, overall=aggregate(rows), single=aggregate(rows[:12]), repeated=aggregate(rows[12:]),
                rows=rows)


def replay(source):
    return assemble(*old.restore(source))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=old.DEFAULT_SOURCE)
    args = parser.parse_args()
    sys.stdout.buffer.write(old.compact(replay(args.source.resolve())))
