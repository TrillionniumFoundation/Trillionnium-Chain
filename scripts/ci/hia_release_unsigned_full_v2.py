#!/usr/bin/env python3
"""Complete ordinary unsigned comparison with independently bound source domains.

The current producer is never rewritten to the historical component graph.
Native HIA, native builders, observers and the complete original Rust test
suite execute under their own retained identities. Old v1 results stay v1.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
from pathlib import Path
import re
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
PLATFORM = "hia/platform/release_unsigned_full_v1"
OWN = "scripts/ci/hia_release_unsigned_full_v2.py"


def result_summary(result):
    return {key: result.get(key) for key in (
        "status", "expected_head", "hia_donor_commit", "original_reference_commit",
        "complete_original_crate_reference_built", "crate_test_suite_executed",
        "original_rust_crate_suite_passed", "original_rust_normal_differential_passed",
        "source_dependency_interval_verified",
    )}


def parse_test_summary(raw):
    found = re.findall(
        rb"(?m)^test result: ok\. ([0-9]+) passed; ([0-9]+) failed; "
        rb"([0-9]+) ignored; ([0-9]+) measured; ([0-9]+) filtered out;",
        raw,
    )
    if len(found) != 1:
        raise ValueError("Expected one complete, successful original test-harness summary")
    return tuple(map(int, found[0]))


def original_suite(root, output, reference, env, stage, contract):
    """Run the Cargo-emitted unchanged original crate's entire default test suite."""
    c = contract
    directory = output / "original-crate-suite"
    directory.mkdir()
    source = output / "reference/source"
    workspace = source / "trillionnium"
    target = output / "reference/target"
    cargo = Path(env["TRNM_HIA_RUSTC"]).with_name("cargo")
    metadata = c.read(output / "reference/commands/locked-metadata/stdout.raw")
    packages = [row for row in metadata["packages"] if row["name"] == "trnm-release-bundle"]
    c.require(len(packages) == 1, "Original release crate metadata is ambiguous")
    package = packages[0]
    crate = workspace / "crates/trnm-release-bundle"
    c.require(package["manifest_path"] == str(crate / "Cargo.toml")
              and len(package["targets"]) == 1
              and package["targets"][0]["kind"] == ["lib"]
              and package["targets"][0]["src_path"] == str(crate / "src/lib.rs"),
              "Complete original crate target roster changed")
    common = [cargo, "test", "--locked", "--offline", "--no-default-features",
              "-p", "trnm-release-bundle", "--manifest-path", workspace / "Cargo.toml",
              "--target-dir", target]
    report = {
        "schema": "trnm.release-unsigned-complete-original-tests.v2", "status": "FAIL",
        "original_commit": c.ORIGINAL, "original_reference_report": reference["report"],
        "original_source_inventory": reference["source_inventory"],
        "crate_features": [], "default_features": False,
        "tests_modified": False, "test_filter_used": False,
        "reference_build_relabelled_as_tests": False,
        "whole_workspace_tested": False, "optional_features_tested": False,
    }
    c.save(directory / "result.json", report)
    try:
        compiled = stage("original-crate-tests-build",
                         [*common, "--lib", "--no-run", "--message-format=json"], 300,
                         cwd=workspace)
        events = [json.loads(line) for line in compiled.stdout.splitlines()]
        c.require(events and events[-1] == {"reason": "build-finished", "success": True},
                  "Original test build did not finish")
        candidates = [row for row in events if row.get("reason") == "compiler-artifact"
                      and row.get("package_id") == package["id"]
                      and row["target"]["name"] == "trnm_release_bundle"
                      and row["profile"]["test"] is True and row.get("executable")]
        c.require(len(candidates) == 1, "Original test executable is ambiguous")
        artifact = candidates[0]
        executable = Path(artifact["executable"]).resolve(strict=True)
        c.require(artifact["fresh"] is False and artifact["features"] == []
                  and artifact["manifest_path"] == str(crate / "Cargo.toml")
                  and artifact["target"]["src_path"] == str(crate / "src/lib.rs")
                  and executable.is_relative_to(target.resolve(strict=True)),
                  "Original unit-test executable source or feature provenance differs")
        executable_before = c.identity(executable)
        c.save(directory / "cargo-test-artifact.json", artifact)

        listing = stage("original-crate-tests-list",
                        [executable, "--list", "--format=pretty"], 30, cwd=workspace)
        text = listing.stdout.decode("utf-8")
        names = [line[:-6] for line in text.splitlines() if line.endswith(": test")]
        tail = re.findall(r"(?m)^([0-9]+) tests?, ([0-9]+) benchmarks?$", text)
        c.require(len(tail) == 1 and len(names) > 0 and len(names) == len(set(names))
                  and tuple(map(int, tail[0])) == (len(names), 0),
                  "Original complete unit-test roster is empty or ambiguous")
        c.save(directory / "test-roster.json", names)
        executed = stage("original-crate-tests",
                         [executable, "--test-threads=1", "--nocapture"], 300, cwd=workspace)
        counts = parse_test_summary(executed.stdout)
        c.require(counts == (len(names), 0, 0, 0, 0),
                  "Original unit suite has failed, skipped, measured or filtered tests")
        docs = stage("original-crate-doctests", [*common, "--doc", "--", "--test-threads=1"],
                     300, cwd=workspace)
        doc_counts = parse_test_summary(docs.stdout)
        c.require(doc_counts == (0, 0, 0, 0, 0), "Pinned original zero-doctest roster changed")
        c.require(c.identity(executable) == executable_before,
                  "Original unit-test executable changed through execution")
        command_names = (
            "original-crate-tests-build", "original-crate-tests-list",
            "original-crate-tests", "original-crate-doctests",
        )
        receipts = {}
        for name in command_names:
            for filename in ("command.json", "stdout.raw", "stderr.raw"):
                path = output / "commands" / name / filename
                receipts[path.relative_to(output).as_posix()] = c.identity(path)
        report.update(status="PASS", unit_tests=len(names), unit_summary=list(counts),
                      doctest_summary=list(doc_counts), complete_default_crate_suite_executed=True,
                      test_binary={"path": str(executable), **executable_before},
                      test_roster=c.identity(directory / "test-roster.json"),
                      cargo_artifact=c.identity(directory / "cargo-test-artifact.json"),
                      command_receipts=receipts)
    except BaseException as error:
        report["failure"] = repr(error)
        (directory / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        c.save(directory / "result.json", report)
    return suite_snapshot(output, c)


def suite_snapshot(output, c):
    directory = output / "original-crate-suite"
    report = c.read(directory / "result.json")
    c.require(report["schema"] == "trnm.release-unsigned-complete-original-tests.v2"
              and report["status"] == "PASS" and report["original_commit"] == c.ORIGINAL
              and report["crate_features"] == [] and report["default_features"] is False
              and report["complete_default_crate_suite_executed"] is True
              and report["tests_modified"] is False and report["test_filter_used"] is False,
              "Complete original crate suite did not pass")
    executable = Path(report["test_binary"]["path"]).resolve(strict=True)
    c.require(executable.is_relative_to((output / "reference/target").resolve(strict=True))
              and c.identity(executable) == {key: report["test_binary"][key]
                                            for key in ("bytes", "sha256")},
              "Original test binary interval changed")
    c.require(c.identity(directory / "test-roster.json") == report["test_roster"]
              and c.identity(directory / "cargo-test-artifact.json") == report["cargo_artifact"],
              "Original test roster/artifact record changed")
    for name, expected in report["command_receipts"].items():
        c.canonical(name)
        c.require(c.identity(output / name) == expected, "Original test command receipt changed")
    return {"report": c.identity(directory / "result.json"), "unit_tests": report["unit_tests"],
            "unit_summary": report["unit_summary"], "doctest_summary": report["doctest_summary"],
            "test_binary": report["test_binary"], "test_roster": report["test_roster"],
            "cargo_artifact": report["cargo_artifact"],
            "command_receipts": report["command_receipts"]}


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
    c = importlib.import_module("hia.platform.release_unsigned_full_v2.contract")
    c.require(Path(c.__file__).resolve() == root / c.NEW_PLATFORM / "contract.py",
              "V2 contract came from another source")
    output.mkdir(parents=True, mode=0o700)
    started = time.monotonic()
    result = {
        "schema": "trnm.release-unsigned-full-ci.v2", "status": "FAIL",
        "expected_head": args.expected_head, "source_root": str(root), "hia_donor_root": str(donor),
        "hia_donor_commit": c.DONOR, "original_reference_commit": c.ORIGINAL,
        "driver": c.identity(Path(__file__)), "contract": c.identity(Path(c.__file__)),
        "complete_original_crate_reference_built": False, "crate_test_suite_executed": False,
        "original_rust_crate_suite_passed": False, "original_rust_normal_differential_passed": False,
        "whole_workspace_tested": False, "optional_features_tested": False,
        "same_call_signature_authority_qualified": False, "accept_bundle_owner_qualified": False,
        "whole_crate_qualified": False, "direct_full_domain_qualified": False,
        "service_budget_qualified": False, "whole_chain_complete": False,
        "retirement_accepted": False, "production_activation": False,
        "old_qualification_modified": False, "old_pass_relabelled": False,
        "old_a_failure_superseded": False, "producer_graph_replaced": False,
        "legacy_generator_builder_checker_modified": False,
        "source_dependency_interval_verified": False,
        "artifact_policy": "Retain the entire output on every outcome; source maps and all commands are part of the result",
        "completed_stages": [], "final_checks": {},
    }
    c.save(output / "result.json", result)
    helper = previous = domains = env = rust_tools = tools_before = metadata = registry_before = None
    admission_before = None
    prepared = prepared_env = prepared_identity = reference_before = suite_before = None
    natives = {}
    completed = False
    saved_environment = dict(os.environ)
    try:
        helper, previous = c.legacy(root)
        domains = c.capture_domains(root, donor, args.expected_head, helper)
        result["source_domains_before"] = c.save_domains(output, "before", domains)
        c.save(output / "result.json", result)
        inputs_json = Path(args.inputs_json).resolve(strict=True) if args.inputs_json else None
        explicit = (args.hepta, args.compiler, args.rustc, args.cargo_home)
        if inputs_json is not None:
            c.require(not any(explicit) and not any(inputs_json.is_relative_to(path) for path in (root, donor)),
                      "Prepared inputs and explicit tool selection are distinct modes")
            prepared_identity = c.identity(inputs_json)
            prepared, prepared_env = helper.load_inputs(inputs_json, root, args.expected_head)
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
        result["input_mode"] = "existing-original-ci-receipt" if inputs_json else "explicit-existing-exact-tools"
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
        registry_before = c.registry_snapshot(root, metadata, output / "registry", env)
        c.save(output / "registry-before.json", registry_before)
        result["locked_registry_packages"] = len(registry_before["all_locked_archives"])
        result["resolved_registry_packages"] = len(registry_before["resolved_registry_sources"])
        admission_before = c.graph_admission(root, domains)
        c.save(output / "include-admission-before.json", admission_before)
        python = Path(sys.executable).resolve(strict=True)
        stage("generator-check-historical-donor",
              [python, "-B", root / "hia/tools/generate_release_unsigned_full_v1.py",
               "--hia-root", donor / "hia", "--output", root, "--check"], 60)
        for backend in ("direct", "selfhost"):
            argv = [python, "-B", root / PLATFORM / "build.py",
                    "--repository", donor, "--backend", backend,
                    "--output", output / ("native-" + backend)]
            if backend == "selfhost":
                argv += ["--compiler", env["HIA_NATIVE_COMPILER"]]
            stage("native-" + backend, argv, 180)
            natives[backend] = previous.native_snapshot(root, output / ("native-" + backend), backend)
        c.save(output / "native-before.json", natives)
        stage("complete-original-reference",
              [python, "-B", root / PLATFORM / "run_reference.py", "--producer", root,
               "--commit", c.ORIGINAL, "--output", output / "reference",
               "--rustc", env["TRNM_HIA_RUSTC"], "--cargo-home", env["CARGO_HOME"],
               "--tmpdir", output / "reference-tmp", "--adapter", root / PLATFORM / "reference.rs"], 900)
        reference_before = previous.reference_snapshot(root, output / "reference", c.ORIGINAL, env,
                                                        label="before-tests-and-differential")
        c.save(output / "reference-before.json", reference_before)
        result["complete_original_crate_reference_built"] = True
        suite_before = original_suite(root, output, reference_before, env, stage, c)
        result["crate_test_suite_executed"] = True
        result["crate_suite"] = suite_before
        c.save(output / "suite-before.json", suite_before)
        stage("full-original-rust-differential",
              [python, "-B", root / PLATFORM / "observe.py", "observe",
               "--reference", output / "reference",
               "--selfhost", output / "native-selfhost/unsigned.so",
               "--direct", output / "native-direct/unsigned.so",
               "--output", output / "differential", "--full"], 3600)
        result["differential"] = previous.check_differential(
            output / "differential", reference_before, natives)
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
        after_natives = {}
        prepared_okay = None

        if domains is not None and helper is not None:
            def unchanged_domains():
                after = c.capture_domains(root, donor, args.expected_head, helper)
                receipt = c.save_domains(output, "after", after)
                c.require(after == domains, "Actual producer, historical donor or original Git domain changed")
                c.require(c.identity(Path(__file__)) == result["driver"]
                          and c.identity(Path(c.__file__)) == result["contract"],
                          "Executing v2 qualifier source changed")
                return receipt
            after_domains = check("three-source-domains", unchanged_domains)

        if prepared is not None and helper is not None:
            def unchanged_preparation():
                after, after_env = helper.load_inputs(inputs_json, root, args.expected_head)
                c.save(output / "prepared-inputs-after.json", after)
                c.require(c.identity(inputs_json) == prepared_identity
                          and after == prepared and after_env == prepared_env,
                          "Original CI preparation receipt or its source/tool/cache interval changed")
                return prepared_identity
            prepared_okay = check("original-prepared-inputs", unchanged_preparation)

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
                after = c.registry_snapshot(root, metadata, output / "registry", env)
                c.save(output / "registry-after.json", after)
                c.require(after == registry_before, "Original locked source/archive interval changed")
                return {"identity": c.identity(output / "registry-after.json"), "packages": len(after["all_locked_archives"]),
                        "resolved_packages": len(after["resolved_registry_sources"])}
            after_registry = check("locked-registry", unchanged_registry)

        for backend, before in natives.items():
            def unchanged_native(backend=backend, before=before):
                after = previous.native_snapshot(root, output / ("native-" + backend), backend)
                c.require(after == before, "Actual native unsigned HIA interval changed")
                return after
            observed = check("native-" + backend, unchanged_native)
            if observed is not None:
                after_natives[backend] = observed
        if natives:
            c.save(output / "native-after.json", after_natives)

        if reference_before is not None and env is not None:
            def unchanged_reference():
                after = previous.reference_snapshot(
                    root, output / "reference", c.ORIGINAL, env, label="after-tests-and-differential")
                c.save(output / "reference-after.json", after)
                c.require(after == reference_before, "Complete original Rust source/reference/dependencies changed")
                return after
            after_reference = check("complete-original-reference", unchanged_reference)

        if suite_before is not None:
            def unchanged_suite():
                after = suite_snapshot(output, c)
                c.save(output / "suite-after.json", after)
                c.require(after == suite_before, "Actual complete original suite receipts changed")
                return after
            after_suite = check("complete-original-crate-suite", unchanged_suite)

        interval = (
            after_domains is not None and after_admission is not None
            and after_tools is not None and after_registry is not None
            and (prepared is None or prepared_okay is not None)
            and len(natives) == 2 and after_natives == natives
            and reference_before is not None and after_reference == reference_before
            and suite_before is not None and after_suite == suite_before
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
                          original_rust_normal_differential_passed=True)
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
    parser.add_argument("--inputs-json", type=Path)
    parser.add_argument("--hepta", type=Path)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--rustc", type=Path)
    parser.add_argument("--cargo-home", type=Path)
    result = qualify(parser.parse_args())
    print(json.dumps(result_summary(result), sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
