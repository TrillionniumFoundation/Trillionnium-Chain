"""Capacity diagnostics only. No owner state or admission is opened or written."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import useful_learning_gate as gate

REVISION = "c488f64917cc357a59ee28ba97851fec028e37b6"
PINS = {
    "cost_lock.json": "e788a2045cab2b1b2279353b0181c318079a7f41799b0fd8c8fa6a9513b8f53f",
    "cost_score.json": "cd98bd3d100d7b04a8fa99e87cf1ff298100689e4e7a8700cec22da876fa6dbd",
}
FRACTIONS = tuple(F(1, 2**i) for i in range(6))
BARRIER = 2560
COSTS = (0, 1, 3, 9)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(folder):
    for name, pin in PINS.items():
        raw = (Path(folder)/name).read_bytes()
        require(sha256(raw).hexdigest() == pin, "artifact identity")
        yield json.loads(raw)


def trace(d):
    require(len(d) > 0, "no evidence")
    streams = [F(1)]*len(FRACTIONS)
    maximum = F(1)
    hit = None
    for i, delta in enumerate(d, start=1):
        require(type(delta) is F and -1 <= delta <= 1, "group loss bound")
        streams = [x*(1+rate*delta) for x, rate in zip(streams, FRACTIONS, strict=True)]
        e = sum(streams)/len(streams)
        maximum = max(maximum, e)
        if e >= BARRIER and hit is None:
            hit = i
    return maximum, e, hit


def constant_e(d, n):
    require(type(d) is F and -1 <= d <= 1 and type(n) is int and n >= 0, "path")
    return sum((1+r*d)**n for r in FRACTIONS)/len(FRACTIONS)


def constant_minimum(d):
    require(F(1, 100) <= d <= 1, "diagnostic range")
    lo, hi = 0, 1
    while constant_e(d, hi) < BARRIER:
        lo, hi = hi, hi*2
    while lo+1 < hi:
        mid = (lo+hi)//2
        if constant_e(d, mid) < BARRIER:
            lo = mid
        else:
            hi = mid
    return hi


def fixed_minimum(d):
    require(F(1, 100) <= d <= 1, "diagnostic range")
    with localcontext() as c:
        c.prec = 70
        cut = 2*Decimal(BARRIER).ln() * d.denominator**2 / d.numerator**2
        return int(cut)+1


def gate_scenarios():
    # Eight layers and eight references reproduce the same per-comparison alpha.
    # This auxiliary plan has no corpus, outcome, owner or installed parent.
    roots = tuple(gate.digest(["capacity-only", i]) for i in range(11))
    template = gate.Plan(*roots[:4], roots[3:],
                         tuple(gate.Stratum(f"s{i}", 0) for i in range(8)),
                         50_000, 2, 1, tuple((k, 0) for k in gate.COST_FIELDS))
    template.validate()
    rows = []
    for d in (F(1, 100), F(1, 50), F(1, 20), F(1, 10), F(1, 5), F(1)):
        fixed, sequential = fixed_minimum(d), constant_minimum(d)
        require(constant_e(d, sequential-1) < BARRIER <= constant_e(d, sequential),
                "sequential boundary")
        # The numerical kernel accepts long vectors even if a plan could not
        # admit that many groups. No call to the admission state machine.
        for n in (fixed-1, fixed):
            _, lower, alpha = gate.paired_lower_bound(template, 1, [int(d*gate.SCALE)]*n)
            require(alpha == F(1, BARRIER) and (lower > 0) == (n == fixed), "fixed boundary")
        rows.append(dict(difference=str(d), constant_path_mixture=sequential,
                         fixed_hoeffding=fixed, fixed_eight_equal_layers_within_trial=
                         8*fixed <= gate.MAX_GROUPS_PER_TRIAL))
    return rows


def check_panel(panel, n, count, episodes):
    raw, leading, groups = panel
    require(len(raw) == 5 and all(type(t) is int and t >= 0 for t in raw)
            and sum(raw) == count, "actions")
    require(len(leading) == 3 and all(type(t) is int and t >= 0 for t in leading)
            and leading[0] <= sum(raw[3:]) and sum(leading[1:]) <= episodes, "prefix")
    require(len(groups) == n, "units")
    obs = [tuple(map(F, row)) for row in groups]
    require(all(len(v) == 5 and sum(v) == 1 and min(v) >= 0 for v in obs), "probability")
    return obs


def loss(row, c):
    # one unit for each miss or mistake, plus c for each incorrect tool.
    extra, missed, wrong, _, _ = row
    return (extra + missed + wrong + c*(extra+wrong))/(1+c)


def evaluate(lock, score):
    require(score["lock_sha256"] == PINS["cost_lock.json"], "lock")
    require(score["types"] == ["spurious", "miss", "wrong_tool", "correct_tool", "correct_reply"],
            "order")
    names = {t+"/"+n for t in ("airline", "retail") for n in ("claude", "gpt", "mini", "o4")}
    require(set(lock["folds"]) == set(score["folds"]) == names, "coverage")
    records, ceilings = {}, {}
    for name, item in score["folds"].items():
        domain = name.split("/")[0]
        n = {"airline": 7, "retail": 10}[domain]
        ceilings[domain] = str(constant_e(F(1), n))
        panels = {k: check_panel(panel, n, item["positions"], item["episodes"])
                  for k, panel in item["panels"].items()}
        require(set(item["arms"].values()) == set(panels), "extra panel")
        for c in COSTS:
            values = {}
            for arm in ("base", "full", "select"):
                mask, tau, _, _ = lock["folds"][name][str(c)][arm]
                require(type(tau) is int and tau >= 0 and type(mask) is int
                        and mask in ({"base": (0,), "full": (7,), "select": range(8)}[arm]),
                        "rule")
                chosen = item["arms"][f"{c}/{arm}"]
                require(chosen == f"{mask}/{tau}", "binding")
                values[arm] = [loss(v, c) for v in panels[chosen]]
            for arm in ("full", "select"):
                differences = [a-b for a, b in zip(values["base"], values[arm], strict=True)]
                peak, end, position = trace(differences)
                require(peak <= F(ceilings[domain]), "above upper bound")
                records[f"{name}/{c}/{arm}"] = dict(
                    n=n, gain=str(sum(differences)/n), first=position,
                    peak_display=float(peak), last_display=float(end))
    require(len(records) == 64, "comparison count")
    return dict(source=REVISION, first_round_alpha="1/40", barrier=BARRIER,
                mixtures=list(map(str, FRACTIONS)), scenario=gate_scenarios(),
                upper=ceilings, comparisons=records, eligible_for_use=False,
                crossed=sum(v["first"] is not None for v in records.values()))


if __name__ == "__main__":
    print(json.dumps(evaluate(*read(sys.argv[1])), indent=2, sort_keys=True))
