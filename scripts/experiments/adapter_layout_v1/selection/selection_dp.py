"""Exact finite-horizon comparison allocation on synthetic Bernoulli row scores."""
from math import comb, gcd
from pathlib import Path
import json


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def cross(x, y):
    return x[0]*y[1] - x[1]*y[0]


def diff(x, y):
    return tuple(a-b for a, b in zip(x, y, strict=True))


def reduce_ratio(a, b):
    common = gcd(a, b)
    return [a // common, b // common]


class Trial:
    """The two simple hypotheses are 1/2 and 7/10."""
    def __init__(self, horizon=256, batch=8, slots=32):
        check(0 < batch <= horizon and horizon % batch == 0 and slots > 0, "grid")
        self.horizon, self.batch, self.slots = horizon, batch, slots
        self.d = 10**horizon
        self.k = slots*20
        self.kernels = [comb(batch, i) for i in range(batch+1)]
        self.sizes = range(0, horizon+1, batch)
        self.mass = {n: [(self.d >> n, (7**s)*(3**(n-s))*10**(horizon-n))
                         for s in range(n+1)] for n in self.sizes}

    def best_response(self, x, y, scale):
        """Minimize expected draws under both laws plus weighted error mass."""
        check(scale > 0, "positive scale")
        rules = []
        next_values = None
        fee = self.batch * scale
        for n in reversed(self.sizes):
            cost = []
            actions = []
            for s, (a, b) in enumerate(self.mass[n]):
                best, how = y*b, "R"
                if x*a < best:
                    best, how = x*a, "A"
                if next_values is not None:
                    cont = fee*(a+b) + sum(w * next_values[s+j] for j, w in enumerate(self.kernels))
                    if n == 0 or cont < best:
                        best, how = cont, "C"
                actions.append(how)
                cost.append(best)
            next_values = cost
            rules.append("".join(actions))
        return list(reversed(rules)), next_values[0]

    def evaluate(self, rule):
        check(len(rule)==len(self.sizes) and rule[0] == "C", "positive sample and horizon")
        mass0 = mass1 = n0 = n1 = fa = miss = 0
        paths = [1]
        for n, layer in zip(self.sizes, rule, strict=True):
            check(len(layer)==n+1 and set(layer) <= set("RCA"), "decision format")
            check(n < self.horizon or "C" not in layer, "unresolved at cap")
            following = [0]*(n+self.batch+1)
            for s, (action, m) in enumerate(zip(layer, paths, strict=True)):
                if m == 0:
                    continue
                if action == "C":
                    for j, c in enumerate(self.kernels):
                        following[s+j] += m*c
                    continue
                a, b = self.mass[n][s]
                mass0 += m*a
                mass1 += m*b
                n0 += m*a*n
                n1 += m*b*n
                fa += m*a*(action == "A")
                miss += m*b*(action == "R")
            paths = following
        check(mass0 == mass1 == self.d, "terminal mass")
        return fa, miss, n0, n1

    def vector(self, metrics):
        a, b, n0, n1 = metrics
        return (self.k*a-self.d, self.k*b-self.slots*self.d, self.k*(n0+n1))

    def fixed(self):
        """Find the first feasible nonrandomized fixed-size cutoff on this grid."""
        for n in self.sizes:
            fa = self.d
            miss = 0
            for s, (a, b) in enumerate(self.mass[n]):
                if fa*self.k <= self.d and miss*20 <= self.d:
                    return n, s, fa, miss
                fa -= a*comb(n, s)
                miss += b*comb(n, s)
        raise ValueError("no feasible fixed-size threshold")

    def initial(self):
        n, s, _, _ = self.fixed()
        return [["C" if i == 0 else "A"*(i+1) for i in self.sizes],
                ["C" if i == 0 else "R"*(i+1) for i in self.sizes],
                ["C"*(i+1) if i<n else "R"*s+"A"*(i+1-s) for i in self.sizes]]

    def solve(self):
        # Three columns suffice for two binding error budgets and unit mass.
        basis = self.initial()
        history = set()
        for i in range(256):
            score = [self.evaluate(rule) for rule in basis]
            points = [self.vector(row) for row in score]
            identity = tuple(points)
            check(identity not in history, "cycling")
            history.add(identity)
            numer = [cross(points[j-2], points[j-1]) for j in range(3)]
            total = sum(numer)
            check(total and all(t*total >= 0 for t in numer), "infeasible basis")
            v, w = diff(points[1], points[0]), diff(points[2], points[0])
            x, y = w[2]*v[1]-v[2]*w[1], v[2]*w[0]-w[2]*v[0]
            sign = 1 if total > 0 else -1
            total, x, y = abs(total), sign*x, sign*y
            numer = [sign*t for t in numer]
            oracle, minimum = self.best_response(x, y, total)
            fresh = self.evaluate(oracle)
            check(x*fresh[0]+y*fresh[1]+total*sum(fresh[2:]) == minimum, "backward/forward")
            value = sum(p[2]*a for p, a in zip(points, numer, strict=True))
            bound = self.k*minimum - self.d*(x+self.slots*y)
            check(bound <= value, "weak duality")
            if bound == value:
                check(x >= 0 and y >= 0, "final multipliers")
                return basis, numer, total, x, y, i+1
            vec = self.vector(fresh)
            factors = [sign*cross(diff(points[j-2], vec),diff(points[j-1], vec)) for j in range(3)]
            check(sum(factors)==total, "pivot coordinates")
            eligible = [j for j in range(3) if factors[j]>0]
            j = eligible[0]
            for k in eligible[1:]:
                if numer[k]*factors[j] < numer[j]*factors[k]:
                    j = k
            basis[j] = oracle
        raise ValueError("pivot budget exhausted")


def compress(rule):
    cuts = []
    for row in rule:
        r, a = row.count("R"), row.count("A")
        check(row == "R"*r + "C"*(len(row)-r-a) + "A"*a, "monotone boundaries")
        cuts.append([r, len(row)-a])
    return cuts


def record(trial):
    policies, weights, total, x, y, iterations = trial.solve()
    outcomes = [trial.evaluate(rule) for rule in policies]
    totals = [sum(a*b for a,b in zip(weights, col, strict=True)) for col in zip(*outcomes, strict=True)]
    unit = total*trial.d
    check(totals[0]*trial.k == unit and totals[1]*20 == unit, "exact error budgets")
    n, s, fa, miss = trial.fixed()
    return dict(batch=trial.batch, pivots=iterations-1, horizon=trial.horizon, slots=trial.slots,
                fixed=[n, s, reduce_ratio(fa,trial.d), reduce_ratio(miss,trial.d)],
                policies=[compress(rule) for rule in policies],
                weights=[reduce_ratio(z,total) for z in weights],
                multipliers=[reduce_ratio(z,total) for z in (x,y)],
                expectations=[reduce_ratio(z,unit) for z in totals])


def study():
    return dict(schema="binary-selection-allocation-v1", iid_win_rates=[[1,2],[7,10]],
                runs=[record(Trial(batch=b)) for b in (1,2,4,8,16,32,64,128,256)],
                operator_evaluation=False, hepta_execution=False,
                production_activation=False, shared_model_selected=False)


if __name__ == "__main__":
    with Path("result.json").open("x") as out:
        json.dump(study(), out, allow_nan=False, separators=(",", ":"))
        out.write("\n")
