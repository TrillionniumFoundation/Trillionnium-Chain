"""Run retained complete Ack/Log semantics on genuinely compiled native ARM ELFs."""
from __future__ import annotations
import argparse
import hashlib
import json
import lzma
import os
from pathlib import Path
import time
import traceback
import unittest
from hia.platform.worker_journal_ack_append import qualify as ack
from hia.platform.worker_journal_log_append import qualify as log
from hia.platform.worker_journal_log_append import cases, contract
from hia.platform.worker_profiles_dual_arch_v1 import rebind as closure
from hia.tests.test_worker_journal_ack_append import WorkerJournalAckAppend as RetainedAck
from hia.tools.ml_dsa_original import check_environment
from . import original, support

ROOT = support.ROOT
HERE = "hia/platform/worker_collector_aarch64_v1/semantic.py"
CLIENTS = ("c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2")
ACK_METHODS = (
    "test_ordinary_c11_cpp17_complete_owned_calls",
    "test_complete_unchanged_original_timestamp_strings_and_options",
    "test_complete_filesystem_error_order_and_locking",
    "test_full_original_byte_capacity_and_late_history_precedence",
    "test_clock_failure_precedes_files_and_original_panic_stays_distinct",
    "test_private_frames_fail_without_files_and_preserve_clock_order",
)
SOURCES = (HERE, "hia/platform/worker_collector_aarch64_v1/original.py",
    "hia/platform/worker_journal_ack_append/observe.c",
    "hia/platform/worker_journal_ack_append/worker_journal_ack_append.h",
    "hia/platform/worker_journal_log_append/observe.c",
    "hia/platform/worker_journal_log_append/caller.c",
    "hia/platform/worker_journal_log_append/worker_journal_log_append.h",
    "hia/platform/worker_clock/qualification/clock_fixture.c")
need = support.need


class AckFixture(unittest.TestCase):
    """Supply actual new artifacts to unchanged retained semantic test bodies."""
    def __init__(self, output, reference, clients):
        super().__init__("runTest")
        self.out, self.original, self.clients = output, reference, clients
        self.native = clients["c11-O2"]

    def reference(self):
        return self.original


def sources():
    names, imported = closure.python_inputs(SOURCES)
    captured = {name: closure.read(ROOT / name) for name in sorted(names)}
    need(all(captured[name][0] == raw for name, raw in imported.items()),
         "native semantic source imports changed during capture")
    return captured


def artifact(path):
    path = Path(path).absolute()
    return {"source": support.ref(path), "elf": original.native_elf(path)}


def _record(output, rows, name, action):
    row = {"name": name, "status": "FAIL", "started_monotonic_ns": time.monotonic_ns()}
    try:
        row["observation"] = action()
        row["status"] = "PASS"
    except Exception:
        row["error"] = traceback.format_exc()
    row["finished_monotonic_ns"] = time.monotonic_ns()
    rows.append(row)
    support.save(output / "events" / (f"{len(rows):03d}-" + name + ".json"), row)
    print(json.dumps({"case": name, "status": row["status"]}), flush=True)
    return row


def _ack(output, reference, clients, rows):
    directory = output / "ack"
    directory.mkdir()
    fixture = AckFixture(directory, reference, clients)
    for method_name in ACK_METHODS:
        method = getattr(RetainedAck, method_name)
        def execute(method=method, method_name=method_name):
            method(fixture)
            return {"retained_method": method_name, "body_modified": False}
        _record(output, rows, "ack-" + method_name, execute)
    return {"retained_semantic_methods": list(ACK_METHODS), "method_count": len(ACK_METHODS),
        "ordinary_requests_per_client": 117, "ordinary_clients": len(CLIENTS),
        "ordinary_original_comparison_requests": 117, "filesystem_pairs": 35,
        "capacity_pairs": 5, "clock_errors": [5, 13, 22],
        "private_refusal_requests": 14, "private_clock_precedence_requests": 1,
        "retained_architecture_specific_x64_product_assertions_invoked": False,
        "native_product_inspection_required_separately": True}


