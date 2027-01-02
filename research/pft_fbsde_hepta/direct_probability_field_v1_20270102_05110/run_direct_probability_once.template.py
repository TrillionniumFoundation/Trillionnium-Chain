"""Direct probability field first execution. Prepare with AST only; never pre-run."""
import base64
import builtins
import datetime
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import sys
import time
import traceback
import types
import unittest
import zipfile

CAPSULE_B64 = "__CAPSULE_B64__"
CAPSULE_SHA256 = "__CAPSULE_SHA256__"
ORIGINAL_FREEZE_SHA256 = "__ORIGINAL_FREEZE_SHA256__"
OBSERVER_B64 = "__OBSERVER_B64__"
OBSERVER_SHA256 = "__OBSERVER_SHA256__"
PLAN_B64 = "__PLAN_B64__"
PLAN_SHA256 = "__PLAN_SHA256__"
TEMPLATE_B64 = "__TEMPLATE_B64__"
TEMPLATE_SHA256 = "__TEMPLATE_SHA256__"
ROOT_FREEZE_B64 = "__ROOT_FREEZE_B64__"
ROOT_FREEZE_SHA256 = "__ROOT_FREEZE_SHA256__"
RUN_ID = 'pft-direct-probability-colab-20270102-05110-v1'
ARTIFACT_NAME = 'pft_direct_probability_v1_05110_artifacts.zip'
PREFIX = '_pft_direct_probability_once_05110_v1'
WORK_NAME = 'pft_direct_probability_v1_05110_once'
FAMILIES = ('common_dyadic_heat_v1', 'heat_gate_origin_v1', 'direct_probability_field_v1', 'direct_probability_reader_v1', 'direct_probability_inference_v1', 'direct_probability_root_v1')
EXACT_TEST_SUITES = [{'module': 'direct_probability_field_v1.test_direct_producer', 'class': 'DirectProducerTests', 'methods': ['test_01_single_state_and_three_class_tie', 'test_02_separated_labels_and_signed_algebra', 'test_03_exact_collision_and_zero_weight', 'test_04_identity_schema_and_zero_total_refusals', 'test_05_invalid_fixed_numerical_plans', 'test_06_budget_and_late_serialization_refusals']}, {'module': 'direct_probability_reader_v1.test_reader_v1', 'class': 'DirectProbabilityIndependentReaderTests', 'methods': ['test_01_collision_zero_row_and_original_label_bound', 'test_02_two_states_tail_source_and_canonical_heat', 'test_03_positive_frequency_floor_active_set', 'test_04_taylor_origin_is_not_the_producer_recipe_claim', 'test_05_valid_but_inconclusive_and_undefined_zero_weight', 'test_06_binding_and_reconstructed_target_tampering', 'test_07_actual_saved_probability_and_representation_rejections', 'test_08_fixed_plan_codec_caps_and_retained_budget']}, {'module': 'direct_probability_inference_v1.test_inference_v1', 'class': 'DirectProbabilityInferenceV1Tests', 'methods': ['test_01_constant_context_reuse', 'test_02_two_centers_unseen_symmetric_point', 'test_03_far_from_both_centers_shift', 'test_04_proved_tie_and_inconclusive_argmax', 'test_05_query_contract_rejections', 'test_06_load_and_query_budget_boundaries']}, {'module': 'direct_probability_root_v1.test_root_direct_integration', 'class': 'RootDirectProbabilityIntegrationTests', 'methods': ['test_01_three_classes_nonbinary_target_actual_bytes', 'test_02_tight_nonzero_gaussian_gate', 'test_03_tight_collision_and_zero_weight']}, {'module': 'direct_probability_root_v1.test_root_saved_field_query', 'class': 'RootSavedFieldQueryTests', 'methods': ['test_04_actual_saved_field_to_unseen_queries']}]
EXPECTED_TEST_GROUPS = 24


