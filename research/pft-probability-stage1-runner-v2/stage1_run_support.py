"""Checked in-memory Stage1 loading and transparent runtime observation catalog."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import types

COLD_PROGRAM_SHA = "5eb7d9712cd7af6c1266345c0146b0dc31805799f7ba50d72557e87afe02cea2"
MODULE_ORDER = ["pft_probability_types_v1", "pft_probability_contract_v1",
                "pft_probability_arithmetic_v1", "pft_probability_reports_v1",
                "pft_probability_scalar_v1", "pft_probability_adapter_v1", "pft_probability_task_v1"]
LITE_FUNCTIONS = {
    "pft_probability_types_v1": {"require", "fields", "sha", "digest", "canonical", "integer", "real",
        "identifier", "vector", "matrix", "rational_record", "bounded_output", "effects"},
    "pft_probability_reports_v1": {"count_report", "update_report", "point_report"},
    "pft_probability_scalar_v1": {"interval_record"},
}
LITE_METHODS = {"Arithmetic": {"__init__", "check", "f", "add", "sub", "mul", "div", "total",
    "outward_unit", "interval_add", "interval_fractions", "float_enclosure", "metadata"},
    "OperationLedger": {"__init__", "receipt"}}
PRODUCER_LITE = {"_require", "_real", "_no_boolean", "_array", "_sum", "_tolerance",
                 "_probability_rows", "_labels", "_weights", "_field", "_query", "_packet"}


def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short_write")
        stream.flush()
        os.fsync(stream.fileno())


def load_checked(name, raw, path):
    if name in sys.modules:
        raise RuntimeError("preloaded_target_module:"+name)
    module = types.ModuleType(name)
    module.__file__, module.__package__ = str(path), ""
    sys.modules[name] = module
    try:
        exec(compile(raw, module.__file__, "exec"), module.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def install_owned(module, journal, prefix, lite_functions=(), after_source=None, classes=()):
    for name, value in list(vars(module).items()):
        if isinstance(value, types.FunctionType) and value.__module__ == module.__name__:
            hook = after_source if name == "load_source" else None
            journal.install(module, name, prefix+"."+name, name not in lite_functions, hook)
    for class_name in classes:
        cls = getattr(module, class_name, None)
        if not isinstance(cls, type) or cls.__module__ != module.__name__:
            continue
        for name, value in list(vars(cls).items()):
            allowed_dunder = name in ("__post_init__", "__init__") and class_name in ("Arithmetic", "OperationLedger")
            if name == "__post_init__":
                allowed_dunder = True
            if name.startswith("__") and not allowed_dunder:
                continue
            function = value.__func__ if isinstance(value, (classmethod, staticmethod)) else value
            if isinstance(value, property):
                function = value.fget
            if isinstance(function, types.FunctionType) and function.__module__ == module.__name__:
                journal.install(cls, name, prefix+"."+class_name+"."+name,
                                name not in LITE_METHODS.get(class_name, set()))


def install_producer(module, journal):
    if getattr(module, "SCHEMA", None) == "hepta.gaussian-decoupling-field.v1":
        prefix, classes = "producer.base", ("GaussianField",)
    elif getattr(module, "SCHEMA", None) == "hepta.gaussian-probability-field-update.v1":
        prefix, classes = "producer.probability", ("ProbabilityCounts",)
    else:
        raise RuntimeError("unexpected_pinned_producer_schema")
    install_owned(module, journal, prefix, PRODUCER_LITE, classes=classes)
    journal.event("producer_runtime_observers_installed", module=module.__name__,
                  source_file=module.__file__, prefix=prefix)


def load_stage1(bundle, journal, *, cold=False):
    modules = {}
    stage = bundle["stage1"]
    root = Path(bundle["stage1_root"])
    for name in MODULE_ORDER:
        if cold and name == "pft_probability_adapter_v1":
            continue
        start = time.perf_counter_ns(), time.process_time_ns()
        module = load_checked(name, stage["scripts/"+name+".py"], root/"scripts"/(name+".py"))
        short = name.removeprefix("pft_probability_").removesuffix("_v1")
        install_owned(module, journal, "stage1."+short, LITE_FUNCTIONS.get(name, ()),
                      after_source=lambda value: install_producer(value, journal),
                      classes=("Arithmetic", "OperationLedger"))
        modules[name] = module
        journal.event("stage1_module_loaded", name=name,
                      wall_ns=time.perf_counter_ns()-start[0], cpu_ns=time.process_time_ns()-start[1])
    if cold:
        if any(name.split(".")[0] in ("numpy", "scipy", "gaussian_decoupling_field",
                                     "gaussian_probability_field") for name in sys.modules):
            raise RuntimeError("producer_dependency_present_in_cold_reader")
    return modules


def install_cold_hook(test_module, journal, args, bundle, runner_directory):
    original = subprocess.run
    counter = [0]

    def audited_cold(command, *positional, **kwargs):
        if (type(command) is not list or len(command) != 7 or positional
                or command[:4] != [sys.executable, "-I", "-B", "-c"]
                or hashlib.sha256(command[4].encode()).hexdigest() != COLD_PROGRAM_SHA
                or kwargs != {"capture_output": True, "text": True, "timeout": 30, "check": True}):
            raise RuntimeError("unexpected_cold_subprocess_request")
        if Path(command[5]).resolve() != Path(bundle["stage1_root"]).resolve()/"scripts":
            raise RuntimeError("cold_script_directory_mismatch")
        counter[0] += 1
        if counter[0] != 1:
            raise RuntimeError("frozen_suite_has_exactly_one_cold_process")
        cold = journal.output/"cold_reader"
        cold.mkdir(exist_ok=False)
        original_program = cold/"ORIGINAL_PROGRAM.py"
        with original_program.open("xb") as stream:
            stream.write(command[4].encode())
            stream.flush()
            os.fsync(stream.fileno())
        copied = {}
        original_inputs = Path(command[6])
        retained_inputs = cold/"original_inputs"
        retained_inputs.mkdir(exist_ok=False)
        for name in ("manifest.json", "result.json", "field.json", "query.json"):
            raw = (original_inputs/name).read_bytes()
            if not 0 < len(raw) <= 2*1024*1024:
                raise RuntimeError("cold_input_byte_budget")
            with (retained_inputs/name).open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            copied[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        actual = [sys.executable, "-I", "-B", str(Path(runner_directory)/"run_stage1_cold.py"),
                  "--output", str(cold), "--freeze-sha256", args.freeze_sha256,
                  "--stage1-root", bundle["stage1_root"], "--base-module", args.base_module,
                  "--probability-module", args.probability_module,
                  "--original-program", str(original_program),
                  "--original-script-directory", command[5], "--original-input-directory", command[6]]
        write_new(cold/"PARENT_LAUNCH.json", {"original_program_sha256": COLD_PROGRAM_SHA,
                  "actual_command": actual, "original_command": command, "input_files": copied,
                  "original_timeout_seconds": 30, "fixture_bytes_changed": False, "automatic_retry": False})
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        start = time.perf_counter_ns(), time.process_time_ns()
        observation = {"started": True, "returned": False, "original_timeout_seconds": 30}
        try:
            completed = original(actual, **kwargs)
            observation["returned"], observation["returncode"] = True, completed.returncode
            return completed
        except BaseException as error:
            observation.update(exception_type=type(error).__name__, message=str(error)[:4096])
            raise
        finally:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            observation.update(wall_ns=time.perf_counter_ns()-start[0],
                parent_process_cpu_ns_during_child=time.process_time_ns()-start[1],
                child_user_cpu_seconds=after.ru_utime-before.ru_utime,
                child_system_cpu_seconds=after.ru_stime-before.ru_stime,
                child_peak_rss_kib=after.ru_maxrss)
            receipt = cold/"COLD_RESULT.json"
            if receipt.exists() and 0 < receipt.stat().st_size <= 8*1024*1024:
                raw = receipt.read_bytes()
                observation["child_receipt_sha256"] = hashlib.sha256(raw).hexdigest()
                observation["child_receipt"] = json.loads(raw)
            else:
                observation["child_receipt"] = {"status": "missing-or-incomplete"}
            journal.cold_observations.append(observation)
            write_new(cold/"PARENT_OBSERVATION.json", observation)
            journal.event("cold_process_observed", observation=observation)
    subprocess.run = journal.wrap(audited_cold, "external.cold_subprocess.run", True)
    journal.hooks.append((subprocess, "run", original))


def load_tests(bundle, journal, args, runner_directory):
    os.environ["PFT_BASE_MODULE"] = args.base_module
    os.environ["PFT_PROBABILITY_MODULE"] = args.probability_module
    name = "test_pft_probability_task_v1"
    module = load_checked(name, bundle["stage1"]["scripts/"+name+".py"],
                          Path(bundle["stage1_root"])/"scripts"/(name+".py"))
    install_owned(module, journal, "fixture")
    install_cold_hook(module, journal, args, bundle, runner_directory)
    return module


def aggregate_processes(snapshot):
    snapshots = [snapshot]
    for observation in snapshot["cold_observations"]:
        receipt = observation.get("child_receipt", {})
        if "audit" in receipt:
            snapshots.append(receipt["audit"])
    totals = {}
    for item in snapshots:
        for label, counts in item["counts"].items():
            if label not in totals:
                totals[label] = {name: 0 for name in ("attempts", "original_invocations",
                    "original_returns", "original_raises", "wrapper_returns", "blocked_before_original", "evidence_failures")}
            for name in totals[label]:
                totals[label][name] += counts[name]
    return {"process_count_with_retained_audit": len(snapshots), "counts": totals,
            "timings_not_summed_across_nested_calls": True,
            "missing_or_incomplete_child_audit_is_not_zero_calls": True}
