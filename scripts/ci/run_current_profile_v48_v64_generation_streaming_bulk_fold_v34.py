#!/usr/bin/env python3
'Execute retained generation-streaming-bulk-fold-v34 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
CI = ROOT / "scripts/ci"
for folder in (ROOT, CI):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
if __name__ == "__main__":
    import hia_exact_ci_python as python_entry
    if Path(python_entry.__file__).resolve(strict=True) != CI / "hia_exact_ci_python.py":
        raise RuntimeError("Canonical Python entry belongs to another source")
    python_entry.reexec_canonical_python()
import hia_exact_ci_inputs_v32 as inputs
import hia_current_profiles_current_v48_v64 as current_profile
inputs.require(Path(inputs.__file__).resolve(strict=True) == CI / "hia_exact_ci_inputs_v32.py",
               "Exact input admission belongs to another source")

PROFILE = "hia/platform/generation_streaming_bulk_fold_v34"
CAPACITIES = [0, 1, 180, 181, 512, 4096]
SCHEMAS = {("trnm.hia-public-exact-ci-inputs.current-v48-v64", "trnm.generation-current-producer-graph.v48-v64")}


def tool_snapshot(env):
    result = {}
    for name in ("cc", "as", "ld", "ar", "objcopy", "nm"):
        selected = shutil.which(name, path=env["PATH"])
        inputs.require(selected is not None, "Required native tool is absent: " + name)
        path = Path(selected).resolve(strict=True)
        result[name] = {"path": str(path), **inputs.identity(path)}
    return result


def result_readback(context, backend):
    report_path = context / "native/result.json"
    value = json.loads(report_path.read_bytes())
    inputs.require(value["schema"] == "trnm.hia.generation-streaming-bulk-fold-qualification.v34"
        and value["status"] == "PASS_NATIVE_STATIC_FOLD_DIFFERENTIAL"
        and value["backend"] == backend and value["source_admission_completed"] is True
        and value["source_interval_unchanged"] is True and value["native_images_unchanged"] is True
        and value["complete_original_capacities_retained"] is True
        and value["native_calls"] == 131036, "The actual native qualifier is incomplete")
    inputs.require([row["records"] for row in value["cases"]] == CAPACITIES,
                   "An original complete capacity fixture is missing")
    for row in value["cases"]:
        retained = context / ("native/records-" + str(row["records"]) + ".json")
        inputs.require(json.loads(retained.read_bytes()) == row and row["compared_bytes"] == 49283072
            and len(row["complete_bank_sha256"]) == 46,
            "The complete state observation differs from its retained actual result")
    for label in ("original", "checked"):
        controls = value["state_controls"][label]
        inputs.require(controls["status"] == "NATIVE_COMPLETE_STATE_CONTROLS_OBSERVED"
            and controls["unchanged_count_root_controls"] == 31 and len(controls["controls"]) == 31
            and len(set(controls["controls"])) == 31 and controls["later_legal_suffix"] is True
            and controls["equivalent_record_permutation"] is True,
            "The original complete-state controls were not preserved")
        linked = value["static_readback"][label]
        anchor = "trnm_g32_fold_step" if label == "original" else "trnm_g34_fold_step"
        inputs.require(Path(linked["image"]).resolve(strict=True) == (context / "native" / label / "fold.so").resolve(strict=True)
            and linked["public_exports"] == sorted(("f0", anchor))
            and inputs.identity(linked["image"]) == linked["identity"]
            and len(linked["rejected_data_controls"]) == 8
            and all(row["rejected"] is True for row in linked["rejected_data_controls"])
            and linked["altered_images_executed"] is False,
            "Static linked-object identity or negative controls differ")
        inputs.require(all(row["complete_text_equal_after_exact_relocations"] is True
            and row["actual_native_targets_bound_inside_image"] is True for row in linked["objects"].values()),
            "Actual complete native text and call targets were not admitted")
        normalized = value["object_readback"][label]
        inputs.require(normalized["object"] == normalized["replay"]
            and normalized["archive"]["members"] == ["fold.o"]
            and normalized["archive"]["member_sha256"] == normalized["object"]["sha256"]
            and len(normalized["rejected_data_controls"]) == 1
            and normalized["rejected_data_controls"][0]["rejected"] is True
            and normalized["altered_objects_executed"] is False,
            "Actual raw-object normalization or archive membership was not independently admitted")
    prepare = value["original_prepare_dynamic_readback"]
    inputs.require(prepare["exports"] == ["f0"] and len(prepare["rejected_data_controls"]) == 1
        and prepare["rejected_data_controls"][0]["rejected"] is True and prepare["altered_images_executed"] is False,
        "The retained prepare image did not bind its actual dynamic entry")
    normalized = value["object_readback"]["prepare"]
    inputs.require(normalized["object"] == normalized["replay"]
        and len(normalized["rejected_data_controls"]) == 1
        and normalized["rejected_data_controls"][0]["rejected"] is True
        and normalized["altered_objects_executed"] is False,
        "The retained prepare normalization was not independently admitted")
    inputs.require(all(value[name] is False for name in (
        "original_rust_compared", "public_node_qualified", "service_performance_qualified",
        "whole_chain_qualified", "production_activation")), "The component result overstates its domain")
    return {"result": str(report_path), **inputs.identity(report_path),
            "backend": backend, "native_calls": value["native_calls"],
            "capacities": CAPACITIES, "bytes_compared_per_case": 49283072,
            "original_state_controls_per_fold": 31, "linked_data_rejections": 17,
            "normalization_data_rejections": 3,
            "candidate_archive_sha256": value["candidate_build"]["archive_sha256"]}


