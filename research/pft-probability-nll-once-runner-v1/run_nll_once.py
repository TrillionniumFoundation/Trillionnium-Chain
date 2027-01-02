"""One frozen execution of six NLL groups with retained inputs, outcomes and costs."""
import time
ENTRY = time.perf_counter_ns(), time.process_time_ns()
import argparse
from contextlib import contextmanager
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import traceback
import unittest

HERE = Path(__file__).resolve().parent
NLL_FREEZE = "eb026077d18342cf988bcdd0a9651c8da423d1327795cfe1ca275c22418d98ba"
COLD_PROGRAM = "9bf56f5dbfd545079a7a950828204a7d81eee4d3760b0e57fccccf01d582db6f"
LIMITS = {"wall_seconds": 600, "cpu_soft_seconds": 360, "cpu_hard_seconds": 365,
          "address_space_bytes": 2147483648, "file_bytes": 33554432,
          "minimum_output_free_bytes": 536870912}
TESTS = ["test_01_full_source_nonincrease_certificate", "test_02_identity_and_failed_sufficient_gate",
         "test_03_zero_total_weight_and_evaluate", "test_04_forged_counts_and_saved_operation_order",
         "test_05_quantized_row_mass_and_near_zero_interval",
         "test_06_budget_source_identity_and_cold_independence"]
