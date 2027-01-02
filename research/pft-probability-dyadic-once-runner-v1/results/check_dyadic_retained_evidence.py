#!/usr/bin/env python3
"""Recheck retained evidence only; never import or execute the scientific sources."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time
import zipfile

PINS = {
    "stage1-v2": {
        "receipt": "b597a51dd7867723f2550066028ad821681b2b68b354f4def12080f091603bda",
        "archive": "8662e367d3a89df75c072493e7c39b53bee2c32ad087b72b78c7cc1899b72e9b",
        "members": 55,
        "source_files": 25,
        "freeze": "1ff9f0a405acf1a87e30751f18190acfb81bc94e73ad689e6a4a81e37d1b14db",
    },
    "gaussian-first": {
        "receipt": "dc4a0d5930ae9710de39dce9233a050c156feda6601d001a30005fcf81ed40ed",
        "archive": "049db8d675abe596a1f547630e3c443675d091720b5a4a6ca7fedfd167f8920b",
        "members": 12,
        "source_files": 7,
        "freeze": "6523590d827479d611a7a88af7e289413ae06f3d25bc084e859eab9077696cb3",
    },
}
COUNT_KEYS = ("attempts", "original_invocations", "original_returns", "original_raises",
              "wrapper_returns", "blocked_before_original", "evidence_failures")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, name):
    if not value:
        raise ValueError(name)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def archive_check(receipt, data, pin):
    require(digest(data) == pin["archive"] == receipt["archive"]["sha256"], "archive identity")
    require(len(data) == receipt["archive"]["bytes"], "archive byte length")
    z = zipfile.ZipFile(__import__("io").BytesIO(data))
    names = z.namelist()
    require(len(names) == len(set(names)) == pin["members"], "unique archive members")
    require(z.testzip() is None, "ZIP CRC")
    roster = receipt["archive"]["files"]
    require(set(names) == {x["path"] for x in roster}, "archive roster")
    for row in roster:
        raw = z.read(row["path"])
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "member " + row["path"])
    source = receipt["source_files"]
    require(len(source) == pin["source_files"], "source roster size")
    for row in source:
        raw = z.read("source/" + row["path"])
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "source " + row["path"])
    require(receipt["returncode"] == 0 and receipt["scientific_launches"] == 1, "one successful launch")
    require(receipt["additional_consensus_credit"] == 0 and not receipt["native_adoption"], "scope")
    return z


import types

DYADIC_PIN = {
    "receipt": "3138898f9f781aacc9fa846a3bfe835fadbd08bcbd44c8e6da115a4dc8e1463e",
    "archive": "f3c2ad96e1583a2814b8b14ce8dc5c24757fb386fba41ed13bab3fea9595289e",
    "members": 37, "source_files": 21,
    "freeze": "d6a5de6a0e5e31097923b1893d63c0a7c5ceae0597eed452dda670fe9261f261",
    "metadata_checker": "b7c3975b3ae516f500a6b0d62f20e0ec49bf965ed71465cf2b651f01b24970b3",
}


def dyadic(z, receipt, extract):
    worker = json.loads(z.read("output/worker/WORKER.json"))
    supervisor = json.loads(z.read("output/FINAL.json"))
    require(worker == receipt["worker"] == supervisor["worker"], "worker equality")
    require(supervisor == receipt["supervisor"], "supervisor equality")
    require(digest(z.read("output/worker/WORKER.json")) == receipt["worker_file_sha256"],
            "worker identity")
    require(digest(z.read("output/FINAL.json")) == receipt["supervisor_file_sha256"],
            "supervisor identity")
    freeze_raw = z.read("source/RUNNER_SOURCE_FREEZE.json")
    require(digest(freeze_raw) == DYADIC_PIN["freeze"] == receipt["runner_freeze_sha256"],
            "runner freeze")
    freeze = json.loads(freeze_raw)
    for collection, prefix in (("runner_files", "source/"), ("target_files", "source/target/")):
        for name, sha in freeze[collection].items():
            require(digest(z.read(prefix + name)) == sha, "frozen source " + name)
    for owner in (worker, supervisor):
        require(owner["source_unchanged"] and owner["source_pre_identity"] ==
                owner["source_post_identity"], "runtime unchanged")
        identities = owner["source_pre_identity"]
        require(identities["runner"] == freeze["runner_files"] and
                identities["target"] == freeze["target_files"] and
                identities["runner_freeze_sha256"] == DYADIC_PIN["freeze"], "runtime pins")
    require(worker["status"] == supervisor["status"] == "passed_fixed_suite", "status")
    require(worker["unittest"]["tests_run"] == 6 and worker["unittest"]["successful"] and
            not any(worker["unittest"][k] for k in ("errors", "failures", "skipped")), "six original groups")
    require(not worker["retry_performed"] and not supervisor["retry_performed"], "no retry")
    require(not worker["native_pon_eligible"] and worker["economic_credit"] == 0 and
            not worker["model_quality_evaluated"], "scope")
    extract.mkdir(exist_ok=False)
    for name in z.namelist():
        if not name.startswith("output/"):
            continue
        relative = Path(name).relative_to("output")
        require(not relative.is_absolute() and ".." not in relative.parts, "output archive path")
        target = extract / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(z.read(name))
    # The frozen module only reads evidence; no numerical module is imported or called.
    code = z.read("source/check_dyadic_evidence.py")
    require(digest(code) == DYADIC_PIN["metadata_checker"], "read-only checker source pin")
    module = types.ModuleType("_retained_dyadic_evidence_checker")
    exec(compile(code, "frozen/check_dyadic_evidence.py", "exec"), module.__dict__)
    expected = json.loads(z.read("source/EXPECTED_CALLS.json"))
    checked = module.check_complete(extract / "worker", expected)
    require(checked == supervisor["independent_trace_check"], "same retained trace reconciliation")
    trace = worker["trace"]
    segments = {row["path"]:z.read("output/worker/" + row["path"]) for row in trace["segments"]}
    records = [json.loads(line) for raw in segments.values() for line in raw.splitlines()]
    markers = sorted(name for name in z.namelist()
                     if name.startswith("output/worker/checkpoints/") and name.endswith(".json"))
    require(len(markers) == trace["checkpoint_attempts"] == trace["checkpoint_returns"] == 8,
            "eight checkpoint prefixes")
    previous_sequence, last = 0, None
    for index, name in enumerate(markers, 1):
        marker = json.loads(z.read(name))
        require(marker["checkpoint_index"] == index, "ordered checkpoint")
        parts = []
        for seg in marker["segments"]:
            raw = segments[seg["path"]][:seg["bytes"]]
            require(len(raw) == seg["bytes"] and digest(raw) == seg["sha256"],
                    "checkpoint segment prefix")
            parts.append(raw)
        prefix = b"".join(parts)
        require(len(prefix) == marker["trace_bytes"] and digest(prefix) == marker["trace_prefix_sha256"],
                "checkpoint whole prefix")
        require(prefix.count(b"\n") == marker["trace_sequence"] > previous_sequence,
                "checkpoint complete increasing boundary")
        event = records[marker["trace_sequence"]-1]["event"]
        require(event["kind"] == "checkpoint_requested", "checkpoint event boundary")
        previous_sequence, last = marker["trace_sequence"], marker
    require(last["trace_sequence"] == len(records) == checked["trace_records"], "final record coverage")
    require(last["state_at_checkpoint"]["api_counts"] == worker["audit"]["api_counts"],
            "terminal checkpoint public counts")
    require(last["state_at_checkpoint"]["budget_observation"]["method_counts"] ==
            worker["audit"]["budget_observation"]["method_counts"], "terminal checkpoint budget counts")
    require(not trace["partial_append_possible"] and trace["all_accepted_records_checkpointed"]
            and trace["records_after_last_successful_checkpoint"] == 0, "no uncheckpointed normal suffix")
    kinds = Counter(row["record_type"] for row in records)
    require(kinds["capture"] == 229 and sum(kinds.values()) == 860, "root record partition")
    return {"frozen_metadata_checker_reconciliation":checked,
            "root_verified_checkpoint_prefixes":len(markers), "record_partition":dict(kinds),
            "declared_budget_ticks":sum(checked["actual_budget_tick_categories"].values()),
            "source_files":len(receipt["source_files"]), "archive_members":len(z.namelist()),
            "original_case_outcomes":worker["cases"], "original_assertions_reexecuted":False,
            "numerical_sources_imported":0, "metadata_checker_modules_loaded":1}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("extract", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    start = time.perf_counter_ns(), time.process_time_ns()
    raw, data = args.receipt.read_bytes(), args.archive.read_bytes()
    require(digest(raw) == DYADIC_PIN["receipt"], "receipt identity")
    receipt = json.loads(raw)
    z = archive_check(receipt, data, DYADIC_PIN)
    details = dyadic(z, receipt, args.extract)
    result = {"schema":"pft.dyadic-simplex-retained-evidence-check.v1", "status":"verified",
              "scientific_functions_executed":0, "numerical_sources_imported":0,
              "metadata_checker_modules_loaded":1, "model_numerics_recomputed":False,
              "scope":"source and artifact identities, frozen read-only trace checker, all checkpoint prefixes",
              "receipt_sha256":digest(raw), "archive_sha256":digest(data),
              "checker_sha256":digest(Path(__file__).read_bytes()), "details":details,
              "checker_cost_before_final_encoding":{"wall_ns":time.perf_counter_ns()-start[0],
                                                      "cpu_ns":time.process_time_ns()-start[1]}}
    with args.output.open("x") as stream:
        json.dump(result, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()

