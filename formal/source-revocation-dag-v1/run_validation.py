"""Run finite model verification and preserve denominators, source and failures."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import time
import traceback
import unittest

from benchmark_model import FAMILIES, QUERIES, REPEATS, SIZES, run_benchmarks
import test_revocation_model as reference_tests


SOURCE_FILES = (
    "revocation_model.py", "oracle.py", "test_revocation_model.py",
    "benchmark_model.py", "run_validation.py",
)


class RecordedResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.success_ids = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.success_ids.append(test.id())


def run(output_directory: str | Path) -> dict:
    output = Path(output_directory)
    output.mkdir(parents=True, exist_ok=False)
    source_root = Path(__file__).resolve().parent
    reference_tests.RANDOM_PROGRESS.clear()
    source_records = {}
    for name in SOURCE_FILES:
        raw = (source_root / name).read_bytes()
        source_records[name] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    started_at = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromModule(reference_tests)
    planned_test_count = suite.countTestCases()
    result = unittest.TextTestRunner(
        stream=stream, verbosity=2, resultclass=RecordedResult,
    ).run(suite)
    (output / "test_output.txt").write_text(stream.getvalue(), encoding="utf-8")
    benchmark_error = None
    try:
        benchmark = run_benchmarks()
    except Exception:
        benchmark = None
        benchmark_error = traceback.format_exc()
    random_progress = reference_tests.RANDOM_PROGRESS
    report = {
        "schema": "trnm.research.revocation.validation.v1",
        "qualification_scope": "finite_reference_model_only",
        "production_authority": False,
        "persistent_anti_rollback_qualified": False,
        "actual_model_loading_qualified": False,
        "final_use_authorized": False,
        "global_source_truth_established": False,
        "quantum_security_certified": False,
        "started_at_utc": started_at,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": time.perf_counter() - start,
        "environment": {
            "python": platform.python_version(), "platform": platform.platform(),
            "cpu_count_visible": os.cpu_count(), "device_used": "host CPU",
            "provider_identity": "not_asserted_by_this_script",
        },
        "source_files": source_records,
        "unit_tests": {
            "planned": planned_test_count, "run": result.testsRun,
            "passed": len(result.success_ids), "failed": len(result.failures),
            "errors": len(result.errors), "skipped": len(result.skipped),
            "expected_failures": len(result.expectedFailures),
            "unexpected_successes": len(result.unexpectedSuccesses),
            "success_ids": result.success_ids,
            "failures": [{"id": test.id(), "traceback": text} for test, text in result.failures],
            "error_records": [{"id": test.id(), "traceback": text} for test, text in result.errors],
        },
        "random_dag_verification": {
            "seed": reference_tests.RANDOM_SEED,
            "planned_graphs": reference_tests.RANDOM_DAGS,
            "graphs_constructed": len(random_progress),
            "planned_comparisons": reference_tests.RANDOM_DAGS * reference_tests.RANDOM_SETS_PER_DAG,
            "comparisons_attempted": sum(x["comparisons_attempted"] for x in random_progress),
            "comparisons_matched": sum(x["comparisons_matched"] for x in random_progress),
            "planned_linear_comparisons": reference_tests.RANDOM_DAGS * reference_tests.RANDOM_SETS_PER_DAG,
            "linear_comparisons_attempted": sum(x["linear_comparisons_attempted"] for x in random_progress),
            "linear_comparisons_matched": sum(x["linear_comparisons_matched"] for x in random_progress),
            "planned_monotonic_steps": reference_tests.RANDOM_DAGS * 12,
            "monotonic_steps_attempted": sum(x["monotonic_steps_attempted"] for x in random_progress),
            "monotonic_steps_matched": sum(x["monotonic_steps_matched"] for x in random_progress),
            "node_range_configured": [8, 96], "max_parents_per_random_node": 4,
            "source_pool_size": 12, "max_direct_sources_per_random_node": 2,
            "graphs": random_progress,
        },
        "benchmark_plan": {
            "families": list(FAMILIES), "sizes": list(SIZES), "queries": list(QUERIES),
            "repeats": REPEATS, "planned_rows": len(FAMILIES) * len(SIZES) * len(QUERIES),
            "oracle_baselines": 2,
        },
        "benchmark": benchmark, "benchmark_error": benchmark_error,
        "overall_model_checks_passed": bool(
            result.wasSuccessful() and not result.skipped and not result.expectedFailures
            and result.testsRun == planned_test_count
            and len(random_progress) == reference_tests.RANDOM_DAGS
            and sum(x["comparisons_matched"] for x in random_progress)
                == reference_tests.RANDOM_DAGS * reference_tests.RANDOM_SETS_PER_DAG
            and sum(x["linear_comparisons_matched"] for x in random_progress)
                == reference_tests.RANDOM_DAGS * reference_tests.RANDOM_SETS_PER_DAG
            and benchmark is not None and benchmark["all_rows_matched"]
            and len(benchmark["rows"]) == benchmark["planned_rows"]
        ),
    }
    (output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    columns = [
        "family", "nodes", "query", "status", "graph_root", "parent_edges",
        "direct_source_memberships", "affected_count", "index_json_bytes",
        "graph_build_ns", "complete_index_validation_ns", "indexed_median_ns",
        "oracle_median_ns", "linear_median_ns", "indexed_vertex_visits", "indexed_child_edge_scans",
        "oracle_ancestor_vertex_reads", "oracle_parent_edge_reads", "attempted_trials",
        "linear_parent_vertex_reads", "linear_parent_edge_reads",
        "matching_trials", "planned_trials", "seed", "error",
    ]
    with (output / "benchmark.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        if benchmark is not None:
            writer.writerows(benchmark["rows"])
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    report = run(args.output)
    print(json.dumps({
        "scope": report["qualification_scope"],
        "passed": report["overall_model_checks_passed"],
        "tests_run": report["unit_tests"]["run"],
        "random_comparisons": report["random_dag_verification"]["comparisons_attempted"],
        "benchmark_rows": len(report["benchmark"]["rows"]) if report["benchmark"] else 0,
        "duration_seconds": report["duration_seconds"],
    }))
    return 0 if report["overall_model_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
