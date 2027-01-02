"""Create-only supervisor and fresh worker entry; no numerical target imports."""
import time
SCRIPT_STARTED_NS = time.perf_counter_ns()
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import selectors
import signal
import subprocess
import sys
import traceback
import types

SCHEMA = "hepta.dyadic-simplex-first-run-freeze.v1"
TARGET_FREEZE = "06932bcc9ce98e2648315671201cac4e30d81dcb839417afa6c5855aa1ebcfd2"
TARGET_COMMIT = "f2575a1cb24bd30c219afa932be471e45aa53614"
LIMITS = {"worker_wall_seconds": 120, "terminate_grace_seconds": 2,
          "supervisor_alarm_seconds": 180, "worker_cpu_soft_seconds": 60,
          "controller_cpu_soft_seconds": 30, "cpu_hard_seconds_per_process": 65,
          "address_space_bytes_per_process": 536870912, "open_files_per_process": 64,
          "file_bytes_per_process": 16777216, "managed_worker_evidence_bytes": 33554432,
          "worker_emergency_bytes": 131072, "stdout_bytes": 1048576,
          "stderr_bytes": 1048576, "controller_evidence_bytes": 2097152,
          "minimum_output_free_bytes": 67108864, "public_api_calls": 128,
          "budget_objects": 512, "budget_tick_attempts": 1000000,
          "budget_fail_attempts": 128, "retries": 0}
TARGET_NAMES = {"BRIDGE_INTERFACE.md", "SPEC.md", "STATIC_REVIEW.md", "THEOREM_SOURCE.md",
                "dyadic_simplex_common.py", "dyadic_simplex_writer.py",
                "dyadic_simplex_verifier.py", "test_dyadic_simplex_v1.py",
                "STATIC_PARSE.json", "SOURCE_FREEZE.json"}
RUNNER_NAMES = {"stage1_run_storage.py", "dyadic_run_journal.py", "dyadic_run_budget.py",
                "dyadic_run_suite.py", "check_dyadic_evidence.py", "run_dyadic_once.py",
                "EXPECTED_CALLS.json", "RUNNER_SPEC.md", "RUNNER_STATIC_REVIEW.md",
                "RUNNER_STATIC_PARSE.json"}


def error_record(error):
    return {"type": type(error).__name__, "message": str(error),
            "traceback": "".join(traceback.format_exception(
                type(error), error, error.__traceback__))}


def read(path, limit=131072):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError("source/receipt type or byte budget: "+str(path))
    return path.read_bytes()


def preflight(args):
    here = Path(__file__).resolve().parent
    raw = read(here/"RUNNER_SOURCE_FREEZE.json")
    if hashlib.sha256(raw).hexdigest() != args.freeze_sha256:
        raise ValueError("runner freeze SHA256")
    manifest = json.loads(raw)
    if (manifest["schema"] != SCHEMA or manifest["limits"] != LIMITS or
            manifest["target_commit"] != TARGET_COMMIT or
            set(manifest["target_files"]) != TARGET_NAMES or
            set(manifest["runner_files"]) != RUNNER_NAMES):
        raise ValueError("frozen source/profile membership")
    sources, runners, identities = {}, {}, {"target": {}, "runner": {},
                                           "runner_freeze_sha256": args.freeze_sha256}
    for key, directory, destination in (("target_files", Path(args.source_root), sources),
                                       ("runner_files", here, runners)):
        for name, wanted in manifest[key].items():
            data = read(directory/name)
            actual = hashlib.sha256(data).hexdigest()
            if actual != wanted:
                raise ValueError("source byte mismatch: "+name)
            destination[name] = (str((directory/name).resolve()), data)
            identities["target" if key == "target_files" else "runner"][name] = actual
    if identities["target"]["SOURCE_FREEZE.json"] != TARGET_FREEZE:
        raise ValueError("original ten-file source freeze identity")
    target_freeze = json.loads(sources["SOURCE_FREEZE.json"][1])
    declared = {row["path"]: row["sha256"] for row in target_freeze["files"]}
    declared["SOURCE_FREEZE.json"] = TARGET_FREEZE
    if declared != manifest["target_files"]:
        raise ValueError("ten-file target pins")
    manifest["expected_calls"] = json.loads(runners["EXPECTED_CALLS.json"][1])
    return manifest, sources, runners, identities


