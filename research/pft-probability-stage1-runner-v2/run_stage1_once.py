"""Version 2 buffered observation; unchanged frozen Stage1 six-group suite."""
import time
ENTRY = time.perf_counter_ns(), time.process_time_ns()
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import sys
import traceback
import types
import unittest

HERE = Path(__file__).resolve().parent
STAGE1_FREEZE = "31fe9af106d1d12edf76982af190e3f7dafb5e3767408163f1be23c29f9bf491"
STAGE1_FREEZE_PATH = "research/pft-probability-field-task-stage1-v1/SOURCE_FREEZE.json"
BASE_PIN = "a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad"
PROBABILITY_PIN = "b5ca7e5c9374ca30d13074b6492c43d1a3fa5a6354455e2c303e71614daeaa67"
RUNNER_NAMES = {"run_stage1_once.py", "run_stage1_cold.py", "stage1_run_audit.py",
                "stage1_run_support.py", "stage1_run_storage.py", "test_stage1_buffered_observer_v2.py", "RUNNER_SPEC.md", "RUNNER_STATIC_REVIEW.md", "RUNNER_STATIC_PARSE.json"}
TEST_METHODS = ["test_01_evaluate_and_independent_cold_reader",
    "test_02_global_raw_counts_and_exact_retention", "test_03_contract_partition_parent_and_discriminants",
    "test_04_false_local_normalization_and_false_counts", "test_05_zero_weight_zero_mass_and_unobserved_column",
    "test_06_rounding_budget_json_and_effect_separation"]
LIMITS = {"wall_seconds": 600, "cpu_seconds": 360, "address_space_bytes": 2*1024**3,
    "per_file_bytes": 32*1024**2, "managed_bytes": 256*1024**2, "single_capture_bytes": 8*1024**2,
    "audited_calls": 100000, "minimum_output_free_bytes": 512*1024**2}
