"""Qualify the fifty ordinary GroupingProfile methods through actual Cargo artifacts."""
from __future__ import annotations
import argparse
import gzip
import json
import os
from pathlib import Path
import traceback
from . import build as b, original_oracle as original, publish, qualify
from hia.platform.executor_schedule_native_v1 import build as schedule_native
from hia.platform.executor_schedule_native_v1 import publish as schedule_publish

OWN = b.PREFIX + "qualify_ordinary.py"
LOADED = Path(__file__).read_bytes()


def cargo_artifacts(raw, target):
    messages = [json.loads(line) for line in raw.splitlines() if line.startswith(b"{")]
    artifacts = [row for row in messages if row.get("reason") == "compiler-artifact"]
    libraries = [Path(name) for row in artifacts if row.get("target", {}).get("name") == "trnm_executor"
                 for name in row.get("filenames", []) if name.endswith(".rlib")]
    b.require(len(libraries) == 1, "one actual ordinary executor Cargo library required")
    directories = {str(Path(name).parent) for row in artifacts for name in row.get("filenames", [])}
    for folder in (target / "debug/deps", target / "release/deps"):
        if folder.is_dir():
            directories.add(str(folder))
    for name in directories:
        path = Path(name)
        b.require(path.is_dir() and path.resolve() == path and path.is_relative_to(target),
                  "actual ordinary dependency directory escaped private target")
    return libraries[0], sorted(directories)


def actual_observer(out, label, library, directories, config, command, env):
    _, opt, assertions, overflow = config
    path = out / ("ordinary-" + label)
    argv = [env["RUSTC"], "--edition=2021", "-Dwarnings", "--cfg", "profile_actual",
            "--check-cfg=cfg(profile_actual)", "--check-cfg=cfg(test)",
            "-C", "opt-level=" + opt, "-C", "debug-assertions=" + assertions,
            "-C", "overflow-checks=" + overflow,
            "-C", "link-arg=-Wl,-z,relro,-z,now,-z,noexecstack",
            b.ROOT / b.PREFIX / "oracle.rs", "--extern", "trnm_executor=" + str(library)]
    for folder in directories:
        argv += ["-L", "dependency=" + folder]
    argv += ["-o", path]
    command("link-actual-" + label, argv, env=env, timeout=240)
    return path


def inspect_schedule_image(path, native, command, label):
    import re
    import struct
    raw = b.read_file(path)
    b.require(raw.count(native) == 1, "complete co-selected scheduler text must occur once")
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    position = raw.index(native); mappings = []
    for index in range(head[10]):
        at = head[5] + 56 * index
        b.require(at + 56 <= len(raw), "co-selected program header outside image")
        kind, flags, offset, _, _, size, _, _ = struct.unpack_from("<II6Q", raw, at)
        if kind == 1 and offset <= position and position + len(native) <= offset + size:
            mappings.append(flags)
    b.require(mappings == [5], "complete co-selected scheduler text must be RX")
    symbols = command("scheduler-symbols-" + label, ["nm", "-S", "--defined-only", path]).decode()
    b.require(len(re.findall(r"(?m)^[0-9a-f]+ [0-9a-f]+ T " + schedule_native.SYMBOL + r"$", symbols)) == 1,
              "actual co-selected scheduler symbol required")
    b.require(b.read_file(path) == raw, "co-selected executable changed during inspection")
    return {"complete_native_text": b.identity(native), "exact_occurrences": 1,
            "symbol": schedule_native.SYMBOL, "rx": True}


def selection_refusals(out, env):
    import subprocess
    rows = []
    settings = (
        ("profile-without-feature", [], {"TRNM_EXECUTOR_PROFILE": "selfhost"},
         b"PROFILE_NATIVE_PROFILE_REQUIRES_FEATURE"),
        ("feature-without-profile", ["--features", "hia-profile-native"], {},
         b"PROFILE_NATIVE_FEATURE_REQUIRES_SELFHOST"),
        ("unqualified-profile", ["--features", "hia-profile-native"],
         {"TRNM_EXECUTOR_PROFILE": "other"}, b"PROFILE_NATIVE_FEATURE_REQUIRES_SELFHOST"),
    )
    folder = out / "selection-refusals"; folder.mkdir()
    for label, features, extra, expected in settings:
        selected = dict(env, CARGO_TARGET_DIR=str(out / ("cargo-refusal-" + label)), **extra)
        argv = ["cargo", "check", "--locked", "--offline", "--manifest-path",
                "trillionnium/Cargo.toml", "-p", "trnm-executor", "--lib", *features]
        process = subprocess.run(argv, cwd=b.ROOT, env=selected, capture_output=True, timeout=600)
        for stream in ("stdout", "stderr"):
            (folder / (label + "." + stream + ".raw")).write_bytes(getattr(process, stream))
        row = {"name": label, "argv": argv, "returncode": process.returncode,
               "stdout": b.identity(process.stdout), "stderr": b.identity(process.stderr),
               "expected_marker": expected.decode(),
               "expected_refusal_observed": process.returncode != 0 and expected in process.stderr}
        rows.append(row)
        (folder / "result.json").write_bytes(b.encoded(rows))
        b.require(row["expected_refusal_observed"], "ordinary selection refusal differed: " + label)
    return rows


