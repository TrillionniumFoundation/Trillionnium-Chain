"""Finite CPU microbenchmarks of declared-source closure, never chain TPS."""

from __future__ import annotations

import random
import statistics
import time
import traceback

from oracle import ancestry_oracle, linear_parent_oracle
from revocation_model import Manifest, ValidatedDAG, canonical_bytes, digest_bytes, indexed_affected


BENCHMARK_SEED = 2026121001
SIZES = (128, 512, 2048)
FAMILIES = ("chain", "sparse_dag")
QUERIES = ("root_source", "leaf_source", "absent_source")
REPEATS = 3


def build_case(family: str, size: int):
    rng = random.Random(BENCHMARK_SEED + size)
    sources = {
        name: digest_bytes("trnm.research.revocation.benchmark-dataset.v1",
                           f"{family}:{size}:{name}".encode())
        for name in QUERIES
    }
    manifests = []
    for i in range(size):
        if family == "chain":
            parents = [manifests[-1].manifest_id] if manifests else []
        elif family == "sparse_dag":
            parent_nodes = rng.sample(manifests, min(3, len(manifests)))
            parents = [parent.manifest_id for parent in parent_nodes]
        else:
            raise ValueError("unknown finite benchmark family")
        direct = []
        if i == 0:
            direct.append(sources["root_source"])
        if i == size - 1:
            direct.append(sources["leaf_source"])
        manifests.append(Manifest.create(f"benchmark:{family}:{size}:{i}".encode(), direct, parents))
    return manifests, sources


def _timed(operation):
    started = time.perf_counter_ns()
    value = operation()
    return value, time.perf_counter_ns() - started


def run_benchmarks():
    rows = []
    for family in FAMILIES:
        for size in SIZES:
            manifests, sources = build_case(family, size)
            graph, build_ns = _timed(lambda: ValidatedDAG.build(manifests))
            _, validate_index_ns = _timed(lambda: ValidatedDAG(manifests, graph.index))
            oracle_records = {mid: (m.source_digests, m.parent_ids)
                              for mid, m in graph.manifests.items()}
            for query in QUERIES:
                row = {
                    "family": family, "nodes": size, "query": query,
                    "seed": BENCHMARK_SEED + size, "graph_root": graph.graph_root,
                    "parent_edges": sum(len(m.parent_ids) for m in manifests),
                    "direct_source_memberships": sum(len(m.source_digests) for m in manifests),
                    "index_json_bytes": len(canonical_bytes(graph.index.to_record())),
                    "graph_build_ns": build_ns,
                    "complete_index_validation_ns": validate_index_ns,
                    "planned_trials": REPEATS, "attempted_trials": 0,
                    "matching_trials": 0, "indexed_ns": [], "oracle_ns": [], "linear_ns": [],
                    "status": "started", "error": None,
                }
                rows.append(row)
                try:
                    # One unmeasured consistency comparison; it is retained in
                    # the denominator and cannot be silently treated as setup.
                    warm_index = indexed_affected(graph, [sources[query]])
                    warm_oracle = ancestry_oracle(oracle_records, [sources[query]])
                    warm_linear = linear_parent_oracle(oracle_records, [sources[query]])
                    row["warmup_comparison_attempted"] = 1
                    row["warmup_comparison_matched"] = int(
                        warm_index.affected == warm_oracle.affected == warm_linear.affected)
                    if not row["warmup_comparison_matched"]:
                        raise AssertionError("warmup closure mismatch")
                    for _ in range(REPEATS):
                        row["attempted_trials"] += 1
                        actual, indexed_ns = _timed(lambda: indexed_affected(graph, [sources[query]]))
                        expected, oracle_ns = _timed(lambda: ancestry_oracle(oracle_records, [sources[query]]))
                        linear, linear_ns = _timed(lambda: linear_parent_oracle(oracle_records, [sources[query]]))
                        row["indexed_ns"].append(indexed_ns)
                        row["oracle_ns"].append(oracle_ns)
                        row["linear_ns"].append(linear_ns)
                        if not (actual.affected == expected.affected == linear.affected):
                            raise AssertionError("measured closure mismatch")
                        row["matching_trials"] += 1
                    row.update({
                        "affected_count": len(actual.affected),
                        "indexed_source_lookups": actual.source_lookups,
                        "indexed_seed_count": actual.seed_count,
                        "indexed_vertex_visits": actual.vertex_visits,
                        "indexed_child_edge_scans": actual.child_edge_scans,
                        "oracle_ancestor_vertex_reads": expected.ancestor_vertex_reads,
                        "oracle_parent_edge_reads": expected.parent_edge_reads,
                        "linear_parent_vertex_reads": linear.ancestor_vertex_reads,
                        "linear_parent_edge_reads": linear.parent_edge_reads,
                        "indexed_median_ns": statistics.median(row["indexed_ns"]),
                        "oracle_median_ns": statistics.median(row["oracle_ns"]),
                        "linear_median_ns": statistics.median(row["linear_ns"]),
                        "status": "matched",
                    })
                except Exception:
                    row["status"] = "failed"
                    row["error"] = traceback.format_exc()
    return {
        "scope": "in_memory_cpu_reference_microbenchmark_only",
        "not_chain_tps": True, "not_model_training_throughput": True,
        "seed": BENCHMARK_SEED, "sizes": list(SIZES), "families": list(FAMILIES),
        "queries": list(QUERIES), "planned_rows": len(FAMILIES) * len(SIZES) * len(QUERIES),
        "planned_measured_comparisons": len(FAMILIES) * len(SIZES) * len(QUERIES) * REPEATS,
        "planned_warmup_comparisons": len(FAMILIES) * len(SIZES) * len(QUERIES),
        "oracle_baselines_per_comparison": 2,
        "rows": rows,
        "all_rows_matched": all(row["status"] == "matched" for row in rows),
    }