def embedded(text, expected, cap):
    if len(text) > 4 * ((cap + 2) // 3):
        raise RuntimeError("embedded input admission limit")
    data = base64.b64decode(text, validate=True)
    if len(data) > cap or hashlib.sha256(data).hexdigest() != expected:
        raise RuntimeError("embedded input identity mismatch")
    return data


def load_observer():
    data = embedded(OBSERVER_B64, OBSERVER_SHA256, 131072)
    name = PREFIX + ".observer"
    if name in sys.modules:
        raise RuntimeError("observer namespace already exists")
    module = types.ModuleType(name)
    module.__file__ = "frozen:heat_once_observer.py"
    sys.modules[name] = module
    exec(compile(data, module.__file__, "exec"), module.__dict__)
    return module, data


def prepare_inputs(observer_source):
    capsule = embedded(CAPSULE_B64, CAPSULE_SHA256, 1048576)
    plan_bytes = embedded(PLAN_B64, PLAN_SHA256, 65536)
    template = embedded(TEMPLATE_B64, TEMPLATE_SHA256, 131072)
    root_freeze_bytes = embedded(ROOT_FREEZE_B64, ROOT_FREEZE_SHA256, 65536)
    plan, freeze = json.loads(plan_bytes), json.loads(root_freeze_bytes)
    expected = {row["path"]: row for row in freeze["files"]}
    inputs = {"pft_direct_probability_v1_source_05110.zip": capsule,
              "heat_once_observer.py": observer_source,
              "FIRST_EXECUTION_PLAN.json": plan_bytes,
              "run_direct_probability_once.template.py": template}
    if len(freeze["files"]) != 4 or set(expected) != set(inputs):
        raise RuntimeError("root source freeze coverage mismatch")
    for name, data in inputs.items():
        if (len(data) != expected[name]["bytes"] or
                hashlib.sha256(data).hexdigest() != expected[name]["sha256"]):
            raise RuntimeError("root source member identity mismatch: " + name)
    if (plan["run_id"] != RUN_ID or plan["artifact_name"] != ARTIFACT_NAME or
            plan["work_name"] != WORK_NAME or plan["private_prefix"] != PREFIX or
            plan["source_capsule_sha256"] != CAPSULE_SHA256 or
            plan["original_source_freeze_sha256"] != ORIGINAL_FREEZE_SHA256 or
            plan["observer_sha256"] != OBSERVER_SHA256 or
            plan["test_suites"] != EXACT_TEST_SUITES or
            plan["test_group_count"] != EXPECTED_TEST_GROUPS or
            tuple(plan["families"]) != FAMILIES):
        raise RuntimeError("fixed execution plan identity mismatch")
    inputs["ROOT_ONCE_SOURCE_FREEZE.json"] = root_freeze_bytes
    return plan, inputs, capsule


def save_source(root, name, data, source_before, ob):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    ob.write_new(path, data, sync=True)
    source_before.append({"path": name, "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})


def stage_science(root, capsule, plan, source_before, ob):
    limits = plan["limits"]
    with zipfile.ZipFile(io.BytesIO(capsule)) as archive:
        infos = archive.infolist()
        names = [item.filename for item in infos]
        if len(names) != limits["source_member_count"] or len(set(names)) != len(names):
            raise ob.EvidenceFailure("original source capsule member count")
        for item in infos:
            path = PurePosixPath(item.filename)
            if (path.is_absolute() or str(path) != item.filename or
                    ".." in path.parts or "\\" in item.filename or item.is_dir() or
                    item.file_size > limits["source_member_bytes"]):
                raise ob.EvidenceFailure("source member path/size admission")
        if sum(item.file_size for item in infos) > limits["source_total_uncompressed_bytes"]:
            raise ob.EvidenceFailure("source capsule expansion admission")
        content = {name: archive.read(name) for name in names}
    original_freeze = content["SOURCE_FREEZE.json"]
    if hashlib.sha256(original_freeze).hexdigest() != ORIGINAL_FREEZE_SHA256:
        raise ob.EvidenceFailure("original source freeze identity mismatch")
    manifest = json.loads(original_freeze)
    expected = {row["path"]: row for row in manifest["files"]}
    if len(expected) != len(manifest["files"]) or set(content) != set(expected) | {"SOURCE_FREEZE.json"}:
        raise ob.EvidenceFailure("original freeze coverage mismatch")
    if (set(plan["load_order"]) != {name for name in content if name.endswith(".py")} or
            len(plan["load_order"]) != 38 or len(set(plan["load_order"])) != 38 or
            limits["python_source_count"] != 38):
        raise ob.EvidenceFailure("all thirty-eight scientific source files must load once")
    for name, data in content.items():
        row = expected.get(name)
        if row is not None and (len(data) != row["bytes"] or
                                len(data.splitlines()) != row["lines"] or
                                hashlib.sha256(data).hexdigest() != row["sha256"]):
            raise ob.EvidenceFailure("original source bytes changed: " + name)
        save_source(root, "sources/" + name, data, source_before, ob)
    return content


def load_science(root, content, plan, observer, ob):
    original_import = builtins.__import__
    allowed_standard = {"dataclasses", "fractions", "hashlib", "json", "os", "pathlib",
                        "unittest", "enum", "math", "re", "typing", "functools", "copy", "time"}
    modules, packages = {}, {}
    if PREFIX in sys.modules:
        raise ob.EvidenceFailure("private namespace already exists")
    package = types.ModuleType(PREFIX)
    package.__path__, package.__package__ = [], PREFIX
    sys.modules[PREFIX] = package
    for family in FAMILIES:
        name = PREFIX + "." + family
        if name in sys.modules:
            raise ob.EvidenceFailure("private scientific package already exists")
        child = types.ModuleType(name)
        child.__path__, child.__package__ = [], name
        sys.modules[name] = child
        packages[family] = child
        setattr(package, family, child)

    def frozen_import(name, globals=None, locals=None, fromlist=(), level=0):
        target = None
        if level:
            parent = None if globals is None else globals.get("__package__")
            family = next((key for key, value in packages.items()
                           if value.__name__ == parent), None)
            if level != 1 or family is None or not name or "." in name:
                raise ImportError("relative import outside frozen package")
            target = family + "." + name
        elif name.split(".", 1)[0] in FAMILIES:
            target = name
        if target is not None:
            if not fromlist or target not in modules:
                raise ImportError("dependency not yet loaded and wrapped: " + target)
            return modules[target]
        if name.split(".", 1)[0] not in allowed_standard:
            raise ImportError("dependency is not frozen: " + name)
        return original_import(name, globals, locals, fromlist, level)

    frozen_builtins = dict(vars(builtins))
    frozen_builtins["__import__"] = frozen_import
    for path in plan["load_order"]:
        family, filename = path.split("/")
        short_name = filename.removesuffix(".py")
        key = family if short_name == "__init__" else family + "." + short_name
        module = packages[family] if short_name == "__init__" else types.ModuleType(PREFIX + "." + key)
        if key in modules or (short_name != "__init__" and module.__name__ in sys.modules):
            raise ob.EvidenceFailure("scientific module loaded twice")
        module.__file__ = str(root / "sources" / path)
        module.__package__ = PREFIX + "." + family
        module.__dict__["__builtins__"] = frozen_builtins
        sys.modules[module.__name__] = module
        exec(compile(content[path], module.__file__, "exec"), module.__dict__)
        if key in plan["budget_constructors"]:
            class_name = plan["budget_constructors"][key]
            cls = getattr(module, class_name)
            observer.budget_types += (cls,)
            cls.__init__ = observer.wrap(cls.__init__, key + "." + class_name + ".__init__")
        for name in plan["observed_boundaries"].get(key, ()):
            setattr(module, name, observer.wrap(getattr(module, name), key + "." + name))
        for name in plan["opaque_bindings"].get(key, ()):
            value = getattr(module, name)
            observer.opaque_named_bindings[key + "." + name] = observer.opaque_id(value)
        modules[key] = module
        if short_name != "__init__":
            setattr(packages[family], short_name, module)
    return modules


def boundary_counts(plan, observer):
    names = [module + "." + name for module, functions in plan["observed_boundaries"].items()
             for name in functions]
    names += [module + "." + cls + ".__init__" for module, cls in plan["budget_constructors"].items()]
    counts = {name: dict(attempts=0, invocations=0, original_returns=0, original_raises=0,
                        delivered_returns=0, delivered_raises=0, blocked_before_original=0)
              for name in names}
    for call in observer.calls:
        row = counts[call["name"]]
        row["attempts"] += 1
        row["invocations"] += int(call["invoked"])
        row["original_returns"] += int(call["original_outcome"] == "return")
        row["original_raises"] += int(call["original_outcome"] == "raise")
        row["delivered_returns"] += int(call["delivered_outcome"] == "return")
        row["delivered_raises"] += int(call["delivered_outcome"] == "raise")
        row["blocked_before_original"] += int(call["blocked_before_original"])
    for item in observer.blocked_aggregate.values():
        row = counts[item["name"]]
        for key in ("attempts", "delivered_raises", "blocked_before_original"):
            row[key] += item["attempts"]
    checks = {name: all(counts[name][key] == value for key, value in wanted.items())
              for name, wanted in plan["expected_boundary_counts"].items()}
    return counts, checks


def make_archive(root, artifact, ob, limits):
    manifest, total = [], 0
    for path in sorted(path for path in root.rglob("*") if path.is_file()):
        data = path.read_bytes()
        total += len(data)
        manifest.append({"path": path.relative_to(root).as_posix(), "bytes": len(data),
                         "sha256": hashlib.sha256(data).hexdigest()})
    manifest_bytes = ob.json_bytes({"files": manifest, "bytes_without_manifest": total,
                                   "scope": "all files except this manifest"})
    if len(manifest_bytes) > limits["metadata_bytes"] or total + len(manifest_bytes) > limits["archive_input_bytes"]:
        raise ob.EvidenceFailure("archive input cap including manifest; original files retained")
    ob.write_new(root / "MANIFEST.json", manifest_bytes, sync=True)
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    with zipfile.ZipFile(artifact, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(path for path in root.rglob("*") if path.is_file()):
            archive.write(path, path.relative_to(root).as_posix())
    data = artifact.read_bytes()
    if len(data) > limits["artifact_bytes"]:
        raise ob.EvidenceFailure("artifact byte cap; archive retained as unqualified")
    return {"artifact": str(artifact), "artifact_bytes": len(data),
            "archive_uncompressed_input_bytes": total + len(manifest_bytes),
            "artifact_sha256": hashlib.sha256(data).hexdigest(),
            "archive_assembly_and_readback_wall_seconds": time.perf_counter() - start_wall,
            "archive_assembly_and_readback_cpu_seconds": time.process_time() - start_cpu}


def run():
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    start_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    ob, observer_source = load_observer()
    plan, inputs, capsule = prepare_inputs(observer_source)
    directory = Path.cwd().resolve()
    root, artifact = directory / WORK_NAME, directory / ARTIFACT_NAME
    claim = directory / (WORK_NAME + "_STARTED.json")
    if artifact.exists():
        raise ob.EvidenceFailure("fixed artifact already exists; no retry")
    claim_data = {"run_id": RUN_ID, "start_utc": start_utc,
                  "original_source_freeze_sha256": ORIGINAL_FREEZE_SHA256,
                  "source_capsule_sha256": CAPSULE_SHA256, "observer_sha256": OBSERVER_SHA256,
                  "execution_plan_sha256": PLAN_SHA256, "template_sha256": TEMPLATE_SHA256,
                  "root_source_freeze_sha256": ROOT_FREEZE_SHA256,
                  "once_claim_scope": "this persistent cwd plus the one provider request"}
    ob.write_new(claim, ob.json_bytes(claim_data), sync=True)
    descriptor = os.open(str(directory), os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    root.mkdir(mode=0o700, exist_ok=False)
    (root / "captures").mkdir(mode=0o700)
    ob.write_new(root / "STARTED.json", ob.json_bytes(claim_data), sync=True)
    observer = ob.Observer(root)
    source_before, source_after, result, fatal, setup_wall = [], [], None, None, None
    try:
        for name, data in inputs.items():
            save_source(root, name, data, source_before, ob)
        content = stage_science(root, capsule, plan, source_before, ob)
        modules = load_science(root, content, plan, observer, ob)
        os.environ["PFT_DIRECT_INTEGRATION_OUTPUT"] = str(root / "actual_field_io")
        cases = []
        for group in EXACT_TEST_SUITES:
            test_class = getattr(modules[group["module"]], group["class"])
            actual_methods = tuple(name for name in test_class.__dict__ if name.startswith("test_"))
            if actual_methods != tuple(group["methods"]):
                raise ob.EvidenceFailure("original test methods or order changed")
            cases.extend(test_class(name) for name in group["methods"])
        if len(cases) != EXPECTED_TEST_GROUPS:
            raise ob.EvidenceFailure("fixed twenty-four test groups required")
        suite = unittest.TestSuite(cases)
        result = ob.FrozenResult(observer, RUN_ID)
        setup_wall = time.perf_counter() - start_wall
        observer.flush({"run_id": RUN_ID, "phase": "before_first_test",
                        "test_suites": EXACT_TEST_SUITES, "unknown_uncheckpointed_suffix": True})
        suite.run(result)
    except BaseException as exc:
        fatal = {"type": type(exc).__name__, "module": type(exc).__module__, "message": str(exc),
                 "traceback": "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))}
        try:
            fatal["complete_exception_capture"] = observer.capture(999999, "outer_fatal",
                                                                    observer.exception(exc))
        except BaseException as evidence:
            observer.poison("fatal_capture", evidence)
            fatal["complete_exception_capture"] = None
    for row in source_before:
        try:
            data = (root / row["path"]).read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            source_after.append(dict(row, after_bytes=len(data), after_sha256=digest,
                                     unchanged=len(data) == row["bytes"] and digest == row["sha256"]))
        except BaseException as exc:
            source_after.append(dict(row, unchanged=False, metadata_error=repr(exc)))
    counts, count_checks = boundary_counts(plan, observer)
    completed = bool(result is not None and result.testsRun == EXPECTED_TEST_GROUPS and len(result.records) == EXPECTED_TEST_GROUPS and
                     all("end_utc" in row for row in result.records) and fatal is None)
    passed = bool(completed and result.wasSuccessful())
    source_ok = len(source_after) == plan["limits"]["source_member_count"] + 5 and all(
        row["unchanged"] for row in source_after)
    quiescent = not observer.stack and all(call["delivered"] for call in observer.calls)
    terminal = {"run_id": RUN_ID, "phase": "terminal", "tests": result.records if result else [],
                "all_twenty_four_test_groups_completed": completed, "all_tests_passed": passed,
                "source_unchanged": source_ok, "fatal": fatal, "observer_quiescent": quiescent,
                "unknown_uncheckpointed_suffix": bool(fatal or not completed or not quiescent or
                                                      observer.failure is not None)}
    try:
        observer.flush(terminal)
    except BaseException as exc:
        observer.poison("terminal_checkpoint", exc)
        terminal["unknown_uncheckpointed_suffix"] = True
    report = {
        **terminal, "qualified_functional_result": bool(passed and source_ok and quiescent and
            all(count_checks.values()) and observer.failure is None and observer.blocked_other is None),
        **claim_data, "source_before": source_before, "source_after": source_after,
        "observed_boundary_counts": counts, "static_count_checks": count_checks,
        "observer_totals": observer.totals, "capture_bytes": observer.capture_bytes,
        "capture_count": len(observer.capture_index), "event_count": len(observer.events),
        "distinct_budget_objects": len(observer.budgets), "evidence_failure": observer.failure,
        "terminal_utc": ob.utc_now(), "setup_wall_seconds": setup_wall,
        "python_version": sys.version, "python_implementation": sys.implementation.name,
        "python_executable": sys.executable, "platform": sys.platform,
        "wall_run_entry_through_terminal_checkpoint_seconds": time.perf_counter() - start_wall,
        "cpu_run_entry_through_terminal_checkpoint_seconds": time.process_time() - start_cpu,
        "process_max_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "timing_scope": "run() entry through named phase; excludes interpreter startup, top-level stdlib imports and provider scheduling/transport",
        "measurement_scope": "35 selected function boundaries plus OracleBudget constructor; scalar arithmetic helpers are not individually wrapped",
        "budget_snapshots_are_cumulative": True, "nested_boundary_times_are_not_additive": True,
        "original_exceptions_and_bytes": "complete before/after captures and CALL_LEDGER.json",
        "candidate_disk_readback_case_executed": bool(result is not None and all(
            any(row["qualified_id"].endswith("." + method) and row["status"] == "passed"
                for row in result.records) for method in EXACT_TEST_SUITES[3]["methods"])),
        "saved_field_query_case_executed": bool(result is not None and any(
            row["qualified_id"].endswith(".test_04_actual_saved_field_to_unseen_queries")
            and row["status"] == "passed" for row in result.records)),
        "io_scope": "original twenty component fixtures use memory bytes; four root groups create/fsync/read actual fields and queries",
        "opaque_named_bindings": dict(observer.opaque_named_bindings),
        "opaque_identity_objects": len(observer.opaque_objects),
        "declared_limits": plan["limits"], "provider_wall_limit_enforced_here": False,
        "local_cpu_or_rss_limiter_installed": False,
        "fixed_functional_fixtures_only": True, "model_quality_experiment": False,
        "native_pon_eligibility": False, "economic_credit": 0, "scientific_retry_count": 0,
        "interruption_policy": "any uncheckpointed suffix is unknown; never resubmit this once run",
    }
    ob.atomic_json(root / "RESULT.json", report)
    archive_info = make_archive(root, artifact, ob, plan["limits"])
    print(json.dumps({**archive_info, "run_id": RUN_ID,
                      "qualified_functional_result": report["qualified_functional_result"],
                      "test_groups_run": result.testsRun if result else 0,
                      "observer_totals": observer.totals, "evidence_failure": observer.failure,
                      "overall_run_entry_through_archive_identity_wall_seconds": time.perf_counter() - start_wall,
                      "overall_run_entry_through_archive_identity_cpu_seconds": time.process_time() - start_cpu},
                     sort_keys=True), flush=True)
    return 0 if report["qualified_functional_result"] else 1


if __name__ == "__main__":
    try:
        exit_code = run()
    except BaseException as failure:
        print(json.dumps({"run_id": RUN_ID, "qualified_functional_result": False,
                          "outer_failure_type": type(failure).__name__, "message": str(failure),
                          "traceback": "".join(traceback.format_exception(type(failure), failure,
                                                                         failure.__traceback__)),
                          "unknown_uncheckpointed_suffix": True, "scientific_retry_count": 0},
                         sort_keys=True), flush=True)
        raise
    raise SystemExit(exit_code)