def run(output):
    out = b.fresh_output(output); out.mkdir(parents=True)
    b.require(b.read_file(b.ROOT / OWN) == LOADED, "loaded ordinary qualifier changed")
    publication = publish.verify_existing()
    scheduler = schedule_publish.verify_existing()
    names = tuple(sorted(set(publish.source_names()) | set(qualify.source_names())
                         | set(schedule_publish.source_names())
                         | set(publish.OUTPUTS) | set(schedule_publish.OUTPUTS) | {OWN}))
    before, modes = b.capture(b.ROOT, names), b.source_modes(b.ROOT, names)
    env = dict(os.environ)
    for key in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                "TRNM_EXECUTOR_PROFILE", "TRNM_EXECUTOR_SCHEDULE_PROFILE"):
        b.require(not env.get(key), "unqualified inherited ordinary option: " + key)
    env.update(PYTHONDONTWRITEBYTECODE="1", CARGO_TERM_COLOR="never", RUST_TEST_THREADS="1",
               LC_ALL="C", CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS="2")
    b.require(Path(env.get("RUSTC", "")).is_file(), "explicit actual Rust compiler required")
    math_environment = qualify.original_math_environment()
    report = {"schema": "trnm.executor-profile.ordinary-qualification.v1", "status": "FAIL",
              "commands": [], "sources": before, "source_modes": modes,
              "publication": publication, "schedule_publication": scheduler,
              "original_math_environment": math_environment,
              "ordinary_executor_selected": False, "whole_chain_native": False,
              "production_activation": False}
    command = qualify.Commands(out, env, report)
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"])
        command("rustc", [env["RUSTC"], "-vV"])
        original_run = original.compile_oracles(out, command, env, out / "cargo-original")
        report["original"] = original_run
        values = qualify.profiles()
        request = "".join(f"{metric:x} " + " ".join(f"{word:016x}" for word in words) + "\n"
                          for words in values for metric in range(50)).encode()
        (out / "ordinary-input.txt.gz").write_bytes(gzip.compress(request, mtime=0))
        originals = {}
        for name, row in original_run["oracles"].items():
            raw = command("run-original-" + name, [row["path"]], input=request, timeout=240)
            originals[name] = qualify.parse_original(raw, len(values) * 50)
        b.require(originals["debug"] == originals["release-checked"]
                  and originals["release"] == originals["debug-wrapping"],
                  "actual original overflow configuration relation differs")
        profile_archive = bytes.fromhex(b.read_file(b.ROOT / publish.NATIVE / publish.HEX).decode())
        profile_text = b.native_text(b.archive_member(profile_archive))
        schedule_archive = bytes.fromhex(schedule_native.read_file(
            b.ROOT / schedule_publish.NATIVE / schedule_publish.HEX).decode())
        schedule_text = schedule_native.native_text(schedule_native.archive_member(schedule_archive))
        report["ordinary"] = {}
        for config in original.CONFIGS:
            name, opt, assertions, overflow = config
            target = out / ("cargo-" + name)
            flags = " ".join(("-C", "opt-level=" + opt, "-C", "debug-assertions=" + assertions,
                              "-C", "overflow-checks=" + overflow,
                              "-C", "link-arg=-Wl,-z,relro,-z,now,-z,noexecstack"))
            selected = dict(env, CARGO_TARGET_DIR=str(target), RUSTFLAGS=flags,
                            TRNM_EXECUTOR_PROFILE="selfhost", TRNM_EXECUTOR_SCHEDULE_PROFILE="selfhost")
            common = ["--locked", "--offline", "--manifest-path", "trillionnium/Cargo.toml",
                      "-p", "trnm-executor", "--features", "hia-profile-native,hia-schedule-native"]
            if name.startswith("release"):
                common += ["--release"]
            raw = command("cargo-build-" + name, ["cargo", "build", *common, "--lib",
                                                  "--message-format=json"], env=selected, timeout=900)
            library, directories = cargo_artifacts(raw, target)
            artifact = original.cargo_identity(library, target)
            observer = actual_observer(out, name, library, directories, config, command, selected)
            image = qualify.inspect_consumer(observer, profile_text, command, "ordinary-" + name)
            actual_raw = command("actual-public-methods-" + name, [observer], env=selected,
                                 input=request, timeout=240)
            actual = qualify.parse_original(actual_raw, len(values) * 50)
            differences = [{"index": i, "profile": i // 50, "metric": i % 50,
                            "actual": a, "original": want}
                           for i, (a, want) in enumerate(zip(actual, originals[name])) if a != want]
            test_raw = command("cargo-tests-" + name, ["cargo", "test", *common, "--lib",
                                                      "--message-format=json"], env=selected, timeout=900)
            messages = [json.loads(line) for line in test_raw.splitlines() if line.startswith(b"{")]
            test_images = [Path(row["executable"]) for row in messages
                           if row.get("reason") == "compiler-artifact" and row.get("executable")
                           and row.get("target", {}).get("name") == "trnm_executor"
                           and row.get("profile", {}).get("test") is True]
            b.require(len(test_images) == 1, "one actual ordinary Cargo test image required")
            tests = qualify.inspect_consumer(test_images[0], profile_text, command, "tests-" + name)
            tests["scheduler"] = inspect_schedule_image(test_images[0], schedule_text, command, name)
            b.require(original.cargo_identity(library, target) == artifact,
                      "actual ordinary Cargo artifact changed during execution")
            row = {"cargo_library": artifact, "dependency_directories": directories,
                   "opt_level": opt, "debug_assertions": assertions, "overflow_checks": overflow,
                   "image": image, "test_image": tests, "cases": len(actual),
                   "checked_overflow_panics": sum(code == 6 for code, _ in actual),
                   "comparison": "complete u64 return bits or exact original panic payload",
                   "differences": differences, "full_parity": not differences}
            report["ordinary"][name] = row
            b.require(not differences, "actual ordinary profile differs from unchanged original: " + name)
        default_env = dict(env, CARGO_TARGET_DIR=str(out / "cargo-default"))
        command("cargo-default-tests", ["cargo", "test", "--locked", "--offline", "--manifest-path",
            "trillionnium/Cargo.toml", "-p", "trnm-executor", "--lib"], env=default_env, timeout=900)
        profile_only = dict(env, CARGO_TARGET_DIR=str(out / "cargo-profile-only"),
                            TRNM_EXECUTOR_PROFILE="selfhost")
        command("cargo-profile-only-tests", ["cargo", "test", "--locked", "--offline", "--manifest-path",
            "trillionnium/Cargo.toml", "-p", "trnm-executor", "--lib", "--features", "hia-profile-native"],
            env=profile_only, timeout=900)
        command("cargo-profile-only-clippy", ["cargo", "clippy", "--locked", "--offline", "--manifest-path",
            "trillionnium/Cargo.toml", "-p", "trnm-executor", "--all-targets", "--features", "hia-profile-native",
            "--", "-D", "warnings"], env=profile_only, timeout=900)
        command("cargo-co-selected-clippy", ["cargo", "clippy", "--locked", "--offline", "--manifest-path",
            "trillionnium/Cargo.toml", "-p", "trnm-executor", "--all-targets",
            "--features", "hia-profile-native,hia-schedule-native", "--", "-D", "warnings"],
            env=selected, timeout=900)
        command("publication-controls", ["python3", "-B", "-m", "unittest", "-v",
            "hia.tests.test_executor_profile_native_publication",
            "hia.tests.test_executor_schedule_native_publication"], timeout=240)
        report["selection_refusals"] = selection_refusals(out, env)
        b.require(publish.verify_existing() == publication
                  and schedule_publish.verify_existing() == scheduler,
                  "ordinary source-bound publication changed")
        b.require(qualify.original_math_environment() == math_environment,
                  "actual original math environment changed")
        report.update(status="ORDINARY_PROFILE_50_FOUR_CONFIGURATIONS_EXACT_PASS",
                      ordinary_executor_selected=True, profiles=len(values), methods=50,
                      actual_configurations=4, ordinary_public_method_calls=len(values) * 50 * 4,
                      original_public_method_calls=len(values) * 50 * 4,
                      independent_feature_and_schedule_co_selection_pass=True)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        try:
            report["source_after_equal_before"] = b.capture(b.ROOT, names) == before
            report["source_modes_after_equal_before"] = b.source_modes(b.ROOT, names) == modes
        except BaseException:
            report["source_after_equal_before"] = False
            report["source_modes_after_equal_before"] = False
            report["source_interval_error"] = traceback.format_exc()
        intact = report["source_after_equal_before"] and report["source_modes_after_equal_before"]
        if not intact:
            report["status"] = "FAIL"
        (out / "result.json").write_bytes(b.encoded(report))
        b.require(intact, "complete ordinary qualification source interval changed")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run(args.output)
    print(json.dumps({key: result[key] for key in
        ("status", "profiles", "methods", "actual_configurations", "ordinary_public_method_calls")}))
