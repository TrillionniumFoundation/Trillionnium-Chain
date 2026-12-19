#!/usr/bin/env python3
"""Qualify V40 dispatch in the complete current M12 and Node library suites.

This is a new current-source qualification. It does not relabel the historical
V39 qualification, qualify ignored tests, or claim a whole-chain native port.
"""
from __future__ import annotations

import argparse
import importlib
import json
from pathlib import Path
import re
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / "scripts/ci"
for entry in (ROOT, CI_ROOT):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))
if __name__ == "__main__":
    import hia_exact_ci_python as python_entry
    if Path(python_entry.__file__).resolve(strict=True) != CI_ROOT / "hia_exact_ci_python.py":
        raise RuntimeError("Canonical Python entry belongs to another producer")
    python_entry.reexec_canonical_python()

import hia_exact_ci_inputs_v40 as inputs
import hia_current_graph_compat_v40 as compat
import hia_registry_source_snapshot as registry
import run_generation_streaming_prepare_v32 as shared

for module, name in ((inputs, "hia_exact_ci_inputs_v40.py"),
                     (compat, "hia_current_graph_compat_v40.py"),
                     (registry, "hia_registry_source_snapshot.py"),
                     (shared, "run_generation_streaming_prepare_v32.py")):
    inputs.require(Path(module.__file__).resolve(strict=True) == CI_ROOT / name,
                   "Dispatch consumer imported a foreign reader: " + name)
inputs.require(shared.ROOT == ROOT, "Shared source reader belongs to another producer")

exact = shared.exact
ordinary = shared.ordinary
PROFILE = "hia/platform/generation_streaming_dispatch_v40"
ENTRY = "trnm_g40_dispatch_step"
FEATURE = "hia-generation-dispatch-native"
FEATURES = ("hia-generation-prepare-native", "hia-generation-local-mutation-native",
            "hia-generation-checked-bulk-fold-native", FEATURE)
ENTRIES = ("trnm_g32_prepare_step", "trnm_g33_mutate_step", "trnm_g34_fold_step", ENTRY)
PACKAGES = {"m12": "trnm-service-settlement", "node": "trnm-pon-node"}
CONTEXTS = (("current-default", None), ("direct-dispatch", "direct"),
            ("selfhost-dispatch", "selfhost"))
TEST_SOURCES = {
    "m12": ("trnm-service-settlement/src/native_generation_budget_v2/tests/native_dispatch_v40.rs",
            "native_generation_budget_v2::tests::native_dispatch_v40::"),
    "node": ("trnm-pon-node/src/store/async_w1_generation_v2/tests/recovery_v3/native_dispatch_v40.rs",
             "store::async_w1_generation_v2::tests::recovery_v3::native_dispatch_v40::"),
}
NATIVE_SELECTORS = ("TRNM_HIA_PREPARE_BACKEND", "TRNM_HIA_PREPARE_COMPILER",
                    "TRNM_HIA_PREPARE_COMPILER_SHA256")


def declared_names(source, prefix):
    inputs.require(isinstance(source, str) and isinstance(prefix, str), "Invalid dispatch test source")
    inputs.require(re.search(r"#\[\s*ignore(?:\s|\]|=)", source) is None,
                   "A required dispatch test was ignored")
    names = re.findall(r"(?m)^\s*#\[test\]\s*\n\s*fn ([A-Za-z_][A-Za-z0-9_]*)\s*\(", source)
    inputs.require(names and len(names) == source.count("#[test]")
                   and len(names) == len(set(names)), "Incomplete or duplicate dispatch test declarations")
    return sorted(prefix + name for name in names)


def verify_features(features, native, kind):
    inputs.require(type(native) is bool and kind in (*PACKAGES, "boundary")
                   and isinstance(features, list) and all(isinstance(name, str) for name in features)
                   and len(features) == len(set(features)), "Malformed feature observation")
    expected = ("native", "local-mutation", "checked-bulk-fold", "dispatch") if kind == "boundary" else FEATURES
    exact(sorted(name for name in features if name != "default"), sorted(expected) if native else [],
          "Actual Cargo feature closure differs from the explicit dispatch profile")


def verify_entries(symbols, native):
    inputs.require(type(native) is bool and isinstance(symbols, dict)
                   and all(isinstance(name, str) and isinstance(kind, str)
                           for name, kind in symbols.items()), "Malformed native symbol observation")
    actual = {name: kind for name, kind in symbols.items()
              if re.fullmatch(r"trnm_g[0-9]+_[A-Za-z0-9_]+_step", name)}
    exact(actual, {name: "T" for name in ENTRIES} if native else {},
          "Actual consumer ELF has another native entry roster")


