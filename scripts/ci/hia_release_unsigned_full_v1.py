"""CI orchestration for the complete original V0 crate / unsigned HIA comparison."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
PLATFORM = "hia/platform/release_unsigned_full_v1"
SOURCE = "hia/src/release_bundle/release_unsigned_full_v1.hepta"
SOURCE_ID = {"bytes": 205890, "sha256": "69c05ac16f4cd3708f392d4815bb4ca1f71e00f8953a9e2bb745c69db0a566b2"}
CORE_SHA = "fae80165faf0593c1de98eb7f0e3889c2f2b0ce4d24ed22389b15d5edce33aa5"
HEPTA = "f33d8da316de8fdf27b504371f1a5310997ff548"
COMPILER_ID = {"bytes": 673903, "sha256": "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"}
RUST = "59807616e1fa2540724bfbac14d7976d7e4a3860"
ORIGINAL = "017149cc83a910426d39eda5f1e63e515c7e8e2f"
DIRECT_LIMIT = 1 << 20
CASES = (
    "one", "two", "seventeen-long", "two-fifty-seven", "no-required",
    "artifacts-4096", "packages-65536", "packages-100000", "inputs-65536",
    "inputs-100000", "required-100001", "combined-max",
)


def require(okay, message):
    if not okay:
        raise ValueError(message)


def identity(path):
    digest, size = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
            size += len(block)
    return {"bytes": size, "sha256": digest.hexdigest()}


def save(path, data):
    Path(path).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def read(path):
    return json.loads(Path(path).read_text())


def exact(path, expected):
    observed = identity(path)
    require(observed == {key: expected[key] for key in ("bytes", "sha256")},
            "Recorded artifact changed: " + str(path))
    return observed


def module_at(name, path):
    specification = importlib.util.spec_from_file_location(name, path)
    require(specification is not None and specification.loader is not None,
            "Cannot load retained source module")
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    require(Path(module.__file__).resolve() == Path(path).resolve(),
            "Retained source module came from another path")
    return module


def native_snapshot(root, directory, backend):
    report = read(directory / "build.json")
    require(report["schema"] == "trnm.release-unsigned-full-build.v1"
            and report["status"] == "PASS" and report["backend"] == backend
            and report["source_unchanged"] is True and report["fallback_used"] is False
            and report["toolchain"]["revision"] == HEPTA
            and report["core_sha256"] == CORE_SHA
            and report["source"] == SOURCE_ID and report["function_count"] == 79,
            "Actual unsigned HIA build is incomplete or identifies another source")
    require(report["source_binding"] == read(root / PLATFORM / "source-binding.json")
            and report["builder"] == identity(root / PLATFORM / "build.py")
            and report["generator"] == identity(root / "hia/tools/generate_release_unsigned_full_v1.py"),
            "Native builder/generator/source binding changed")
    if backend == "selfhost":
        require(report["compiler"]["identity"] == COMPILER_ID
                and report["compiler"]["returncode"] == 0,
                "Selfhost build did not use the exact compiler")
    else:
        require(report["borrowed_buffer_extent_limit"] == DIRECT_LIMIT,
                "The retained Direct buffer limit changed")
    return {"report": identity(directory / "build.json"),
            "source": exact(directory / "release_unsigned_full_v1.hepta", SOURCE_ID),
            "object": exact(directory / "unsigned.o", report["object"]),
            "library": exact(directory / "unsigned.so", report["library"]),
            "backend": backend}


def reference_snapshot(root, directory, reference_commit, env, *, label):
    report = read(directory / "result.json")
    require(report["schema"] == "trnm.release-unsigned-full-original-crate.v1"
            and report["status"] == "PASS" and report["genuine_commit"] == reference_commit
            and report["original_anchor"] == ORIGINAL and report["rust_commit"] == RUST
            and report["complete_original_crate_built"] is True and report["source_unchanged"] is True
            and report["original_function_extraction_used"] is False
            and report["crate_test_suite_executed"] is False
            and report["crate_features"] == [] and report["default_features"] is False
            and report["signature_approval"] is False,
            "A genuine complete original crate build is required")
    before = {"report": identity(directory / "result.json"),
              "source_inventory": exact(directory / "source-inventory.json", report["source_inventory"])}
    for key in ("binary", "library", "adapter"):
        path = Path(report[key]["path"]).resolve(strict=True)
        require(path.is_relative_to(directory) if key != "adapter"
                else path == root / PLATFORM / "reference.rs", "Original artifact path differs")
        before[key] = exact(path, report[key])
    rustc = Path(env["TRNM_HIA_RUSTC"]).resolve(strict=True)
    before["rustc"] = exact(rustc, report["rustc"])
    before["cargo"] = exact(rustc.with_name("cargo"), report["cargo"])
    for name, expected in report["original_guard_sources"].items():
        exact(root / name, expected)
    reference = module_at("ci_original_release_reference", root / PLATFORM / "run_reference.py")
    expected_sources = read(directory / "source-inventory.json")
    reference.verify_source(directory / "source", expected_sources)
    metadata_path = directory / "commands/locked-metadata/stdout.raw"
    metadata = read(metadata_path)
    workspace = directory / "source/trillionnium"
    require(metadata["workspace_root"] == str(workspace) and len(metadata["workspace_members"]) == 28,
            "Complete original workspace metadata changed")
    registry_before, registry_after = (read(directory / name)
                                     for name in ("registry-before.json", "registry-after.json"))
    require(registry_before == registry_after
            and len(registry_before) == report["locked_registry_packages"],
            "Original complete build dependency interval differs")
    for name, row in registry_before.items():
        require(identity(directory / "registry" / (name + ".crate"))["sha256"] == row["archive_sha256"],
                "Retained locked crate archive changed")
    sys.path.insert(0, str(root))
    gate = importlib.import_module("hia.tests.test_worker_commitment_hash")
    tools = importlib.import_module("hia.platform.auth_delta_candidate.run_signed_h1")
    require(Path(gate.__file__).resolve() == root / "hia/tests/test_worker_commitment_hash.py"
            and Path(tools.__file__).resolve() == root / "hia/platform/auth_delta_candidate/run_signed_h1.py",
            "Original dependency/context gate came from another source")
    tools.check_cargo_context(workspace, env)
    registry_now = gate.registry_inputs(metadata, (workspace / "Cargo.lock").read_bytes(), directory / "registry")
    save(directory.parent / ("registry-" + label + ".json"), registry_now)
    require(registry_now == registry_before, "Locked dependency source/archive changed across differential")
    before.update(metadata=identity(metadata_path), registry_before=identity(directory / "registry-before.json"),
                  registry_after=identity(directory / "registry-after.json"),
                  registry=identity(directory.parent / ("registry-" + label + ".json")),
                  locked_registry_packages=len(registry_now), source_files=len(expected_sources))
    return before


def check_differential(directory, reference, natives):
    report = read(directory / "result.json")
    require(report["schema"] == "trnm.release-unsigned-full-normal-differential.v1"
            and report["status"] == "PASS" and report["case_count"] == 12
            and report["normal_cases_only"] is True
            and report["full_domain_boundary_cases_executed"] is True
            and report["direct_full_domain_qualified"] is False
            and report["crate_test_suite_executed"] is False
            and report["signature_approval"] is False
            and report["whole_crate_qualified"] is False
            and report["production_activation"] is False
            and set(report["cases"]) == set(CASES)
            and set(report["libraries"]) == {"direct", "selfhost"},
            "The complete twelve-case original Rust/HIA differential did not pass")
    require(report["complete_original_crate_reference"]["result"] == reference["report"],
            "Differential used another original crate reference")
    counts = {"selfhost": 0, "direct": 0, "direct_not_run": 0}
    for name in CASES:
        case = report["cases"][name]
        fixture = case["fixture"]
        original = case["original"]
        require(case["status"] == "PASS" and original["reached_original_signature_boundary_once"] is True
                and original["signature_callback_refused"] is True
                and len(bytes.fromhex(original["output_hex"])) == 168
                and original["output_hex"] == fixture["expected_hex"],
                "Original public crate did not produce the complete expected projection: " + name)
        small = max(fixture["wire"]["bytes"], fixture["workspace_bytes"]) <= DIRECT_LIMIT
        require(set(case["native"]) == ({"selfhost", "direct"} if small else {"selfhost"})
                and set(case["not_run"]) == (set() if small else {"direct"}),
                "Normal backend domain differs: " + name)
        counts["direct_not_run"] += int(not small)
        for backend, observed in case["native"].items():
            require(observed["status_word"] == 0 and observed["output_hex"] == original["output_hex"]
                    and observed["input_unchanged"] is True
                    and observed["allocation_guards_unchanged"] == [True, True, True]
                    and observed["allocation_ranges_disjoint"] is True
                    and observed["source"] == SOURCE_ID
                    and observed["library"] == natives[backend]["library"],
                    "Actual unsigned HIA result/provenance differs: " + name + "/" + backend)
            counts[backend] += 1
    require(counts == {"selfhost": 12, "direct": 5, "direct_not_run": 7},
            "Normal execution roster is incomplete")
    return {"report": identity(directory / "result.json"), "case_count": 12, **counts}


def qualify(root, expected_head, inputs_json, output):
    root, inputs_json = Path(root).resolve(strict=True), Path(inputs_json).resolve(strict=True)
    output = Path(output).resolve()
    require(re.fullmatch(r"[0-9a-f]{40}", expected_head) is not None, "Use one exact Git commit")
    require(HERE == root / "scripts/ci", "Run the driver from its actual bound source checkout")
    require(not output.exists() and not output.is_relative_to(root)
            and not inputs_json.is_relative_to(root), "Use fresh evidence outside the source checkout")
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    result = {
        "schema": "trnm.release-unsigned-full-ci.v1", "status": "FAIL", "expected_head": expected_head,
        "source_root": str(root), "prepared_inputs": str(inputs_json),
        "original_reference_commit": ORIGINAL, "driver": identity(Path(__file__)), "source": SOURCE_ID,
        "complete_original_crate_reference_built": False,
        "original_rust_normal_differential_passed": False,
        "crate_test_suite_executed": False, "whole_workspace_tested": False,
        "same_call_signature_authority_qualified": False,
        "accept_bundle_owner_qualified": False, "whole_crate_qualified": False,
        "direct_full_domain_qualified": False, "service_budget_qualified": False,
        "whole_chain_complete": False, "retirement_accepted": False, "production_activation": False,
        "old_qualification_modified": False, "old_pass_relabelled": False,
        "source_dependency_interval_verified": False,
        "artifact_policy": "Retain this entire output and the common input evidence on every outcome",
        "completed_stages": [], "final_checks": {},
    }
    save(output / "result.json", result)
    helper = prepared = env = input_identity = reference_before = None
    natives = {}
    completed = False
    try:
        helper = importlib.import_module("hia_exact_ci_inputs")
        require(Path(helper.__file__).resolve() == root / "scripts/ci/hia_exact_ci_inputs.py",
                "Common preparation helper came from another checkout")
        input_identity = identity(inputs_json)
        prepared, env = helper.load_inputs(inputs_json, root, expected_head)
        require(prepared["status"] == "PASS" and prepared["expected_head"] == expected_head,
                "Common exact input preparation did not pass")
        save(output / "inputs-before.json", prepared)
        require(identity(root / SOURCE) == SOURCE_ID, "This versioned unsigned source differs")
        require(env["HIA_NATIVE_COMPILER_SHA256"] == COMPILER_ID["sha256"], "Compiler pin differs")
        exact(Path(env["HIA_NATIVE_COMPILER"]), COMPILER_ID)

        def stage(name, argv, timeout):
            result["stage"] = name
            save(output / "result.json", result)
            print(json.dumps({"stage": name, "state": "running"}), flush=True)
            process = helper.run(output, name, argv, cwd=root, env=env, timeout=timeout)
            result["completed_stages"].append(name)
            save(output / "result.json", result)
            return process

        tree_result = stage("separate-source-domains", ["git", "--no-replace-objects", "rev-parse",
            expected_head + ":trillionnium", ORIGINAL + ":trillionnium",
            expected_head + ":config/pon", ORIGINAL + ":config/pon"], 60)
        trees = tree_result.stdout.decode().splitlines()
        require(len(trees) == 4 and all(re.fullmatch(r"[0-9a-f]{40}", value) for value in trees)
                and trees[0] == trees[1], "Current and original complete Rust trees differ")
        result["source_domains"] = {
            "candidate": {"commit": expected_head, "trillionnium_tree": trees[0], "config_pon_tree": trees[2]},
            "reference": {"commit": ORIGINAL, "trillionnium_tree": trees[1], "config_pon_tree": trees[3]},
            "complete_rust_tree_identical": True,
            "current_config_relabelled_as_original": False,
        }
        python = Path(sys.executable).resolve(strict=True)
        stage("generator-check", [python, "-B", root / "hia/tools/generate_release_unsigned_full_v1.py",
            "--hia-root", root / "hia", "--output", root, "--check"], 60)
        execute_stages(root, output, env, stage, python, natives)
        reference_before = reference_snapshot(root, output / "reference", ORIGINAL, env,
                                              label="before-differential")
        save(output / "reference-before.json", reference_before)
        result["complete_original_crate_reference_built"] = True
        stage("full-original-rust-differential", [python, "-B", root / PLATFORM / "observe.py", "observe",
            "--reference", output / "reference", "--selfhost", output / "native-selfhost/unsigned.so",
            "--direct", output / "native-direct/unsigned.so", "--output", output / "differential",
            "--full"], 3600)
        result["differential"] = check_differential(output / "differential", reference_before, natives)
        completed = True
    except BaseException as error:
        result["failure"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        finalize(root, expected_head, inputs_json, output, result, helper, prepared, env,
                 input_identity, reference_before, natives, completed, started)
    return result


def execute_stages(root, output, env, stage, python, natives):
    for backend in ("direct", "selfhost"):
        argv = [python, "-B", root / PLATFORM / "build.py", "--repository", root,
                "--backend", backend, "--output", output / ("native-" + backend)]
        if backend == "selfhost":
            argv += ["--compiler", env["HIA_NATIVE_COMPILER"]]
        stage("native-" + backend, argv, 180)
        natives[backend] = native_snapshot(root, output / ("native-" + backend), backend)
    save(output / "native-before.json", natives)
    stage("complete-original-reference", [python, "-B", root / PLATFORM / "run_reference.py",
        "--producer", root, "--commit", ORIGINAL, "--output", output / "reference",
        "--rustc", env["TRNM_HIA_RUSTC"], "--cargo-home", env["CARGO_HOME"],
        "--tmpdir", output / "tmp", "--adapter", root / PLATFORM / "reference.rs"], 900)


def finalize(root, expected_head, inputs_json, output, result, helper, prepared, env,
             input_identity, reference_before, natives, completed, started):
    failures = {}

    def check(name, operation):
        try:
            value = operation()
            result["final_checks"][name] = {"status": "PASS", "observation": value}
            return value
        except BaseException as error:
            failures[name] = {"error": repr(error), "traceback": traceback.format_exc()}
            result["final_checks"][name] = {"status": "FAIL", "error": repr(error)}
            return None

    def inputs_unchanged():
        after, after_env = helper.load_inputs(inputs_json, root, expected_head)
        save(output / "inputs-after.json", after)
        require(identity(inputs_json) == input_identity and after == prepared and after_env == env,
                "The complete prepared source/tool/dependency domain changed")
        exact(Path(__file__), result["driver"])
        require(identity(root / SOURCE) == SOURCE_ID, "Unsigned HIA source changed")
        return {"inputs_report": input_identity, "current_source_and_tools_rechecked": True}

    inputs_okay = (check("inputs", inputs_unchanged)
                   if helper is not None and prepared is not None and env is not None else None)
    after_native = {}
    for backend, before in natives.items():
        def native_unchanged(backend=backend, before=before):
            after = native_snapshot(root, output / ("native-" + backend), backend)
            require(after == before, "Unsigned native artifact interval changed")
            return after
        observed = check("native-" + backend, native_unchanged)
        if observed is not None:
            after_native[backend] = observed
    if natives:
        save(output / "native-after.json", after_native)
    after_reference = None
    if reference_before is not None and inputs_okay is not None:
        def reference_unchanged():
            after = reference_snapshot(root, output / "reference", ORIGINAL, env,
                                       label="after-differential")
            save(output / "reference-after.json", after)
            require(after == reference_before, "Original source/tool/dependency/reference interval changed")
            return after
        after_reference = check("reference", reference_unchanged)
    interval = (inputs_okay is not None and len(natives) == 2 and after_native == natives
                and reference_before is not None and after_reference == reference_before)
    result["source_dependency_interval_verified"] = interval
    if failures:
        save(output / "final-check-failures.json", failures)
        result["final_check_failures"] = sorted(failures)
    if completed and interval and not failures:
        result.update(status="PASS", original_rust_normal_differential_passed=True)
    else:
        result["status"] = "FAIL"
        result.setdefault("failure", "Required execution or final identity checks did not complete")
    result["seconds"] = time.monotonic() - started
    save(output / "result.json", result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--inputs-json", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.root, args.expected_head, args.inputs_json, args.output)
    print(json.dumps({key: result[key] for key in ("status", "expected_head", "original_reference_commit",
        "complete_original_crate_reference_built", "original_rust_normal_differential_passed",
        "source_dependency_interval_verified")}))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
