"""Check all interval statistics by following one consumer at a time."""
import json
from pathlib import Path
import sys

from cohort import BOUNDARIES, KINDS, LIMIT, N, REPS, SIZES, STEPS, row_digest, stream


def require(condition, context):
    if not condition:
        raise ValueError(context)


def count(mask, rows):
    reads = publishes = misses = 0
    for trace in rows:
        dirty = True
        for request, updated in trace:
            if updated & mask:
                publishes += 1
                dirty = True
            if request & mask:
                reads += 1
                if dirty:
                    misses += 1
                    dirty = False
    return [reads, publishes, misses]


def reference():
    groups = []
    for i in range(N):
        total = 0
        for j in range(i, N):
            if j > i and j in BOUNDARIES:
                break
            total += SIZES[j]
            if total > LIMIT:
                break
            groups.append([i, j+1])
    cohorts = []
    for kind in KINDS:
        for split in (0, 1):
            rows = [list(stream(kind, split, r)) for r in range(REPS)]
            values = [count(sum(1 << x for x in range(i, j)), rows) for i, j in groups]
            cohorts.append([kind, split, row_digest(rows), values])
    return {"schema": "single-record-interval-trace-v1", "spans": groups, "cohorts": cohorts}


def validate(expected, observed):
    require(len(expected["spans"]) == 258, "span roster")
    for key in ("schema", "spans", "cohorts"):
        require(json.dumps(observed[key], sort_keys=True) == json.dumps(expected[key], sort_keys=True),
                "unmatched " + key)
    return len(KINDS) * 2 * len(expected["spans"]) * REPS * STEPS


if __name__ == "__main__":
    base = reference()
    if len(sys.argv) == 1:
        print(json.dumps(base, sort_keys=True, separators=(",", ":")))
    else:
        print(validate(base, json.loads(Path(sys.argv[1]).read_bytes())))
