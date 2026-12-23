'Build the complete V49-admitted current Release and retain all original unsigned observations.'
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import traceback


def summary(raw):
    values = re.findall(
        rb"(?m)^test result: ok\. ([0-9]+) passed; ([0-9]+) failed; "
        rb"([0-9]+) ignored; ([0-9]+) measured; ([0-9]+) filtered out;", raw)
    if len(values) != 1:
        raise ValueError("One actual complete current test summary required")
    return tuple(map(int, values[0]))


def build_and_test(root, output, metadata, env, stage, c, graph, authority):
    directory = output / "current-crate"
    directory.mkdir()
    target = directory / "target"
    workspace = root / "trillionnium"
    crate = workspace / "crates/trnm-release-bundle"
    adapter = root / c.PLATFORM / "reference.rs"
    rustc = Path(env["TRNM_HIA_RUSTC"])
    cargo = rustc.with_name("cargo")
    graph_admission = c.validate_current_metadata(root, graph, metadata, env, authority)
    rows = [r for r in metadata["packages"] if r["name"] == "trnm-release-bundle"]
    c.require(len(rows) == 1 and metadata["workspace_root"] == str(workspace)
              and len(metadata["workspace_members"]) == graph["workspace_members"] == 29,
              "Complete independently admitted current release graph differs")
    package = rows[0]
    c.require(package["manifest_path"] == str(crate / "Cargo.toml")
              and len(package["targets"]) == 1
              and package["targets"][0]["kind"] == ["lib"]
              and package["targets"][0]["src_path"] == str(crate / "src/lib.rs"),
              "Actual current release target roster differs")
    common = ["--locked", "--offline", "--no-default-features", "-p", "trnm-release-bundle",
              "--manifest-path", workspace / "Cargo.toml", "--target-dir", target]
    report = {
        "schema": "trnm.release-unsigned-actual-current-crate.v8", "status": "FAIL",
        "source_root": str(root), "workspace_root": str(workspace),
        "actual_current_source": True, "current_build_relabelled_as_original": False,
        "source_export_used": False, "tests_modified": False, "test_filter_used": False,
        "crate_features": [], "default_features": False, "optional_features_tested": False,
        "whole_workspace_tested": False, "signature_approval": False,
        "production_activation": False, "adapter_before": c.identity(adapter),
        "commands": {},
        "current_producer_graph": graph, "current_default_metadata_admission": graph_admission,
    }
    names = []
    try:
        def artifact(process, *, test):
            events = [json.loads(line) for line in process.stdout.splitlines()]
            c.require(events and events[-1] == {"reason": "build-finished", "success": True},
                      "Actual current Cargo build did not finish")
            found = [r for r in events if r.get("reason") == "compiler-artifact"
                     and r.get("package_id") == package["id"]
                     and r["target"]["name"] == "trnm_release_bundle"
                     and r["profile"]["test"] is test]
            c.require(len(found) == 1, "Actual current Cargo artifact is ambiguous")
            row = found[0]
            c.require(row["fresh"] is False and row["features"] == []
                      and row["manifest_path"] == str(crate / "Cargo.toml")
                      and row["target"]["src_path"] == str(crate / "src/lib.rs"),
                      "Actual current artifact source/features differ")
            return row

        built = stage("current-crate-build", [cargo, "build", *common, "--lib", "--message-format=json"],
                      300, cwd=workspace)
        library_artifact = artifact(built, test=False)
        libraries = [Path(p) for p in library_artifact["filenames"] if p.endswith(".rlib")]
        c.require(len(libraries) == 1 and libraries[0].resolve(strict=True) == libraries[0]
                  and libraries[0].is_relative_to(target), "Actual current library left its fresh target")
        library = libraries[0]
        report["library"] = {"path": str(library), **c.identity(library)}
        c.save(directory / "cargo-library-artifact.json", library_artifact)
        binary = directory / "current-reference"
        stage("current-link-observer", [rustc, "--edition=2021", "-Dwarnings", adapter,
              "-L", "dependency=" + str(target / "debug/deps"), "--extern",
              "trnm_release_bundle=" + str(library), "-o", binary], 60, cwd=root)
        report["binary"] = {"path": str(binary), **c.identity(binary)}
        compiled = stage("current-crate-tests-build",
                         [cargo, "test", *common, "--lib", "--no-run", "--message-format=json"],
                         300, cwd=workspace)
        test_artifact = artifact(compiled, test=True)
        executable = Path(test_artifact["executable"])
        c.require(executable.resolve(strict=True) == executable and executable.is_relative_to(target),
                  "Actual current unit executable left its fresh target")
        report["test_binary"] = {"path": str(executable), **c.identity(executable)}
        c.save(directory / "cargo-test-artifact.json", test_artifact)
        listing = stage("current-crate-tests-list", [executable, "--list", "--format=pretty"],
                        30, cwd=workspace)
        text = listing.stdout.decode()
        names = [line[:-6] for line in text.splitlines() if line.endswith(": test")]
        tail = re.findall(r"(?m)^([0-9]+) tests?, ([0-9]+) benchmarks?$", text)
        original_names = c.read(output / "original-crate-suite/test-roster.json")
        c.require(len(tail) == 1 and tuple(map(int, tail[0])) == (len(names), 0)
                  and names and len(names) == len(set(names))
                  and names == original_names, "Complete current test names differ from retained original roster")
        c.save(directory / "test-roster.json", names)
        executed = stage("current-crate-tests", [executable, "--test-threads=1", "--nocapture"],
                         300, cwd=workspace)
        outcomes = re.findall(rb"(?m)^test (.+) \.\.\. (\w+)\r?$", executed.stdout)
        c.require(summary(executed.stdout) == (len(names), 0, 0, 0, 0)
                  and outcomes == [(name.encode(), b"ok") for name in names],
                  "Actual current tests did not all execute with original names and successful outcomes")
        docs = stage("current-crate-doctests", [cargo, "test", *common, "--doc", "--", "--test-threads=1"],
                     300, cwd=workspace)
        c.require(summary(docs.stdout) == (0, 0, 0, 0, 0), "Actual current zero-doctest roster differs")
        for name in ("current-crate-build", "current-link-observer", "current-crate-tests-build",
                     "current-crate-tests-list", "current-crate-tests", "current-crate-doctests"):
            for leaf in ("command.json", "stdout.raw", "stderr.raw"):
                path = output / "commands" / name / leaf
                report["commands"][path.relative_to(output).as_posix()] = c.identity(path)
        report["artifacts"] = {name: c.identity(directory / name) for name in (
            "cargo-library-artifact.json", "cargo-test-artifact.json", "test-roster.json")}
        c.require(c.identity(adapter) == report["adapter_before"], "Current observer adapter source changed")
        for key in ("library", "binary", "test_binary"):
            c.require(c.identity(report[key]["path"]) == {k: report[key][k] for k in ("bytes", "sha256")},
                      "Actual current artifact changed during its suite")
        report.update(status="PASS", unit_tests=len(names), unit_summary=list(summary(executed.stdout)),
                      doctest_summary=list(summary(docs.stdout)), complete_current_crate_suite_executed=True,
                      original_and_current_full_test_names_equal=True)
    except BaseException as error:
        report.update(status="FAIL", failure=repr(error))
        (directory / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        c.save(directory / "result.json", report)
    return snapshot(root, output, c)


def snapshot(root, output, c):
    directory = output / "current-crate"
    report = c.read(directory / "result.json")
    c.require(report["schema"] == "trnm.release-unsigned-actual-current-crate.v8"
              and report["status"] == "PASS" and report["source_root"] == str(root)
              and report["actual_current_source"] is True
              and report["current_build_relabelled_as_original"] is False
              and report["complete_current_crate_suite_executed"] is True
              and report["original_and_current_full_test_names_equal"] is True
              and report["tests_modified"] is False and report["test_filter_used"] is False
              and report["crate_features"] == [] and report["default_features"] is False
              and c.validate_current_metadata_report(
                  report["current_producer_graph"], report["current_default_metadata_admission"]),
              "Complete actual current release suite did not pass")
    for key in ("library", "binary", "test_binary"):
        path = Path(report[key]["path"])
        c.require(path.resolve(strict=True) == path and path.is_relative_to(directory)
                  and c.identity(path) == {k: report[key][k] for k in ("bytes", "sha256")},
                  "Actual current artifact interval changed: " + key)
    for name, expected in report["artifacts"].items():
        c.canonical(name)
        c.require(c.identity(directory / name) == expected, "Actual current Cargo/test receipt changed")
    for name, expected in report["commands"].items():
        c.canonical(name)
        c.require(c.identity(output / name) == expected, "Actual current command receipt changed")
    c.require(c.identity(root / c.PLATFORM / "reference.rs") == report["adapter_before"],
              "Actual current adapter changed")
    return {"report": c.identity(directory / "result.json"), **{name: report[name] for name in (
        "library", "binary", "test_binary", "artifacts", "commands", "unit_tests", "unit_summary", "doctest_summary")}}


def compare(root, output, current, natives, c):
    old_root = root / c.PLATFORM
    sys.path.insert(0, str(old_root))
    spec = importlib.util.spec_from_file_location("unsigned_v3_retained_normal_runner", old_root / "observe.py")
    c.require(spec is not None and spec.loader is not None, "Retained normal runner is missing")
    observer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(observer)
    fixture_module = sys.modules.get("fixtures")
    c.require(fixture_module is not None
              and Path(fixture_module.__file__).resolve() == old_root / "fixtures.py",
              "Actual retained fixture writer came from another root")
    original = c.read(output / "differential/result.json")
    c.require(original["status"] == "PASS" and original["case_count"] == 12,
              "Fresh complete original/HIA comparison required before current comparison")
    original_identity = c.identity(output / "differential/result.json")
    scripts = {name: c.identity(old_root / name) for name in ("observe.py", "fixtures.py", "reference.rs")}
    directory = output / "current-differential"
    directory.mkdir()
    report = {"schema": "trnm.release-unsigned-actual-current-comparison.v8", "status": "FAIL",
              "actual_current_crate": current, "actual_original_differential": original_identity,
              "cases": {}, "scripts": scripts, "signature_approval": False,
              "production_activation": False, "normal_cases_only": True,
              "current_build_relabelled_as_original": False, "native_results_reexecuted_in_this_comparison": False}
    try:
        cases = observer.small_cases() + observer.full_cases()
        c.require(len(cases) == 12 and {x.name for x in cases} == set(original["cases"]),
                  "Actual current comparison case roster differs")
        for case in cases:
            destination = directory / case.name
            destination.mkdir()
            wire = destination / "input.wire"
            fixture = observer.write_fixture(case, wire)
            before = original["cases"][case.name]
            c.require(before["status"] == "PASS" and fixture == before["fixture"],
                      "Current fixture differs from actual original/native fixture")
            c.save(destination / "fixture.json", fixture)
            raw = observer.run_retained(destination / "current", [current["binary"]["path"]],
                                        stdin_path=wire, timeout=900)
            c.require(len(raw) == 168 and raw.hex() == fixture["expected_hex"]
                      and raw.hex() == before["original"]["output_hex"]
                      and c.identity(wire) == fixture["wire"],
                      "Actual current release projection differs from the complete original")
            for backend, row in before["native"].items():
                c.require(row["output_hex"] == raw.hex() and row["library"] == natives[backend]["library"]
                          and row["status_word"] == 0, "Actual current and native projection differ")
            commands = {leaf: c.identity(destination / "current" / leaf)
                        for leaf in ("command.json", "stdout.raw", "stderr.raw")}
            row = {"status": "PASS", "fixture": fixture, "output_hex": raw.hex(),
                   "output_sha256": hashlib.sha256(raw).hexdigest(), "commands": commands,
                   "equal_to_actual_original": True, "equal_to_actual_native": sorted(before["native"]),
                   "direct_not_run": before["not_run"], "retained_wire": False}
            c.save(destination / "result.json", row)
            report["cases"][case.name] = row
            wire.unlink()
            c.save(directory / "result.json", report)
            print(json.dumps({"current_unsigned_case": case.name, "status": "PASS"}), flush=True)
        c.require(snapshot(root, output, c) == current
                  and c.identity(output / "differential/result.json") == original_identity
                  and all(c.identity(old_root / name) == expected for name, expected in scripts.items()),
                  "Actual current comparison source/artifact interval changed")
        report.update(status="PASS", current_calls=12, current_selfhost_matches=12,
                      current_direct_matches=5, direct_cases_outside_unchanged_extent=7)
    except BaseException as error:
        report.update(status="FAIL", failure=repr(error))
        (directory / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        c.save(directory / "result.json", report)
    return comparison_snapshot(output, c)


def comparison_snapshot(output, c):
    directory = output / "current-differential"
    report = c.read(directory / "result.json")
    c.require(report["schema"] == "trnm.release-unsigned-actual-current-comparison.v8"
              and report["status"] == "PASS" and report["current_calls"] == 12
              and len(report["cases"]) == 12 and report["current_selfhost_matches"] == 12
              and report["current_direct_matches"] == 5
              and report["direct_cases_outside_unchanged_extent"] == 7
              and report["current_build_relabelled_as_original"] is False
              and report["native_results_reexecuted_in_this_comparison"] is False,
              "Complete current/native/original comparison is missing")
    c.require(c.identity(output / "differential/result.json") == report["actual_original_differential"],
              "Original/native comparison receipt changed")
    for name, row in report["cases"].items():
        c.canonical(name)
        c.require(c.read(directory / name / "result.json") == row
                  and c.read(directory / name / "fixture.json") == row["fixture"]
                  and row["status"] == "PASS" and row["equal_to_actual_original"] is True,
                  "Actual current case or fixture changed")
        for leaf, expected in row["commands"].items():
            c.require(leaf in ("command.json", "stdout.raw", "stderr.raw")
                      and c.identity(directory / name / "current" / leaf) == expected,
                      "Actual current comparison command bytes changed")
        c.require((directory / name / "current/stdout.raw").read_bytes().hex() == row["output_hex"],
                  "Actual current output bytes differ from their recorded projection")
    return {"report": c.identity(directory / "result.json"), "status": report["status"],
            "current_calls": report["current_calls"], "current_selfhost_matches": 12,
            "current_direct_matches": 5, "direct_cases_outside_unchanged_extent": 7}


def original_differential_snapshot(output, c):
    """Close the original/native raw observation interval across the new C phase."""
    directory = output / "differential"
    report = c.read(directory / "result.json")
    c.require(report["status"] == "PASS" and report["case_count"] == len(report["cases"]) == 12,
              "Fresh complete original/native comparison required")
    files = {"result.json": c.identity(directory / "result.json")}
    commands = 0
    for name, row in report["cases"].items():
        c.canonical(name)
        case = directory / name
        c.require(c.read(case / "result.json") == row
                  and c.read(case / "fixture.json") == row["fixture"],
                  "Original/native case or fixture differs from aggregate comparison")
        for leaf in ("result.json", "fixture.json"):
            files[name + "/" + leaf] = c.identity(case / leaf)
        for role in ("original", *sorted(row["native"])):
            child = case / role
            receipt = c.read(child / "command.json")
            c.require(receipt["exit_code"] == 0 and receipt["timed_out"] is False
                      and receipt["timeout_seconds"] == 900
                      and c.identity(child / "stdout.raw") == receipt["stdout"]
                      and c.identity(child / "stderr.raw") == receipt["stderr"]
                      and (child / "stderr.raw").read_bytes() == b"",
                      "Original/native child command observation changed")
            raw = (child / "stdout.raw").read_bytes()
            if role == "original":
                c.require(len(raw) == 168 and raw.hex() == row["original"]["output_hex"],
                          "Complete original projection raw bytes changed")
            else:
                c.require(json.loads(raw) == row["native"][role],
                          "Actual native raw observation differs from aggregate result")
            for leaf in ("command.json", "stdout.raw", "stderr.raw"):
                files[name + "/" + role + "/" + leaf] = c.identity(child / leaf)
            commands += 1
    c.require(commands == 29, "Complete original/native actual command roster differs")
    return {"actual_command_pairs": commands, "files": files}



def quality(root, output, env, stage, c):
    """New V8 current-only lint stages; no historical stage is relabelled."""
    directory = output / "current-crate-quality"
    directory.mkdir()
    rust = Path(env["TRNM_HIA_RUSTC"]).parent
    workspace = root / "trillionnium"
    tools = {}
    c.require(env["PATH"].split(":")[0] == str(rust)
              and env.get("RUSTFMT", "") in ("", str(rust / "rustfmt"))
              and not any(env.get(name) for name in ("CLIPPY_ARGS", "CLIPPY_DRIVER_PATH", "CLIPPY_CONF_DIR")),
              "Current Release quality must use its explicit tool and lint policy")
    for name in ("rustc", "cargo", "cargo-fmt", "rustfmt", "cargo-clippy", "clippy-driver"):
        path = rust / name
        c.require(path.resolve(strict=True) == path and path.is_file() and not path.is_symlink(),
                  "Current Release quality tool must be a real pinned-toolchain file: " + name)
        tools[name] = {"path": str(path), **c.identity(path)}
    report = {
        "schema": "trnm.release-unsigned-current-crate-quality.v8", "status": "FAIL",
        "source_root": str(root), "package": "trnm-release-bundle",
        "current_no_default_features_clippy": True, "whole_workspace_checked": False,
        "optional_features_executed": False, "old_v7_stages_relabelled": False,
        "signature_approval": False, "production_activation": False,
        "tools": tools, "commands": {},
        "deadline_basis": {
            "current-release-format": {"seconds": 60, "basis": "new V8 package-format budget"},
            "current-release-strict-clippy": {
                "seconds": 360,
                "basis": "same package deadline as pq_release_owner/qualification/original.py; V8 uses no-default-features, not its all-features owner route"},
        },
    }
    try:
        stage("current-release-format",
              [rust / "cargo", "fmt", "--manifest-path", workspace / "Cargo.toml",
               "-p", "trnm-release-bundle", "--", "--check"], 60, cwd=workspace)
        stage("current-release-strict-clippy",
              [rust / "cargo-clippy", "clippy", "--locked", "--offline",
               "--no-default-features", "-p", "trnm-release-bundle", "--all-targets",
               "--manifest-path", workspace / "Cargo.toml",
               "--target-dir", directory / "target", "--", "-D", "warnings"],
              360, cwd=workspace)
        for name in ("current-release-format", "current-release-strict-clippy"):
            for leaf in ("command.json", "stdout.raw", "stderr.raw"):
                path = output / "commands" / name / leaf
                report["commands"][path.relative_to(output).as_posix()] = c.identity(path)
        c.require(all(c.identity(row["path"]) == {key: row[key] for key in ("bytes", "sha256")}
                      for row in tools.values()), "Current Release quality tools changed")
        report.update(status="PASS", package_format_passed=True, strict_no_default_features_clippy_passed=True)
    except BaseException as error:
        report["failure"] = repr(error)
        (directory / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        c.save(directory / "result.json", report)
    return quality_snapshot(root, output, c)


def quality_snapshot(root, output, c):
    path = output / "current-crate-quality/result.json"
    report = c.read(path)
    c.require(report["schema"] == "trnm.release-unsigned-current-crate-quality.v8"
              and report["source_root"] == str(root) and report["package"] == "trnm-release-bundle"
              and report["status"] == "PASS" and report["package_format_passed"] is True
              and report["strict_no_default_features_clippy_passed"] is True
              and report["whole_workspace_checked"] is False
              and report["optional_features_executed"] is False
              and report["old_v7_stages_relabelled"] is False,
              "Current Release format and strict no-default-features Clippy must actually pass")
    for row in report["tools"].values():
        c.require(c.identity(row["path"]) == {key: row[key] for key in ("bytes", "sha256")},
                  "Current Release quality tool interval changed")
    c.require(len(report["commands"]) == 6, "Current Release quality command roster differs")
    for name, expected in report["commands"].items():
        c.canonical(name)
        c.require(c.identity(output / name) == expected, "Current Release quality raw stream changed")
    return {"report": c.identity(path), "commands": report["commands"],
            "tools": report["tools"], "package_format_passed": True,
            "strict_no_default_features_clippy_passed": True}