def load_verified(name, pair):
    if name in sys.modules:
        raise RuntimeError("fresh module name required: "+name)
    filename, data = pair
    module = types.ModuleType(name)
    module.__file__ = filename
    sys.modules[name] = module
    exec(compile(data, filename, "exec"), module.__dict__)
    return module


def interrupted(signum, unused):
    raise InterruptedError("resource/supervisor signal "+str(signum))


def limits(worker):
    if sys.platform != "linux" or sys.implementation.name != "cpython":
        raise RuntimeError("requires CPython on Linux")
    if not (3, 11) <= sys.version_info[:2] <= (3, 14):
        raise RuntimeError("declared Python range is 3.11..3.14")
    soft = LIMITS["worker_cpu_soft_seconds"] if worker else LIMITS["controller_cpu_soft_seconds"]
    resource.setrlimit(resource.RLIMIT_CPU, (soft, LIMITS["cpu_hard_seconds_per_process"]))
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes_per_process"],)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["file_bytes_per_process"],)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (LIMITS["open_files_per_process"],)*2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGXCPU, signal.SIGXFSZ,
                   signal.SIGALRM):
        signal.signal(signum, interrupted)
    if not worker:
        signal.alarm(LIMITS["supervisor_alarm_seconds"])


def child_pipes(process, output):
    started = time.perf_counter_ns()
    deadline = time.monotonic()+LIMITS["worker_wall_seconds"]
    sizes = {"stdout": 0, "stderr": 0}
    selector = selectors.DefaultSelector()
    streams = {}
    try:
        for name in sizes:
            stream = (output/("worker."+name)).open("xb", buffering=0)
            streams[name] = stream
            pipe = getattr(process, name)
            selector.register(pipe, selectors.EVENT_READ, name)
        while selector.get_map():
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(process.args, LIMITS["worker_wall_seconds"])
            for key, unused in selector.select(min(0.2, remaining)):
                raw = os.read(key.fileobj.fileno(), 65536)
                if not raw:
                    selector.unregister(key.fileobj)
                    continue
                name = key.data
                if sizes[name]+len(raw) > LIMITS[name+"_bytes"]:
                    raise RuntimeError(name+" capture budget; no retry")
                if streams[name].write(raw) != len(raw):
                    raise OSError("short pipe capture write")
                sizes[name] += len(raw)
        process.wait(timeout=max(0.001, deadline-time.monotonic()))
        exit_observed = time.perf_counter_ns()
        for stream in streams.values():
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        selector.close()
        for stream in streams.values():
            stream.close()
    return {"bytes": sizes, "process_exit_observed_ns": exit_observed,
            "pipe_observation_wall_ns": time.perf_counter_ns()-started}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if re.fullmatch("[0-9a-f]{64}", args.freeze_sha256) is None:
        parser.error("full lowercase freeze SHA256 required")
    limits(args.worker)
    if args.worker:
        manifest, sources, runners, identities = preflight(args)
        for filename in ("stage1_run_storage.py", "dyadic_run_journal.py",
                         "dyadic_run_budget.py", "dyadic_run_suite.py"):
            module = load_verified(filename[:-3], runners[filename])
        return module.worker(Path(args.output_dir)/"worker", manifest, sources,
                             load_verified, lambda: preflight(args)[3])
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output/"worker").mkdir(exist_ok=False)
    bytes_written = 0
    def persist(name, value):
        nonlocal bytes_written
        raw = (json.dumps(value, sort_keys=True, allow_nan=False)+"\n").encode()
        if len(raw) > 1048576 or bytes_written+len(raw) > LIMITS["controller_evidence_bytes"]:
            raise RuntimeError("controller receipt budget")
        bytes_written += len(raw)
        with (output/name).open("xb") as stream:
            if stream.write(raw) != len(raw):
                raise OSError("short controller receipt")
            stream.flush()
            os.fsync(stream.fileno())
    receipt = {"schema": "hepta.dyadic-simplex-first-run-supervisor.v1", "status": "starting",
        "started_utc": datetime.now(timezone.utc).isoformat(), "limits": LIMITS,
        "declared_target_commit": TARGET_COMMIT, "remote_commit_authenticated": False,
        "runner_freeze_sha256": args.freeze_sha256, "retry_performed": False,
        "source_profile": "exact-rational-dyadic-simplex-v1", "economic_credit": 0,
        "model_quality_evaluated": False, "native_pon_eligible": False,
        "uncheckpointed_suffix_unknown": True}
    process, before, child_started = None, None, None
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        manifest, sources, runners, before = preflight(args)
        receipt["source_pre_identity"] = before
        disk = os.statvfs(output)
        if disk.f_bavail*disk.f_frsize < LIMITS["minimum_output_free_bytes"]:
            raise RuntimeError("insufficient output free space; worker not launched")
        persist("START.json", receipt)
        command = [sys.executable, "-I", str(Path(__file__).resolve()), "--worker",
                   "--source-root", str(Path(args.source_root).resolve()),
                   "--output-dir", str(output), "--freeze-sha256", args.freeze_sha256]
        child_started = time.perf_counter_ns()
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=True)
        receipt["pipe_capture"] = child_pipes(process, output)
        receipt["worker_launch_through_first_exit_observation_wall_ns"] = (
            receipt["pipe_capture"]["process_exit_observed_ns"]-child_started)
    except BaseException as error:
        receipt["controller_error"] = error_record(error)
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=LIMITS["terminate_grace_seconds"])
            except ProcessLookupError:
                pass
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
        if process is not None:
            process.wait()
        receipt["worker_exit_code"] = None if process is None else process.returncode
        receipt["worker_launch_through_wait_wall_ns"] = None if child_started is None else (
            time.perf_counter_ns()-child_started)
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["child_os_usage_complete_process"] = {
            "user_cpu_seconds": usage.ru_utime-usage_before.ru_utime,
            "system_cpu_seconds": usage.ru_stime-usage_before.ru_stime,
            "peak_rss_linux_kib": usage.ru_maxrss, "input_blocks": usage.ru_inblock-usage_before.ru_inblock,
            "output_blocks": usage.ru_oublock-usage_before.ru_oublock,
            "one_child_only": True}
        try:
            receipt["worker"] = json.loads(read(output/"worker"/"WORKER.json", 1048576))
            lines = read(output/"worker.stdout", 1048576).decode().splitlines()
            receipt["worker_terminal_measurement"] = json.loads(lines[-1]) if lines else None
        except BaseException as error:
            receipt["worker_read_error"] = error_record(error)
        try:
            unused, unused2, runners, after = preflight(args)
            receipt["source_post_identity"] = after
            receipt["source_unchanged"] = before is not None and before == after
            checker = load_verified("check_dyadic_evidence", runners["check_dyadic_evidence.py"])
            receipt["independent_trace_check"] = checker.check_complete(
                output/"worker", manifest["expected_calls"])
        except BaseException as error:
            receipt["postflight_or_trace_error"] = error_record(error)
        passed = (receipt["worker_exit_code"] == 0 and
            "controller_error" not in receipt and receipt.get("source_unchanged") is True and
            receipt.get("independent_trace_check", {}).get("status") ==
                "verified_complete_normal_trace" and
            (receipt.get("worker_terminal_measurement") or {}).get("trace_complete") is True)
        receipt["status"] = "passed_fixed_suite" if passed else "not_passed_or_interrupted"
        receipt["uncheckpointed_suffix_unknown"] = not passed
        receipt["finished_utc"] = datetime.now(timezone.utc).isoformat()
        receipt["controller_wall_since_early_script_import_ns"] = (
            time.perf_counter_ns()-SCRIPT_STARTED_NS)
        own = resource.getrusage(resource.RUSAGE_SELF)
        receipt["controller_os_usage_before_final_receipt"] = {
            "user_cpu_seconds": own.ru_utime, "system_cpu_seconds": own.ru_stime,
            "peak_rss_linux_kib": own.ru_maxrss, "input_blocks": own.ru_inblock,
            "output_blocks": own.ru_oublock}
        persist("FINAL.json", receipt)
    print(json.dumps({"status": receipt["status"], "receipt": str(output/"FINAL.json"),
                      "controller_wall_through_final_receipt_ns":
                          time.perf_counter_ns()-SCRIPT_STARTED_NS}))
    return 0 if receipt["status"] == "passed_fixed_suite" else 1


if __name__ == "__main__":
    raise SystemExit(main())
