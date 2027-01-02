"""Run the complete Worker cohort with explicit journal, shell and named-clock source views.

Every original test method and current source fence remains mandatory. Four
journal, six shell-reader and one named-clock module use their reviewed source stages;
their receipts identify those stages and never claim current native execution.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import nullcontext
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import time
import traceback
import unittest

ROOT = Path(__file__).resolve().parents[2]
SELF = 'hia/tools/worker_suite_current_journal_observer_v1.py'
LOADED = Path(__file__).read_bytes()
sys.path.insert(0, str(ROOT))
from hia.tools.component_partition import ObservedResult, flatten, select_cases
from hia.tools import worker_runtime_profile_current_v3 as worker_runtime_profile
from hia.tests import worker_journal_historical_views_v1 as journal_views
from hia.tests import worker_shell_historical_views_v1 as shell_views
from hia.tools import worker_journal_observer_current_v1 as journal_observer
from hia.tests import worker_clock_named29_historical_view_v1 as clock_views

SCHEMA = "trnm.hia.worker-suite-current-journal-process.v1"
MAX_PROCESSES = 2


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def checksum(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    with Path(path).open("xb") as stream:
        stream.write(encoded(value))
        stream.flush()
        os.fsync(stream.fileno())


def head():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def issues(rows):
    return [{"id": test.id(), "display": str(test), "detail": detail}
            for test, detail in rows]


def result_record(result):
    return {"run": result.testsRun,
            "started": result.started_tests, "finished": result.finished_tests,
            "failures": issues(result.failures), "errors": issues(result.errors),
            "skipped": issues(result.skipped), "expected_failures": issues(result.expectedFailures),
            "unexpected_successes": [{"id": test.id(), "display": str(test)}
                                     for test in result.unexpectedSuccesses],
            "successful": result.wasSuccessful()}


def complete(record, selected):
    return (type(record["run"]) is int and record["run"] == len(selected)
            and len(record["started"]) == len(record["finished"]) == len(selected)
            and sorted(record["started"]) == sorted(record["finished"]) == sorted(selected))


def load_selected_suite(module, selected):
    """Apply the module's original load_tests lifecycle before exact selection."""
    loader = unittest.TestLoader()
    discovered = loader.loadTestsFromName(module)
    need(not loader.errors, "Worker module load_tests failed: " + repr(loader.errors))
    suite = select_cases(discovered, selected)
    actual = list(flatten(suite))
    need([test.id() for test in actual] == selected,
         "Worker loader changed the selected test roster")
    need(all(type(test).__module__ == module for test in actual),
         "Worker loader changed a selected module")
    return suite


