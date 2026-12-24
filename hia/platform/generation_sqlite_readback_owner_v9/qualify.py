"""Normal physical historical readback against the original public Rust API.

All SQLite files are private disposable fixtures. The runtime entry receives
only pins, a record ID and a pathname. The host does not supply a snapshot,
accepted history, reconstructed readback, or successful cleanup result.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

from hia.platform.generation_sqlite_readback_owner_v9.binding import bind_sources, need, sha
from hia.platform.generation_sqlite_readback_owner_v9.build import LinkedOwner
from hia.platform.generation_sqlite_readback_owner_v9.wire import request, MAX_PUBLICATION
from hia.platform.generation_sqlite_readback_v8.qualify import (
    Commands, COMPILER_SHA256, CONFIGURATION, FIELD_NAMES, originals, normal_cases,
    physical_snapshot, publication, compare_original_fields, file_identity, identity,
)
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.test_settlement_generation_sqlite_observation_v2 import provider_dependencies
from hia.tools.toolchain import HIA_ROOT
import struct

ROOT = HIA_ROOT.parent
BODY_HEADER = 112


def progress(stage):
    print(json.dumps({"generation_readback_owner_v9": stage}), flush=True)


def source_snapshot():
    return {str(path): identity(raw) for path, raw in bind_sources().items()}


def saved(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def recorded(args, output, label, rows, *, timeout, input=None, env=None, pass_fds=()):
    argv = [str(value) for value in args]
    stdout = stderr = b""
    code = None
    timed_out = False
    started = time.monotonic()
    if input is not None:
        (output / (label + ".stdin")).write_bytes(input)
    try:
        done = subprocess.run(argv, cwd=ROOT, input=input, capture_output=True,
                              check=False, timeout=timeout, env=env, pass_fds=pass_fds)
        stdout, stderr, code = done.stdout, done.stderr, done.returncode
        return done
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        timed_out = True
        raise
    finally:
        (output / (label + ".stdout.raw")).write_bytes(stdout)
        (output / (label + ".stderr.raw")).write_bytes(stderr)
        row = {"argv": argv, "cwd": str(ROOT), "timeout_seconds": timeout,
               "returncode": code, "timed_out": timed_out, "seconds": time.monotonic() - started,
               "stdout": identity(stdout), "stderr": identity(stderr),
               "stdout_path": label + ".stdout.raw", "stderr_path": label + ".stderr.raw",
               "stdin": None if input is None else identity(input),
               "stdin_path": None if input is None else label + ".stdin"}
        rows.append(row)
        saved(output / (label + ".command.json"), row)


def checked_trace(raw):
    need(raw and len(raw) % 40 == 0, "Actual readonly provider trace extent differs")
    rows = [list(row) for row in struct.iter_unpack("<5Q", raw)]
    for action, phase, op, width, code in rows:
        need(action == 1 and op in {2, 3, 5, 7, 8, 9, 15}
             and 24 <= width <= 16408, "Readonly provider escaped its original opcode/width contract")
        if op == 7:
            need(code in (100, 101), "Normal SQLite STEP was neither ROW nor DONE")
        elif phase in (30, 31, 32, 33) and op == 15:
            need(width == 24 and code in (0, 2), "Original nofollow STAT result differs")
        else:
            need(code == 0, "Normal readonly provider operation failed")
    need([row for row in rows if row[2] == 2] == [[1, 1, 2, 24, 0]],
         "Readonly owner did not acquire exactly one actual connection")
    need([row for row in rows if row[2] == 3] == [[1, 23, 3, 24, 0]]
         and rows[-1] == [1, 23, 3, 24, 0],
         "Readonly history did not finish with the actual CLOSE reply")
    need([row[1] for row in rows if row[2] == 15] == [30, 31, 32, 33],
         "Original four nofollow path observations differ")
    need(any(row[2] == 8 for row in rows), "Readonly owner omitted actual SQLite columns")
    return rows


def invoke(image, case, query, output, label, commands, observed):
    raw = request(case["journal"], CONFIGURATION, query, case["database"])
    message = {"directory": str(case["database"].parent), "database": str(case["database"]),
               "image": [str(image.library), image.artifact_sha256], "input": raw.hex()}
    encoded = json.dumps(message, sort_keys=True).encode()
    env = {key: value for key, value in os.environ.items() if not key.startswith("TRNM_GHO_")}
    args = [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_readback_owner_v9.fixture_host"]
    trace = output / (label + ".trace.bin")
    database_before = file_identity(case["database"])
    if observed:
        with trace.open("xb") as stream:
            env["TRNM_GHO_TRACE_FD"] = str(stream.fileno())
            done = recorded(args, output, label, commands, timeout=45, input=encoded,
                            env=env, pass_fds=(stream.fileno(),))
    else:
        done = recorded(args, output, label, commands, timeout=45, input=encoded, env=env)
    need(done.returncode == 0 and not done.stderr,
         "Opaque native fixture failed: " + repr((done.returncode, done.stderr)))
    value = json.loads(done.stdout)
    need(value["input_and_output_guards"] is True and value["open_fixture_descriptors"] == [],
         "Native caller guards or actual descriptor cleanup differ")
    wire = bytes.fromhex(value["output"])
    need(len(wire) == MAX_PUBLICATION + 17, "Native external buffer extent differs")
    need(database_before == file_identity(case["database"]), "Readonly native call changed database bytes")
    raw_trace = trace.read_bytes() if observed else None
    trace_rows = checked_trace(raw_trace) if observed else None
    return value, wire, raw_trace, trace_rows, identity(raw)


def run(output):
    output = Path(output).absolute()
    need(output.resolve() == output and not output.exists()
         and output != ROOT and ROOT not in output.parents, "Fresh canonical external output required")
    output.mkdir(mode=0o700, parents=True)
    started = time.monotonic()
    original_commands, native_commands = Commands(output), []
    report = {
        "schema": "trnm.generation-physical-historical-readback-normal.v9", "status": "FAIL",
        "scope": "normal-private-readonly-historical-owner",
        "runtime_c_carrier": False, "host_business_projection": False,
        "rust_owner_retired": False, "production_node_qualified": False,
        "public_readback_api_replaced": False, "currentness_or_recovery_authority": False,
        "full_failure_qualification": False, "fuzz_stress_or_fault_injection": False,
        "cases": [], "builds": {}, "native_invocations": 0,
    }
    try:
        original_commands(["bash", ROOT / "scripts/project-preflight.sh", "--dev"], timeout=30)
        need(not sys.flags.optimize and os.environ.get("PYTHONOPTIMIZE") in (None, "", "0"),
             "Normal qualification refuses optimized Python")
        compiler = os.environ.get("HIA_NATIVE_COMPILER")
        need(compiler and os.environ.get("HIA_NATIVE_COMPILER_SHA256") == COMPILER_SHA256
             and file_identity(compiler)["sha256"] == COMPILER_SHA256,
             "Explicit actual pinned HIA compiler required")
        report["compiler"] = {"path": compiler, **file_identity(compiler)}
        report["source_before"] = source_snapshot()
        report["git_before"] = original_commands(["git", "rev-parse", "HEAD", "HEAD^{tree}"]).stdout.decode().splitlines()
        data = output / "m12-readback-owner-v9-data"
        data.mkdir(mode=0o700)
        progress("fresh_original_public_reference")
        reference, journals, binaries = originals(data, original_commands)
        report["original_binaries"] = binaries
        configuration, cases = normal_cases(data, journals)
        (data / "cases").chmod(0o700)
        need(len(cases) == 18, "Frozen normal history roster changed")
        unknown_case = cases[-2]
        unknown = bytes([0xEE]) * 32
        need(all(case["query"] != unknown for case in cases), "Normal unknown record collides")
        progress("fresh_original_provider")
        provider = ProviderBuild(provider_dependencies(), output / "provider").run()
        check_provider(Reader().read, provider.parent, ROOT)
        provider_report = (provider.parent / "build.json").read_bytes()
        report["provider"] = {"origin": "fresh_build", "image": file_identity(provider),
                              "build_receipt": identity(provider_report),
                              "directory": str(provider.parent)}
        native_values = {case["name"]: {} for case in cases}
        native_unknown, traces, unit_text = {}, {}, {}
        for backend in ("direct", "selfhost"):
            for observed in (False, True):
                profile = backend + ("-observed" if observed else "-plain")
                progress("build_" + profile)
                with LinkedOwner(backend, provider.parent, observed=observed, output=output / profile) as image:
                    text = {role: row["text_sha256"] for role, row in image.receipt["units"].items()}
                    need(backend not in unit_text or unit_text[backend] == text,
                         "Plain/observed changed real HIA unit instructions")
                    unit_text[backend] = text
                    report["builds"][profile] = {"image": file_identity(image.library),
                                                "receipt": file_identity(output / profile / "build.json")}
                    progress("execute_" + profile)
                    for number, case in enumerate(cases):
                        label = profile + "-" + f"{number:02d}" + "-" + case["name"]
                        result, buffer, trace, rows, incoming = invoke(
                            image, case, case["query"], output, label, native_commands, observed)
                        need(result["status"] == 0, "Normal physical historical readback refused: "
                             + case["name"] + ": " + str(result["status"]))
                        size = result["publication_bytes"]
                        raw = buffer[:size]
                        publication(raw, expected_journal=case["journal"],
                                    expected_query=case["query"], expected_snapshot=case["snapshot"])
                        native_values[case["name"]][profile] = {
                            "raw": raw, "request": incoming,
                            "trace": None if trace is None else identity(trace), "provider_responses": rows}
                        if observed:
                            traces.setdefault(case["name"], {})[backend] = trace
                        report["native_invocations"] += 1
                    label = profile + "-unknown-complete-history"
                    result, buffer, trace, rows, incoming = invoke(
                        image, unknown_case, unknown, output, label, native_commands, observed)
                    need(result["status"] == 108 and result["publication_bytes"] == 0
                         and buffer == b"\xa5" * (MAX_PUBLICATION + 17),
                         "Complete valid history unknown record published or returned another status")
                    if observed:
                        need(trace == traces[unknown_case["name"]][backend],
                             "Unknown query skipped part of the same actual complete physical history")
                        traces.setdefault("unknown-complete-history", {})[backend] = trace
                    native_unknown[profile] = {"status": result["status"], "request": incoming,
                                               "output_unchanged": True,
                                               "trace": None if trace is None else identity(trace),
                                               "provider_responses": rows}
                    report["native_invocations"] += 1
        # Values from the independent original public API are observed only
        # after all native runs. They never become a proposed native output.
        progress("original_public_cold_readback_and_reobservation")
        for case in cases:
            argv = [reference, case["database"], configuration, case["query"].hex()]
            original = original_commands(argv, timeout=30)
            repeated = original_commands([*argv, "--reobserve-public" if case["reobserve"]
                                          else "--repeat-public"], timeout=30)
            need(not original.stderr and not repeated.stderr and original.stdout == repeated.stdout,
                 "Original public cold/replay observation differs")
            snapshot, metadata, events = physical_snapshot(case["database"])
            need(snapshot == case["snapshot"] and (metadata, events) == case["physical"],
                 "Native or original public readback changed the actual history")
            row = {"name": case["name"], "query": case["query"].hex(),
                   "original_body": identity(original.stdout), "repeat_body": identity(repeated.stdout),
                   "original_public_reobservation": case["reobserve"], "profiles": {}}
            values = native_values[case["name"]]
            need(len(values) == 4 and len({item["raw"] for item in values.values()}) == 1,
                 "Native profiles disagree on the complete historical value")
            for profile, value in values.items():
                fields = compare_original_fields(value["raw"][BODY_HEADER:], original.stdout)
                need(tuple(fields) == FIELD_NAMES, "An original readback field is missing")
                row["profiles"][profile] = {"publication": identity(value["raw"]),
                                            "fields": fields, "request": value["request"],
                                            "trace": value["trace"],
                                            "provider_responses": value["provider_responses"],
                                            "actual_fixture_descriptors_after_return": []}
            report["cases"].append(row)
        unknown_result = recorded(
            [reference, unknown_case["database"], configuration, unknown.hex()], output,
            "original-public-unknown", native_commands, timeout=30)
        need(unknown_result.returncode != 0 and not unknown_result.stdout
             and b'public readback: Invalid(\\"GENERATION_UNKNOWN\\")' in unknown_result.stderr,
             "Original public unknown-record observation does not match its actual error")
        report["unknown"] = {"query": unknown.hex(), "history": unknown_case["name"],
                             "original_returncode": unknown_result.returncode,
                             "original_stdout": identity(unknown_result.stdout),
                             "original_stderr": identity(unknown_result.stderr),
                             "profiles": native_unknown}
        need(len(traces) == 19 and all(set(streams) == {"direct", "selfhost"}
             and streams["direct"] == streams["selfhost"] for streams in traces.values()),
             "Actual normal readonly provider responses differ between native backends")
        report["source_after"] = source_snapshot()
        report["git_after"] = original_commands(["git", "rev-parse", "HEAD", "HEAD^{tree}"]).stdout.decode().splitlines()
        need(report["source_before"] == report["source_after"]
             and report["git_before"] == report["git_after"], "Normal source interval changed")
        need((provider.parent / "build.json").read_bytes() == provider_report,
             "Original provider build receipt changed")
        check_provider(Reader().read, provider.parent, ROOT)
        need(report["native_invocations"] == 76, "Normal physical invocation roster changed")
        report.update(status="NORMAL_PHYSICAL_READBACK_PASS", normal_histories=18,
                      complete_original_fields=9, native_invocations=76,
                      normal_unknown_native_invocations=4, original_public_readback_checks=18,
                      original_public_repeat_checks=18, original_public_reobservations=1,
                      source_unchanged=True, fresh_original_public_reference=True,
                      fresh_provider=True, plain_observed_hia_text_equal=True,
                      observed_backend_response_streams_equal=True,
                      actual_one_open_one_close_per_observed_call=True,
                      no_fixture_descriptors_after_native_return=True,
                      publication_after_actual_provider_reset_and_free=True,
                      unknown_query_after_complete_history=True)
        progress("NORMAL_PHYSICAL_READBACK_PASS")
        return report
    except BaseException as error:
        report.update(failure=repr(error), traceback=traceback.format_exc())
        for name in ("stdout", "stderr"):
            raw = getattr(error, name, None)
            if raw is not None:
                (output / ("failure." + name + ".raw")).write_bytes(raw.encode() if isinstance(raw, str) else raw)
        raise
    finally:
        report["original_commands"] = original_commands.rows
        report["other_commands"] = native_commands
        report["seconds"] = time.monotonic() - started
        saved(output / "normal.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = run(args.output)
    print(json.dumps({name: report[name] for name in
                      ("status", "normal_histories", "native_invocations")}, sort_keys=True))


if __name__ == "__main__":
    main()