THREAD_ENV = {name: "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                                   "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")}
IO_PROFILE = json.loads(r'''{"schema":"trnm.pft.stage1-observer-io-profile.v2","maximum_buffer_bytes":1048576,"maximum_event_payload_bytes":524288,"maximum_capture_payload_bytes":8388608,"maximum_trace_records":1000000,"maximum_trace_bytes":268435456,"maximum_checkpoint_bytes":8388608,"main_checkpoints":["observers-ready","each-original-test-end","process-finalization"],"cold_checkpoints":["process-finalization"],"buffer_pressure_writes_without_fsync":true,"per_event_or_capture_fsync":false,"checkpoint_trace_and_marker_fsync":true,"normal_close_does_not_resync_an_unchanged_trace":true,"hard_termination_uncheckpointed_suffix":"unknown-not-zero","maximum_segment_bytes":16777216,"maximum_segments":64}''')
STDLIB_IMPORT = {"wall_ns": time.perf_counter_ns()-ENTRY[0], "cpu_ns": time.process_time_ns()-ENTRY[1]}


def elapsed(start):
    return {"wall_ns": time.perf_counter_ns()-start[0], "cpu_ns": time.process_time_ns()-start[1]}


def measured(phases, name, invoke):
    start, returned = (time.perf_counter_ns(), time.process_time_ns()), False
    try:
        value = invoke()
        returned = True
        return value
    finally:
        phases[name] = {**elapsed(start), "returned": returned}


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = value
        return result
    def bad(value):
        raise ValueError("nonfinite_json")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short_evidence_write")
        stream.flush()
        os.fsync(stream.fileno())


def checked_file(path, pin, size=None):
    if not path.is_file() or not 0 < path.stat().st_size <= 2*1024**2:
        raise ValueError("source_file_budget:"+str(path))
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin or (size is not None and len(raw) != size):
        raise ValueError("source_identity:"+str(path))
    return raw


def verify_bundle(args):
    if re.fullmatch("[0-9a-f]{64}", args.freeze_sha256) is None:
        raise ValueError("runner_freeze_digest")
    raw = checked_file(HERE/"RUNNER_SOURCE_FREEZE.json", args.freeze_sha256)
    freeze = parse(raw)
    if (freeze["schema"] != "trnm.pft.stage1-once-runner-freeze.v2"
            or freeze["stage1_freeze_sha256"] != STAGE1_FREEZE
            or freeze["test_methods"] != TEST_METHODS or freeze["runtime_limits"] != LIMITS
            or freeze["thread_environment"] != THREAD_ENV or freeze["observer_io_profile"] != IO_PROFILE):
        raise ValueError("runner_freeze_identity")
    if {item["path"] for item in freeze["files"]} != RUNNER_NAMES or len(freeze["files"]) != len(RUNNER_NAMES):
        raise ValueError("runner_file_coverage")
    runner = {}
    for item in freeze["files"]:
        name = item["path"]
        content = checked_file(HERE/name, item["sha256"], item["bytes"])
        if len(content.splitlines()) != item["lines"] or (name.endswith(".py") and item["lines"] >= 500):
            raise ValueError("runner_source_lines")
        if hashlib.sha1(b"blob "+str(len(content)).encode()+b"\0"+content).hexdigest() != item["git_blob_sha"]:
            raise ValueError("runner_git_blob_identity")
        runner[name] = content
    root = Path(args.stage1_root).resolve()
    old_raw = checked_file(root/STAGE1_FREEZE_PATH, STAGE1_FREEZE)
    old = parse(old_raw)
    entries = [item for item in old["files"] if item["repository_path"] is not None]
    if len(entries) != 12 or len({item["repository_path"] for item in entries}) != 12:
        raise ValueError("stage1_file_coverage")
    stage1 = {STAGE1_FREEZE_PATH: old_raw}
    for item in entries:
        name = item["repository_path"]
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("stage1_relative_source_path")
        stage1[name] = checked_file(root/path, item["sha256"], item["bytes"])
    checked_file(Path(args.base_module), BASE_PIN)
    checked_file(Path(args.probability_module), PROBABILITY_PIN)
    return {"runner": runner, "stage1": stage1, "stage1_root": str(root), "freeze": freeze}


def load_checked(name, filename, sources):
    if name in sys.modules:
        raise RuntimeError("preloaded_runner_module:"+name)
    module = types.ModuleType(name)
    module.__file__, module.__package__ = str(HERE/filename), ""
    sys.modules[name] = module
    try:
        exec(compile(sources[filename], module.__file__, "exec"), module.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def leaf_tests(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from leaf_tests(test)
        else:
            yield test


def worker(args):
    out = Path(args.output)
    marker = parse((out/"SUPERVISOR_START.json").read_bytes())
    if marker["freeze_sha256"] != args.freeze_sha256:
        raise ValueError("worker_launch_binding")
    write_new(out/"WORKER_START.json", {"pid": os.getpid(), "parent_pid": os.getppid(),
        "freeze_sha256": args.freeze_sha256, "status": "started-not-yet-verified"})
    journal, support, held = None, None, []
    phases = {"stdlib_import": STDLIB_IMPORT}
    report = {"schema": "trnm.pft.stage1-once-worker.v2", "status": "failed", "automatic_retry": False,
              "model_quality_evaluated": False, "additional_consensus_credit": 0,
              "actual_consumer_use": "not-observed", "native_payment": "not-observed",
              "native_activation": False, "frozen_fixture_bytes_changed": False}
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        if sys.platform != "linux":
            raise RuntimeError("linux_resource_accounting_required")
        resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_seconds"], LIMITS["cpu_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"], LIMITS["address_space_bytes"]))
        resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["per_file_bytes"], LIMITS["per_file_bytes"]))
        os.environ.update(THREAD_ENV)
        bundle = measured(phases, "source_verification", lambda: verify_bundle(args))
        write_new(out/"SOURCE_CHECK.json", {"runner_freeze": args.freeze_sha256,
            "stage1_freeze": STAGE1_FREEZE, "stage1_files_checked": 13,
            "producer_dependencies": [BASE_PIN, PROBABILITY_PIN], "status": "verified"})
        storage = measured(phases, "storage_import", lambda: load_checked("stage1_run_storage", "stage1_run_storage.py", bundle["runner"]))
        if storage.IO_PROFILE != IO_PROFILE:
            raise RuntimeError("observer_io_profile_mismatch")
        audit = measured(phases, "audit_import", lambda: load_checked("stage1_run_audit", "stage1_run_audit.py", bundle["runner"]))
        support = measured(phases, "support_import", lambda: load_checked("stage1_run_support", "stage1_run_support.py", bundle["runner"]))
        journal = audit.Journal(out)
        measured(phases, "stage1_imports", lambda: support.load_stage1(bundle, journal))
        tests = measured(phases, "test_import", lambda: support.load_tests(bundle, journal, args, HERE))
        journal.checkpoint("observers-ready")
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(tests.ProbabilityTaskStage1Tests)
        names = [test._testMethodName for test in leaf_tests(suite)]
        if names != TEST_METHODS:
            raise RuntimeError("frozen_six_test_methods_mismatch")
        class Result(unittest.TextTestResult):
            def __init__(self, *values, **keywords):
                super().__init__(*values, **keywords)
                held.append(self)
            def startTest(self, test):
                journal.test_id = test.id()
                journal.event("test_begin", test=test.id())
                super().startTest(test)
            def stopTest(self, test):
                journal.event("test_end", test=test.id())
                super().stopTest(test)
                journal.checkpoint("test-end:"+test.id())
                journal.test_id = None
            def addSubTest(self, test, subtest, error):
                journal.event("subtest", test=test.id(), subtest=str(subtest), passed=error is None,
                              error_type=error[0].__name__ if error else None,
                              message=str(error[1]) if error else None)
                super().addSubTest(test, subtest, error)
        def run_suite():
            with (out/"UNITTEST.log").open("x", encoding="utf-8") as stream:
                runner = unittest.TextTestRunner(stream=stream, verbosity=2, resultclass=Result)
                try:
                    return runner.run(suite)
                finally:
                    stream.flush()
                    os.fsync(stream.fileno())
        result = measured(phases, "original_six_groups", run_suite)
        snapshot = journal.snapshot()
        combined = support.aggregate_processes(snapshot)
        counts = combined["counts"]
        required = {"stage1.task.execute_task": 8, "stage1.task.verify_result": 12,
                    "producer.probability.responsibility_counts": 14,
                    "producer.probability.merge_counts": 7, "producer.probability.update_from_counts": 7,
                    "producer.probability.probability_outputs": 8}
        planned_observed = all(counts.get(name, {}).get("original_invocations") == expected for name, expected in required.items())
        cold_ok = len(snapshot["cold_observations"]) == 1 and snapshot["cold_observations"][0].get("child_receipt", {}).get("status") == "passed"
        report.update(planned_invocations=required, planned_invocations_observed=planned_observed,
                      combined_call_observation=combined, cold_process_complete=cold_ok)
        if (result.wasSuccessful() and result.testsRun == 6 and not result.skipped and not result.expectedFailures
                and not result.unexpectedSuccesses and not snapshot["audit_faults"] and not snapshot["incomplete_calls"]
                and planned_observed and cold_ok):
            report["status"] = "passed"
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error),
                          "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__))}
    finally:
        if held:
            result = held[-1]
            report["unittest"] = {"tests_run": result.testsRun,
                "errors": [(str(test), text) for test, text in result.errors],
                "failures": [(str(test), text) for test, text in result.failures],
                "skipped": [(str(test), text) for test, text in result.skipped],
                "expected_failures": [(str(test), text) for test, text in result.expectedFailures],
                "unexpected_successes": [str(test) for test in result.unexpectedSuccesses]}
        else:
            report["unittest"] = {"tests_run": 0, "suite_completion_not_retained": True}
        if journal is not None:
            try:
                journal.restore()
                try:
                    journal.close()
                finally:
                    report["audit"] = journal.snapshot()
                    if support is not None:
                        report["combined_call_observation"] = support.aggregate_processes(report["audit"])
                if not report["audit"]["trace_storage"]["normal_terminal_trace_complete"]:
                    report["status"] = "failed"
            except BaseException as error:
                report["status"] = "failed"
                report["audit_finalization_error"] = {"type": type(error).__name__, "message": str(error)}
        child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        report.update(phases=phases, worker_self_before_final_receipt=elapsed(ENTRY),
            reaped_child_user_cpu_seconds=child_after.ru_utime-child_before.ru_utime,
            reaped_child_system_cpu_seconds=child_after.ru_stime-child_before.ru_stime,
            worker_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            worker_final_receipt_encoding_excluded=True,
            nested_and_os_child_cpu_observations_must_not_be_double_counted=True)
    try:
        write_new(out/"WORKER_RESULT.json", report)
    except BaseException as error:
        print(json.dumps({"kind": "worker_result_persistence_failed", "report": report,
                          "error_type": type(error).__name__, "message": str(error)}, sort_keys=True), file=sys.stderr, flush=True)
        return 2
    print(json.dumps({"status": report["status"], "tests_run": report["unittest"]["tests_run"]}), flush=True)
    return 0 if report["status"] == "passed" else 1


