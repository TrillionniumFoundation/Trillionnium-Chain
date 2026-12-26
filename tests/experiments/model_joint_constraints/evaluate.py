"""Independently enumerate the finite classifier cases and replay the paired panels."""
import re
from maps import HERE, check, dump, sha, examples, bound, recover
from panels import THIRD, UPDATE, design, f, extra
from measure import all_names


def cases(weights):
    # Tokenize a generated line directly and work with the un-clipped sums.
    # Score only the columns carrying a weight, including the fixed bias.
    rows = []
    for d in (0, 1):
        for y in range(3):
            for shift in design.SHIFTS:
                source = design.source(THIRD, "extra", d, y, 0, shift)
                words = re.findall("[a-z][a-z0-9_]*", source)
                words = [s for s in words if not s.startswith("item_")]
                fixed = [0] * 256
                for word in words:
                    for j, v in enumerate(f.features(word)[:-1]):
                        fixed[j] += v
                clipped = [max(-8, min(q, 8)) for q in fixed] + [8]
                by, base = examples()[1][len(rows)]
                check(by == y and base == clipped, "name-free input")
                rows.append((y, fixed))
    saved = all_names(weights)
    minimum, total, correct, ties, strict = None, 0, 0, 0, 0
    support = [[(j, val) for j, val in enumerate(v) if val] for v in weights]
    for (y, fixed), row in zip(rows, saved, strict=True):
        fixed += [8]
        gap = []
        hist = [0] * 3
        for j in range(256):
            for direction in (-1, 1):
                fixed[j] += direction
                scores = [sum(max(-8, min(8, fixed[q])) * val for q, val in v) for v in support]
                fixed[j] -= direction
                winner = scores.index(max(scores))
                hist[winner] += 1
                diff = scores[y] - max(score for k, score in enumerate(scores) if k != y)
                gap.append(diff)
                total += 1
                correct += y == winner
                strict += diff > 0
                ties += diff == 0
        check(row[1] == y and row[4:] == [min(gap), hist], "independent enumeration")
        minimum = min(gap) if minimum is None else min(minimum, min(gap))
    return dict(minimum=minimum, correct=correct, target_ties=ties, strict=strict, total=total)


def results():
    data, models, weights = recover()
    history, _ = examples()
    report = {}
    for mode, w in weights.items():
        exact = cases(w)
        limits = bound(w)
        check(exact["minimum"] >= limits["grammar"], "sufficient margin")
        h = [sum(a*b for a, b in zip(w[y], x)) -
             max(sum(a*b for a, b in zip(w[k], x)) for k in range(3) if k != y)
             for y, x in history]
        check(min(h) == limits["history"], "old panel")
        report[mode] = dict(artifact=models[mode]["artifact"], changed=models[mode]["changed"],
                            score=models[mode]["score"], signed_and_history=models[mode]["correct"],
                            bounds=limits, finite=exact, strict_history=sum(m > 0 for m in h))
    old = extra.locked()
    panels = []
    for seed in (extra.TRAINING_COMMIT, UPDATE, THIRD):
        rows = list(design.later(seed))
        labels = [r[1] for r in rows]
        xs = [extra.vector(r[-1]) for r in rows]
        answers = {n: extra.classify(bytes.fromhex(m["model"]), xs)
                   for n, m in {**models, "parent": old["models"]["parent"]}.items()}
        answers["dictionary"] = [design.literal(r[-1]) for r in rows]
        comp = {k: extra.compare(v, answers["parent"], labels, list(range(len(rows))))
                for k, v in answers.items()}
        check(answers["joint"] == answers["dictionary"] == labels, "complete finite panel")
        panels.append(dict(seed=seed, rows=len(rows), panel=sha(dump(rows).encode()), correct_wins_losses=comp))
    z = report["joint"]
    check(z["strict_history"] == 25 and z["finite"]["strict"] == z["finite"]["total"] == 12288,
          "both margins required")
    check(data["eligible"] == ["joint"], "joint admission")
    return dict(solutions=sha((HERE / "solutions.json").read_bytes()), exposed=report,
                panels=panels, independent_held_out_rows=0, native_checked=False, production_activation=False)


if __name__ == "__main__":
    print(dump(results()), end="")