def run_child(request_path):
    from hia.tools import qualify

    raw = request_path.read_bytes()
    request = json.loads(raw)
    receipt_path = request_path.parent / "receipt.json"
    started = time.monotonic()
    receipt = {"schema": SCHEMA, "request_sha256": checksum(raw),
               "nonce": request["nonce"], "module": request["module"], "pid": os.getpid(),
               "selected": request["selected"], "source_set_sha256": request["source_set_sha256"],
               "git_head": request["git_head"], "execution_completed": False}
    code = 1
    try:
        need(not sys.flags.optimize and os.environ.get("PYTHONOPTIMIZE") in (None, "", "0"),
             "Worker qualification refuses optimized Python")
        need(request["schema"] == SCHEMA, "Unexpected worker request schema")
        runtime_request = request.get("runtime_profile")
        if runtime_request is not None:
            need(request["module"] == worker_runtime_profile.MODULE,
                 "Isolated runtime requested for an unrelated Worker module")
            receipt["runtime_profile"] = {"before": worker_runtime_profile.observe_child(runtime_request)}
        source_raw = Path(request["source_map"]).read_bytes()
        need(checksum(source_raw) == request["source_set_sha256"], "Worker source-map bytes differ")
        before = json.loads(source_raw)
        need(qualify.sources() == before and head() == request["git_head"],
             "Worker checkout differs before execution")

        historical_view = None
        if request["module"] in journal_views.MODULE_STAGES:
            marker = request.get("journal_historical_view")
            need(type(marker) is dict and set(marker) == {"stage", "output"}
                 and type(marker["stage"]) is int
                 and marker["stage"] == journal_views.MODULE_STAGES[request["module"]]
                 and marker["output"] == str(request_path.parent / "journal-historical-view"),
                 "Worker historical journal request differs")
            historical_view = journal_views.prepare(ROOT, Path(marker["output"]), request["module"])
            receipt["journal_historical_view"] = historical_view
        else:
            need("journal_historical_view" not in request,
                 "Historical journal view requested for an unrelated module")

        shell_view = None
        need(not set(journal_views.MODULE_STAGES).intersection(shell_views.MODULE_STAGES),
             "Historical source module domains overlap")
        if request["module"] in shell_views.MODULE_STAGES:
            marker = request.get("shell_historical_view")
            need(type(marker) is dict and set(marker) == {"stage", "output"}
                 and type(marker["stage"]) is str
                 and marker["stage"] == shell_views.MODULE_STAGES[request["module"]]
                 and marker["output"] == str(request_path.parent / "shell-historical-view"),
                 "Worker historical shell request differs")
            shell_view = shell_views.prepare(ROOT, Path(marker["output"]), request["module"])
            receipt["shell_historical_view"] = shell_view
        else:
            need("shell_historical_view" not in request,
                 "Historical shell view requested for an unrelated module")

        clock_view = None
        need(clock_views.MODULE not in set(journal_views.MODULE_STAGES) | set(shell_views.MODULE_STAGES),
             "Historical named-clock module domain overlaps")
        if request["module"] == clock_views.MODULE:
            marker = request.get("clock_historical_view")
            need(type(marker) is dict and set(marker) == {"stage", "output"}
                 and type(marker["stage"]) is str and marker["stage"] == clock_views.STAGE
                 and marker["output"] == str(request_path.parent / "clock-historical-view"),
                 "Worker historical named-clock request differs")
            need(sorted(request["selected"]) == sorted(clock_views.METHODS),
                 "Complete original thirteen-method clock domain required")
            clock_view = clock_views.prepare(ROOT, Path(marker["output"]), request["module"])
            receipt["clock_historical_view"] = clock_view
        else:
            need("clock_historical_view" not in request,
                 "Historical named-clock view requested for an unrelated module")

        def action():
            context = (journal_views.activate(historical_view, root=ROOT, module=request["module"])
                       if historical_view is not None else
                       shell_views.activate(shell_view, root=ROOT, module=request["module"])
                       if shell_view is not None else
                       clock_views.activate(clock_view, root=ROOT, module=request["module"])
                       if clock_view is not None else nullcontext())
            with context:
                suite = load_selected_suite(request["module"], request["selected"])
                actual = list(flatten(suite))
                need([test.id() for test in actual] == request["selected"],
                     "Worker loader changed the selected test roster")
                need(all(type(test).__module__ == request["module"] for test in actual),
                     "Worker loader changed a selected module")
                return unittest.TextTestRunner(stream=sys.stderr, verbosity=2,
                                               resultclass=ObservedResult).run(suite)

        if request["module"] in journal_observer.MODULE_FACTORIES:
            receipt["journal_native_observation"] = journal_observer.context_record(before, request["module"])
            result, builds, calls, linked = journal_observer.observe_suite(
                before, action, module_name=request["module"])
        else:
            result, builds, calls, linked = qualify.observe_suite(before, action)
        record = result_record(result)
        if runtime_request is not None:
            receipt["runtime_profile"]["after"] = worker_runtime_profile.observe_child(runtime_request)
        stable = qualify.sources() == before and head() == request["git_head"]
        receipt.update({"execution_completed": True, "result": record,
                        "source_unchanged": stable, "all_selected_completed": complete(record, request["selected"]),
                        "builds": builds, "linked_builds": list(linked.values()),
                        "calls": [{"backend": b, "outcome": s, "count": n}
                                  for (b, s), n in sorted(calls.items())]})
        code = 0 if record["successful"] and stable and receipt["all_selected_completed"] else 1
    except BaseException:
        receipt["exception"] = traceback.format_exc()
        sys.stderr.write(receipt["exception"])
        sys.stderr.flush()
    receipt["wall_seconds"] = time.monotonic() - started
    receipt["exit_code"] = code
    write_new(receipt_path, receipt)
    return code


class StoredTest:
    def __init__(self, identity, display=None):
        self.identity = identity
        self.display = identity if display is None else display

    def id(self):
        return self.identity

    def __str__(self):
        return self.display