def complete_execution(raw, expected, ignored, previous=None):
    """Require every actual libtest entry and an unfiltered successful finish."""
    inputs.require(isinstance(raw, bytes) and isinstance(expected, list)
                   and expected == sorted(set(expected)) and expected
                   and isinstance(ignored, list) and ignored == sorted(set(ignored))
                   and set(ignored) <= set(expected), "Invalid complete test registry")
    text = raw.decode("utf-8")
    rows = re.findall(r"(?m)^test ([A-Za-z_][A-Za-z0-9_:]*) \.\.\. (.+)$", text)
    inputs.require(len(rows) == len(expected) and sorted(name for name, _ in rows) == expected,
                   "A complete retained library test disappeared, repeated or was not observed")
    statuses = dict(rows)
    inputs.require(all(status == "ok" if name not in ignored else
                       status == "ignored" or status.startswith("ignored, ")
                       for name, status in rows), "A library test failed or acquired an unlisted ignore")
    ignored_statuses = {name: statuses[name] for name in ignored}
    if previous is not None:
        exact(ignored_statuses, previous, "A retained ignored test or its reason changed")
    summaries = re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; (\d+) ignored; "
                           r"0 measured; 0 filtered out; finished in .+$", text)
    exact(summaries, [(str(len(expected) - len(ignored)), str(len(ignored)))],
          "Full library execution did not finish with zero filtered tests")
    return {"registered": len(expected), "passed": len(expected) - len(ignored),
            "failed": 0, "ignored": len(ignored), "filtered": 0,
            "tests": [name for name in expected if name not in ignored],
            "preexisting_current_ignored": ignored_statuses, "ignored_tests_qualified": False}


def cargo_arguments(env, operation, native, kind=None):
    inputs.require(operation in ("test", "clippy") and type(native) is bool
                   and (kind in PACKAGES if operation == "test" else kind is None),
                   "Unknown full-library Cargo context")
    argv = [Path(env["TRNM_HIA_RUSTC"]).with_name("cargo"), operation, "--locked", "--offline",
            "--manifest-path", ROOT / "trillionnium/Cargo.toml", "--no-default-features"]
    for package in ([PACKAGES[kind]] if kind else PACKAGES.values()):
        argv += ["-p", package]
    if native:
        argv += ["--features", FEATURE]
    if operation == "test":
        argv += ["--lib", "--no-run", "--message-format=json"]
    else:
        argv += ["--all-targets", "--", "-D", "warnings"]
    return argv


