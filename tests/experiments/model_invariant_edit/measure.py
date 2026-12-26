"""Apply the frozen controls and check a finite one-token feature condition."""
from collections import Counter
import json
import re
from learn import HERE, PANEL, build, check, controls, dump, evo, FAMILY, fit, f, sha
import extra
import design

UPDATE = "8b567706094c93ace44c95b227b3fb68553e4abc"
PINS = {
    "extra.py": "53b2035924d8102d77bb838958010fedd35fdda37777f4afc92137b14588e515",
    "native.py": "4e3323a7bb10b616467d7557be7d1982a5f385f7729ede28f27310111ac96e82",
    "window.rs": "429a74d8d75f44633bfc19a0387b79d4d9263909b45a03b166b68434d5fb39e3",
    "verify.py": "c86c0503840f90e2a886e83892338a5a83a5c0099f3fc336d78baf360869faa5",
}


def frozen():
    for k, digest in PINS.items():
        check(sha((PANEL / k).read_bytes()) == digest, k)
    summary, data, w = build()
    raw = (HERE / "update.json").read_bytes()
    check(sha(raw) == "32ddd0070c3c13b1bfa2c255b85a1360a6acd34b13306dedd117ee2486f5e695"
          and raw == dump(summary).encode(), "fitted candidate")
    return data, w


def logits(w, x):
    return [sum(a * b for a, b in zip(row, x)) for row in w]


def winner(values):
    return max(range(3), key=values.__getitem__)


def margin(values, y):
    return values[y] - max(v for k, v in enumerate(values) if k != y)


def all_names(w):
    # The two fixed components are in different coordinates from 'fn'.
    # Opposite signs and coincidences between action and comment are retained.
    results = []
    for d in range(2):
        for y in range(3):
            for shift in design.SHIFTS:
                text = design.source(UPDATE, "extra", d, y, 0, shift)
                fixed = re.sub(r"item_[a-f0-9]{20}", "", text)
                fields = re.findall("[a-z][a-z0-9_]*", fixed)
                vectors = [f.features(t) for t in fields]
                total = [sum(v[j] for v in vectors) for j in range(256)]
                clipped = [max(-8, min(8, v)) for v in total] + [8]
                check(clipped == f.features(fixed), "fixed map")
                base = logits(w, clipped)
                hist = Counter()
                worst = 10000
                for j in range(256):
                    for sign in (-1, 1):
                        change = max(-8, min(8, total[j] + sign)) - clipped[j]
                        scores = [z + change * row[j] for z, row in zip(base, w)]
                        hist[winner(scores)] += 1
                        worst = min(worst, margin(scores, y))
                results.append([d, y, shift, base, worst, [hist[j] for j in range(3)]])
    return results


def measure(seed, added, w):
    old = extra.locked()
    rows = list(design.later(seed))
    labels = [r[1] for r in rows]
    xs = [extra.vector(r[-1]) for r in rows]
    fits = [s for d in range(2) for m in (False, True) for s, _ in design.training(d, m)]
    known = set(map(extra.vector, fits))
    names = {re.search("item_[a-f0-9]{20}", t[-1]).group() for t in rows}
    check(len(names) == 576 and not any(name in s for name in names for s in fits), "name split")
    check(len({t[-1] for t in rows}) == 2304 and all(t[-1] not in fits for t in rows), "source split")
    preds = {k: extra.classify(bytes.fromhex(model["model"]), xs)
             for k, model in {**old["models"], **added}.items()}
    for k, v in controls().items():
        preds[k] = extra.classify(evo.encode_model(FAMILY, v, 7), xs)
    preds["constant"] = [0] * len(xs)
    preds["literal"] = [design.literal(t[-1]) for t in rows]
    check(preds["literal"] == labels, "rule")
    check([winner(logits(w, x)) for x in xs] == preds["coordinate"], "class decoder")
    groups = {k: extra.outcome(seq, preds["parent"], labels, rows) for k, seq in preds.items()}
    if seed == extra.TRAINING_COMMIT:
        previous = json.loads((PANEL / "extra.json").read_bytes())
        check(all(out == groups[k] for k, out in previous["counts"].items()), "previous panel")
        check(previous["panel"]["sha256"] == sha(dump(rows).encode()), "same first panel")
    scores = {k: extra.metrics(groups, k) for k in (*design.ARMS, *added)}
    detail = {k: [g[d]["all"] + [g[d]["any_comment_change"]] for d in ("A", "B")]
              for k, g in groups.items()}
    stats = dict(seed=seed, rows=len(rows), names=len(names), fit_overlap=sum(x in known for x in xs),
                 unique_features=len(set(xs)), panel_digest=sha(dump(rows).encode()),
                 all_counts_digest=sha(dump(groups).encode()), totals=detail, comparisons=scores,
                 candidate=groups["coordinate"], outputs={k: sha(bytes(v)) for k, v in preds.items()})
    return stats, names, set(xs)


def evaluate():
    data, w = frozen()
    new = {"coordinate": data["models"]["coordinate"]}
    first, a, x = measure(extra.TRAINING_COMMIT, new, w)
    second, b, y = measure(UPDATE, new, w)
    check(not a & b, "between-panel names")
    outcomes = all_names(w)
    return dict(first=first, second=second, feature_overlap_between_panels=len(x & y),
                name_overlap_between_panels=0, all_names=outcomes,
                all_names_correct=all(hist[label] == 512 for _, label, _, _, _, hist in outcomes),
                native_replay_checked=False, production_activation=False)


if __name__ == "__main__":
    print(dump(evaluate()), end="")