def validate_receipt(receipt, request, request_sha256, pid, returncode, sources):
    """Refuse missing, stale, incomplete or unbound process observations."""
    from hia.tools import qualify

    need(type(receipt) is dict and receipt.get("schema") == SCHEMA, "Malformed worker receipt")
    for key in ("nonce", "module", "selected", "source_set_sha256", "git_head"):
        need(receipt.get(key) == request[key], "Worker receipt differs: " + key)
    need(type(receipt.get("pid")) is int and receipt["pid"] == pid, "Worker process identity differs")
    need(receipt.get("request_sha256") == request_sha256, "Worker request bytes differ")
    need(type(returncode) is int and type(receipt.get("exit_code")) is int
         and receipt["exit_code"] == returncode, "Worker exit identity differs")
    wall = receipt.get("wall_seconds")
    need(type(wall) in (int, float) and math.isfinite(wall) and wall >= 0, "Invalid worker duration")
    need(receipt.get("execution_completed") is True, "Worker execution did not complete: " + str(receipt.get("exception")))
    need(receipt.get("source_unchanged") is True, "Worker sources changed during execution")
    result = receipt.get("result")
    need(type(result) is dict and set(result) == {
        "run", "started", "finished", "failures", "errors", "skipped", "expected_failures",
        "unexpected_successes", "successful"}, "Malformed worker unittest result")
    need(type(result["run"]) is int and result["run"] >= 0, "Invalid worker test count")
    for key in ("started", "finished"):
        need(type(result[key]) is list and all(type(item) is str for item in result[key]),
             "Malformed worker completion records")
        need(len(result[key]) == len(set(result[key]))
             and set(result[key]) <= set(request["selected"]), "Unexpected worker completion identities")
    for key in ("failures", "errors", "skipped", "expected_failures", "unexpected_successes"):
        rows = result[key]
        fields = {"id", "display"} if key == "unexpected_successes" else {"id", "display", "detail"}
        need(type(rows) is list and all(type(row) is dict and set(row) == fields
             and all(type(value) is str for value in row.values()) for row in rows),
             "Malformed worker diagnostic records")
    successful = not (result["failures"] or result["errors"] or result["unexpected_successes"])
    need(type(result["successful"]) is bool and result["successful"] == successful,
         "Worker success disagrees with actual diagnostics")
    completed = complete(result, request["selected"])
    need(type(receipt.get("all_selected_completed")) is bool
         and receipt["all_selected_completed"] == completed, "Worker completion claim differs")
    need(returncode == (0 if successful and completed else 1), "Worker exit disagrees with test result")
    for key in ("builds", "linked_builds", "calls"):
        need(type(receipt.get(key)) is list, "Missing worker native observations")
    for build in receipt["builds"]:
        qualify.validate_build_provenance(build, sources)
        qualify._sha256(build.get("artifact_sha256"))
    for build in receipt["linked_builds"]:
        journal_observer.validate_linked_build(build, sources, module_name=request["module"])
    if request["module"] in journal_observer.MODULE_FACTORIES:
        need(receipt.get("journal_native_observation") == journal_observer.context_record(sources, request["module"]),
             "Complete current journal observer binding differs")
    else:
        need("journal_native_observation" not in receipt, "Journal observer attached to another consumer")
    for call in receipt["calls"]:
        need(type(call) is dict and set(call) == {"backend", "outcome", "count"}
             and call["backend"] in (*qualify.EMITTERS, "mixed") and type(call["outcome"]) is str
             and type(call["count"]) is int and call["count"] > 0, "Malformed worker native-call count")
    if request["module"] in journal_views.MODULE_STAGES:
        marker = request.get("journal_historical_view")
        need(type(marker) is dict and set(marker) == {"stage", "output"}
             and type(marker["stage"]) is int
             and marker["stage"] == journal_views.MODULE_STAGES[request["module"]],
             "Worker historical journal request binding differs")
        view = receipt.get("journal_historical_view")
        need(type(view) is dict and view.get("view") == str(Path(marker["output"]) / "source"),
             "Worker historical journal fixture path differs")
        journal_views.verify(view, root=ROOT, module=request["module"])
        need(not receipt["builds"] and not receipt["linked_builds"] and not receipt["calls"],
             "Historical journal source controls reported native execution")
    else:
        need("journal_historical_view" not in request and "journal_historical_view" not in receipt,
             "Unexpected historical journal observation")
    if request["module"] in shell_views.MODULE_STAGES:
        marker = request.get("shell_historical_view")
        need(type(marker) is dict and set(marker) == {"stage", "output"}
             and type(marker["stage"]) is str
             and marker["stage"] == shell_views.MODULE_STAGES[request["module"]],
             "Worker historical shell request binding differs")
        view = receipt.get("shell_historical_view")
        need(type(view) is dict and view.get("view") == str(Path(marker["output"]) / "source"),
             "Worker historical shell fixture path differs")
        shell_views.verify(view, root=ROOT, module=request["module"])
        need(sorted(view["original_method_ids"]) == sorted(request["selected"]),
             "Worker historical shell original method domain differs")
        need(not receipt["builds"] and not receipt["linked_builds"] and not receipt["calls"],
             "Historical shell source controls reported native execution")
    else:
        need("shell_historical_view" not in request and "shell_historical_view" not in receipt,
             "Unexpected historical shell observation")
    if request["module"] == clock_views.MODULE:
        marker = request.get("clock_historical_view")
        need(type(marker) is dict and set(marker) == {"stage", "output"}
             and type(marker["stage"]) is str and marker["stage"] == clock_views.STAGE,
             "Worker historical named-clock request binding differs")
        view = receipt.get("clock_historical_view")
        need(type(view) is dict and view.get("view_root") == str(Path(marker["output"]) / "source"),
             "Worker historical named-clock fixture path differs")
        clock_views.verify(view, root=ROOT, module=request["module"])
        need(sorted(view["methods"]) == sorted(request["selected"])
             and sorted(request["selected"]) == sorted(clock_views.METHODS),
             "Worker historical named-clock original method domain differs")
        need(not receipt["builds"] and not receipt["linked_builds"] and not receipt["calls"],
             "Historical named-clock source controls reported native execution")
    else:
        need("clock_historical_view" not in request and "clock_historical_view" not in receipt,
             "Unexpected historical named-clock observation")
    return receipt