def library_suite(context, kind, backend, env, baseline, required):
    native, package = backend is not None, PACKAGES[kind]
    compiled = inputs.run(context, kind + "-build", cargo_arguments(env, "test", native, kind),
        cwd=ROOT / "trillionnium", env=shared.cargo_environment(env), timeout=2400)
    events = [json.loads(line) for line in compiled.stdout.splitlines() if line]
    inputs.require(events and events[-1] == {"reason": "build-finished", "success": True},
                   "Incomplete actual Cargo test build")
    artifacts = [row for row in events if row.get("reason") == "compiler-artifact"
                 and row["target"]["kind"] == ["lib"]
                 and row["target"]["name"] == package.replace("-", "_")
                 and row["profile"]["test"] is True and row.get("executable")]
    inputs.require(len(artifacts) == 1, "Expected exactly one actual library test executable")
    artifact = artifacts[0]
    executable, target = Path(artifact["executable"]), Path(env["CARGO_TARGET_DIR"])
    inputs.require(not artifact["fresh"] and executable.parent == target / "debug/deps"
                   and Path(artifact["target"]["src_path"]) == ROOT / "trillionnium/crates" / package / "src/lib.rs"
                   and artifact["profile"]["debug_assertions"] is True
                   and artifact["profile"]["opt_level"] == ("3" if kind == "node" else "0"),
                   "Actual test source, freshness or original Cargo profile differs")
    verify_features(artifact["features"], native, kind)
    if native:
        boundary = [row for row in events if row.get("reason") == "compiler-artifact"
                    and row["target"]["kind"] == ["lib"]
                    and row["target"]["name"] == "trnm_generation_prepare_boundary"]
        inputs.require(boundary, "Native boundary feature observation is missing")
        for row in boundary:
            verify_features(row["features"], True, "boundary")
    identity = ordinary(executable)
    with executable.open("rb") as stream:
        inputs.require(stream.read(4) == b"\x7fELF", "Actual library test image is not ELF")
    inputs.save(context / (kind + "-artifact.json"), {"artifact": artifact, "identity": identity})
    cwd = ROOT / "trillionnium/crates" / package
    listing = inputs.run(context, kind + "-registry", [executable, "--list", "--format", "terse"],
                         cwd=cwd, env=env, timeout=60)
    names = shared.registered_tests(listing.stdout)
    ignored_listing = inputs.run(context, kind + "-ignored-registry",
        [executable, "--ignored", "--list", "--format", "terse"], cwd=cwd, env=env, timeout=60)
    ignored = shared.registered_tests(ignored_listing.stdout, allow_empty=True)
    if native:
        inputs.require(baseline is not None and set(baseline["registry"]) <= set(names)
                       and set(required) <= set(names) and not set(required) & set(ignored),
                       "A retained or required dispatch test is missing or ignored")
        exact(ignored, baseline["ignored_registry"], "Native selection added or removed an ignored test")
    else:
        inputs.require(not set(names) & set(required), "Default library activated a dispatch-only test")
    verify_entries(shared.public_symbols(context, kind + "-elf-symbols", executable, env), native)
    executed = inputs.run(context, kind + "-execute",
        [executable, "--test-threads=1", "--format", "pretty"], cwd=cwd, env=env, timeout=2400, check=False)
    inputs.require(executed.returncode == 0, "Actual complete library suite failed: " + kind)
    observation = complete_execution(executed.stdout, names, ignored,
        baseline["executed"]["preexisting_current_ignored"] if native else None)
    exact(ordinary(executable), identity, "Actual test image changed during execution")
    return {"executable": str(executable), "identity": identity, "features": artifact["features"],
            "original_test_profile": artifact["profile"], "registry": names, "ignored_registry": ignored,
            "required_dispatch_tests": required if native else [], "executed": observation}


def dispatch_readback(context, target, backend, source, component, libraries):
    archive_reader = importlib.import_module("hia.platform.generation_streaming_bulk_fold_v34.qualify_static")
    link_reader = importlib.import_module("hia.platform.generation_witness_constructor_v17.link_readback")
    for module, path in ((archive_reader, "hia/platform/generation_streaming_bulk_fold_v34/qualify_static.py"),
                         (link_reader, "hia/platform/generation_witness_constructor_v17/link_readback.py")):
        inputs.require(Path(module.__file__).resolve(strict=True) == ROOT / path,
                       "Foreign native artifact reader")
    receipts = sorted(target.glob(
        "debug/build/trnm-generation-prepare-boundary-*/out/dispatch-v40/v40-native-build.json"))
    inputs.require(receipts, "Actual Cargo compilation emitted no dispatch archive")
    result = []
    for index, path in enumerate(receipts):
        directory, actual = path.parent, json.loads(path.read_bytes())
        inputs.require(actual["schema"] == "trnm.hia.generation-streaming-dispatch-static.v40"
                       and actual["status"] == "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED"
                       and actual["backend"] == backend and actual["public"] == ENTRY,
                       "Actual Cargo dispatch archive belongs to another profile")
        for name, digest in actual["source_sha256"].items():
            inputs.require(name in source["sources"] and source["sources"][name]["sha256"] == digest
                           and ordinary(ROOT / name)["sha256"] == digest,
                           "Actual dispatch composition differs from the captured source")
        for name, digest in actual["producer_sha256"].items():
            relative = PROFILE + "/" + name
            inputs.require(relative in source["sources"] and source["sources"][relative]["sha256"] == digest
                           and ordinary(ROOT / relative)["sha256"] == digest,
                           "Actual dispatch producer differs from the captured source")
        obj = directory / "dispatch.o"
        exact(ordinary(obj)["sha256"], component["backends"][backend]["build"]["object_sha256"],
              "Actual Cargo dispatch object differs from the freshly executed component object")
        checked = archive_reader.object_readback(directory, "dispatch", ENTRY,
            actual["compiler_receipt"], directory / "libtrnm_generation_dispatch_v40.a")
        linked = {}
        for kind, library in libraries.items():
            executable = Path(library["executable"])
            exact(ordinary(executable), library["identity"], "Executed library changed before readback")
            linked[kind] = link_reader.check_object(executable.read_bytes(), obj.read_bytes(), ENTRY, set(ENTRIES))
            exact(ordinary(executable), library["identity"], "Executed library changed during readback")
        record = {"receipt": shared.retain(path, context / ("dispatch-receipt-" + str(index) + ".json")),
                  "archive_readback": checked, "actual_executed_library_readback": linked}
        inputs.save(context / ("dispatch-readback-" + str(index) + ".json"), record)
        result.append(record)
    return result


