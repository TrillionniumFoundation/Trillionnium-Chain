"""Random-permutation estimates and cold replay costs. No individual results are serialized."""
from fractions import Fraction as F
from itertools import combinations
from math import factorial, sqrt
import random

from public_group import check


LENGTHS = (8,32,128)
REPEATS = 256
CAPS = ((256,30),(1024,120),(4096,480))
FAMILY = (6+24)*6*2*len(LENGTHS)
# A rational upper bound on ln(2*FAMILY/0.05) for exact strict interval decisions.
LOG_BOUND = F(267,25)
METHODS = ("independent","reverse")


def orders(n, repeat):
    check(type(n) is int and n in (6,24) and type(repeat) is int and 0 <= repeat < REPEATS, "sample index")
    stream = random.Random(241227000+1000*n+repeat)
    for _ in range(LENGTHS[-1]):
        items = list(range(n))
        stream.shuffle(items)
        yield tuple(items)


def path(order, score):
    n = len(order)
    check(n in (6,24) and sorted(order) == list(range(n)), "invalid owner order")
    initial = last = score(0,0)
    masks = [0,0]
    visited = [(0,0), (1,0)]
    increments = [None]*n
    for i in order:
        if n == 6:
            for d in (0,1):
                masks[d] |= 65 << i
                visited.append((d,masks[d]))
        else:
            d, j = divmod(i,12)
            masks[d] |= 1 << j
            visited.append((d,masks[d]))
        v = score(*masks)
        increments[i] = tuple(a-b for a,b in zip(v,last,strict=True))
        last = v
    check(masks == [4095,4095] and all(sum(col) == b-a for col,a,b in
          zip(zip(*increments,strict=True),initial,last,strict=True)), "sampling path mismatch")
    return increments, visited


def sign(x):
    return int(x > 0)-int(x < 0)


class Target:
    def __init__(self, truth, unit):
        self.truth = truth
        self.unit = unit
        self.n = len(truth)
        self.signs = [sign(x) for x in truth]
        self.pairs = [(i,j,sign(truth[i]-truth[j])) for i,j in combinations(range(self.n),2)]

    def evaluate(self, totals, length, independent=0):
        scale = self.unit*length
        errors = [float((F(t,length)-x)/self.unit)
                  for t,x in zip(totals,self.truth,strict=True)]
        signs = sum(sign(x) == s for x,s in zip(totals,self.signs,strict=True))
        positive = sum(s != 0 and sign(x) == s for x,s in zip(totals,self.signs,strict=True))
        differences = [(totals[i]-totals[j], s) for i,j,s in self.pairs]
        ranks = sum(sign(x) == s for x,s in differences)
        strict = sum(s != 0 and sign(x) == s for x,s in differences)
        row = dict(mae_ppm=sum(map(abs,errors))/self.n*1e6, mse=sum(e*e for e in errors)/self.n,
                   sign_hits=signs, nonzero_sign_hits=positive, pair_hits=ranks, strict_pair_hits=strict)
        if independent:
            rhs = 2*LOG_BOUND*scale*scale
            detected = [(x,s) for x,s in zip(totals,self.signs,strict=True) if x*x*independent > rhs]
            ranked = [(x,s) for x,s in differences if x*x*independent > 4*rhs]
            row.update(certified_signs=len(detected), certified_pairs=len(ranked),
                       certified_errors=sum(sign(x) != s for x,s in detected+ranked))
        return row

    def describe(self):
        return dict(positive=self.signs.count(1), negative=self.signs.count(-1),
                    zero=self.signs.count(0), nonzero=sum(s != 0 for s in self.signs),
                    strict_pairs=sum(s != 0 for _,_,s in self.pairs), pairs=len(self.pairs))


def rounded(row):
    return {k:round(x, 6) if type(x) is float else x for k,x in row.items()}


def display(row):
    data = dict(row)
    data["rmse_ppm"] = sqrt(data.pop("mse"))*1e6
    return rounded(data)