def qualify(receipt, expected_head, output):
    output = Path(output).resolve()
    inputs.require(not output.exists() and not output.is_relative_to(ROOT),
                   "A fresh evidence directory outside the producer is required")
    output.mkdir(parents=True)
    report = {"schema": 'trnm.hia-current-profile.generation-streaming-bulk-fold-v34.v48-v64',
        "status": "FAIL", "expected_head": expected_head, "contexts": {},
        "native_static_fold_domain_qualified": False, "old_builds_or_results_reused": False,
        "original_rust_compared": False, "entire_node_native": False,
        "whole_chain_native": False, "service_performance_qualified": False,
        "production_activation": False}
    source_before = hepta_before = tools_before = python_before = prepared = env = None
    try:
        prepared, env = current_profile.load_inputs('generation-streaming-bulk-fold-v34', receipt, ROOT, expected_head)
        inputs.require((prepared["schema"], prepared.get("producer_graph", {}).get("schema")) in SCHEMAS
            and prepared["workspace_members"] == 30, "The retained V34 native profile requires the exact current V42 producer")
        canonical = Path(sys.executable).resolve(strict=True)
        inputs.require(Path(sys.executable) == canonical, "The native reader interpreter is not canonical")
        python_before = {"path": str(canonical), **inputs.identity(canonical)}
        tools_before = tool_snapshot(env)
        source_before = inputs.source_snapshot(ROOT, expected_head)
        hepta_before = inputs.hepta_snapshot(Path(prepared["hepta"]))
        inputs.save(output / "source-before.json", source_before)
        inputs.save(output / "hepta-before.json", hepta_before)
        inputs.save(output / "native-tools-before.json", tools_before)
        report.update(producer_input_schema=prepared["schema"], native_python=python_before,
                      current_rust_tests_executed=False, pq_provider_used=False)
        for name in (PROFILE + "/qualify_static.py", PROFILE + "/build_static.py",
                     "scripts/ci/run_generation_streaming_bulk_fold_v34.py",
                     ".github/workflows/generation-streaming-bulk-fold-v34.yml",
                     "hia/tests/test_generation_streaming_bulk_fold_v34.py"):
            inputs.require(name in source_before["sources"], "An executed source is outside exact admission: " + name)
        inputs.run(output, "source-controls", [canonical, "-B", "-m", "unittest",
            "hia.tests.test_generation_streaming_bulk_fold_v34", "-v"], cwd=ROOT, env=env, timeout=120)
        graph_controls = {"trnm.hia-public-exact-ci-inputs.current-v48-v64": "test_hia_current_cargo_graph_v48_v64.py"}
        if prepared["schema"] in graph_controls:
            inputs.run(output, "source-graph-controls", [canonical, "-B",
                CI / graph_controls[prepared["schema"]], "-v"], cwd=ROOT, env=env, timeout=180)
        for name, profile in (("copy", "hia/platform/checked_bulk_copy_v34"), ("fold", PROFILE)):
            inputs.run(output, name + "-derivation", [canonical, "-B", profile + "/authoring/generate.py",
                "--reference-root", ROOT, "--check"], cwd=ROOT, env=env, timeout=120)
        for backend in ("direct", "selfhost"):
            context = output / backend
            context.mkdir()
            temporary = context / "tmp"
            temporary.mkdir()
            runtime = {**env, "TMPDIR": str(temporary)}
            argv = [canonical, "-B", "-m", "hia.platform.generation_streaming_bulk_fold_v34.qualify_static",
                    "--backend", backend, "--output", context / "native"]
            if backend == "selfhost":
                argv += ["--compiler", env["HIA_NATIVE_COMPILER"],
                         "--compiler-sha256", env["HIA_NATIVE_COMPILER_SHA256"]]
            inputs.run(context, "actual-native-qualification", argv, cwd=ROOT, env=runtime, timeout=2400)
            report["contexts"][backend] = result_readback(context, backend)
        report["status"] = "PASS"
    except BaseException as error:
        report.update(status="FAIL", failure=repr(error))
        traceback.print_exc()
    finally:
        checks = {}
        if source_before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                inputs.save(output / "source-after.json", after)
                checks["source"] = after == source_before
            except BaseException as error:
                checks["source"] = False
                report["source_after_error"] = repr(error)
        if prepared is not None:
            try:
                reread, _ = current_profile.load_inputs('generation-streaming-bulk-fold-v34', receipt, ROOT, expected_head)
                checks["prepared_inputs"] = reread == prepared
                after = inputs.hepta_snapshot(Path(prepared["hepta"]))
                inputs.save(output / "hepta-after.json", after)
                checks["hepta"] = after == hepta_before
            except BaseException as error:
                checks["prepared_inputs"] = False
                report["prepared_after_error"] = repr(error)
        if tools_before is not None:
            try:
                after = tool_snapshot(env)
                inputs.save(output / "native-tools-after.json", after)
                checks["native_tools"] = after == tools_before
                checks["python"] = inputs.identity(python_before["path"]) == {
                    key: python_before[key] for key in ("bytes", "sha256")}
            except BaseException as error:
                checks["native_tools"] = False
                report["tools_after_error"] = repr(error)
        report["interval_checks"] = checks
        if (set(checks) != {"source", "prepared_inputs", "hepta", "native_tools", "python"}
                or not all(checks.values()) or set(report["contexts"]) != {"direct", "selfhost"}):
            report["status"] = "FAIL"
        report["native_static_fold_domain_qualified"] = report["status"] == "PASS"
        inputs.save(output / "result.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = qualify(args.inputs, args.expected_head, args.output)
    print(json.dumps({key: report[key] for key in ("schema", "status", "expected_head",
        "native_static_fold_domain_qualified", "entire_node_native", "whole_chain_native")}, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
