"""Exact finite counterfactuals for the twelve public window rows."""
from collections import Counter
from itertools import permutations

from plan import check, fixture, fit


def matrix(rows):
    return [[sum(x * y for x, y in zip(a["features"], b["features"])) for b in rows] for a in rows]


def simulate(gram, labels, sequence, count):
    scores = [[0, 0, 0] for _ in labels]
    corrections = 0
    for step in range(count):
        i = sequence[step % len(sequence)]
        j = max(range(3), key=scores[i].__getitem__)
        y = labels[i]
        if j != y:
            corrections += 1
            for values, increment in zip(scores, gram[i]):
                values[j] -= increment
                values[y] += increment
    right = [max(range(3), key=s.__getitem__) == y for s, y in zip(scores, labels)]
    return sum(right[:6]), sum(right[6:]), corrections


def dense(rows, seq):
    w, changes = fit([rows[i] for i in seq], 72)
    right = []
    for row in rows:
        scores = [sum(a * b for a, b in zip(line, row["features"])) for line in w]
        right.append(max(range(3), key=scores.__getitem__) == row["label"])
    return sum(right[:6]), sum(right[6:]), changes


def sweep():
    old, new = fixture.generate()[1]["windows"]
    rows = old["rows"] + new["rows"]
    gram = matrix(rows)
    labels = [row["label"] for row in rows]
    report = {}
    for name in ("new", "concatenate", "alternate"):
        results = []
        for k, p in enumerate(permutations(range(6))):
            q = tuple(i + 6 for i in p)
            seq = {"new": q, "concatenate": p + q, "alternate": sum(zip(p, q), ())}[name]
            obs = simulate(gram, labels, seq, 72)
            if k % 47 == 0 or k == 719:
                check(dense(rows, seq) == obs, "coordinate and score updates disagree")
            results.append(obs)
        scores = Counter((a, b) for a, b, _ in results)
        changes = [n for _, _, n in results]
        report[name] = dict(orders=len(results), corrections=[min(changes), max(changes)],
                            points=[[a, b, n] for (a, b), n in sorted(scores.items())],
                            positive=sum(n for (_, b), n in scores.items() if b > 2),
                            perfect_new=sum(n for (_, b), n in scores.items() if b == 6),
                            perfect_both=scores[6, 6], dense_checks=17)
    return report


def cap(n, rivals, parent):
    """Longest positive integer score path at fixed data and controls."""
    check(type(n) is int and 1 <= n <= 32, "row count")
    check(all(type(x) is int and 0 <= x <= n for x in (rivals, parent)), "score")
    return n - max(rivals, parent)


def exhaustive():
    checked = 0
    for n in range(1, 33):
        for rivals in range(n + 1):
            dp = [0] * (n + 1)
            for p in range(n, -1, -1):
                dp[p] = max([0] + [1 + dp[q] for q in range(n + 1)
                                   if 1000000 * max(0, q - max(p, rivals)) // n > 0])
                check(dp[p] == cap(n, rivals, p), "fixed-set bound")
                checked += 1
    return checked


if __name__ == "__main__":
    print(sweep(), exhaustive())