def aggregate(rows):
    return display({k:sum(row[k] for row in rows)/len(rows) for k in rows[0] if not k.startswith("certified_")})


def collect(n, repeat, method, paths, charges, targets):
    batch = 1 if method == METHODS[0] else 2
    check(method in METHODS and len(paths) == 128, "sampling method")
    totals = [[0]*n for _ in targets]
    visited, cpu_ns = set(), 0
    prefix, checkpoints = {}, {}
    for j, group in enumerate(paths[:128//batch], 1):
        check(len(group) >= batch, "missing antithetic partner")
        for changes, keys in group[:batch]:
            for key in keys:
                if key not in visited:
                    visited.add(key)
                    cpu_ns += charges[key[0]][key[1]]
            for owner, values in enumerate(changes):
                for score_index, value in enumerate(values):
                    totals[score_index][owner] += value
        length = j*batch
        if length in LENGTHS:
            check(len(visited) <= 4+length*n*(2 if n == 6 else 1), "evaluation count overrun")
            checkpoints[length] = (len(visited), cpu_ns,
                [t.evaluate(v,length,j if not repeat else 0) for t,v in zip(targets,totals,strict=True)])
        if not repeat:
            for cap,seconds in CAPS:
                if len(visited) <= cap and cpu_ns <= seconds*10**9:
                    prefix[cap] = (length,len(visited),cpu_ns,[v.copy() for v in totals])
    budgets = []
    if not repeat:
        for cap,seconds in CAPS:
            record = dict(evaluation_limit=cap,cpu_seconds_limit=seconds,paths=0,complete_units=0)
            if cap in prefix:
                length,count,used,values = prefix[cap]
                record.update(paths=length,complete_units=length//batch,evaluations=count,cpu_ns=used,
                              metrics=[display(t.evaluate(v,length))
                                       for t,v in zip(targets,values,strict=True)])
            budgets.append(record)
    return checkpoints,budgets


def summarize(n, truth, unit, score, charges, repeats=REPEATS):
    check(1 <= repeats <= REPEATS and len(truth) == 6 and all(len(t) == n for t in truth),
          "missing exact truth")
    check(sum(LOG_BOUND**i/factorial(i) for i in range(40)) > 40*FAMILY, "unsafe radius")
    targets = [Target(values, unit) for values in truth]
    samples = {m:{k:[] for k in LENGTHS} for m in METHODS}
    result = {}
    for repeat in range(repeats):
        paths = [[path(order,score), path(order[::-1],score)] if j < 64 else [path(order,score)]
                 for j,order in enumerate(orders(n,repeat))]
        for method in METHODS:
            checkpoints, budgets = collect(n, repeat, method, paths, charges, targets)
            if not repeat:
                result[method] = dict(first_budget=budgets,fixed={})
            for length,data in checkpoints.items():
                samples[method][length].append(data)
    for method in METHODS:
        for length,rows in samples[method].items():
            count,ns,first = rows[0]
            independent = length if method == METHODS[0] else length//2
            all_counts = [r[0] for r in rows]
            all_costs = [r[1] for r in rows]
            cap = 4+length*n*(2 if n == 6 else 1)
            result[method]["fixed"][str(length)] = dict(
                independent_units=independent, bound_evaluations=cap,
                radius_ppm=round(1e6*sqrt(float(2*LOG_BOUND/independent)),6),
                first=dict(evaluations=count,cpu_ns=ns,metrics=[display(v) for v in first]),
                calibration=dict(repeats=len(rows), mean_evaluations=sum(all_counts)/len(rows),
                    min_evaluations=min(all_counts), max_evaluations=max(all_counts),
                    mean_cpu_ns=round(sum(all_costs)/len(rows)),
                    mean_metrics=[aggregate([r[2][k] for r in rows]) for k in range(len(truth))]))
    return dict(truth=[t.describe() for t in targets], **result)
