"""Run ten configuration checks with the actual Cargo-built boundary script.

Use a completed selected Worker Cargo JSON stream, including --no-run streams.
The existing executable is retained and executed without recompilation. Every
case has its own temporary source root and OUT_DIR. Only those copies change;
complete command streams, exit codes, input bytes and the accepted archive are
retained outside the checkout.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import tempfile
import traceback

from . import static_build as native
from hia.platform.worker_clock import static_build as clock_native
from .qualify import Commands, file_identity

ROOT = native.ROOT
BOUNDARY_REL = "trillionnium/crates/trnm-worker-task-state-boundary"
PROFILE = "TRNM_WORKER_DECISIONS_PROFILE"
FEATURE_ENV = "CARGO_FEATURE_DECISIONS_CANDIDATE"
TARGET = "x86_64-unknown-linux-gnu"
SCHEMA = "trnm.worker-decisions-clock-build-profiles.v1"
CASES = (
    ("selfhost", None),
    ("feature-only", None),
    ("missing-feature", b"requires the decisions-candidate boundary feature"),
    ("unknown-profile", b"unsupported Worker decisions profile"),
    ("unsupported-target", b"require x86_64-unknown-linux-gnu host and target"),
    ("source-drift", b"Worker decisions source identity differs"),
    ("archive-drift", b"Worker decisions archive identity differs"),
    ("clock-source-drift", b"Worker clock source identity differs"),
    ("clock-manifest-drift", b"Worker clock manifest identity differs"),
    ("clock-archive-drift", b"Worker clock archive hex identity differs"),
)
require, identity, save = native.require, native.identity, native.save


def ordinary(path, *, single_link=True):
    path = Path(path).absolute()
    require(path.resolve(strict=True) == path,
            "Input pathname must be canonical: " + str(path))
    file_identity(path, source=single_link)
    return path


def relative(name):
    require(isinstance(name, str) and name and not name.startswith("/")
            and not any(char in name for char in "\\\n\r\0")
            and all(part not in ("", ".", "..") for part in name.split("/")),
            "Noncanonical copied source name")
    return Path(name)


def write_new(path, raw, mode=0o400):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
    path.chmod(mode)
    require(file_identity(path) == identity(raw), "Retained input bytes differ")


def selected_build_script(cargo_events, target_directory):
    """Select the real boundary custom-build artifact from a successful run."""
    cargo_events = ordinary(cargo_events)
    target_directory = Path(target_directory).absolute()
    require(target_directory.resolve(strict=True) == target_directory
            and target_directory.is_dir() and not target_directory.is_relative_to(ROOT),
            "Cargo target must be a canonical external directory")
    raw = cargo_events.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    require(rows and rows[-1] == {"reason": "build-finished", "success": True},
            "Cargo JSON does not record a complete successful build")
    candidates = [row for row in rows if row.get("reason") == "compiler-artifact"
                  and row.get("manifest_path") == str(native.BOUNDARY / "Cargo.toml")
                  and row.get("target", {}).get("kind") == ["custom-build"]]
    require(len(candidates) == 1, "No unique actual boundary build-script artifact")
    event = candidates[0]
    require(event["target"]["name"] == "build-script-build"
            and event["target"]["src_path"] == str(native.BOUNDARY / "build.rs")
            and event.get("features") == ["decisions-candidate"]
            and event["profile"]["test"] is False,
            "Boundary artifact came from another source or feature selection")
    filenames = event.get("filenames")
    require(isinstance(filenames, list) and len(filenames) == 1,
            "Boundary custom-build artifact roster is not exact")
    executable = ordinary(filenames[0], single_link=False)
    require(executable.is_relative_to(target_directory)
            and executable.name == "build-script-build"
            and executable.parent.name.startswith("trnm-worker-task-state-boundary-")
            and executable.parent.parent.name == "build"
            and os.access(executable, os.X_OK)
            and event.get("executable") in (None, str(executable)),
            "Actual boundary build script is outside the selected Cargo target")
    return cargo_events, raw, executable, executable.read_bytes(), event


def original_inputs():
    source = native.source_map()
    clock_source = clock_native.source_map()
    inputs = dict(source)
    for name, expected in clock_source.items():
        require(name not in inputs or inputs[name] == expected, "Shared clock/decision input differs")
        inputs[name] = expected
    for name in (*native.PUBLICATION, *clock_native.PUBLICATION):
        path = native.BOUNDARY / "native" / name
        inputs[path.relative_to(ROOT).as_posix()] = file_identity(path, source=True)
    raw = {}
    for name, expected in sorted(inputs.items()):
        path = ordinary(ROOT / relative(name))
        raw[name] = path.read_bytes()
        require(identity(raw[name]) == expected, "Source changed while acquiring inputs")
    manifest = json.loads(raw[BOUNDARY_REL + "/native/" + native.PUBLICATION[0]])
    require(manifest["schema"] == "trnm.worker-decisions-static.v1"
            and manifest["backend"] == "selfhost" and manifest["self_hosted"] is True
            and manifest["fallback_used"] is False
            and manifest["compiler_sha256"] == native.COMPILER
            and manifest["toolchain_commit"] == native.TOOLCHAIN
            and manifest["target"] == TARGET and manifest["sources"] == source,
            "Installed native publication does not bind the current source")
    encoded = raw[BOUNDARY_REL + "/native/" + native.PUBLICATION[2]]
    archive = bytes.fromhex(encoded.decode("ascii"))
    require(archive.startswith(b"!<arch>\n") and identity(archive) == manifest["archive"],
            "Published native archive differs from its manifest")
    clock_manifest = json.loads(raw[BOUNDARY_REL + "/native/" + clock_native.PUBLICATION[0]])
    require(clock_manifest["schema"] == "trnm.worker-clock-static.v1"
            and clock_manifest["backend"] == "selfhost" and clock_manifest["self_hosted"] is True
            and clock_manifest["fallback_used"] is False and clock_manifest["sources"] == clock_source
            and clock_manifest["compiler_sha256"] == native.COMPILER
            and clock_manifest["toolchain_commit"] == native.TOOLCHAIN
            and clock_manifest["target"] == TARGET, "Installed clock publication does not bind current source")
    clock_hex = raw[BOUNDARY_REL + "/native/" + clock_native.PUBLICATION[2]]
    clock_archive = bytes.fromhex(clock_hex.decode("ascii"))
    require(clock_archive.startswith(b"!<arch>\n") and identity(clock_archive) == clock_manifest["archive"]
            and identity(clock_hex) == clock_manifest["archive_hex"], "Published clock archive differs")
    helpers = {path.relative_to(ROOT).as_posix(): file_identity(path, source=True)
               for path in (Path(__file__).absolute(), Path(__file__).with_name("qualify.py").absolute())}
    return ({"inputs": dict(sorted(inputs.items())), "helpers": helpers}, raw,
            {"decisions": archive, "clock": clock_archive},
            {"decisions": manifest, "clock": clock_manifest})


def readback(root, names):
    return {name: file_identity(root / relative(name), source=True) for name in sorted(names)}


def case_environment(directory, output, name):
    # No inherited profile, compiler or loader selection enters these calls.
    env = {"PATH": "", "LC_ALL": "C", "LANG": "C", "RUST_BACKTRACE": "0",
           "CARGO_MANIFEST_DIR": str(directory), "OUT_DIR": str(output),
           "HOST": TARGET, "TARGET": TARGET, "CARGO_CFG_TARGET_OS": "linux",
           "CARGO_CFG_TARGET_ARCH": "x86_64", "CARGO_CFG_TARGET_ENDIAN": "little",
           "CARGO_CFG_TARGET_POINTER_WIDTH": "64", FEATURE_ENV: "1", PROFILE: "selfhost"}
    if name == "feature-only":
        del env[PROFILE]
    elif name == "missing-feature":
        del env[FEATURE_ENV]
    elif name == "unknown-profile":
        env[PROFILE] = "unsupported"
    elif name == "unsupported-target":
        env.update(TARGET="aarch64-unknown-linux-gnu", CARGO_CFG_TARGET_ARCH="aarch64")
    return env


def run_case(commands, retained, temporary, executable, raw, archives, name, diagnostic):
    record = {"name": name, "status": "FAIL", "expected_refusal": diagnostic is not None}
    folder = retained / name
    folder.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix=name + "-", dir=temporary) as work:
            work = Path(work)
            root, output = work / "source", work / "out"
            root.mkdir()
            output.mkdir()
            actual = dict(raw)
            mutation = None
            mutations = {
                "source-drift": native.ENTRIES[0][1],
                "archive-drift": BOUNDARY_REL + "/native/" + native.PUBLICATION[2],
                "clock-source-drift": "hia/src/worker_agent/clock_millis.hepta",
                "clock-manifest-drift": BOUNDARY_REL + "/native/" + clock_native.PUBLICATION[0],
                "clock-archive-drift": BOUNDARY_REL + "/native/" + clock_native.PUBLICATION[2],
            }
            if name in mutations:
                path = mutations[name]
                previous = actual[path]
                require(previous, "Cannot mutate an empty functional fixture")
                # Keep the exact length, and keep the archive fixture valid hex.
                changed = ((b"0" if previous[:1] != b"0" else b"1") + previous[1:]
                           if name in ("archive-drift", "clock-archive-drift")
                           else previous[:-1] + bytes((previous[-1] ^ 1,)))
                actual[path] = changed
                mutation = {"path": path, "before": identity(previous), "after": identity(changed)}
            for path, data in actual.items():
                write_new(root / relative(path), data)
            expected = {path: identity(data) for path, data in sorted(actual.items())}
            require(readback(root, actual) == expected, "Copied fixture source differs")
            directory = root / BOUNDARY_REL
            require(directory.parents[2] == root, "Boundary source-root calculation differs")
            env = case_environment(directory, output, name)
            record.update(environment=env, copied_inputs=expected, mutation=mutation)
            save(folder / "result.json", record)
            process = commands.run(name, [executable], cwd=directory, env=env, timeout=30,
                                   succeeds=False, keep_timeout=True)
            command = commands.records[-1]
            record.update(exit_code=process.returncode, timed_out=command["timed_out"],
                          command_directory=command["directory"],
                          stdout=identity(process.stdout), stderr=identity(process.stderr))
            record["copied_inputs_unchanged"] = readback(root, actual) == expected
            require(record["copied_inputs_unchanged"], "Build script changed its copied source")
            staged = {path.name: file_identity(path, source=True) for path in output.iterdir()}
            record["staged_files"] = staged
            lines = process.stdout.splitlines()
            cfg = b"cargo::rustc-cfg=worker_decisions_hia"
            metadata = b"cargo::metadata=worker_decisions=selfhost"
            clock_cfg = b"cargo::rustc-cfg=worker_clock_hia"
            clock_metadata = b"cargo::metadata=worker_clock=selfhost"
            links = [line for line in lines if line.startswith(b"cargo::rustc-link-")]
            selected = [line for line in lines if line.startswith(b"cargo::rustc-cfg=")]
            require(not command["timed_out"] and command["launch_error"] is None,
                    "A timeout or launch failure is not a functional refusal")
            if name == "selfhost":
                wanted_links, wanted_files = [], {}
                for role in ("decisions", "clock"):
                    archive = archives[role]
                    library = "trnm_worker_" + role + "_hia_" + identity(archive)["sha256"][:16]
                    filename = "lib" + library + ".a"
                    wanted_links += [b"cargo::rustc-link-search=native=" + os.fsencode(output),
                                     b"cargo::rustc-link-lib=static=" + library.encode("ascii")]
                    wanted_files[filename] = identity(archive)
                    written = (output / filename).read_bytes()
                    require(written == archive, "Staged archive bytes differ: " + role)
                    write_new(folder / filename, written)
                require(process.returncode == 0 and process.stderr == b""
                        and selected == [cfg, clock_cfg] and lines.count(metadata) == 1
                        and lines.count(clock_metadata) == 1 and links == wanted_links
                        and staged == wanted_files,
                        "Selfhost did not select and stage exactly both bound archives")
                record.update(status="PASS", selected_native=True, archive_staged=True)
            elif name == "feature-only":
                require(process.returncode == 0 and process.stderr == b""
                        and not selected and not links and metadata not in lines
                        and clock_metadata not in lines and not staged,
                        "Feature-only mode unexpectedly selected or staged native code")
                record.update(status="PASS", selected_native=False, archive_staged=False)
            else:
                require(process.returncode != 0 and diagnostic in process.stderr
                        and not selected and not links and metadata not in lines
                        and clock_metadata not in lines and not staged,
                        "Invalid selection did not fail before native staging")
                record.update(status="PASS", selected_native=False, archive_staged=False,
                              refused_without_staging=True, failure_remained_nonzero=True)
    except Exception as error:
        record.update(status="FAIL", failure=repr(error))
        (folder / "failure.txt").write_text(traceback.format_exc())
    save(folder / "result.json", record)
    return record


def check_profiles(output, cargo_events, target_directory):
    require(Path.cwd().resolve() == ROOT and os.uname().sysname == "Linux"
            and os.uname().machine == "x86_64", "Run from the actual Chain checkout on Linux x86_64")
    output = Path(output).absolute()
    require(output.resolve() == output and not output.exists() and not output.is_relative_to(ROOT),
            "Use a new canonical evidence directory outside the checkout")
    output.mkdir(parents=True)
    commands = Commands(output / "commands")
    report = {"schema": SCHEMA, "status": "FAIL", "source_unchanged": False,
              "actual_cargo_build_script_reused": False, "source_modified": False,
              "whole_worker_native": False, "production_activation": False,
              "package_retirement_accepted": False, "cases": []}
    before = binary = events_path = before_cargo = None
    try:
        commands.run("project-preflight", ["bash", ROOT / "scripts/project-preflight.sh", "--dev"],
                     timeout=60)
        native.pinned_toolchain()
        before, raw, archives, manifests = original_inputs()
        save(output / "source-before.json", before)
        events_path, events, binary, program, event = selected_build_script(cargo_events, target_directory)
        before_cargo = {"events": identity(events), "executable": identity(program)}
        report["cargo_input"] = {"events_path": str(events_path), "executable_path": str(binary),
                                 "identity": before_cargo, "compiler_artifact": event}
        save(output / "cargo-input.json", report["cargo_input"])
        for path, data in raw.items():
            write_new(output / "inputs/source" / relative(path), data)
        for path, expected in before["helpers"].items():
            helper = (ROOT / path).read_bytes()
            require(identity(helper) == expected, "Qualification helper changed while retaining inputs")
            write_new(output / "inputs/helpers" / relative(path), helper)
        write_new(output / "inputs/cargo-events.jsonl", events)
        executable = output / "inputs/build-script-build"
        write_new(executable, program, 0o500)
        report.update(actual_cargo_build_script_reused=True,
                      native_archives={role: manifest["archive"] for role, manifest in manifests.items()},
                      executed_artifact=identity(program))
        retained, temporary = output / "cases", output / "tmp"
        retained.mkdir()
        temporary.mkdir()
        for name, diagnostic in CASES:
            report["cases"].append(run_case(commands, retained, temporary, executable, raw,
                                             archives, name, diagnostic))
            save(output / "result.json", report)
        require(len(report["cases"]) == len(CASES) == 10
                and all(row["status"] == "PASS" for row in report["cases"]),
                "An actual build-profile observation failed")
        report.update(status="PASS", successful_selections=1, unselected_successes=1,
                      exact_configuration_refusals=8)
    except Exception as error:
        report.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after, _, _, _ = original_inputs()
                save(output / "source-after.json", after)
                report["source_unchanged"] = before == after
                require(before == after, "Original source or publication changed during checks")
            except Exception as error:
                report.update(status="FAIL", source_failure=repr(error))
        if before_cargo is not None:
            try:
                after_cargo = {"events": file_identity(events_path, source=True),
                               "executable": file_identity(binary)}
                report["cargo_inputs_unchanged"] = before_cargo == after_cargo
                require(before_cargo == after_cargo, "Original Cargo evidence or executable changed")
            except Exception as error:
                report.update(status="FAIL", cargo_input_failure=repr(error))
        report["commands"] = commands.records
        save(output / "result.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cargo-events", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    args = parser.parse_args()
    result = check_profiles(args.output, args.cargo_events, args.target_dir)
    print(json.dumps({key: result[key] for key in ("schema", "status", "source_unchanged")}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)