def _log_caller(output, name, executable, commands):
    directory = output / "log" / "consumers" / name
    (directory / "fs").mkdir(parents=True)
    before = artifact(executable)
    log.capture_files(directory, "before")
    executed = commands("log-public-" + name, [executable, directory / "fs"], cwd=ROOT, timeout=60)
    log.capture_files(directory, "after")
    need(executed.returncode == 0 and executed.stdout == b"C_CALLS_PASS 7\n"
         and not executed.stderr, "retained Log public caller failed: " + name)
    need(artifact(executable) == before, "native public caller artifact changed")
    log.verify_files(directory, "before")
    log.verify_files(directory, "after")
    return {"name": name, "calls": 7, "artifact": before,
            "complete_file_contents_retained": True}


def _log(output, reference, observer, callers, rows, commands):
    directory = output / "log"
    directory.mkdir()
    small = cases.records()
    small.insert(1, (1, cases.packet(2)))
    small.insert(3, (2, cases.packet(3)))
    invalid = cases.invalid_records()
    filesystem, capacities = cases.filesystem_cases(), cases.capacity_cases()
    need((len(small), len(invalid), len(filesystem), len(capacities)) == (116, 42, 35, 17),
         "complete retained native Log semantic roster differs")

    def ordinary():
        proof = log.pair(reference, observer, log.fixtures.case("ordinary-records-and-recovery"),
                         directory / "ordinary", rows=small)
        need([row[1] for row in proof["replies"]] ==
            [contract.ENCODER_REJECT if i in (1, 3) else 0 for i in range(116)],
            "persistent Log error recovery differs")
        return proof

    def refusals():
        proof = log.pair(reference, observer,
            log.fixtures.case("private-refusal-before-all-file-effects", path=b"new/deep/log"),
            directory / "refusal", rows=invalid)
        need(all(row[1] == contract.ENCODER_REJECT and row[3] == 1 and row[4] == 0
             and row[5] == 102 and row[6:] == [0] * 8 for row in proof["replies"]),
             "private Log admission result differs")
        need(json.loads((directory / "refusal/native/after.json").read_bytes())["entries"] == {},
             "private record refusal had filesystem effects")
        return proof

    _record(output, rows, "log-ordinary", ordinary)
    _record(output, rows, "log-refusal", refusals)
    for group, specifications in (("filesystem", filesystem), ("capacity", capacities)):
        for specification in specifications:
            relative = group + "/" + specification["name"]
            _record(output, rows, "log-" + group + "-" + specification["name"],
                lambda specification=specification, relative=relative:
                    log.pair(reference, observer, specification, directory / relative))
    for name in CLIENTS:
        _record(output, rows, "log-public-" + name,
                lambda name=name: _log_caller(output, name, callers[name], commands))
    return {"ordinary_requests": len(small), "private_refusal_requests": len(invalid),
        "filesystem_pairs": len(filesystem), "capacity_pairs": len(capacities),
        "consumer_executions": len(CLIENTS), "consumer_calls": len(CLIENTS) * 7}


def _observations(output):
    roster = {}
    for owner, expected_count in (("ack", 101), ("log", 108)):
        paths = sorted((output / owner).rglob("observation.json"))
        need(len(paths) == expected_count, "complete native process observation count: " + owner)
        for path in paths:
            row = json.loads(path.read_bytes())
            need(row["exit_code"] == 0 and row["timed_out"] is False
                 and row["timeout_seconds"] == 60, "retained native subprocess did not pass")
            need(row["artifact"] == row["artifact_after"] == ack.identity(Path(row["argv"][0])),
                 "executed native comparison artifact changed")
            for label in ("stdout", "stderr", "before", "after"):
                suffix = ".json" if label in ("before", "after") else ".raw"
                need(ack.identity(path.parent / (label + suffix)) == row[label],
                     "retained native observation differs: " + label)
            for label in ("before", "after"):
                log.verify_files(path.parent, label)
            count, digest = 0, hashlib.sha256()
            with lzma.open(path.parent / "stdin.raw.xz", "rb") as stream:
                for block in iter(lambda: stream.read(1 << 20), b""):
                    count += len(block)
                    digest.update(block)
            need({"bytes": count, "sha256": digest.hexdigest()} == row["stdin"],
                 "retained complete native request differs")
            roster[path.relative_to(output).as_posix()] = support.ref(path)
    return roster


