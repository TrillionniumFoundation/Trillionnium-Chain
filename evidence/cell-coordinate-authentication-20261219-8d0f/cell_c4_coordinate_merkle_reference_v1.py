#!/usr/bin/env python3
"""Bounded local coordinate authentication; arbitrary vectors, no C4 codec."""
import sys
if sys.flags.optimize:
    raise SystemExit("optimized Python is forbidden")

import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import resource
import signal
import struct
import time

GS = (1, 2, 4096)
MS = (16, 8, 4, 2, 1, 16)
MAX_FILE = 2 * 1024 * 1024
SOURCE_ID = hashlib.sha256(b"arbitrary-coordinate-fixture-source-v1").digest()
PROFILE = b"n6-k4-l32-arbitrary-vectors-no-codec-sha256-v1"
SCOPE = {
    "arbitrary_coordinate_fixture_only": True,
    "legal_c4_codeword_verified": False,
    "model_or_codec_executed": False,
    "network_executed": False,
    "authorization_or_manifest_origin_verified": False,
    "physical_disk_io_measured": False,
    "wan_throughput_measured": False,
    "full_cell_repair_completed": False,
    "quantum_security_proved": False,
    "production_qualified": False,
}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def H(raw):
    return hashlib.sha256(raw).digest()


def U32(n):
    return struct.pack(">I", n)


def U64(n):
    return struct.pack(">Q", n)


def context(g, ordinal=7):
    # An acyclic pre-root fixture identity. No derived root or release ID enters.
    # SOURCE_ID is a fixed arbitrary label, not authenticated model provenance.
    need(g in GS and 0 <= ordinal < 2**64, "invalid fixture context")
    return (b"coordinate-auth.context.v1\x00" + U32(len(PROFILE)) + PROFILE
            + SOURCE_ID + U32(6) + U32(4) + U32(32) + U64(g)
            + U64(ordinal) + U64(128 * g) + U32(0))


def selected(target):
    need(type(target) is int and 0 <= target < 6, "invalid selector")
    return tuple(a for a in range(32)
                 if ((a >> target) & 1) == 0) if target < 5 else tuple(
                     a for a in range(32) if a.bit_count() % 2 == 0)


def position(node):
    need(1 <= node < 64, "invalid tree node")
    depth = node.bit_length() - 1
    width = 32 >> depth
    return (node - (1 << depth)) * width, width, 5 - depth


def leaf_hash(ctx, helper, coordinate, data):
    return H(b"coordinate-auth.leaf.v1\x00" + ctx + U32(helper)
             + U32(coordinate) + U64(len(data)) + data)


def parent_hash(ctx, helper, node, left, right):
    first, width, level = position(node)
    need(width > 1 and len(left) == len(right) == 32, "invalid internal node")
    return H(b"coordinate-auth.node.v1\x00" + ctx + U32(helper)
             + U32(level) + U32(first) + left + right)


def arbitrary_column(g, helper):
    # All vectors are independent fixture bytes; no finite-field arithmetic.
    return tuple(hashlib.shake_256(
        b"arbitrary-vector-v1\x00" + U64(g) + U32(helper) + U32(a)
    ).digest(g) for a in range(32))


def full_cache(ctx, helper, column):
    nodes = [b""] * 64
    for a, data in enumerate(column):
        nodes[32 + a] = leaf_hash(ctx, helper, a, data)
    for node in range(31, 0, -1):
        nodes[node] = parent_hash(ctx, helper, node, nodes[2 * node], nodes[2 * node + 1])
    need(all(len(v) == 32 for v in nodes[1:]), "63-digest cache shape")
    return tuple(nodes)  # empty slot zero is not included in metadata bytes


