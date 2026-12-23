#!/usr/bin/env python3
"""V8 unsigned source domains with a distinct V50 route and retained V49 graph."""
from __future__ import annotations

import argparse
import importlib
import hashlib
import types
import json
import os
from pathlib import Path
import re
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
PLATFORM = "hia/platform/release_unsigned_full_v1"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if __name__ == "__main__":
    entry_path = ROOT / "scripts/ci/hia_exact_ci_python.py"
    entry_raw = entry_path.read_bytes()
    if len(entry_raw) != 3364 or hashlib.sha256(entry_raw).hexdigest() != (
            "4a2bd4620a56871c65199ff4e283a7b38f644f2ce60bb67011bd20dec7739fee"):
        raise ValueError("Unchanged canonical Python entry source required")
    python_entry = types.ModuleType("release_unsigned_v6_canonical_python")
    python_entry.__file__ = str(entry_path)
    python_entry.__package__ = ""
    exec(compile(entry_raw, str(entry_path), "exec", dont_inherit=True), python_entry.__dict__)
    python_entry.reexec_canonical_python()
from hia.platform.release_unsigned_current_graph_v8 import current

# These parameterized original suite helpers retain their original definitions.
# Neither their globals nor their source-root policy is modified.
original_suite_path = ROOT / "scripts/ci/hia_release_unsigned_full_v2.py"
original_suite_raw = original_suite_path.read_bytes()
if len(original_suite_raw) != 25810 or hashlib.sha256(original_suite_raw).hexdigest() != (
        "9b17a0cc71b9ed2b958e11b9cad6cb649fc6e4d081a47b7ce05edf40e1e5173f"):
    raise ValueError("Unchanged original V2 suite source required")
v2_driver = types.ModuleType("release_unsigned_v6_original_suite")
v2_driver.__file__ = str(original_suite_path)
v2_driver.__package__ = ""
exec(compile(original_suite_raw, str(original_suite_path), "exec", dont_inherit=True),
     v2_driver.__dict__)


def result_summary(result):
    return {key: result.get(key) for key in (
        "status", "expected_head", "hia_donor_commit", "original_reference_commit",
        "complete_original_crate_reference_built", "crate_test_suite_executed",
        "original_rust_crate_suite_passed", "original_rust_normal_differential_passed",
        "current_rust_crate_suite_passed", "current_rust_normal_differential_passed",
        "source_dependency_interval_verified",
    )}


