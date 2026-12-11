#!/usr/bin/env python3
"""Check the complete finite validation plan; grant no production authority."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODULES = (
    "revocation_model.py", "oracle.py", "test_revocation_model.py",
    "benchmark_model.py", "run_validation.py",
)


def require(value, message):
    if not value:
        raise ValueError(message)


def load(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError("nonfinite JSON value: " + value)

    raw = path.read_bytes()
    require(0 < len(raw) <= 4 * 1024 * 1024, "validation record size differs")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)


def check(path):
    report = load(path)
    capsule = load(ROOT / "capsule_manifest.json")
    require(report["schema"] == "trnm.research.revocation.validation.v1"
            and report["qualification_scope"] == "finite_reference_model_only",
            "finite validation namespace/scope differs")
    for name in ("production_authority", "persistent_anti_rollback_qualified",
                 "actual_model_loading_qualified", "final_use_authorized",
                 "global_source_truth_established", "quantum_security_certified"):
        require(report[name] is False, "unsupported qualification: " + name)
    require(set(report["source_files"]) == set(MODULES)
            and set(capsule["embedded_files"]) == set(MODULES), "source roster differs")
    for name in MODULES:
        raw = (ROOT / name).read_bytes()
        expected = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        require(report["source_files"][name] == capsule["embedded_files"][name] == expected,
                "execution/capsule/current module differ: " + name)
    raw = (ROOT / "cloud_task.py").read_bytes()
    require(len(raw) == capsule["bytes"]
            and hashlib.sha256(raw).hexdigest() == capsule["sha256"], "capsule bytes differ")
    tests = report["unit_tests"]
    require(tests["planned"] == tests["run"] == tests["passed"] == 39,
            "unit-test denominator differs")
    require(len(tests["success_ids"]) == len(set(tests["success_ids"])) == 39,
            "unit-test identities omitted or repeated")
    test_source = ast.parse((ROOT / "test_revocation_model.py").read_bytes())
    expected_ids = {
        "test_revocation_model." + cls.name + "." + method.name
        for cls in test_source.body if isinstance(cls, ast.ClassDef)
        for method in cls.body if isinstance(method, ast.FunctionDef)
        and method.name.startswith("test_")
    }
    require(len(expected_ids) == 39 and set(tests["success_ids"]) == expected_ids,
            "executed test roster differs from the frozen source")
    require(all(tests[key] == 0 for key in ("failed", "errors", "skipped",
                                         "expected_failures", "unexpected_successes")),
            "non-passing unit observation")
    random = report["random_dag_verification"]
    require(random["seed"] == 20261210
            and random["planned_graphs"] == random["graphs_constructed"] == len(random["graphs"]) == 128,
            "random DAG plan differs")
    require(random["node_range_configured"] == [8, 96]
            and random["max_parents_per_random_node"] == 4
            and random["source_pool_size"] == 12
            and random["max_direct_sources_per_random_node"] == 2,
            "random DAG dimensions differ")
    require([graph["graph_number"] for graph in random["graphs"]] == list(range(128)),
            "random graph identities omitted, repeated or reordered")
    for keys in (("planned_comparisons", "comparisons_attempted", "comparisons_matched"),
                 ("planned_linear_comparisons", "linear_comparisons_attempted", "linear_comparisons_matched"),
                 ("planned_monotonic_steps", "monotonic_steps_attempted", "monotonic_steps_matched")):
        require(all(random[key] == 1536 for key in keys), "incomplete random comparison")
        for key in keys[1:]:
            require(all(graph[key] == 12 for graph in random["graphs"])
                    and sum(graph[key] for graph in random["graphs"]) == random[key],
                    "per-graph comparison differs from the declared total")
    benchmark = report["benchmark"]
    require(report["benchmark_plan"] == {
        "families": ["chain", "sparse_dag"], "sizes": [128, 512, 2048],
        "queries": ["root_source", "leaf_source", "absent_source"],
        "repeats": 3, "planned_rows": 18, "oracle_baselines": 2,
    }, "finite benchmark plan differs")
    require(benchmark["scope"] == "in_memory_cpu_reference_microbenchmark_only"
            and benchmark["not_chain_tps"] is True
            and benchmark["not_model_training_throughput"] is True
            and benchmark["oracle_baselines_per_comparison"] == 2
            and benchmark["seed"] == 2026121001,
            "benchmark scope, oracle count or seed differs")
    for key in ("sizes", "families", "queries"):
        require(benchmark[key] == report["benchmark_plan"][key], "benchmark configuration differs")
    wanted = {(family, size, query) for family in ("chain", "sparse_dag")
              for size in (128, 512, 2048)
              for query in ("root_source", "leaf_source", "absent_source")}
    rows = benchmark["rows"]
    require(len(rows) == benchmark["planned_rows"] == 18
            and {(row["family"], row["nodes"], row["query"]) for row in rows} == wanted,
            "benchmark configuration roster differs")
    require(benchmark["planned_measured_comparisons"] == 54
            and benchmark["planned_warmup_comparisons"] == 18,
            "benchmark comparison plan differs")
    for row in rows:
        require(row["planned_trials"] == row["attempted_trials"] == row["matching_trials"] == 3
                and row["warmup_comparison_attempted"] == row["warmup_comparison_matched"] == 1,
                "benchmark comparison incomplete")
        require(row["status"] == "matched" and row["error"] is None,
                "benchmark has an unsuccessful observation")
        require(all(len(row[key]) == 3 for key in ("indexed_ns", "oracle_ns", "linear_ns")),
                "raw timing denominator differs")
    require(report["benchmark_error"] is None and benchmark["all_rows_matched"] is True
            and report["overall_model_checks_passed"] is True, "finite run failed")
    return {"result": "PASS_FINITE_REFERENCE_MODEL_ONLY", "unit_methods": 39,
            "random_dags": 128, "comparisons_per_oracle": 1536,
            "monotonicity_checks": 1536, "benchmark_configurations": 18,
            "production_authority": False, "final_use_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.record), sort_keys=True))


if __name__ == "__main__":
    main()
