#!/usr/bin/env python3
"""Recompute the fixed retained Context component archive; no native gate is run."""
import argparse
import hashlib
import io
import json
import pathlib
import re
import tarfile
from fractions import Fraction
from statistics import median

if not __debug__:
    raise RuntimeError("optimized mode is unsupported")

def need(condition, message):
    if not condition:
        raise RuntimeError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--archive", type=pathlib.Path,
                    default=pathlib.Path(__file__).with_name("context_query_prepare_raw_v1.tar.gz"))
args = parser.parse_args()
archive_raw = args.archive.read_bytes()
need(len(archive_raw) == 365582 and digest(archive_raw) ==
     "781f1efec7797411a192fcb7daa59958323e8af9d1733f2a4c486094e20799dd",
     "original archive identity")
files = {}
with tarfile.open(fileobj=io.BytesIO(archive_raw), mode="r:gz") as archive:
    for item in archive:
        path = pathlib.PurePosixPath(item.name)
        need(item.isfile() and not path.is_absolute() and ".." not in path.parts
             and item.name not in files and 0 <= item.size <= 2 * 1024 * 1024,
             "regular bounded unique archive member")
        data = archive.extractfile(item).read(item.size + 1)
        need(len(data) == item.size, "member byte count")
        files[item.name] = data
need(len(files) == 35 and sum(map(len, files.values())) == 2445567,
     "entire original member roster")
need(digest(files["FILES.json"]) ==
     "4f737f23e6c13be1c930a0e617f10405c72d196f995194a070b6610900908c55",
     "original independent member declaration")
declaration = json.loads(files["FILES.json"])
pins = {row["path"]: row for row in declaration["files"]}
need(len(pins) == len(declaration["files"]) == 34
     and set(pins) == set(files) - {"FILES.json"}, "declared original roster")
for name, row in pins.items():
    need(len(files[name]) == row["bytes"] and digest(files[name]) == row["sha256"],
         "member identity: " + name)

def read(name):
    return files[name]

def positive_integer(value, name):
    need(type(value) is int and value > 0, name)