def bottom_up_frontier(chosen):
    layer = {32 + a for a in chosen}
    proof_nodes = set()
    while layer != {1}:
        for node in layer:
            if (node ^ 1) not in layer:
                proof_nodes.add(node ^ 1)
        layer = {node // 2 for node in layer}
    return tuple(sorted(proof_nodes, key=lambda n: position(n)[:2]))


class ReadGuard:
    """A semantic code-path counter; neither a sandbox nor physical I/O."""
    def __init__(self, column, chosen):
        self.column, self.allowed = column, frozenset(chosen)
        self.reads, self.bytes_read = [], 0

    def read(self, a):
        need(a in self.allowed and a not in self.reads, "unexpected raw coordinate read")
        data = self.column[a]
        self.reads.append(a)
        self.bytes_read += len(data)
        return data


def produce(cache, reader, chosen):
    positions = bottom_up_frontier(chosen)
    return ({a: reader.read(a) for a in chosen},
            tuple(cache[n] for n in positions), positions)


def verify(ctx, g, helper, target, payload, proof, trusted_root):
    chosen = selected(target)
    wanted = frozenset(chosen)
    if not (type(helper) is int and 0 <= helper < 6 and helper != target):
        return False, None
    if not isinstance(trusted_root, bytes) or len(trusted_root) != 32:
        return False, None
    if not isinstance(payload, dict) or set(payload) != wanted:
        return False, None
    if any(not isinstance(payload[a], bytes) or len(payload[a]) != g for a in chosen):
        return False, None
    if len(proof) != MS[target] or any(not isinstance(v, bytes) or len(v) != 32 for v in proof):
        return False, None
    cursor, leaves, internals = 0, 0, 0

    def visit(node, first, width):
        nonlocal cursor, leaves, internals
        if not any(first <= a < first + width for a in wanted):
            value = proof[cursor]
            cursor += 1
            return value
        if width == 1:
            leaves += 1
            return leaf_hash(ctx, helper, first, payload[first])
        left = visit(2 * node, first, width // 2)
        right = visit(2 * node + 1, first + width // 2, width // 2)
        internals += 1
        return parent_hash(ctx, helper, node, left, right)

    root = visit(1, 0, 32)
    need(cursor == len(proof), "unconsumed proof")
    return hmac.compare_digest(root, trusted_root), {
        "selected_leaf_hash_calls": leaves,
        "internal_hash_calls": internals,
        "proof_hashes_consumed": cursor,
    }


def cap(kind, ceiling):
    soft, hard = resource.getrlimit(kind)
    hard = ceiling if hard == resource.RLIM_INFINITY else min(hard, ceiling)
    soft = hard if soft == resource.RLIM_INFINITY else min(soft, hard)
    resource.setrlimit(kind, (soft, hard))
    actual = resource.getrlimit(kind)
    need(actual[0] <= ceiling and actual[1] <= ceiling, "resource guard missing")
    return list(actual)


def timeout(signum, frame):
    os.write(2, b"FAIL: original 20-second wall limit exhausted\n")
    os._exit(124)


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    need(len(raw) <= MAX_FILE, "per-file limit exceeded")
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return {"bytes": len(raw), "sha256": H(raw).hex()}


def cases():
    rows, groups = [], []
    valid = changed_leaf = changed_context = 0
    for g in GS:
        ctx = context(g)
        columns = tuple(arbitrary_column(g, j) for j in range(6))
        caches = tuple(full_cache(ctx, j, columns[j]) for j in range(6))
        cache_bytes = b"".join(v for cache in caches for v in cache[1:])
        need(len(cache_bytes) == 6 * 63 * 32 == 12096, "cache accounting")
        groups.append({
            "g": g, "context_sha256": H(ctx).hex(), "group_ordinal": 7,
            "roots": [c[1].hex() for c in caches],
            "arbitrary_column_bytes": 32 * g,
            "all_six_arbitrary_column_bytes": 192 * g,
            "all_tree_digest_bytes_excluding_container_overhead": len(cache_bytes),
            "tree_digest_bytes_sha256": H(cache_bytes).hex(),
            "cache_build_leaf_hash_calls": 192,
            "cache_build_internal_hash_calls": 186,
            "cache_build_raw_data_bytes": 192 * g,
        })
        for target in range(6):
            chosen = selected(target)
            need(len(chosen) == len(set(chosen)) == 16, "selector cardinality")
            data_total = proof_total = 0
            for helper in range(6):
                if helper == target:
                    continue
                reader = ReadGuard(columns[helper], chosen)
                payload, proof, nodes = produce(caches[helper], reader, chosen)
                need(reader.reads == list(chosen) and reader.bytes_read == 16 * g,
                     "selected-read boundary")
                need(len(nodes) == MS[target], "frontier size mismatch")
                ok, counts = verify(ctx, g, helper, target, payload, proof, caches[helper][1])
                need(ok, "valid proof rejected")
                need(counts["selected_leaf_hash_calls"] == 16
                     and counts["internal_hash_calls"] == 15 + len(proof),
                     "verification hash count")
                valid += 1
                changed = dict(payload)
                old = payload[chosen[0]]
                changed[chosen[0]] = bytes((old[0] ^ 1,)) + old[1:]
                ok_leaf, _ = verify(ctx, g, helper, target, changed, proof, caches[helper][1])
                need(not ok_leaf, "changed leaf accepted")
                changed_leaf += 1
                ok_ctx, _ = verify(context(g, 8), g, helper, target, payload, proof, caches[helper][1])
                need(not ok_ctx, "changed pre-root context accepted")
                changed_context += 1
                data = b"".join(payload[a] for a in chosen)
                proof_wire = b"".join(proof)
                data_total += len(data)
                proof_total += len(proof_wire)
                rows.append({
                    "g": g, "target": target, "helper": helper,
                    "selected_coordinates": list(chosen), "frontier_heap_nodes": list(nodes),
                    "trusted_fixture_root": caches[helper][1].hex(),
                    "payload_bytes": len(data), "payload_sha256": H(data).hex(),
                    "proof_bytes": len(proof_wire), "proof_sha256": H(proof_wire).hex(),
                    "semantic_raw_reads": len(reader.reads), "semantic_raw_bytes": reader.bytes_read,
                    "valid_root_reconstructed": True,
                    "changed_leaf_rejected": True, "changed_context_rejected": True,
                    "verification_counts": counts,
                })
            need(data_total == 80 * g and proof_total == 160 * MS[target],
                 "five-helper byte accounting")
    need(valid == changed_leaf == changed_context == 90, "incomplete finite roster")
    return {
        "groups": groups, "cases": rows, "valid_proofs": valid,
        "changed_leaf_rejections": changed_leaf, "changed_context_rejections": changed_context,
        "five_helper_proof_bytes": [160 * m for m in MS],
        "minimum_integer_g_when_extra_bytes_zero": [(160 * m) // 48 + 1 for m in MS],
        "all_six_column_complete_cache_bytes": 12096,
        "g4096_worst_selector_wire_arithmetic": {
            "baseline_payload_bytes": 524288, "selected_payload_bytes": 327680,
            "proof_bytes": 2560, "selected_payload_plus_proof_bytes": 330240,
            "saving_numerator": 194048, "saving_denominator": 524288,
            "extra_manifest_authorization_framing_bytes_measured": False,
        },
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--expected-source-sha256", required=True)
    args = p.parse_args()
    need(sys.platform.startswith("linux"), "Linux accounting required")
    limits = {
        "cpu_seconds": cap(resource.RLIMIT_CPU, 10),
        "address_space_bytes": cap(resource.RLIMIT_AS, 128 * 1024 * 1024),
        "per_file_bytes": cap(resource.RLIMIT_FSIZE, MAX_FILE),
        "wall_seconds": 20,
    }
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, 20)
    start = time.monotonic_ns()
    original = Path(__file__).read_bytes()
    source_sha = H(original).hex()
    need(source_sha == args.expected_source_sha256 and len(original) <= MAX_FILE, "source binding")
    args.output.mkdir(parents=True, exist_ok=False)
    write_json(args.output / "execution-intent.json", {
        "schema": "coordinate-merkle-finite-intent-v1", "source_sha256": source_sha,
        "source_bytes": len(original), "python_version": sys.version,
        "python_optimize": sys.flags.optimize, "limits": limits, "g": list(GS),
        "valid_cases_expected": 90, "changed_leaf_cases_expected": 90,
        "changed_context_cases_expected": 90, "scope": SCOPE,
    })
    with (args.output / "executed-source.py").open("xb") as f:
        f.write(original)
    try:
        result = cases()
        need(Path(__file__).read_bytes() == original, "source changed")
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result.update({
            "schema": "coordinate-merkle-finite-result-v1",
            "state": "PASS_FINITE_COORDINATE_AUTHENTICATION_ONLY",
            "source_sha256": source_sha, "source_unchanged": True,
            "scope": SCOPE, "limits": limits,
            "wall_ns_before_result_serialization": time.monotonic_ns() - start,
            "process_user_seconds": usage.ru_utime, "process_system_seconds": usage.ru_stime,
            "process_peak_rss_bytes": usage.ru_maxrss * 1024,
            "timing_scope": "whole reference work before result serialization; no protocol throughput",
        })
        identity = write_json(args.output / "result.json", result)
        print(json.dumps({
            "state": result["state"], "result": identity, "source_sha256": source_sha,
            "valid_proofs": result["valid_proofs"], "changed_leaf_rejections": result["changed_leaf_rejections"],
            "changed_context_rejections": result["changed_context_rejections"], "production_qualified": False,
        }, sort_keys=True), flush=True)
    except BaseException as e:
        write_json(args.output / "failure.json", {
            "state": "FAILED", "type": type(e).__name__, "message": str(e),
            "source_sha256": source_sha, "scope": SCOPE, "limits": limits,
            "wall_ns": time.monotonic_ns() - start,
        })
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == "__main__":
    main()
