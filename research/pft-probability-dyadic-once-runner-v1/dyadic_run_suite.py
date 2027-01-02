"""Run the six original tests once in the fresh worker; no target imports here."""
import json
from pathlib import Path
import platform
import resource
import sys
import unittest

from dyadic_run_journal import AuditFault, Journal, clock, elapsed, encode, error_record
from dyadic_run_budget import BudgetObserver


class TestTranscript:
    def __init__(self, journal):
        self.journal, self.parts, self.bytes = journal, [], 0

    def write(self, text):
        raw = text.encode("utf-8")
        if self.bytes+len(raw) > 1048576:
            raise AuditFault("unittest_transcript_budget")
        self.journal.event("unittest_output", text=text)
        self.parts.append(text)
        self.bytes += len(raw)
        return len(text)

    def flush(self):
        pass

    def persist(self):
        raw = "".join(self.parts).encode("utf-8")
        self.journal.persist_new(self.journal.output/"TEST_OUTPUT.txt", raw)


def cases_match(journal, expected):
    names = ("quantize_row", "to_record", "verify_row")
    for case in expected["cases"]:
        observed = journal.cases.get(case["name"], {})
        for name in names:
            row = observed.get(name, {})
            projection = {"attempts": row.get("original_invocations", 0),
                          "returns": row.get("original_returns", 0),
                          "raises": row.get("original_raises", 0)}
            if projection != case[name]:
                return False
        statuses = journal.verification_status.get(case["name"], {})
        if {key: statuses.get(key, 0) for key in case["verification_status"]} != (
                case["verification_status"]) or set(statuses)-set(case["verification_status"]):
            return False
        failures = journal.budget_observer.case_failures.get(
            case["name"], {"attempts": 0, "budget_rejections": 0})
        if failures != case["budget_fail"]:
            return False
    return set(journal.cases) == {case["name"] for case in expected["cases"]}


def result_class(journal, state):
    class RecordedResult(unittest.TextTestResult):
        def startTest(self, test):
            journal.case = test._testMethodName
            self.current_start = clock()
            journal.event("test_begin", name=journal.case)
            super().startTest(test)

        def outcome(self, test, status, error=None):
            row = {"name": test._testMethodName, "status": status}
            if error is not None:
                row["exception_capture"] = journal.capture(
                    None, "test_exception:"+row["name"], error_record(error[1]))
            state["cases"].append(row)
            journal.event("test_outcome", **row)

        def addSuccess(self, test):
            self.outcome(test, "passed")
            super().addSuccess(test)

        def addFailure(self, test, error):
            self.outcome(test, "assertion_failed", error)
            super().addFailure(test, error)

        def addError(self, test, error):
            self.outcome(test, "error", error)
            super().addError(test, error)

        def addSkip(self, test, reason):
            self.outcome(test, "skipped")
            journal.event("test_skip_reason", reason=reason)
            super().addSkip(test, reason)

        def addSubTest(self, test, subtest, error):
            journal.event("subtest_outcome", description=str(subtest),
                          status="passed" if error is None else "failed")
            if error is not None:
                journal.capture(None, "subtest_exception", error_record(error[1]))
            super().addSubTest(test, subtest, error)

        def stopTest(self, test):
            super().stopTest(test)
            if not any(row["name"] == test._testMethodName for row in state["cases"]):
                self.outcome(test, "completed_without_success_record")
            journal.event("test_end", name=test._testMethodName,
                          cost_including_observation=elapsed(self.current_start))
            journal.checkpoint("original-test-end:"+test._testMethodName)
    return RecordedResult


