"""Minimize modeled application traffic for static contiguous one-chunk manifests."""
import json
from pathlib import Path
import sys

from cohort import KINDS, N, REPS, SIZES, STEPS, spans
from reference import require

HERE = Path(__file__).resolve().parent
DIRECTORIES = (0, 1, 2, 4)
# Successful one-record directory and TCM1 byte accounting from discovery_cost_v1.
LOOKUP = 319 + 6938
PUBLISH = 7228 + 3369
DATA_FRAMING = 2 * 37 + 284


def measure(interval, frequencies, d):
    lo, hi = interval
    reads, publications, misses = frequencies
    require(all(type(x) is int and 0 <= x <= STEPS * REPS for x in frequencies)
            and misses <= min(reads, publications), "frequency")
    # The worker pays each query. Across participants also charge one provider
    # for announcing every new group version to the whole directory roster.
    return (reads * d * LOOKUP, publications * d * PUBLISH, misses * DATA_FRAMING,
            misses * sum(SIZES[lo:hi]))


def dp(cost, length=N):
    """Ties prefer fewer manifests and then the earliest sequence of ends."""
    best = [(0, 0, ())]
    for hi in range(1, length + 1):
        options = [(best[lo][0] + cost[lo, hi], best[lo][1] + 1, best[lo][2] + (hi,))
                   for lo in range(hi) if (lo, hi) in cost]
        require(options, "no feasible prefix")
        best.append(min(options))
    return best[-1]


def total(layout, costs):
    edges = list(zip((0,) + layout[:-1], layout, strict=True))
    require(layout[-1] == N and all(edge in costs for edge in edges), "partition")
    return [sum(costs[e][i] for e in edges) for i in range(4)]


def tables(values, d):
    return {edge: measure(edge, stats, d)
            for edge, stats in zip(spans(), values, strict=True)}


def optimum(costs):
    return dp({edge: sum(x) for edge, x in costs.items()})[2]


def solve(data):
    require(data["schema"] == "single-record-interval-trace-v1"
            and data["spans"] == [list(x) for x in spans()], "intervals")
    rows = data["cohorts"]
    groups = [(k, s) for k in KINDS for s in (0, 1)]
    require([(k, s) for k, s, _, _ in rows] == groups, "cohort")
    result = []
    for d in DIRECTORIES:
        counts = {(k, s): tables(values, d) for k, s, digest, values in rows}
        for kind in KINDS:
            train, held = (counts[kind, i] for i in (0, 1))
            options = {
                "separate": tuple(range(1, N + 1)),
                "module": tuple(range(3, N + 1, 3)),
                "paired": tuple(range(6, N + 1, 6)),
                "train": optimum(train),
                "oracle": optimum(held),
            }
            detail = {name: {"ends": list(ends), "fit": total(ends, train),
                             "test": total(ends, held)} for name, ends in options.items()}
            for field, chosen in (("fit", "train"), ("test", "oracle")):
                require(sum(detail[chosen][field]) == min(sum(x[field]) for x in detail.values()),
                        "optimality")
            result.append({"directories": d, "scenario": kind, "layouts": detail})
    return result


def printable(results):
    names = ("separate", "module", "paired", "train", "oracle")
    print("d scenario groups", *names, "change_vs_best_fixed_percent oracle_gap_percent")
    for row in results:
        costs = [sum(row["layouts"][k]["test"]) for k in names]
        print(row["directories"], row["scenario"], len(row["layouts"]["train"]["ends"]),
              *costs, round(100 * (costs[3]/min(costs[:3])-1), 3),
              round(100 * (costs[3]/costs[4]-1), 3))


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "counts.json"
    printable(solve(json.loads(src.read_bytes())))