def aggregate_result():
    result = unittest.TestResult()
    result.started_tests, result.finished_tests = [], []
    return result


def merge_result(target, record):
    target.testsRun += record["run"]
    target.started_tests.extend(record["started"])
    target.finished_tests.extend(record["finished"])
    for key, attribute in (("failures", "failures"), ("errors", "errors"), ("skipped", "skipped"),
                           ("expected_failures", "expectedFailures")):
        getattr(target, attribute).extend((StoredTest(row["id"], row["display"]), row["detail"])
                                          for row in record[key])
    target.unexpectedSuccesses.extend(StoredTest(row["id"], row["display"])
                                     for row in record["unexpected_successes"])


def stop_owned(processes):
    """Only terminate the process groups created by this controller."""
    for process in processes:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    deadline = time.monotonic() + 5
    for process in processes:
        if process.poll() is not None:
            continue
        try:
            process.wait(timeout=max(0.01, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()


def run_parallel_suite(suite, sources, git_head, output, *, environ=None):
    """Run every selected module once, retaining observations from both processes."""
    cases = list(flatten(suite))
    identities = [test.id() for test in cases]
    need(len(identities) == len(set(identities)), "Duplicate selected test identity")
    grouped = defaultdict(list)
    for test in cases:
        grouped[type(test).__module__].append(test.id())
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    source_path = output / "sources.json"
    write_new(source_path, sources)
    source_hash = checksum(source_path.read_bytes())
    nonce = secrets.token_hex(24)
    plan = {"schema": SCHEMA, "nonce": nonce, "max_processes": MAX_PROCESSES,
            "git_head": git_head, "source_set_sha256": source_hash,
            "selected": identities, "modules": dict(sorted(grouped.items()))}
    write_new(output / "plan.json", plan)
    pending = sorted(grouped, key=lambda name: (-len(grouped[name]), name))
    result, builds, calls, linked = aggregate_result(), [], Counter(), {}
    active, summaries = [], []
    started = time.monotonic()
    child_env = dict(os.environ if environ is None else environ)
    try:
        while pending or active:
            while pending and len(active) < MAX_PROCESSES:
                module = pending.pop(0)
                directory = output / module.replace(".", "_")
                directory.mkdir()
                request = {"schema": SCHEMA, "nonce": nonce, "module": module,
                           "selected": grouped[module], "git_head": git_head,
                           "source_map": str(source_path), "source_set_sha256": source_hash}
                if module in journal_views.MODULE_STAGES:
                    request["journal_historical_view"] = {
                        "stage": journal_views.MODULE_STAGES[module],
                        "output": str(directory / "journal-historical-view")}
                if module in shell_views.MODULE_STAGES:
                    request["shell_historical_view"] = {
                        "stage": shell_views.MODULE_STAGES[module],
                        "output": str(directory / "shell-historical-view")}
                if module == clock_views.MODULE:
                    request["clock_historical_view"] = {
                        "stage": clock_views.STAGE,
                        "output": str(directory / "clock-historical-view")}
                runtime = worker_runtime_profile.prepare(module, child_env, directory,
                    root=ROOT, source_map=sources, expected_head=git_head)
                if runtime is not None:
                    request["runtime_profile"] = runtime["child_request"]
                request_path = directory / "request.json"
                write_new(request_path, request)
                stdout = (directory / "stdout.txt").open("xb")
                stderr = (directory / "stderr.txt").open("xb")
                try:
                    binding = worker_runtime_profile.launch(
                        [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", str(request_path)],
                        cwd=ROOT, environment=child_env, stdout=stdout, stderr=stderr, runtime=runtime)
                    process = binding.process
                except BaseException:
                    stdout.close()
                    stderr.close()
                    raise
                active.append((process, stdout, stderr, request, request_path, binding))
            finished = [item for item in active if item[0].poll() is not None]
            if not finished:
                time.sleep(0.05)
                continue
            for item in finished:
                active.remove(item)
                process, stdout, stderr, request, request_path, binding = item
                stdout.close()
                stderr.close()
                receipt_path = request_path.parent / "receipt.json"
                summary = {"module": request["module"], "pid": binding.pid,
                           "returncode": process.returncode,
                           "request": str(request_path.relative_to(output)),
                           "stdout": str((request_path.parent / "stdout.txt").relative_to(output)),
                           "stderr": str((request_path.parent / "stderr.txt").relative_to(output)),
                           "receipt": str(receipt_path.relative_to(output))}
                try:
                    raw = receipt_path.read_bytes()
                    receipt = json.loads(raw)
                    runtime_observation = binding.validate(receipt)
                    if runtime_observation is not None:
                        summary["runtime_profile"] = runtime_observation
                        summary["launcher_pid"] = process.pid
                    observed = validate_receipt(receipt, request,
                        checksum(request_path.read_bytes()), binding.pid, process.returncode, sources)
                    if "journal_historical_view" in observed:
                        summary["journal_historical_view"] = {
                            "stage": observed["journal_historical_view"]["stage"],
                            "current_journal": observed["journal_historical_view"]["current_journal"],
                            "historical_journal": observed["journal_historical_view"]["historical_journal"],
                            "current_native_qualified": False}
                    if "shell_historical_view" in observed:
                        summary["shell_historical_view"] = {
                            "stage": observed["shell_historical_view"]["stage"],
                            "original_method_ids": observed["shell_historical_view"]["original_method_ids"],
                            "current_native_qualified": False}
                    if "clock_historical_view" in observed:
                        summary["clock_historical_view"] = {
                            "stage": observed["clock_historical_view"]["stage"],
                            "historical_anchor": observed["clock_historical_view"]["historical_anchor"]["anchor"],
                            "original_method_ids": observed["clock_historical_view"]["methods"],
                            "current_native_qualified": False}
                    if "journal_native_observation" in observed:
                        summary["journal_native_observation"] = observed["journal_native_observation"]
                    merge_result(result, observed["result"])
                    builds.extend(observed["builds"])
                    for build in observed["linked_builds"]:
                        linked[checksum(encoded(build))] = build
                    for call in observed["calls"]:
                        calls[(call["backend"], call["outcome"])] += call["count"]
                    summary.update({"receipt_sha256": checksum(raw), "validated": True,
                                    "tests_run": observed["result"]["run"],
                                    "wall_seconds": observed["wall_seconds"]})
                except Exception:
                    detail = traceback.format_exc()
                    result.errors.append((StoredTest("worker-process:" + request["module"]), detail))
                    summary.update({"validated": False, "error": detail})
                finally:
                    binding.close()
                summaries.append(summary)
                sys.stderr.write("Worker process " + request["module"] + ": "
                    + ("observed" if summary["validated"] else "FAILED")
                    + ", exit=" + str(process.returncode) + "\n")
                sys.stderr.flush()
    finally:
        stop_owned([item[0] for item in active])
        for _, stdout, stderr, _, _, binding in active:
            stdout.close()
            stderr.close()
            binding.close()
    observation = {"schema": SCHEMA, "nonce": nonce, "max_processes": MAX_PROCESSES,
                   "selected": identities, "source_set_sha256": source_hash,
                   "git_head": git_head, "modules": summaries,
                   "wall_seconds": time.monotonic() - started,
                   "all_process_receipts_validated": len(summaries) == len(grouped)
                        and all(item["validated"] for item in summaries)}
    write_new(output / "processes.json", observation)
    return result, builds, calls, linked, observation


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--worker":
        raise SystemExit("Expected --worker REQUEST.json")
    raise SystemExit(run_child(Path(sys.argv[2])))