def worker(output, manifest, sources, loader, postflight):
    started = clock()
    journal, transcript = None, None
    state = {"schema": "hepta.dyadic-simplex-first-run-worker.v1", "status": "starting",
             "cases": [], "model_quality_evaluated": False, "economic_credit": 0,
             "native_pon_eligible": False, "retry_performed": False}
    try:
        journal = Journal(output)
        transcript = TestTranscript(journal)
        state["runtime"] = {"python": sys.version, "implementation": platform.python_implementation(),
                            "executable": sys.executable, "platform": sys.platform,
                            "fresh_worker_isolated_mode": bool(sys.flags.isolated),
                            "fraction_infrastructure_shared": True}
        state["source_pre_identity"] = postflight()
        load_start = clock()
        common = loader("dyadic_simplex_common", sources["dyadic_simplex_common.py"])
        writer = loader("dyadic_simplex_writer", sources["dyadic_simplex_writer.py"])
        verifier = loader("dyadic_simplex_verifier", sources["dyadic_simplex_verifier.py"])
        state["target_import_cost"] = elapsed(load_start)
        observer = BudgetObserver(journal)
        journal.budget_observer = observer
        observer.install(common)
        for module, name in ((writer, "quantize_row"), (writer, "to_record"),
                             (verifier, "verify_row")):
            journal.install(module, name)
        journal.event("observers_ready", public_apis=list(journal.counts),
                      original_sources_loaded_from_verified_bytes=True)
        journal.checkpoint("observers-ready-before-test-import")
        import_start = clock()
        fixtures = loader("test_dyadic_simplex_v1", sources["test_dyadic_simplex_v1.py"])
        state["test_module_import_cost"] = elapsed(import_start)
        expected = manifest["expected_calls"]
        suite = unittest.TestSuite(fixtures.DyadicSimplexTests(case["name"])
                                   for case in expected["cases"])
        result = unittest.TextTestRunner(stream=transcript, verbosity=2,
                    resultclass=result_class(journal, state)).run(suite)
        state["unittest"] = {"tests_run": result.testsRun, "successful": result.wasSuccessful(),
                            "errors": result.errors, "failures": result.failures,
                            "skipped": result.skipped}
        # Test objects in these lists are represented by original textual ids.
        for key in ("errors", "failures", "skipped"):
            state["unittest"][key] = [(item.id(), details)
                                      for item, details in state["unittest"][key]]
        state["expected_calls"] = expected
        state["static_count_match"] = cases_match(journal, expected)
        state["source_post_identity"] = postflight()
        state["source_unchanged"] = state["source_pre_identity"] == state["source_post_identity"]
        audit = journal.state()
        observation_ok = (audit["counter_balanced"] and not audit["active_calls"]
            and not audit["faults"]
            and all(not row["evidence_failures"] and not row["blocked_before_original"]
                    for row in audit["api_counts"].values())
            and audit["budget_observation"]["counter_balanced"]
            and audit["budget_observation"]["all_tick_states_agree"]
            and not audit["budget_observation"]["evidence_failures"])
        passed = (result.testsRun == 6 and result.wasSuccessful()
                  and len(state["cases"]) == 6
                  and all(row["status"] == "passed" for row in state["cases"])
                  and state["static_count_match"] and state["source_unchanged"]
                  and observation_ok and journal.serial == 90)
        state["status"] = "passed_fixed_suite" if passed else "not_passed"
    except BaseException as error:
        state["status"] = "failed_or_interrupted"
        state["error"] = error_record(error)
    finally:
        if journal is not None:
            try:
                if transcript is not None:
                    transcript.persist()
                journal.event("worker_finish", status=state["status"])
                journal.checkpoint("process-finalization")
                journal.close()
            except BaseException as error:
                state["status"] = "evidence_failure"
                state["finalization_error"] = error_record(error)
                journal.fault("worker_finalization", error)
            state["audit"] = journal.state()
            state["trace"] = journal.trace.metadata()
        state["cost_before_terminal_receipt"] = elapsed(started)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        state["os_usage_before_terminal_receipt"] = {
            "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
            "peak_rss_linux_kib": usage.ru_maxrss, "input_blocks": usage.ru_inblock,
            "output_blocks": usage.ru_oublock}
        raw = (json.dumps(encode(state), sort_keys=True, allow_nan=False)+"\n").encode()
        if len(raw) > 1048576:
            raise AuditFault("worker_terminal_receipt_budget")
        if journal is None:
            with (Path(output)/"WORKER.json").open("xb") as stream:
                stream.write(raw)
        else:
            journal.persist_new(Path(output)/"WORKER.json", raw)
    measurement = {"status": state["status"], "worker_function_cost_through_receipt": elapsed(started),
                   "trace_complete": state.get("trace", {}).get("normal_terminal_trace_complete", False)}
    print(json.dumps(measurement, sort_keys=True))
    return 0 if state["status"] == "passed_fixed_suite" and measurement["trace_complete"] else 1