THREAD_ENV = {x: "1" for x in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")}


def timing(start):
    return {"wall_ns": time.perf_counter_ns()-start[0], "cpu_ns": time.process_time_ns()-start[1]}


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short evidence write")
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": sha(raw)}


def verify(args):
    raw = (HERE/"RUNNER_SOURCE_FREEZE.json").read_bytes()
    if sha(raw) != args.freeze_sha256:
        raise ValueError("runner freeze identity")
    freeze = json.loads(raw)
    if freeze["limits"] != LIMITS or freeze["tests"] != TESTS or freeze["nll_freeze_sha256"] != NLL_FREEZE:
        raise ValueError("runner frozen contract")
    roots = {"runner": HERE, "source": Path(args.source_root).resolve()}
    verified = {}
    for row in freeze["files"]:
        path = Path(row["path"])
        if path.is_absolute() or ".." in path.parts or row["root"] not in roots:
            raise ValueError("source path")
        target = roots[row["root"]]/path
        with target.open("rb") as stream:
            content = stream.read(2097153)
        if len(content) != row["bytes"] or sha(content) != row["sha256"]:
            raise ValueError("source mismatch:"+str(target))
        verified[row["root"]+"/"+row["path"]] = row["sha256"]
    if sha((roots["source"]/"SOURCE_FREEZE.json").read_bytes()) != NLL_FREEZE:
        raise ValueError("NLL source freeze")
    return verified


def install_private(runtime, journal, state):
    original = runtime.isolated_reference
    @contextmanager
    def watched(*args, **kwargs):
        with original(*args, **kwargs) as pair:
            mapping, engine = pair
            state["private_reference_instances"] += 1
            for name, function, label, full in [
                ("contract", "validate_task", "private_stage1.validate_task", True),
                ("contract", "unpack", "private_stage1.unpack", False),
                ("task", "unpack", "private_stage1.unpack", False),
                ("task", "verify_result", "private_stage1.verify_result", True),
            ]:
                owner = mapping["pft_probability_"+name+"_v1"]
                if function not in vars(owner):
                    raise RuntimeError("private observer target absent:"+name+"."+function)
                journal.install(owner, function, label, full=full)
            journal.install(engine, "log_interval", "log_engine.log_interval", full=True)
            journal.event("private_reference_observers_installed",
                          instance=state["private_reference_instances"],
                          import_log2_series_precedes_hooks=True)
            yield pair
    runtime.isolated_reference = watched
    journal.hooks.append((runtime, "isolated_reference", original))


def install_cold(journal, args, state):
    original = subprocess.run
    def cold(command, *positional, **kwargs):
        if (type(command) is not list or len(command) != 10 or positional
                or command[:4] != [sys.executable, "-I", "-B", "-c"]
                or sha(command[4].encode()) != COLD_PROGRAM
                or kwargs != {"capture_output": True, "text": True, "timeout": 30, "check": True}):
            raise RuntimeError("unexpected cold command")
        if Path(command[5]).resolve() != Path(args.source_root).resolve() or command[9] != NLL_FREEZE:
            raise RuntimeError("cold source identity")
        if state["cold_observations"]:
            raise RuntimeError("exactly one frozen cold invocation")
        root = journal.output/"cold"
        root.mkdir()
        input_dir = Path(command[6])
        copied = {}
        for name in ("manifest.json", "result.json", "parent.json", "dataset.json", "partition.json",
                     "query.json", "changed_interval.py"):
            raw = (input_dir/name).read_bytes()
            if len(raw) > 2097152:
                raise ValueError("cold input budget")
            with (root/name).open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            copied[name] = {"bytes": len(raw), "sha256": sha(raw)}
        with (root/"ORIGINAL_PROGRAM.py").open("xb") as stream:
            stream.write(command[4].encode())
            stream.flush()
            os.fsync(stream.fileno())
        write(root/"LAUNCH.json", {"original_command": command, "kwargs": kwargs,
              "original_program_sha256": COLD_PROGRAM, "retained_inputs": copied,
              "wrapper_added_inside_cold_process": False})
        started, usage = clock(), resource.getrusage(resource.RUSAGE_CHILDREN)
        observation = {"started": True, "completed": False, "timeout_seconds": 30,
                       "cold_inner_counts_are_source_reported_not_individually_traced": True}
        state["cold_observations"].append(observation)
        try:
            result = original(command, **kwargs)
            observation["original_subprocess_returned"] = True
            report = json.loads(result.stdout)
            observation.update(completed=True, returncode=result.returncode, acceptance=report["acceptance"],
                               retained_report_sha256=sha(result.stdout.encode()),
                               source_reported_operation_observation=report["operation_observation"])
            with (root/"ACCEPTANCE_STDOUT.json").open("xb") as stream:
                stream.write(result.stdout.encode())
                stream.flush()
                os.fsync(stream.fileno())
            return result
        except BaseException as error:
            observation["failure"] = {"type": type(error).__name__, "message": str(error)}
            raise
        finally:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            observation.update(elapsed=timing(started),
                os_child_user_cpu_seconds=after.ru_utime-usage.ru_utime,
                os_child_system_cpu_seconds=after.ru_stime-usage.ru_stime,
                os_child_peak_rss_kib=after.ru_maxrss)
            write(root/"OBSERVATION.json", observation)
    subprocess.run = journal.wrap(cold, "external.original_cold_subprocess", full=True)
    journal.hooks.append((subprocess, "run", original))


def worker(args):
    start, output = clock(), Path(args.output)
    state = {"schema": "trnm.pft.nll-once-worker.v1", "status": "starting",
             "private_reference_instances": 0, "cold_observations": [], "phases": {},
             "science_retries": 0, "original_fixture_changed": False,
             "additional_consensus_credit": 0, "native_activation": False}
    journal, result = None, None
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_soft_seconds"], LIMITS["cpu_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["file_bytes"],)*2)
        phase = clock()
        state["source_before"] = verify(args)
        state["phases"]["source_before"] = timing(phase)
        sys.path.insert(0, str(HERE))
        phase = clock()
        from stage1_run_audit import Journal
        journal = Journal(output)
        state["phases"]["observer_import"] = timing(phase)
        root = Path(args.source_root).resolve()
        environment = {"PFT_STAGE1_ROOT": str(root/"dependencies/stage1"),
            "PFT_INTERVAL_MODULE": str(root/"dependencies/probability_interval_acceptance.py"),
            "PFT_ACCEPTANCE_FREEZE_SHA256": NLL_FREEZE,
            "PFT_BASE_MODULE": str(root/"dependencies/gaussian_decoupling_field.py"),
            "PFT_PROBABILITY_MODULE": str(root/"dependencies/gaussian_probability_field.py")}
        os.environ.update(environment)
        sys.path.insert(0, str(root))
        phase = clock()
        runtime = importlib.import_module("pft_probability_nll_runtime_v1")
        install_private(runtime, journal, state)
        exact = importlib.import_module("pft_probability_nll_exact_v1")
        for name in ("reference_count_error", "evaluate_bound"):
            journal.install(exact, name, "nll."+name, full=True)
        journal.install(exact.LogBounds, "enclose", "nll.LogBounds.enclose", full=True)
        journal.install(exact.Exact, "check", "nll.Exact.check", full=False)
        api = importlib.import_module("pft_probability_nll_acceptance_v1")
        journal.install(api, "accept_conditional_nll", "nll.accept_conditional_nll", full=True)
        journal.install(api, "acceptance_from_bound", "nll.acceptance_from_bound", full=True)
        tests = importlib.import_module("test_pft_probability_nll_acceptance_v1")
        sys.path.insert(0, str(root/"dependencies/stage1/scripts"))
        task = importlib.import_module("pft_probability_task_v1")
        journal.install(task, "execute_task", "stage1.execute_task", full=True)
        install_cold(journal, args, state)
        state["phases"]["new_suite_imports"] = timing(phase)
        journal.checkpoint("observers-ready")
        class Result(unittest.TextTestResult):
            def startTest(self, test):
                journal.test_id = test.id()
                journal.event("test_begin")
                super().startTest(test)
            def stopTest(self, test):
                super().stopTest(test)
                journal.event("test_end")
                journal.checkpoint("original-new-test-end")
                journal.test_id = None
            def addSubTest(self, test, subtest, error):
                journal.event("subtest", description=str(subtest), passed=error is None)
                super().addSubTest(test, subtest, error)
        suite = unittest.TestSuite(tests.ProbabilityNllAcceptanceTests(name) for name in TESTS)
        phase = clock()
        with (output/"UNITTEST.log").open("x") as log:
            result = unittest.TextTestRunner(stream=log, verbosity=2, resultclass=Result).run(suite)
        state["phases"]["original_new_six_groups"] = timing(phase)
        state["unittest"] = {"tests_run": result.testsRun, "errors": [(str(t), e) for t, e in result.errors],
            "failures": [(str(t), e) for t, e in result.failures], "skipped": [(str(t), e) for t, e in result.skipped],
            "expected_failures": len(result.expectedFailures), "unexpected_successes": len(result.unexpectedSuccesses)}
        counts = journal.counts
        state["frozen_plan_observed"] = (
            counts.get("stage1.execute_task", {}).get("original_invocations") == 9
            and counts.get("nll.accept_conditional_nll", {}).get("original_invocations") == 13
            and counts.get("nll.accept_conditional_nll", {}).get("original_returns") == 12
            and counts.get("nll.accept_conditional_nll", {}).get("original_raises") == 1
            and len(state["cold_observations"]) == 1
            and state["cold_observations"][0].get("completed")
            and state["cold_observations"][0].get("acceptance") == "certified")
        state["status"] = "passed" if (result.wasSuccessful() and result.testsRun == 6
            and not result.skipped and not result.expectedFailures and state["frozen_plan_observed"]) else "not-passed"
    except BaseException as error:
        state["status"] = "failed"
        state["failure"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        if journal is not None:
            try:
                journal.close()
            except BaseException as error:
                state["status"] = "evidence-finalization-failed"
                state["evidence_failure"] = str(error)
            journal.restore()
            state["audit"] = journal.snapshot()
            if journal.faults or journal.active:
                state["status"] = "evidence-incomplete"
        try:
            state["source_after"] = verify(args)
            state["source_unchanged"] = state.get("source_before") == state["source_after"]
            if not state["source_unchanged"]:
                state["status"] = "source-mismatch"
        except BaseException as error:
            state["source_unchanged"], state["source_after_error"] = False, str(error)
            state["status"] = "source-mismatch"
        state["worker_cost_before_final_receipt"] = timing(start)
        state["worker_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        state["unobserved_helpers_are_not_zero_work"] = True
        state["nested_times_must_not_be_added"] = True
        write(output/"WORKER_RESULT.json", state)
    return 0 if state["status"] == "passed" else 1


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-root", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--freeze-sha256", required=True)
    p.add_argument("--worker", action="store_true")
    args = p.parse_args()
    if args.worker:
        return worker(args)
    start, process = clock(), None
    output = Path(args.output).resolve()
    if output == HERE or output.is_relative_to(HERE) or output.is_relative_to(Path(args.source_root).resolve()):
        raise ValueError("output outside frozen source required")
    output.mkdir(parents=True, exist_ok=False)
    result = {"schema": "trnm.pft.nll-once-supervisor.v1", "status": "starting",
              "automatic_retry": False, "additional_consensus_credit": 0, "native_activation": False}
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        result["source_verification"] = verify(args)
        if os.statvfs(output).f_bavail*os.statvfs(output).f_frsize < LIMITS["minimum_output_free_bytes"]:
            raise RuntimeError("insufficient output reserve")
        environment = dict(os.environ, **THREAD_ENV, PYTHONDONTWRITEBYTECODE="1")
        command = [sys.executable, "-I", "-B", str(HERE/"run_nll_once.py"),
                   "--source-root", str(Path(args.source_root).resolve()),
                   "--output", str(output), "--freeze-sha256", args.freeze_sha256, "--worker"]
        result["command"] = command
        write(output/"SUPERVISOR_START.json", result)
        with (output/"WORKER_STDOUT.log").open("xb") as stdout, (output/"WORKER_STDERR.log").open("xb") as stderr:
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr, env=environment, start_new_session=True)
            process.wait(timeout=LIMITS["wall_seconds"])
    except BaseException as error:
        result["failure"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
        result["returncode"] = process.returncode if process else None
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(os_child_user_cpu_seconds=after.ru_utime-before.ru_utime,
                      os_child_system_cpu_seconds=after.ru_stime-before.ru_stime,
                      os_child_peak_rss_kib=after.ru_maxrss)
        if (output/"WORKER_RESULT.json").is_file():
            raw = (output/"WORKER_RESULT.json").read_bytes()
            result["worker"], result["worker_result_sha256"] = json.loads(raw), sha(raw)
        result["status"] = "passed" if (result["returncode"] == 0 and not result.get("failure")
            and result.get("worker", {}).get("status") == "passed") else "not-passed-or-interrupted"
        result["supervisor_cost_before_final_receipt"] = timing(start)
        result["retained_trace_suffix_unknown_if_incomplete"] = result["status"] != "passed"
        write(output/"SUPERVISOR_RESULT.json", result)
    print(json.dumps({"status": result["status"], "output": str(output)}, sort_keys=True))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
