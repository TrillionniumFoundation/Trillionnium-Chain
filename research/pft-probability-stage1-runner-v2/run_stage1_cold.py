"""Instrument the unchanged frozen cold-reader program in one fresh process."""
import time
ENTRY = time.perf_counter_ns(), time.process_time_ns()
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import traceback
import types

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "freeze-sha256", "stage1-root", "base-module", "probability-module",
                 "original-program", "original-script-directory", "original-input-directory"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    out = Path(args.output)
    journal, runner, report = None, None, {
        "schema": "trnm.pft.stage1-cold-reader-observation.v2", "status": "failed",
        "original_program_executed": False, "automatic_retry": False,
        "numeric_result_authentication": False, "fixture_bytes_changed": False}
    code, phases = 2, {}
    try:
        freeze_path = HERE/"RUNNER_SOURCE_FREEZE.json"
        if not 0 < freeze_path.stat().st_size <= 2*1024*1024:
            raise ValueError("cold_freeze_byte_budget")
        freeze_raw = freeze_path.read_bytes()
        if hashlib.sha256(freeze_raw).hexdigest() != args.freeze_sha256:
            raise ValueError("cold_runner_freeze_pin")
        freeze = json.loads(freeze_raw)
        item = next(row for row in freeze["files"] if row["path"] == "run_stage1_once.py")
        raw = (HERE/"run_stage1_once.py").read_bytes()
        if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("cold_bootstrap_pin")
        runner = types.ModuleType("stage1_cold_checked_bootstrap")
        runner.__file__, runner.__package__ = str(HERE/"run_stage1_once.py"), ""
        sys.modules[runner.__name__] = runner
        exec(compile(raw, runner.__file__, "exec"), runner.__dict__)
        bundle = runner.measured(phases, "source_verification", lambda: runner.verify_bundle(args))
        storage = runner.measured(phases, "storage_import",
            lambda: runner.load_checked("stage1_run_storage", "stage1_run_storage.py", bundle["runner"]))
        if storage.IO_PROFILE != runner.IO_PROFILE:
            raise RuntimeError("cold_observer_io_profile_mismatch")
        audit = runner.measured(phases, "audit_import",
            lambda: runner.load_checked("stage1_run_audit", "stage1_run_audit.py", bundle["runner"]))
        support = runner.measured(phases, "support_import",
            lambda: runner.load_checked("stage1_run_support", "stage1_run_support.py", bundle["runner"]))
        if Path(args.original_script_directory).resolve() != Path(bundle["stage1_root"])/"scripts":
            raise ValueError("original_script_directory_binding")
        original = runner.checked_file(Path(args.original_program), support.COLD_PROGRAM_SHA)
        runner.write_new(out/"COLD_START.json", {"pid": __import__("os").getpid(),
            "runner_freeze_sha256": args.freeze_sha256, "stage1_freeze_sha256": runner.STAGE1_FREEZE,
            "original_program_sha256": support.COLD_PROGRAM_SHA, "original_program_bytes": len(original)})
        journal = audit.Journal(out)
        journal.test_id = "test_pft_probability_task_v1.ProbabilityTaskStage1Tests.test_01_evaluate_and_independent_cold_reader"
        runner.measured(phases, "fresh_stage1_imports", lambda: support.load_stage1(bundle, journal, cold=True))
        previous_argv = sys.argv
        sys.argv = ["-c", args.original_script_directory, args.original_input_directory]
        start = time.perf_counter_ns(), time.process_time_ns()
        report["original_program_executed"] = True
        try:
            exec(compile(original, str(Path(args.original_program)), "exec"), {"__name__": "__main__"})
            code = 0
        except SystemExit as error:
            code = error.code if type(error.code) is int else (0 if error.code is None else 1)
        finally:
            phases["original_program_execution"] = runner.elapsed(start)
            sys.argv = previous_argv
        snapshot = journal.snapshot()
        forbidden = [name for name in sys.modules if name.split(".")[0] in
                     ("numpy", "scipy", "gaussian_decoupling_field", "gaussian_probability_field")]
        report["forbidden_modules_present"] = forbidden
        count = snapshot["counts"].get("stage1.task.verify_result", {})
        if code == 0 and not forbidden and not snapshot["audit_faults"] and not snapshot["incomplete_calls"] and count.get("original_invocations") == 1:
            report["status"] = "passed"
        else:
            code = code or 2
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error),
            "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__))}
        code = 2
    finally:
        if journal is not None:
            try:
                journal.restore()
                try:
                    journal.close()
                finally:
                    report["audit"] = journal.snapshot()
                if not report["audit"]["trace_storage"]["normal_terminal_trace_complete"]:
                    report["status"], code = "failed", 2
            except BaseException as error:
                report["status"], code = "failed", 2
                report["audit_finalization_error"] = {"type": type(error).__name__, "message": str(error)}
        report.update(exit_code=code, phases=phases,
            process_self_wall_ns_before_final_receipt=time.perf_counter_ns()-ENTRY[0],
            process_self_cpu_ns_before_final_receipt=time.process_time_ns()-ENTRY[1],
            process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            final_receipt_encoding_excluded=True, additional_consensus_credit=0)
    try:
        raw = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
        with (out/"COLD_RESULT.json").open("xb") as stream:
            stream.write(raw)
            stream.flush()
            __import__("os").fsync(stream.fileno())
    except BaseException as error:
        print(json.dumps({"kind": "cold_receipt_persistence_failed", "report": report,
                          "error_type": type(error).__name__, "message": str(error)}), file=sys.stderr, flush=True)
        return 2
    return code


if __name__ == "__main__":
    raise SystemExit(main())