def run(output, original_result_path, ack_clients, log_observer, log_callers, *, input_mapping=None):
    environment = support.native()
    guard = check_environment(ROOT, os.environ)
    if input_mapping is not None:
        need(support.ref(Path(input_mapping["path"])) == input_mapping,
             "native semantic input mapping changed before execution")
    need(set(ack_clients) == set(log_callers) == set(CLIENTS), "complete C/C++ O0/O2 roster required")
    output = Path(output).absolute()
    need(output.resolve() == output and not output.exists() and not output.is_relative_to(ROOT),
         "fresh external native semantic evidence directory required")
    original_result_path = Path(original_result_path).absolute()
    original_receipt = support.ref(original_result_path)
    reference = json.loads(original_result_path.read_bytes())
    need(reference["schema"] == "trnm.worker-arm-original-references.v1"
         and reference["status"] == "PASS" and reference["target"] == support.TARGET
         and reference["kernel_page_bytes"] == 4096
         and reference["original_operation_bodies_unchanged"] is True
         and reference["exact_metadata_graph_validated"] is True
         and reference["full_lock_sha256"] == original.graph.LOCK_SHA256,
         "actual unchanged native original-reference build required")
    references = {name: Path(row["path"]) for name, row in reference["artifacts"].items()}
    need(set(references) == {"append", "ack", "log"}, "complete actual original build artifact roster")
    need(all(original.native_elf(path) == reference["artifacts"][name]
             for name, path in references.items()), "original reference ELF differs from actual build")
    ack_clients = {name: Path(path).absolute() for name, path in ack_clients.items()}
    log_callers = {name: Path(path).absolute() for name, path in log_callers.items()}
    log_observer = Path(log_observer).absolute()
    binaries = {**{"original-" + name: path for name, path in references.items()},
        **{"ack-" + name: path for name, path in ack_clients.items()},
        **{"log-public-" + name: path for name, path in log_callers.items()}, "log-observer": log_observer}
    before = {name: artifact(path) for name, path in binaries.items()}
    clock = Path(reference["clock_fixture"]["path"])
    need(original.native_elf(clock) == reference["clock_fixture"], "bound actual clock fixture changed")
    source_before = sources()
    output.mkdir(parents=True, mode=0o700)
    rows, commands = [], support.Commands(output)
    result = {"schema": "trnm.worker-current-arm-original-semantics.v1", "status": "FAIL",
        "environment": environment, "environment_guard": guard, "original_build": original_receipt,
        "input_mapping": input_mapping,
        "source_inputs": {name: pin for name, (_, pin) in source_before.items()},
        "artifact_inputs": before, "events": rows, "public_caller_commands": commands.rows,
        "whole_worker_qualified": False, "cargo_qualified": False,
        "standalone_append_reference_executed": False}
    try:
        result["ack_roster"] = _ack(output, references["ack"], ack_clients, rows)
        result["log_roster"] = _log(output, references["log"], log_observer, log_callers, rows, commands)
        need(len(rows) == 64 and all(row["status"] == "PASS" for row in rows),
             "complete retained ARM original/native semantic matrix did not pass")
        result["observations"] = _observations(output)
        need(len(commands.rows) == 4 and all(row["exit_code"] == 0
             and not row["timed_out"] and row["launch_error"] is None for row in commands.rows),
             "all four retained native public caller processes required")
        need(sources() == source_before, "complete native semantic source closure changed")
        need({name: artifact(path) for name, path in binaries.items()} == before,
             "executed original/native semantic binary changed")
        need(original.native_elf(clock) == reference["clock_fixture"]
             and support.ref(original_result_path) == original_receipt,
             "actual original clock/build binding changed")
        if input_mapping is not None:
            need(support.ref(Path(input_mapping["path"])) == input_mapping,
                 "native semantic input mapping changed during execution")
        result.update(status="PASS", actual_observation_processes=209,
            actual_public_caller_processes=4, semantic_event_count=64,
            complete_original_ack_and_log_bodies_executed=True,
            source_and_artifact_interval_unchanged=True,
            complete_before_after_file_contents_retained=True)
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        support.save(output / "result.json", result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    args = parser.parse_args()
    input_binding = support.ref(args.inputs.absolute())
    value = json.loads(args.inputs.read_bytes())
    report = run(args.output, value["original_result"], value["ack_clients"],
                 value["log_observer"], value["log_callers"], input_mapping=input_binding)
    print(json.dumps({"schema": report["schema"], "status": report["status"]}))


if __name__ == "__main__":
    main()