def qualify(args):
    root = Path(args.root).resolve(strict=True)
    donor = Path(args.donor).resolve(strict=True)
    output = Path(args.output).resolve()
    if root != ROOT or re.fullmatch(r"[0-9a-f]{40}", args.expected_head) is None:
        raise ValueError("Run the committed driver from its exact actual producer")
    if output.exists() or any(output.is_relative_to(path) or path.is_relative_to(output)
                              for path in (root, donor)):
        raise ValueError("Use fresh independent evidence outside both source checkouts")
    sys.path.insert(0, str(root))
    c = importlib.import_module("hia.platform.release_unsigned_current_graph_v8.contract")
    c.require(Path(c.__file__).resolve() == root / c.NEW_PLATFORM / "contract.py",
              "V8 current graph contract came from another source")
    c.require(Path(current.__file__).resolve(strict=True) == root / c.NEW_PLATFORM / "current.py",
              "V8 current builder came from another actual producer")
    output.mkdir(parents=True, mode=0o700)
    started = time.monotonic()
    result = {
        "schema": 'trnm.release-unsigned-current-graph.v8', "status": "FAIL",
        "expected_head": args.expected_head, "source_root": str(root), "hia_donor_root": str(donor),
        "legacy_execution_root": str(donor), "legacy_execution_relabelled_as_current": False,
        "old_v7_gate_executed": False, "old_v7_failure_superseded": False,
        "hia_donor_commit": c.DONOR, "original_reference_commit": c.ORIGINAL,
        "driver": c.identity(Path(__file__)), "contract": c.identity(Path(c.__file__)),
        "complete_original_crate_reference_built": False, "crate_test_suite_executed": False,
        "original_rust_crate_suite_passed": False, "original_rust_normal_differential_passed": False,
        "whole_workspace_tested": False, "optional_features_tested": False,
        "current_package_format_passed": False, "current_strict_clippy_passed": False,
        "same_call_signature_authority_qualified": False, "accept_bundle_owner_qualified": False,
        "whole_crate_qualified": False, "direct_full_domain_qualified": False,
        "service_budget_qualified": False, "whole_chain_complete": False,
        "retirement_accepted": False, "production_activation": False,
        "old_qualification_modified": False, "old_pass_relabelled": False,
        "old_a_failure_superseded": False, "producer_graph_replaced": False,
        "legacy_generator_builder_checker_modified": False,
        "source_dependency_interval_verified": False,
        "current_rust_crate_suite_passed": False,
        "current_rust_normal_differential_passed": False,
        "current_source_selected_from_original_export": False,
        "artifact_policy": "Retain the entire output on every outcome; source maps and all commands are part of the result",
        "completed_stages": [], "final_checks": {},
    }
    c.save(output / "result.json", result)
    helper = previous = domains = env = rust_tools = tools_before = metadata = registry_before = None
    admission_before = None
    current_reader = graph = graph_authority = metadata_command_before = None
    prepared = prepared_env = prepared_identity = reference_before = suite_before = None
    natives = {}
    current_before = current_differential_before = original_streams_before = None
    reference_bridge_before = None
    quality_before = None
    completed = False
    saved_environment = dict(os.environ)
    try:
        helper, previous = c.legacy(root)
        domains = c.capture_domains(root, donor, args.expected_head, helper)
        result["source_domains_before"] = c.save_domains(output, "before", domains)
        c.save(output / "result.json", result)
        current_reader = c.current_input_reader(root, args.expected_head)
        graph, graph_authority = c.producer_graph(root, args.expected_head, current_reader)
        result["current_producer_graph"] = graph
        c.save(output / "current-producer-graph-before.json", graph)
        inputs_json = Path(args.inputs_json).resolve(strict=True) if args.inputs_json else None
        explicit = (args.hepta, args.compiler, args.rustc, args.cargo_home)
        if inputs_json is not None:
            c.require(not any(explicit) and not any(inputs_json.is_relative_to(path) for path in (root, donor)),
                      "Prepared inputs and explicit tool selection are distinct modes")
            prepared_identity = c.identity(inputs_json)
            prepared, prepared_env = c.load_current_inputs(
                inputs_json, root, args.expected_head, current_reader, graph)
            c.save(output / "prepared-inputs-before.json", prepared)
            hepta, compiler = prepared["hepta"], prepared_env["HIA_NATIVE_COMPILER"]
            rustc, cargo_home = prepared_env["TRNM_HIA_RUSTC"], prepared_env["CARGO_HOME"]
        else:
            c.require(all(explicit), "Explicit mode needs --hepta, --compiler, --rustc and --cargo-home")
            hepta, compiler, rustc, cargo_home = explicit
        selected = [Path(path).resolve(strict=True) for path in (hepta, cargo_home)]
        c.require(all(not output.is_relative_to(path) and not path.is_relative_to(output)
                      for path in selected), "Evidence cannot overlap the toolchain or Cargo cache")
        env, runtime, rust_tools, cargo = c.tooling(
            root, hepta, compiler, rustc, cargo_home, output / "tmp", helper)
        result["input_mode"] = "existing-current-graph-ci-receipt" if inputs_json else "explicit-existing-exact-tools"
        result["prepared_inputs"] = (
            {"path": str(inputs_json), **prepared_identity} if inputs_json else None)
        result["exact_tools_rebuilt_this_driver"] = False
        result["bound_environment"] = {name: env[name] for name in (
            "PATH", "CARGO_HOME", "TMPDIR", "TRNM_HIA_RUSTC", "RUSTC", "CARGO_BUILD_JOBS",
            "CARGO_INCREMENTAL", "CARGO_PROFILE_DEV_DEBUG", "CARGO_NET_OFFLINE",
            "HIA_TOOLCHAIN_ROOT", "HIA_NATIVE_COMPILER", "HIA_NATIVE_COMPILER_SHA256",
        )}

        def stage(name, argv, timeout, *, cwd=root):
            result["stage"] = name
            c.save(output / "result.json", result)
            print(json.dumps({"stage": name, "state": "running"}), flush=True)
            process = helper.run(output, name, argv, cwd=cwd, env=env, timeout=timeout)
            result["completed_stages"].append(name)
            c.save(output / "result.json", result)
            return process

        for name, checkout in (("producer-preflight", root), ("donor-preflight", donor)):
            observed = stage(name, ["bash", "scripts/project-preflight.sh", "--audit"], 30, cwd=checkout)
            c.require(json.loads(observed.stdout)["result"] == "PASS" and not observed.stderr,
                      "Actual source preflight failed")
        tools_before = c.tools_snapshot(root, env, helper, rust_tools)
        c.save(output / "tools-before.json", tools_before)
        rust_version = stage("exact-rust-identity", [env["TRNM_HIA_RUSTC"], "-Vv"], 15)
        c.require(("commit-hash: " + helper.RUST + "\n").encode() in rust_version.stdout
                  and b"host: x86_64-unknown-linux-gnu\n" in rust_version.stdout,
                  "Actual original Rust identity differs")
        metadata = json.loads(stage("complete-locked-metadata",
            [cargo, "metadata", "--locked", "--offline", "--format-version=1",
             "--manifest-path", root / "trillionnium/Cargo.toml"], 60, cwd=root / "trillionnium").stdout)
        metadata_command_before = c.metadata_command_snapshot(root, output, cargo, metadata)
        c.save(output / "current-metadata-command-before.json", metadata_command_before)
        registry_before = c.registry_snapshot(
            root, metadata, output / "registry", env, graph, graph_authority)
        c.save(output / "registry-before.json", registry_before)
        result["locked_registry_packages"] = len(registry_before["all_locked_archives"])
        result["resolved_registry_packages"] = len(registry_before["resolved_registry_sources"])
        admission_before = c.graph_admission(root, domains)
        c.save(output / "include-admission-before.json", admission_before)
        python = Path(sys.executable).resolve(strict=True)
        stage("generator-check-historical-donor",
              [python, "-B", donor / "hia/tools/generate_release_unsigned_full_v1.py",
               "--hia-root", donor / "hia", "--output", donor, "--check"], 60)
        for backend in ("direct", "selfhost"):
            argv = [python, "-B", donor / PLATFORM / "build.py",
                    "--repository", donor, "--backend", backend,
                    "--output", output / ("native-" + backend)]
            if backend == "selfhost":
                argv += ["--compiler", env["HIA_NATIVE_COMPILER"]]
            stage("native-" + backend, argv, 180)
            natives[backend] = previous.native_snapshot(donor, output / ("native-" + backend), backend)
        c.save(output / "native-before.json", natives)
        stage("complete-original-reference",
              [python, "-B", donor / PLATFORM / "run_reference.py", "--producer", donor,
               "--commit", c.ORIGINAL, "--output", output / "reference",
               "--rustc", env["TRNM_HIA_RUSTC"], "--cargo-home", env["CARGO_HOME"],
               "--tmpdir", output / "reference-tmp", "--adapter", donor / PLATFORM / "reference.rs"], 900)
        reference_before = c.reference_snapshot(
            root, donor, args.expected_head, output, stage, label="before-tests-and-differential")
        reference_bridge_before = c.reference_bridge_snapshot(output, "before-tests-and-differential")
        result["historical_reference_bridge_before"] = reference_bridge_before
        c.save(output / "reference-before.json", reference_before)
        result["complete_original_crate_reference_built"] = True
        suite_before = v2_driver.original_suite(root, output, reference_before, env, stage, c)
        result["crate_test_suite_executed"] = True
        result["crate_suite"] = suite_before
        c.save(output / "suite-before.json", suite_before)
        stage("full-original-rust-differential",
              [python, "-B", donor / PLATFORM / "observe.py", "observe",
               "--reference", output / "reference",
               "--selfhost", output / "native-selfhost/unsigned.so",
               "--direct", output / "native-direct/unsigned.so",
               "--output", output / "differential", "--full"], 3600)
        result["differential"] = previous.check_differential(
            output / "differential", reference_before, natives)
        original_streams_before = current.original_differential_snapshot(output, c)
        result["original_differential_streams"] = original_streams_before
        current_before = current.build_and_test(
            root, output, metadata, env, stage, c, graph, graph_authority)
        result["current_crate"] = current_before
        quality_before = current.quality(root, output, env, stage, c)
        result["current_release_quality"] = quality_before
        result["current_source_selected_from_original_export"] = False
        current_differential_before = current.compare(
            root, output, current_before, natives, c)
        result["current_differential"] = current_differential_before
        completed = True
    except BaseException as error:
        result["failure"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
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

        after_domains = after_tools = after_registry = after_reference = after_suite = None
        after_admission = None
        after_graph = after_metadata_command = None
        after_current = after_current_differential = after_original_streams = None
        after_quality = None
        after_natives = {}
        prepared_okay = None

        if domains is not None and helper is not None:
            def unchanged_domains():
                after = c.capture_domains(root, donor, args.expected_head, helper)
                receipt = c.save_domains(output, "after", after)
                c.require(after == domains, "Actual producer, historical donor or original Git domain changed")
                c.require(c.identity(Path(__file__)) == result["driver"]
                          and c.identity(Path(c.__file__)) == result["contract"],
                          "Executing V8 qualifier source changed")
                return receipt
            after_domains = check("three-source-domains", unchanged_domains)

        if graph is not None and current_reader is not None:
            def unchanged_current_graph():
                reader = c.current_input_reader(root, args.expected_head)
                after, authority = c.producer_graph(root, args.expected_head, reader)
                c.save(output / "current-producer-graph-after.json", after)
                c.require(after == graph, "Complete current Cargo source graph changed")
                if metadata is not None and env is not None:
                    c.validate_current_metadata(root, after, metadata, env, authority)
                return c.identity(output / "current-producer-graph-after.json")
            after_graph = check("complete-current-graph", unchanged_current_graph)

        if metadata_command_before is not None:
            def unchanged_current_metadata_command():
                after = c.metadata_command_snapshot(root, output, cargo, metadata)
                c.save(output / "current-metadata-command-after.json", after)
                c.require(after == metadata_command_before,
                          "Actual complete current metadata command or raw output changed")
                return after
            after_metadata_command = check("complete-current-metadata-command", unchanged_current_metadata_command)

        if prepared is not None and current_reader is not None:
            def unchanged_preparation():
                after, after_env = c.load_current_inputs(
                    inputs_json, root, args.expected_head, current_reader, graph)
                c.save(output / "prepared-inputs-after.json", after)
                c.require(c.identity(inputs_json) == prepared_identity
                          and after == prepared and after_env == prepared_env,
                          "Current CI preparation receipt or its source/tool/cache interval changed")
                return prepared_identity
            prepared_okay = check("current-prepared-inputs", unchanged_preparation)

        if admission_before is not None:
            def unchanged_admission():
                after = c.graph_admission(root, domains)
                c.save(output / "include-admission-after.json", after)
                c.require(after == admission_before, "Original added-include admission interval changed")
                return c.identity(output / "include-admission-after.json")
            after_admission = check("original-include-closure", unchanged_admission)

        if tools_before is not None and env is not None:
            def unchanged_tools():
                after = c.tools_snapshot(root, env, helper, rust_tools)
                c.save(output / "tools-after.json", after)
                c.require(after == tools_before, "Actual compiler, toolchain source or native link tools changed")
                return c.identity(output / "tools-after.json")
            after_tools = check("exact-tools", unchanged_tools)

        if registry_before is not None and env is not None:
            def unchanged_registry():
                rust_tools.check_cargo_context(root / "trillionnium", env)
                after = c.registry_snapshot(
                    root, metadata, output / "registry", env, graph, graph_authority)
                c.save(output / "registry-after.json", after)
                c.require(after == registry_before, "Current complete graph or locked source/archive interval changed")
                return {"identity": c.identity(output / "registry-after.json"), "packages": len(after["all_locked_archives"]),
                        "resolved_packages": len(after["resolved_registry_sources"])}
            after_registry = check("locked-registry", unchanged_registry)

        for backend, before in natives.items():
            def unchanged_native(backend=backend, before=before):
                after = previous.native_snapshot(donor, output / ("native-" + backend), backend)
                c.require(after == before, "Actual native unsigned HIA interval changed")
                return after
            observed = check("native-" + backend, unchanged_native)
            if observed is not None:
                after_natives[backend] = observed
        if natives:
            c.save(output / "native-after.json", after_natives)

        if reference_before is not None and env is not None:
            def unchanged_reference():
                after = c.reference_snapshot(
                    root, donor, args.expected_head, output, stage, label="after-tests-and-differential")
                c.verify_reference_bridge_interval(
                    output, "before-tests-and-differential", reference_bridge_before)
                result["historical_reference_bridge_after"] = c.reference_bridge_snapshot(
                    output, "after-tests-and-differential")
                c.save(output / "reference-after.json", after)
                c.require(after == reference_before, "Complete original Rust source/reference/dependencies changed")
                return after
            after_reference = check("complete-original-reference", unchanged_reference)

        if suite_before is not None:
            def unchanged_suite():
                after = v2_driver.suite_snapshot(output, c)
                c.save(output / "suite-after.json", after)
                c.require(after == suite_before, "Actual complete original suite receipts changed")
                return after
            after_suite = check("complete-original-crate-suite", unchanged_suite)

        if current_before is not None:
            def unchanged_current():
                after = current.snapshot(root, output, c)
                c.require(after == current_before,
                          "Actual current release library, observer, test or command interval changed")
                return after
            after_current = check("complete-current-crate-suite", unchanged_current)

        if quality_before is not None:
            def unchanged_quality():
                after = current.quality_snapshot(root, output, c)
                c.require(after == quality_before, "Current Release quality interval changed")
                return after
            after_quality = check("current-release-quality", unchanged_quality)

        if current_differential_before is not None:
            def unchanged_current_differential():
                after = current.comparison_snapshot(output, c)
                c.require(after == current_differential_before,
                          "Actual current comparison observations changed")
                return after
            after_current_differential = check("current-original-native-comparison", unchanged_current_differential)

        if original_streams_before is not None:
            def unchanged_original_streams():
                previous.check_differential(output / "differential", reference_before, natives)
                after = current.original_differential_snapshot(output, c)
                c.require(after == original_streams_before,
                          "Original/native raw observation streams changed during the current phase")
                return after
            after_original_streams = check("original-native-differential-raw-streams", unchanged_original_streams)

        interval = (
            after_domains is not None and after_admission is not None
            and after_graph is not None and metadata_command_before is not None
            and after_metadata_command == metadata_command_before
            and after_tools is not None and after_registry is not None
            and (prepared is None or prepared_okay is not None)
            and len(natives) == 2 and after_natives == natives
            and reference_before is not None and after_reference == reference_before
            and suite_before is not None and after_suite == suite_before
            and current_before is not None and after_current == current_before
            and quality_before is not None and after_quality == quality_before
            and current_differential_before is not None
            and after_current_differential == current_differential_before
            and original_streams_before is not None and after_original_streams == original_streams_before
        )
        result["source_dependency_interval_verified"] = interval
        def restore_environment():
            os.environ.clear()
            os.environ.update(saved_environment)
            c.require(dict(os.environ) == saved_environment, "Caller environment restoration failed")
            return {"restored": True}
        check("caller-environment-restoration", restore_environment)
        if failures:
            c.save(output / "final-check-failures.json", failures)
            result["final_check_failures"] = sorted(failures)
        if completed and interval and not failures:
            result.update(status="PASS", original_rust_crate_suite_passed=True,
                          original_rust_normal_differential_passed=True,
                          current_rust_crate_suite_passed=True,
                          current_rust_normal_differential_passed=True,
                          current_package_format_passed=True, current_strict_clippy_passed=True)
        else:
            result["status"] = "FAIL"
            result.setdefault("failure", "Required execution or final identity checks did not complete")
        result["seconds"] = time.monotonic() - started
        c.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--donor", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--inputs-json", type=Path, required=True)
    parser.add_argument("--hepta", type=Path)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--rustc", type=Path)
    parser.add_argument("--cargo-home", type=Path)
    result = qualify(parser.parse_args())
    print(json.dumps(result_summary(result), sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
