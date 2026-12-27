"""Exhaustive cut and label oracles. No archived data is needed for the enumeration."""
from itertools import combinations, product
import json

from schedule import Record, causal, check, expand, hindsight, offline


def optima(rows, cap, lag=0, age=None, pointwise=False):
    """Try every partition and compare actual deadline bits at each required lag."""
    possibilities = []
    total = len(rows)
    for mask in range(1 << (total-1)):
        cuts = [0] + [j for j in range(1,total) if mask & (1 << (j-1))] + [total]
        if any(b-a > cap for a,b in zip(cuts, cuts[1:])):
            continue
        dispatch = [rows[b-1].done for a,b in zip(cuts,cuts[1:]) for _ in range(a,b)]
        if age is not None and any(t+lag-row.done > age for row,t in zip(rows,dispatch)):
            continue
        ticks = range(lag+1) if pointwise else [lag]
        if all((t+e <= d) == (row.done+e <= d) for row,t in zip(rows,dispatch)
               for d in row.deadlines for e in ticks):
            possibilities.append((len(cuts)-1, sum(t-row.done for row,t in zip(rows,dispatch))))
    return min(possibilities)


def fifo():
    clock_cases = 0
    excess_wait = 0
    checked_domains = 0
    for gaps in product((1,2), repeat=3):
        marks = [1,1+gaps[0],1+gaps[0]+gaps[1],1+sum(gaps)]
        for deltas in product(((-1,0),(-1,1),(-1,-1),(1,3),(0,2)), repeat=4):
            rows = [Record(c, (c+a,c+b)) for c,(a,b) in zip(marks,deltas)]
            clock_cases += 1
            end = marks[-1]+1
            for cap in range(1,5):
                target = optima(rows, cap)
                reference = offline(rows, end, cap)
                used = causal(rows, end, cap)
                sent = expand(rows, end, cap, used)
                check(target == reference[:2] and len(used) == target[0], "minimum groups by cuts")
                wait = sum(t-c for t,c in zip(sent,marks))
                check(wait >= target[1], "smallest minimum-count wait")
                excess_wait += wait > target[1]
                checked_domains += 1
    return dict(streams=clock_cases, cases=checked_domains, slower_than_hindsight=excess_wait)


def shift():
    # Delay arithmetic and the nonzero option need no archived measurements.
    from reserve import dispatch_grades
    cases = 0
    more = 0
    for gaps in product((1,2), repeat=2):
        marks = [1,1+gaps[0],1+sum(gaps)]
        end = marks[-1]+2
        for deltas in product(((-1,0),(0,3),(-1,-1),(1,3),(2,5)), repeat=3):
            rows = [Record(c,(c+a,c+b)) for c,(a,b) in zip(marks,deltas)]
            for cap, age in product((1,2,3), (None,3)):
                counts = []
                for same in (False,True):
                    shifted = dispatch_grades(rows, 2, age, pointwise=same)
                    expected = optima(rows, cap, 2, age, same)
                    reference = offline(shifted, end, cap)
                    used = causal(shifted, end, cap)
                    sent = expand(shifted, end, cap, used)
                    check(reference[:2] == expected and len(used) == expected[0], "all shifted cuts")
                    for row,t in zip(rows,sent):
                        check(age is None or t+2-row.done<=age, "actual age")
                        for lag in (range(3) if same else [2]):
                            check(row.labels(row.done+lag) == row.labels(t+lag), "direct lag check")
                    counts.append(len(used))
                    cases += 1
                check(counts[0] <= counts[1], "stronger standard")
                more += counts[0] < counts[1]
    return dict(cases=cases, paired=cases//2, more_reports_for_same_lag=more)


def spacing():
    domains = 0
    retargeting = 0
    invalid_pick = 0
    for gaps in product((1,2,3), repeat=4):
        ready = [sum(gaps[:i]) for i in range(5)]
        for interval in (1,2,3,4):
            selected = [0]
            for j in range(1,len(ready)):
                if ready[j]-ready[selected[-1]]>interval:
                    selected.append(j)
            valid = []
            for k in range(5):
                for tail in combinations(range(1,5), k):
                    slots = (0,)+tail
                    if all(ready[j]-ready[i] > interval for i,j in zip(slots,slots[1:])):
                        valid.append(slots)
            length = max(map(len,valid))
            check(length == len(selected), "greedy maximum cardinality")
            for labels in product((False,True), repeat=5):
                optimum = max(sum(labels[j] for j in slots) for slots in valid if len(slots)==length)
                fixed = sum(labels[i] for i in selected)
                picked = min(sum(labels),length)
                check(optimum == hindsight(ready,interval,labels,length) and fixed <= optimum <= picked,
                      "same-first spacing comparison")
                domains += 1
                retargeting += fixed < optimum
                invalid_pick += optimum < picked
    return dict(cases=domains, benefit_from_retargeting=retargeting, further_gain_ignoring_rules=invalid_pick)


def run():
    return dict(fifo=fifo(), reserve=shift(), spacing=spacing())


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