def qualify(input_receipt, expected_head, output):
    input_receipt, output = Path(input_receipt).resolve(strict=True), Path(output).resolve()
    inputs.require(not output.exists() and not output.is_relative_to(ROOT),
                   "Use a fresh evidence directory outside the producer checkout")
    output.mkdir(parents=True)
    result = {"schema": "trnm.generation-dispatch-consumer-public-ci.v40", "status": "FAIL",
              "expected_head": expected_head, "root": str(ROOT), "contexts": {},
              "current_complete_active_libraries_qualified": False,
              "source_and_registry_intervals_unchanged": False,
              "historical_v39_qualification_reused": False,
              "historical_original_full_libraries_compared": False,
              "all_retained_native_objects_requalified": False,
              "ignored_tests_qualified": False, "whole_chain_native": False,
              "production_activation": False}
    before = extra_before = registry_before = registry_metadata = env = python_before = None

    def interval(directory, phase):
        observed = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(directory / ("source-" + phase + ".json"), observed)
        exact(observed, before, "The complete producer source interval changed")
        observed = shared.extra_compiled_snapshot(ROOT, expected_head)
        inputs.save(directory / ("compiled-inputs-" + phase + ".json"), observed)
        exact(observed, extra_before, "An original include_str/include_bytes input changed")
        observed = registry.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
        inputs.save(directory / ("registry-" + phase + ".json"), observed)
        exact(observed, registry_before, "An actual locked registry archive or source changed")

    try:
        # This independently checks the new reader's exact reviewed bytes and
        # Git binding before allowing a v6 receipt into the V40 runner.
        reader = compat.load_reader(ROOT, expected_head)
        prepared, env = reader.load_inputs(input_receipt, ROOT, expected_head)
        selected = compat.input_profile(prepared)
        inputs.require(selected["input_schema"] == "trnm.hia-public-exact-ci-inputs.v6",
                       "Dispatch qualification requires its separately admitted v6 inputs")
        compat.metadata_profile(prepared["producer_graph"], prepared["producer_metadata"])
        result["producer_inputs"] = {"receipt": ordinary(input_receipt),
            "schema": prepared["schema"], "graph": prepared["producer_graph"],
            "default_metadata": prepared["producer_metadata"]}
        scoped = {"RUSTC": prepared["tools"]["rustc"]["path"], "CARGO_PROFILE_DEV_DEBUG": "0"}
        exact({name: env.get(name) for name in scoped}, scoped, "Prepared compiler scope differs")
        del env["CARGO_PROFILE_DEV_DEBUG"]
        result["prepared_build_only_environment"] = {"CARGO_PROFILE_DEV_DEBUG": "0"}
        result["selected_rustc"] = prepared["tools"]["rustc"]
        python_before = shared.build_python(env)
        result["native_build_python"] = python_before
        overrides = {"RUSTFLAGS", "RUSTDOCFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
            "CARGO_ENCODED_RUSTFLAGS", "CARGO_ENCODED_RUSTDOCFLAGS", "RUSTC_BOOTSTRAP",
            "CARGO_BUILD_TARGET", "CARGO_TARGET_DIR", "PKG_CONFIG_PATH", "PKG_CONFIG_LIBDIR",
            "CC", "CXX", "CFLAGS", "CXXFLAGS", "LDFLAGS"}
        inputs.require(not any(value for name, value in env.items() if name in overrides
                       or name.startswith(("CARGO_PROFILE_", "CARGO_SOURCE_", "CARGO_REGISTRIES_", "OPENSSL_"))),
                       "Unadmitted Cargo, compiler, profile, source or provider override")
        inputs.require(not any(value for name, value in env.items()
                               if re.match(r"TRNM_V[0-9]+_GRAPH_TEST_", name)),
                       "Public graph controls require actual Cargo metadata")
        for name in NATIVE_SELECTORS:
            env.pop(name, None)
        rust_context = importlib.import_module("hia.platform.auth_delta_candidate.run_signed_h1")
        inputs.require(Path(rust_context.__file__).resolve(strict=True) ==
                       ROOT / "hia/platform/auth_delta_candidate/run_signed_h1.py",
                       "Cargo context admission belongs to another producer")
        rust_context.check_cargo_context(ROOT / "trillionnium", env)
        before = inputs.source_snapshot(ROOT, expected_head)
        extra_before = shared.extra_compiled_snapshot(ROOT, expected_head)
        inputs.save(output / "source-before.json", before)
        inputs.save(output / "compiled-inputs-before.json", extra_before)
        cargo = Path(env["TRNM_HIA_RUSTC"]).with_name("cargo")
        inputs.run(output, "format", [cargo, "fmt", "--all", "--check"],
                   cwd=ROOT / "trillionnium", env=env, timeout=180)
        inputs.run(output, "v40-graph-and-input-controls", [sys.executable, "-B",
            CI_ROOT / "test_hia_exact_ci_graph_v40.py", "--metadata", "--result", output / "graph-controls.json"],
            cwd=ROOT, env=env, timeout=300)
        inputs.run(output, "v40-consumer-controls", [sys.executable, "-B",
            CI_ROOT / "test_hia_generation_dispatch_consumer_v40.py", "-v"], cwd=ROOT, env=env, timeout=180)
        inputs.run(output, "registry-source-controls", [sys.executable, "-B",
            CI_ROOT / "test_hia_registry_source_snapshot.py", "-v"], cwd=ROOT, env=env, timeout=180)
        # Re-observe current default Cargo metadata; native materialization
        # below cannot substitute for the exact default graph authority.
        default_metadata = inputs.run(output, "current-default-metadata", [cargo, "metadata", "--locked",
            "--offline", "--format-version=1", "--manifest-path", ROOT / "trillionnium/Cargo.toml"],
            cwd=ROOT / "trillionnium", env=env, timeout=180)
        graph, authority = reader.producer_graph(ROOT, expected_head)
        compat.require_authority(ROOT, graph, authority)
        observed = authority.validate_metadata(ROOT, graph, json.loads(default_metadata.stdout), env["CARGO_HOME"])
        exact(observed, prepared["producer_metadata"], "Actual current default metadata changed after input preparation")
        result["actual_current_default_metadata"] = observed
        metadata = inputs.run(output, "dispatch-registry-metadata", [cargo, "metadata", "--locked", "--offline",
            "--format-version=1", "--manifest-path", ROOT / "trillionnium/Cargo.toml",
            "--features", "trnm-pon-node/" + FEATURE], cwd=ROOT / "trillionnium", env=env, timeout=180)
        registry_metadata = json.loads(metadata.stdout)
        registry_before = registry.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
        inputs.require(registry_before["locked_registry_packages"] == 162
                       and registry_before["active_registry_packages"] == 157,
                       "Dispatch selected another original registry source domain")
        inputs.save(output / "registry-before.json", registry_before)
        inputs.run(output, "fresh-component-both-backends", [sys.executable, "-B",
            ROOT / PROFILE / "qualify.py", "--output", output / "component",
            "--compiler", env["HIA_NATIVE_COMPILER"],
            "--compiler-sha256", env["HIA_NATIVE_COMPILER_SHA256"]], cwd=ROOT, env=env, timeout=1800)
        component = json.loads((output / "component/result.json").read_bytes())
        inputs.require(component["schema"] == "trnm.generation-streaming-dispatch-qualification.v40"
                       and component["status"] == "ACTUAL_NATIVE_DISPATCH_AND_MACHINE_READBACK_PASS"
                       and component["producer_native_execution_qualified"] is True
                       and component["source_interval_unchanged"] is True
                       and set(component["backends"]) == {"direct", "selfhost"}
                       and all(row["cases"] == 40 for row in component["backends"].values()),
                       "Fresh Direct/Selfhost component execution and readback did not pass")
        for name, identity in component["source_sha256"].items():
            inputs.require(name in before["sources"] and all(before["sources"][name][key] == identity[key]
                           for key in ("bytes", "sha256")), "Qualified component source differs from the triggering head")
        result["fresh_component"] = ordinary(output / "component/result.json")
        required = {kind: declared_names((ROOT / "trillionnium/crates" / path).read_text(), prefix)
                    for kind, (path, prefix) in TEST_SOURCES.items()}
        result["declared_dispatch_tests"] = required
        baseline = {}
        for name, backend in CONTEXTS:
            context = output / name
            context.mkdir()
            target, temporary = context / "target", context / "tmp"
            inputs.require(not target.exists(), "A supposedly fresh Cargo target already exists")
            temporary.mkdir()
            runtime = {**env, "CARGO_TARGET_DIR": str(target), "TMPDIR": str(temporary)}
            if backend is not None:
                runtime.update(TRNM_HIA_PREPARE_BACKEND=backend)
                if backend == "selfhost":
                    runtime.update(TRNM_HIA_PREPARE_COMPILER=env["HIA_NATIVE_COMPILER"],
                                   TRNM_HIA_PREPARE_COMPILER_SHA256=env["HIA_NATIVE_COMPILER_SHA256"])
            row = {"status": "RUNNING", "backend": backend, "fresh_target": True,
                   "source_interval_unchanged": False, "suites": {}}
            result["contexts"][name] = row
            rust_context.check_cargo_context(ROOT / "trillionnium", runtime)
            interval(context, "before")
            environment_keys = ("CARGO_HOME", "CARGO_TARGET_DIR", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
                "CARGO_NET_OFFLINE", "TMPDIR", "TRNM_HIA_RUSTC", "RUSTC", "TRNM_HIA_PYTHON",
                "HIA_TOOLCHAIN_ROOT", "HIA_NATIVE_COMPILER", "HIA_NATIVE_COMPILER_SHA256", "PATH", *NATIVE_SELECTORS)
            selected_environment = {key: runtime[key] for key in environment_keys if key in runtime}
            selected_environment["build_only_environment"] = {
                "LD_LIBRARY_PATH": shared.cargo_environment(runtime)["LD_LIBRARY_PATH"]}
            inputs.save(context / "environment.json", selected_environment)
            inputs.run(context, "complete-consumer-strict-clippy", cargo_arguments(runtime, "clippy", backend is not None),
                       cwd=ROOT / "trillionnium", env=shared.cargo_environment(runtime), timeout=2400)
            for kind in PACKAGES:
                row["suites"][kind] = library_suite(context, kind, backend, runtime, baseline.get(kind), required[kind])
                if backend is None:
                    baseline[kind] = row["suites"][kind]
            if backend is not None:
                row["dispatch_archive_and_actual_library_readback"] = dispatch_readback(
                    context, target, backend, before, component, row["suites"])
            compiled = shared.compiled_dependencies(ROOT, target, before, extra_before)
            inputs.save(context / "actual-compiler-dependencies.json", compiled)
            row["actual_compiler_dependencies"] = ordinary(context / "actual-compiler-dependencies.json")
            interval(context, "after")
            row.update(status="PASS", source_interval_unchanged=True)
            inputs.save(context / "result.json", row)
        for kind in PACKAGES:
            direct = result["contexts"]["direct-dispatch"]["suites"][kind]
            selfhost = result["contexts"]["selfhost-dispatch"]["suites"][kind]
            exact(direct["registry"], selfhost["registry"], "Direct/Selfhost complete test registries differ")
            exact(direct["executed"], selfhost["executed"], "Direct/Selfhost complete execution observations differ")
        reader.load_inputs(input_receipt, ROOT, expected_head)
        rust_context.check_cargo_context(ROOT / "trillionnium", env)
        result.update(status="CURRENT_V40_COMPONENT_AND_ACTIVE_LIBRARIES_PASS",
                      current_complete_active_libraries_qualified=True)
    except BaseException as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        failures = []
        for label, capture, expected in (
                ("source", lambda: inputs.source_snapshot(ROOT, expected_head), before),
                ("compiled-inputs", lambda: shared.extra_compiled_snapshot(ROOT, expected_head), extra_before),
                ("registry", lambda: registry.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata), registry_before),
                ("python", lambda: shared.build_python(env), python_before)):
            if expected is None:
                continue
            try:
                observed = capture()
                inputs.save(output / (label + "-after.json"), observed)
                exact(observed, expected, "The final " + label + " interval changed")
            except BaseException as error:
                failures.append({"interval": label, "failure": repr(error)})
        if failures:
            result.update(status="FAIL", interval_failures=failures,
                          current_complete_active_libraries_qualified=False)
        if result["status"] == "CURRENT_V40_COMPONENT_AND_ACTIVE_LIBRARIES_PASS":
            result["source_and_registry_intervals_unchanged"] = True
        inputs.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = qualify(args.inputs, args.expected_head, args.output)
    print(json.dumps({key: report[key] for key in ("schema", "status", "expected_head")}))
    return 0 if report["status"] == "CURRENT_V40_COMPONENT_AND_ACTIVE_LIBRARIES_PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
