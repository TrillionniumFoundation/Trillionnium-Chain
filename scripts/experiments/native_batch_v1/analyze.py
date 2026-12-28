"""Descriptive paired width and atomic-local-group observations."""
from collections import Counter
import json
from pathlib import Path
import statistics
import sys

HERE = Path(__file__).resolve().parent
WIDTHS = (1, 4, 8, 16, 32, 64)
PAIRS = tuple((w, g) for w in WIDTHS[2:] for g in (1, min(w, 16)))
N = 256
PROOF = 49188


def require(condition, why):
    if not condition:
        raise ValueError(why)


def read(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def audit(rows, grouped):
    columns = PAIRS if grouped else tuple((w, 1) for w in WIDTHS)
    order = (0, 1, 7, 2, 6, 3, 5, 4) if grouped else (0, 1, 5, 2, 4, 3)
    size = len(columns)
    require(len(rows) == size**2, "rotation size")
    data = {k: [] for k in columns}
    previous = Counter()
    tips = {}
    for i, row in enumerate(rows):
        r, s = divmod(i, size)
        w, g = columns[(r + order[s]) % size]
        require((r, s, w, g) == (row["round"], row["slot"], row["width"], row.get("group", 1)),
                "unbalanced order")
        require(("group" in row) == grouped and row["count"] == N, "workload")
        require(row["bytes"] == (320 + PROOF) * (N // w) + N * 201, "wire")
        require(row["peak_raw"] == w * 199 and row["proof"] == (N // w) * PROOF, "size")
        times = row["stage_ns"]
        require(len(times) == N // w, "incomplete stages")
        require(all(type(t) is int and t > 0 for t in
                    times + [row["elapsed_ns"], row["submit_ns"], row["reopen_and_check_ns"]]), "clock")
        require(sum(times) + row["submit_ns"] <= row["elapsed_ns"], "timing overlap")
        require(len(bytes.fromhex(row["tip"])) == len(bytes.fromhex(row["stream"])) == 32, "digests")
        require(row["stream"] == rows[0]["stream"], "signed stream")
        require(tips.setdefault(w, row["tip"]) == row["tip"], "tip changed")
        if s:
            previous[columns[(r + order[s-1]) % size], (w, g)] += 1
        data[w, g].append(row)
    require(len(previous) == size * (size-1) and set(previous.values()) == {1}, "predecessors")
    require(len(set(tips.values())) == len(tips), "tip width")
    return data


def describe(values):
    mid = statistics.median
    elapsed = [r["elapsed_ns"] for r in values]
    return dict(ms=mid(elapsed)/1e6, submit_ms=mid(r["submit_ns"] for r in values)/1e6,
                stage_ms=mid(sum(r["stage_ns"]) for r in values)/1e6,
                reopen_check_ms=mid(r["reopen_and_check_ns"] for r in values)/1e6,
                elapsed_range_ms=[min(elapsed)/1e6, max(elapsed)/1e6],
                bytes=values[0]["bytes"], rate_at_median_ns=N*1e9/mid(elapsed))


def comparisons(data):
    out = {}
    for w in WIDTHS[2:]:
        a = data[w, 1]
        b = data[w, min(w, 16)]
        ratios = [x["elapsed_ns"]/y["elapsed_ns"] for x, y in zip(a, b, strict=True)]
        out[w] = dict(paired_speedup_median=statistics.median(ratios),
                      paired_range=[min(ratios), max(ratios)], faster=sum(t > 1 for t in ratios))
    return out


def report(a, b):
    x, y = audit(a, False), audit(b, True)
    for w in WIDTHS[2:]:
        for key in ("stream", "tip", "bytes", "proof"):
            require(x[w, 1][0][key] == y[w, 1][0][key], "unmatched cohorts")
    def table(data):
        return {f"{w}/{g}": describe(v) for (w, g), v in data.items()}
    return dict(widths=table(x), groups=table(y), paired=comparisons(y))


if __name__ == "__main__":
    paths = [Path(s) for s in sys.argv[1:]] or [HERE/"widths.jsonl", HERE/"groups.jsonl"]
    require(len(paths) == 2, "two cohorts")
    print(json.dumps(report(*map(read, paths)), indent=2))
