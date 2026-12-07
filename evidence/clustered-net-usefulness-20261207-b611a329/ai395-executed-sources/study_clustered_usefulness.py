"""Exact correlated-trajectory counterexamples and real local ledger execution."""
from fractions import Fraction as F
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time

from dev_clustered_usefulness import Interval, LocalEvidenceLedger, Measurement, Terms, unpair


def pin(text):
    return hashlib.sha256(text.encode()).hexdigest()


def describe(q):
    return {"numerator": str(q.numerator), "denominator": str(q.denominator), "decimal": float(q)}


def exact_cluster_law(clusters, copies, alpha=F(1, 40), minimum_updates=20):
    """Each independent cluster has one fair sign repeated `copies` times.

    Integer path counts and rational wealth yield exact first-passage mass.
    Surviving states (n, positives) suffice for this fixed-bet finite law.
    """
    alive = {0: 1}
    absorbed = 0
    for n in range(1, clusters + 1):
        future = {}
        fresh = 0
        for positives, count in alive.items():
            prior = F(3, 2)**(copies * positives) * F(1, 2)**(copies * (n - 1 - positives))
            for positive in (0, 1):
                factor = F(3, 2) if positive else F(1, 2)
                hit = any((n - 1) * copies + j >= minimum_updates
                          and prior * factor**j >= 1 / alpha for j in range(1, copies + 1))
                if hit:
                    fresh += count
                else:
                    k = positives + positive
                    future[k] = future.get(k, 0) + count
        absorbed = 2 * absorbed + fresh
        alive = future
        assert absorbed + sum(alive.values()) == 2**n
    return F(absorbed, 2**clusters)


def enumerate_cluster_law(clusters, copies, alpha=F(1, 40), minimum_updates=20):
    hits = 0
    for path in range(1 << clusters):
        wealth = F(1)
        hit = False
        updates = 0
        for n in range(clusters):
            factor = F(3, 2) if (path >> n) & 1 else F(1, 2)
            for _ in range(copies):
                wealth *= factor
                updates += 1
                hit |= updates >= minimum_updates and wealth >= 1 / alpha
        hits += hit
    return F(hits, 2**clusters)


def cost_case(path, cost_lower, cost_upper):
    ledger = LocalEvidenceLedger.create(path)
    try:
        terms = Terms(pin("parent"), pin("candidate"), pin("fixed-independent-clusters"),
                      pin("quality-minus-complete-cost"), minimum_clusters=20, maximum_clusters=24)
        t = ledger.reserve(terms)
        for index in range(24):
            member, cluster = pin("member" + str(index)), pin("cluster" + str(index))
            ledger.commit_cluster(t, cluster, (member,))
            row = Measurement(member, Interval(F(1), F(1)), Interval(F(0), F(0)),
                              Interval(F(0), F(0)), Interval(F(cost_lower), F(cost_upper)))
            result = ledger.complete_cluster(t, cluster, (row,))
            if result["conditional_status"] != "open":
                break
        return result
    finally:
        ledger.close()


def execute(destination):
    destination.mkdir(parents=True, exist_ok=False)
    clock = time.perf_counter()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    files = [Path(__file__), Path(__file__).with_name("dev_clustered_usefulness.py"),
             Path(__file__).with_name("test_dev_clustered_usefulness.py")]
    intent = {"schema": "trnm-clustered-net-usefulness-exact-study-v1",
              "sources": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
              "clusters": 24, "copies_per_cluster": [1, 4, 8, 64],
              "alpha": describe(F(1, 40)), "minimum_updates": 20,
              "model_fits": 0, "model_forwards": 0, "actual_independent_users": 0}
    (destination / "INTENT.json").write_text(json.dumps(intent, indent=2) + "\n")
    laws = []
    for copies in intent["copies_per_cluster"]:
        probability = exact_cluster_law(24, copies)
        laws.append({"copies": copies, "false_crossing_probability": describe(probability),
                     "conditionally_valid": copies == 1})
        prefix = exact_cluster_law(8, copies, minimum_updates=1)
        brute = enumerate_cluster_law(8, copies, minimum_updates=1)
        assert prefix == brute
    assert F(int(laws[0]["false_crossing_probability"]["numerator"]),
             int(laws[0]["false_crossing_probability"]["denominator"])) <= F(1, 40)
    assert all(row["false_crossing_probability"]["decimal"] > 0.025 for row in laws[1:])
    costs = {"incorrect_omitted_cost": cost_case(destination / "omitted.sqlite3", 0, 0),
             "valid_complete_cost": cost_case(destination / "complete.sqlite3", 1, 1),
             "valid_enclosing_cost_interval": cost_case(destination / "interval.sqlite3", 0, 1)}
    assert costs["incorrect_omitted_cost"]["conditional_status"] == "crossed"
    for name in ("valid_complete_cost", "valid_enclosing_cost_interval"):
        assert costs[name]["conditional_status"] == "exhausted"
        assert unpair(costs[name]["exact_wealth"]) == 1
    end_usage = resource.getrusage(resource.RUSAGE_SELF)
    output = {"intent": intent, "cluster_correlation_counterexample": laws,
              "independent_enumeration_checks": 4, "paths_per_check": 256,
              "quality_one_minus_actual_extra_cost_one_is_null": costs,
              "wall_seconds": time.perf_counter() - clock,
              "process_cpu_seconds": (end_usage.ru_utime + end_usage.ru_stime
                                       - usage.ru_utime - usage.ru_stime),
              "physical_cost_provenance_verified": False,
              "sybil_identity_verified": False, "external_rollback_witness": False,
              "native_chain_connected": False, "public_reward_qualified": False}
    (destination / "RESULT.json").write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    execute(parser.parse_args().output)