source_raw = read("SOURCE_MANIFEST.json")
native_raw = read("NATIVE.json")
summary_raw = read("SUMMARY.json")
elf_raw = read("ELF_IDENTITY.json")
raw = read("RAW_OBSERVATIONS.json")
source = json.loads(source_raw)
native = json.loads(native_raw)
summary = json.loads(summary_raw)
elf = json.loads(elf_raw)
observed = json.loads(raw)
need(digest(source_raw) == "ae5f9660e08ea0b5132af9c70d08fd24a2bbed057b81fa5aea4b02595c67f009", "original source manifest")
need(digest(native_raw) == "15da72524d9093dd87cf9b6cd61a8c7983925527c10acb709ecb59b5933363f0", "original native receipt")
need(digest(summary_raw) == "d6ecd5188a82df482105ccc1487c0dcc8f9931772acf633d3a057f76918522de", "original summary")
need(digest(raw) == summary["raw_sha256"] and digest(elf_raw) == summary["elf_identity_sha256"], "raw/ELF record binding")
need(digest(read("NATIVE.stdout")) == native["stdout_sha256"] and digest(read("NATIVE.stderr")) == native["stderr_sha256"], "original output binding")
need(native["exit_code"] == 0 and native["timed_out"] is False and native["source_before_after_equal"] is True, "actual native outcome")
need(native["source_manifest_sha256"] == digest(source_raw), "native source binding")
need(0 < native["native_wall_ns"] < 600_000_000_000, "original native time bound")
need(source["old_lock_sha256"] == "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e", "old 5.0 dependency identity")
need(source["old_5_0_epoch_not_transferred_to_5_1"] is True and source["frozen_40_modified"] is False, "epoch/scope")
need(source["source_files"] == 1841 and source["other_1839_file_bytes_unchanged"] is True and len(source["changed_files"]) == 2, "source roster")
need(native["original_pressure_gate_executed"] is False and native["whole_service_advantage_claimed"] is False, "native qualification boundary")
need(summary["native_original_controls_passed"] == 5 and summary["additional_native_controls_passed"] == 2 and summary["production_patch_published"] is False and summary["performance_qualification_granted"] is False, "summary qualification boundary")
stdout = read("NATIVE.stdout").decode()
need(re.search(r"test result: ok\. 7 passed; 0 failed; 0 ignored;", stdout) is not None, "seven actual tests")
lines = [line.split("HEPTA_HEADER_QUERY_PREPARE_V1 ", 1)[1] for line in stdout.splitlines() if "HEPTA_HEADER_QUERY_PREPARE_V1 " in line]
need(len(lines) == 1 and json.loads(lines[0]) == observed, "actual native observation serialization")
need(observed["original_fixed_window_cost_gate_executed"] is False and observed["whole_service_performance_advantage_claimed"] is False, "raw qualification boundary")
need(observed["clock_sample_order"] == "calling-thread CPU before wall start; wall end before calling-thread CPU end; no CPU<=wall claim", "actual sample order")
need(len(observed["groups"]) == 4 and len(summary["groups"]) == 4, "four independent state/capacity cells")
groups = set()
calls = 0
cpu_greater_wall = 0
recomputed = []
for group, retained in zip(observed["groups"], summary["groups"]):
    need(type(group["authenticated_state"]) is bool and type(group["statement_cache_capacity"]) is int, "group type")
    key = (group["authenticated_state"], group["statement_cache_capacity"])
    need(key not in groups and key[1] in (0, 16), "unique capacity/state cell")
    groups.add(key)
    need(group["prior_real_blocks"] == 3 and group["blocks"] == 4 and group["new_packet_context_result"] == "none", "actual fixture")
    rows = group["samples"]
    need(len(rows) == 16, "fixed sixteen samples per cell")
    thread_ids = set()
    for index, row in enumerate(rows):
        need(type(row["cached_sql_preparation"]) is bool and row["cached_sql_preparation"] is [False, True, True, False][index % 4], "original ABBA order")
        need(type(row["block"]) is int and row["block"] == index // 4 and type(row["slot"]) is int and row["slot"] == index % 4, "fixed sample position")
        need(row["iterations"] == 64 and row["callback_count"] == 384, "original callback count")
        positive_integer(row["calling_thread_cpu_ns"], "CPU clock sample")
        positive_integer(row["wall_ns"], "wall clock sample")
        need(type(row["thread_identity"]) is str and row["thread_identity"], "calling thread identity")
        thread_ids.add(row["thread_identity"])
        calls += row["iterations"]
        cpu_greater_wall += row["calling_thread_cpu_ns"] > row["wall_ns"]
    need(len(thread_ids) == 1, "same native measuring thread")
    old = sum(row["calling_thread_cpu_ns"] for row in rows if not row["cached_sql_preparation"])
    new = sum(row["calling_thread_cpu_ns"] for row in rows if row["cached_sql_preparation"])
    pairs = []
    for block in range(4):
        window = rows[block * 4:(block + 1) * 4]
        pairs.append(Fraction(window[0]["calling_thread_cpu_ns"] + window[3]["calling_thread_cpu_ns"] - window[1]["calling_thread_cpu_ns"] - window[2]["calling_thread_cpu_ns"], 128))
    mid = median(pairs)
    expected = {"authenticated_state": key[0], "statement_cache_capacity": key[1], "old_calling_thread_cpu_ns": old, "new_calling_thread_cpu_ns": new, "paired_saved_cpu_ns_per_header": [{"numerator": v.numerator, "denominator": v.denominator} for v in pairs], "median_saved_cpu_ns_per_header": {"numerator": mid.numerator, "denominator": mid.denominator}, "aggregate_fraction_saved": {"numerator": old - new, "denominator": old}}
    need(expected == retained, "independent exact rational recomputation")
    recomputed.append(expected)
need(groups == {(False, 0), (False, 16), (True, 0), (True, 16)} and calls == 4096, "entire fixed measurement roster")
print(json.dumps({"schema": "context-archive-independent-audit-v1", "archive_sha256": digest(archive_raw), "archive_members_rehashed": len(files), "result": "RECOMPUTED", "original_native_tests_passed": 7, "samples": 64, "header_calls": calls, "cpu_greater_than_wall_samples": cpu_greater_wall, "cpu_wall_relation": "UNQUALIFIED_SAMPLE_ENDPOINT_ORDER", "wall_speedup_qualified": False, "new_5_1_native_qualified": False, "original_pressure_gate_closed": False, "source_manifest_sha256": digest(source_raw), "native_receipt_sha256": digest(native_raw), "summary_sha256": digest(summary_raw), "groups": recomputed}, indent=2))
