#!/usr/bin/env python3
"""Rehash retained raw archives and recompute the tiny record-only contrast."""
import argparse
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import re
import statistics
import tarfile

if not __debug__:
    raise RuntimeError("audit requires normal Python; optimized mode is unsupported")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_archives(root, manifest):
    result = {}
    for archive in manifest["archives"]:
        name = archive["path"]
        need(Path(name).name == name, "archive path must be a basename")
        raw = (root / name).read_bytes()
        need(len(raw) == archive["bytes"] and sha(raw) == archive["sha256"], "archive digest: " + name)
        expected = {r["path"]: r for r in archive["members"]}
        need(len(expected) == len(archive["members"]), "duplicate member declaration")
        seen = set()
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
            for member in tar:
                need(member.isfile() and Path(member.name).name == member.name, "nonregular/nested raw archive member")
                need(member.name in expected and member.name not in seen, "unreviewed or duplicate member")
                row = expected[member.name]
                need(member.size == row["bytes"] and member.size <= 2 * 1024 * 1024, "member byte bound")
                stream = tar.extractfile(member)
                need(stream is not None, "missing regular member")
                data = stream.read(member.size + 1)
                need(len(data) == row["bytes"] and sha(data) == row["sha256"], "member digest: " + member.name)
                seen.add(member.name)
                need(member.name not in result, "cross-epoch member name collision")
                result[member.name] = data
        need(seen == set(expected), "missing archive member")
    return result


def ratio(value):
    return {"numerator": value.numerator, "denominator": value.denominator,
            "decimal_ns": float(value)}


def recording_contrast(raw):
    record = json.loads(raw)
    need(record["schema"] == "pon-local-admission-attribution-recording-cost-v1"
         and record["observation_has_consensus_authority"] is False
         and record["original_fixed_window_cost_gate"] is False, "recording cost scope")
    samples = record["samples"]
    need(len(samples) == 16, "recording sample count")
    differences, walls, rows = [], [], []
    for block in range(4):
        group = samples[block * 4:block * 4 + 4]
        need([r["recorded"] for r in group] ==
             ([False, True, True, False] if block % 2 == 0 else [True, False, False, True]),
             "original block order")
        for sample in group:
            need(type(sample["block"]) is int and sample["block"] == block, "block identity")
            need(type(sample["iterations"]) is int and sample["iterations"] == 1024, "iteration identity")
            need(type(sample["recorded"]) is bool, "arm type")
            for name in ("thread_cpu_ns", "wall_ns"):
                need(type(sample[name]) is int and 0 <= sample[name] < 1 << 64, "nonnegative clock")
        def contrast(clock):
            treatment = sum(r[clock] for r in group if r["recorded"])
            control = sum(r[clock] for r in group if not r["recorded"])
            return Fraction(treatment - control, 2 * 1024)
        cpu, wall = contrast("thread_cpu_ns"), contrast("wall_ns")
        differences.append(cpu)
        walls.append(wall)
        rows.append({"block": block, "incremental_calling_thread_cpu_ns": ratio(cpu),
                     "incremental_wall_ns": ratio(wall)})
    return {"raw_sha256": sha(raw), "blocks": rows,
            "median_incremental_calling_thread_cpu_ns": ratio(statistics.median(differences)),
            "mean_incremental_calling_thread_cpu_ns": ratio(statistics.mean(differences)),
            "median_incremental_wall_ns": ratio(statistics.median(walls)),
            "scope": record["scope"],
            "original_fixed_window_cost_gate_executed": False,
            "complete_observer_or_service_cost_bound_claimed": False,
            "clock_note": "CPU and wall endpoints are separately sampled; differences are observed double-arm costs, not a CPU<=wall proof or a performance advantage."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path,
                        default=Path(__file__).with_name("RAW_ARCHIVE_MANIFEST.json"))
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_bytes())
    need(manifest["schema"] == "chain-admission-retained-raw-archives-v1", "archive manifest schema")
    files = load_archives(args.manifest.parent, manifest)
    expected = {"AFTER_HISTORY_v3.stdout": (82, 0, 1),
                "AFTER_SCALAR_CPU_v1.stdout": (72, 0, 0),
                "BEFORE_TEST_v4.stdout": (0, 1, 0)}
    observed = {}
    for name, counts in expected.items():
        text = files[name].decode("utf-8")
        hits = re.findall(r"test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;", text)
        need(len(hits) == 1 and tuple(map(int, hits[0])) == counts, "native result: " + name)
        observed[name] = dict(zip(("passed", "failed", "ignored"), counts))
    for name, code in (("AFTER_HISTORY_v3.json", 0), ("AFTER_SCALAR_CPU_v1.json", 0),
                       ("CLIPPY_v2.json", 0), ("BEFORE_TEST_v4.json", 101)):
        need(json.loads(files[name])["exit_code"] == code, "command exit: " + name)
    candidate = json.loads(files["CANDIDATE_SOURCE_v4.json"])
    need(candidate["before_commit"] == "d774428c05efc56d4a7e9e22b432e1a02077e60d"
         and candidate["cargo_lock_sha256"] ==
         "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e",
         "paired native source/dependency epoch")
    need(sha(files["CANDIDATE_SOURCE_v4.patch"]) == candidate["patch_sha256"],
         "candidate patch digest")
    result = {"schema": "chain-admission-retained-raw-audit-v1",
              "archives_rehashed": len(manifest["archives"]), "members_rehashed": len(files),
              "native_results": observed,
              "recording_only_contrast": recording_contrast(files["AFTER_HISTORY_v3_RECORDING_COST.json"]),
              "paired_native_5_0_results_transferred_to_5_1": False,
              "original_cost_gate_executed": False,
              "source_execution_authenticated_by_this_parser": False,
              "qualification_granted": False}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
