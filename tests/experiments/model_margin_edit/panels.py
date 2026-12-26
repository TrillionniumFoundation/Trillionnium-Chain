"""Replay three deterministic name panels and enumerate finite score margins."""
import json
import re
from repair import HERE, PREVIOUS, build, check, dump, sha, evo, FAMILY
from measure import frozen, UPDATE, logits, winner, margin, design, extra, all_names, f, measure

THIRD = "d277403ed39e96da0187f8ad95440a46c2baa76f"


def candidate():
    s, data, w = build()
    pin = (HERE / "proposal.json").read_bytes()
    check(sha(pin) == "4f2857e9a7c080c7cd7e90921a4114e597a175bd4d0b00130962fb177db08d51"
          and pin == dump(s).encode(), "candidate frozen")
    return data, w


def certify(w):
    events = all_names(w)
    terminal = []
    checks = 0
    for d, label, shift, base, minimum, hist in events:
        # Independently vary the single input on all retained columns and one
        # zero-support column, carrying the full multiplicity of the latter.
        item = design.source(THIRD, "extra", d, label, 1, shift)
        fixed = re.sub(r"item_[a-f0-9]{20}", "", item)
        x = f.features(fixed)
        active = {j for j in range(256) if any(r[j] for r in w)}
        check(len(active) == 5 and max(abs(x[j]) for j in active) <= 3, "one-token support")
        check(logits(w, x) == base, "score vector")
        scores = [base]
        for j in active:
            for sign in (-1, 1):
                q = x.copy()
                q[j] += sign
                scores.append(logits(w, q))
        check(min(margin(z, label) for z in scores) == minimum, "independent worst margin")
        check(all(winner(z) == label for z in scores) and minimum > 0 and hist[label] == 512,
              "strict finite score")
        terminal.append([d, label, shift, minimum])
        checks += sum(hist)
    return dict(cases=checks, minimum=min(r[-1] for r in terminal), cell_margins=terminal)


def full():
    data, w = candidate()
    before, old_w = frozen()
    added = {"coordinate": before["models"]["coordinate"], "margin": data["models"]["margin"]}
    previous = json.loads((PREVIOUS / "measurements.json").read_bytes())
    seen = set()
    labels = ("first", "second", "third")
    groups = {}
    details = {}
    for key, seed in zip(labels, (extra.TRAINING_COMMIT, UPDATE, THIRD), strict=True):
        info, names, _ = measure(seed, added, old_w)
        check(not names & seen, "between-panel identifiers")
        seen |= names
        if key != "third":
            last = previous[key]
            for k in ("seed", "panel_digest", "fit_overlap", "unique_features"):
                check(last[k] == info[k], "past panel " + k)
            for k in ("comparisons", "outputs", "totals"):
                check(last[k] == {n: r for n, r in info[k].items() if n != "margin"}, "prior results " + k)
        rows = list(design.later(seed))
        truth = [t[1] for t in rows]
        votes = [logits(w, f.features(t[-1])) for t in rows]
        predicted = [winner(z) for z in votes]
        check(sha(bytes(predicted)) == info["outputs"]["margin"], "new decoder")
        observed = min(margin(z, y) for z, y in zip(votes, truth))
        groups[key] = dict(minimum_margin=observed, seed=seed, total=sum(
            r[0] for r in info["totals"]["margin"]), controls_and_models=info["totals"],
            same_as_fit=info["fit_overlap"], unique_features=info["unique_features"],
            paired=info["comparisons"]["margin"], panel_sha256=info["panel_digest"],
            counts_sha256=info["all_counts_digest"], prediction_sha256=info["outputs"]["margin"])
        details[key] = info["comparisons"]
    prior = extra.locked()
    old = evo.EMPIRICAL["tasks"]
    h = [t["features"] for t in old]
    answers = [t["label"] for t in old]
    def result(c):
        return extra.classify(bytes.fromhex(c["model"]), h)
    baseline = result(prior["models"]["parent"])
    historical = {name: extra.compare(result(c), baseline, answers, list(range(len(old))))
                  for name, c in {**prior["models"], **added}.items()}
    return dict(panels=groups, old_comparisons=details, historical=historical, names=len(seen),
                certificate=certify(w), independent_accepted=False, production_activation=False)


if __name__ == "__main__":
    print(dump(full()), end="")