def supervisor(args):
    requested = Path(args.output)
    if not requested.is_absolute():
        raise ValueError("fresh_absolute_output_required")
    out, stage = requested.resolve(), Path(args.stage1_root).resolve()
    if out == HERE or HERE in out.parents or out == stage or stage in out.parents:
        raise ValueError("output_must_be_outside_frozen_sources")
    out.mkdir(exist_ok=False)
    write_new(out/"SUPERVISOR_START.json", {"freeze_sha256": args.freeze_sha256,
        "stage1_freeze": STAGE1_FREEZE, "pid": os.getpid(), "automatic_retry": False, "runtime_limits": LIMITS})
    report = {"schema": "trnm.pft.stage1-once-supervisor.v2", "status": "failed", "worker_started": False,
              "timed_out": False, "automatic_retry": False, "freeze_sha256": args.freeze_sha256}
    process = None
    try:
        if sys.platform != "linux":
            raise RuntimeError("linux_resource_accounting_required")
        measured(report, "source_verification", lambda: verify_bundle(args))
        free = shutil.disk_usage(out).free
        report["output_free_bytes"] = free
        if free < LIMITS["minimum_output_free_bytes"]:
            raise RuntimeError("output_storage_budget")
        command = [sys.executable, "-I", "-B", str(HERE/"run_stage1_once.py"), "--worker",
            "--output", str(out), "--freeze-sha256", args.freeze_sha256, "--stage1-root", str(stage),
            "--base-module", str(Path(args.base_module).resolve()),
            "--probability-module", str(Path(args.probability_module).resolve())]
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        with (out/"WORKER_STDOUT.log").open("xb") as stdout, (out/"WORKER_STDERR.log").open("xb") as stderr:
            start = time.perf_counter_ns(), time.process_time_ns()
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
            report["worker_started"], report["worker_pid"] = True, process.pid
            try:
                returncode = process.wait(timeout=LIMITS["wall_seconds"])
            except subprocess.TimeoutExpired:
                report["timed_out"] = True
                os.killpg(process.pid, signal.SIGKILL)
                returncode = process.wait(timeout=10)
            finally:
                report["complete_worker_wall_ns"] = time.perf_counter_ns()-start[0]
                report["launcher_self_cpu_ns_during_worker"] = time.process_time_ns()-start[1]
                after = resource.getrusage(resource.RUSAGE_CHILDREN)
                report["os_reaped_child_user_cpu_seconds"] = after.ru_utime-before.ru_utime
                report["os_reaped_child_system_cpu_seconds"] = after.ru_stime-before.ru_stime
                report["os_reaped_child_peak_rss_kib"] = after.ru_maxrss
                for stream in (stdout, stderr):
                    stream.flush()
                    os.fsync(stream.fileno())
        report["returncode"] = returncode
        path = out/"WORKER_RESULT.json"
        if path.exists() and 0 < path.stat().st_size <= 8*1024**2:
            raw = path.read_bytes()
            outcome = parse(raw)
            report["worker_report_sha256"] = hashlib.sha256(raw).hexdigest()
            report["worker_status"] = outcome.get("status")
            report["tests_run"] = outcome.get("unittest", {}).get("tests_run")
            if returncode == 0 and not report["timed_out"] and outcome.get("status") == "passed" and report["tests_run"] == 6:
                report["status"] = "passed"
        else:
            report["worker_status"] = "missing-or-incomplete"
    except BaseException as error:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=10)
        report["error"] = {"type": type(error).__name__, "message": str(error),
                          "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__))}
    report.update(launcher_before_final_receipt=elapsed(ENTRY),
                  launcher_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  launcher_receipt_encoding_and_interpreter_startup_excluded=True,
                  os_child_and_nested_worker_cpu_must_not_be_added=True)
    try:
        write_new(out/"SUPERVISOR_RESULT.json", report)
    except BaseException as error:
        print(json.dumps({"kind": "supervisor_result_persistence_failed", "report": report,
                          "error_type": type(error).__name__, "message": str(error)}, sort_keys=True), file=sys.stderr, flush=True)
        return 2
    print(json.dumps(report, sort_keys=True), flush=True)
    return 0 if report["status"] == "passed" else 1


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "freeze-sha256", "stage1-root", "base-module", "probability-module"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args()


if __name__ == "__main__":
    try:
        options = arguments()
        raise SystemExit(worker(options) if options.worker else supervisor(options))
    except Exception as error:
        print(json.dumps({"status": "refused-before-or-at-worker-start", "type": type(error).__name__,
                          "message": str(error)}), file=sys.stderr, flush=True)
        raise SystemExit(2)
