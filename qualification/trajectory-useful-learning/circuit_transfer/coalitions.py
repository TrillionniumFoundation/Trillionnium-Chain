"""Reconstruct public three-player games via Möbius coefficients. Read-only."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys

SOURCE = "fef7392324aecc6b4f5940db7296d911caed8837"
PINS = {
    "teacher_lock.json": "8545b592d496ff1559206558c77daff69ea7f2c7cb5b0e32f6e94a52f06f91ce",
    "teacher_scores.json": "0a9635dde2f8e4428380cad523ca3b76e114df957ed5199cd44edee7a7f99b39",
}
TEACHERS = ("claude", "gpt", "mini", "o4")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(folder):
    for name, pin in PINS.items():
        raw = (Path(folder)/name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == pin, "artifact identity")
        yield json.loads(raw)


def game(v):
    """v[mask] is the exact rate of the frozen pooled model for coalition mask."""
    require(len(v) == 8 and all(isinstance(x, F) and 0 <= x <= 1 for x in v), "rates")
    c = []
    for s, value in enumerate(v):
        c.append(value - sum(c[t] for t in range(s) if t & s == t))
    phi = [sum(c[s]/s.bit_count() for s in range(1, 8) if s & bit) for bit in (1, 2, 4)]
    require(sum(phi) == v[7]-v[0], "allocation")
    change = [[v[s|bit] - v[s] for s in range(8) if not s & bit] for bit in (1, 2, 4)]
    # Diminishing returns requires every second finite difference to be non-positive.
    second = [v[s|a|b] - v[s|a] - v[s|b] + v[s] for a, b in ((1, 2), (1, 4), (2, 4))
              for s in range(8) if not s & (a|b)]
    return dict(phi=phi, remove_loss=[d[-1] for d in change], change=change,
                positive_interactions=sum(x > 0 for x in second),
                negative_edges=sum(x < 0 for d in change for x in d),
                negative_allocations=sum(x < 0 for x in phi),
                positive_allocation_harmful_last=sum(x > 0 and d[-1] < 0
                                                      for x, d in zip(phi, change)),
                negative_last=sum(d[-1] < 0 for d in change),
                sign_switch=sum(min(d) < 0 < max(d) for d in change))


def assess(item, fixed, groups):
    names = fixed["sources"]
    def subset(s):
        return "+".join(n for i, n in enumerate(names) if s & (1 << i)) or "empty"
    keys = set(map(subset, range(8))) | {"roles", "selector", "matched_mix"} | {
        "matched_"+n for n in names}
    require(set(item["rates"]) == set(fixed["model_sha256"]) == keys, "strategy inventory")
    require(item["groups"] == groups and set(item["group_wins_ties_losses_vs_pool"]) == keys,
            "units")
    rates = {k: F(x) for k, x in item["rates"].items()}
    pool = rates[subset(7)]
    for k, (w, t, l) in item["group_wins_ties_losses_vs_pool"].items():
        require(all(type(x) is int and x >= 0 for x in (w, t, l)) and w+t+l == groups, "counts")
        require(0 <= rates[k] <= 1 and -l <= groups*(rates[k]-pool) <= w, "group feasibility")
    result = game([rates[subset(s)] for s in range(8)])
    require(result["phi"] == [F(item["shapley"][n]) for n in names]
            and set(item["shapley"]) == set(names), "Möbius mismatch")
    require(result["negative_edges"] == item["marginal_negative_edges"], "edges")
    diff = pool - rates[fixed["selected_single"]]
    matched = [rates["matched_"+n] for n in names]
    result.update(pool_beats_calibrated=int(diff > 0), pool_loses_calibrated=int(diff < 0),
                  matched_beats_best=int(rates["matched_mix"] > max(matched)),
                  matched_beats_mean=int(3*rates["matched_mix"] > sum(matched)))
    per_source = {n: dict(average=str(x), at_full=str(delta),
                          min=str(min(d)), max=str(max(d)))
                  for n, x, delta, d in zip(names, result.pop("phi"),
                                            result.pop("remove_loss"), result.pop("change"), strict=True)}
    return result, per_source


def reconcile(lock, scores):
    require(lock["schema"] == "hepta.four-teacher.public.v1"
            and scores["lock_sha256"] == PINS["teacher_lock.json"], "frozen pair")
    require(set(lock["domains"]) == set(scores["scores"]) == {"airline", "retail"}, "domains")
    output = {"source": SOURCE, "scope": "arithmetic_only", "by_metric": {}}
    for task in ("all", "tool"):
        rows, totals = {}, {}
        for domain, studies in scores["scores"].items():
            fixed = lock["domains"][domain]
            require(set(studies) == set(fixed["folds"]) == set(TEACHERS), "folds")
            for target, values in studies.items():
                info = fixed["folds"][target]
                require(info["sources"] == [n for n in TEACHERS if n != target]
                        and info["selected_single"] in info["sources"], "teacher split")
                counts, detail = assess(values[task], info, fixed["inventory"]["components"][2])
                rows[domain+"/"+target] = detail
                for k, x in counts.items():
                    totals[k] = totals.get(k, 0) + x
        output["by_metric"][task] = dict(totals=totals, by_target=rows, games=len(rows),
                                         edges=12*len(rows), sources=3*len(rows),
                                         second_differences=6*len(rows))
    return output


if __name__ == "__main__":
    print(json.dumps(reconcile(*read(sys.argv[1])), sort_keys=True, indent=2))
