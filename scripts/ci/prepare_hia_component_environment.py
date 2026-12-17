#!/usr/bin/env python3
"""Prepare the pinned selfhost compiler for native component build checks.

This reuses the original fixed-point recovery, not the full cold qualification.
All inputs/outputs live outside the Chain source under RUNNER_TEMP. No native
feature, compiler fallback, runtime activation or throughput claim is granted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

from hia_exact_ci_inputs_v32 import COMPILER, HEPTA

ROOT = Path(__file__).resolve().parents[2]
RECOVERY = Path(__file__).with_name("hia_exact_ci_compiler.py")
COMPILER_BYTES = 673903


def require(condition, message):
    if not condition:
        raise ValueError("HIA component environment: " + message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate receipt field")
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_text(), object_pairs_hook=unique)


def verify_recovery(directory, report):
    """Read the actual E3 executable; a successful JSON declaration is insufficient."""
    expected = directory / "E3.elf"
    require(report.get("schema") == "trnm.exact-compiler-recovery.v1"
            and report.get("status") == "EXACT_COMPILER_RECOVERED"
            and report.get("toolchain_commit") == HEPTA
            and report.get("required_compiler_sha256") == COMPILER,
            "recovery receipt source/status differs")
    require(all(report.get(name) is True for name in
                ("source_unchanged", "flat_fixed_point", "executable_fixed_point"))
            and report.get("changed_inputs") == []
            and all(report.get(name) is False for name in
                    ("full_cold_qualification", "source_mutations", "negative_fixtures",
                     "production_activation")),
            "recovery fixed-point/source/claim boundary differs")
    require(report.get("executable") == str(expected)
            and type(report.get("compiler_bytes")) is int
            and report["compiler_bytes"] == COMPILER_BYTES
            and report.get("compiler_sha256") == COMPILER,
            "recovery executable identity differs")
    before = expected.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size == COMPILER_BYTES
            and stat.S_IMODE(before.st_mode) == 0o500,
            "E3 is not the original regular executable")
    with os.fdopen(os.open(expected, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read(COMPILER_BYTES + 1)
        after = os.fstat(stream.fileno())
    fingerprint = lambda value: (value.st_dev, value.st_ino, value.st_size,
                                 value.st_mtime_ns, value.st_ctime_ns, value.st_mode)
    require(fingerprint(before) == fingerprint(opened) == fingerprint(after)
            == fingerprint(expected.lstat())
            and len(raw) == COMPILER_BYTES
            and hashlib.sha256(raw).hexdigest() == COMPILER,
            "actual E3 bytes changed or differ from the independent pin")
    return {"path": str(expected), "bytes": len(raw), "sha256": COMPILER}


def selected_environment(toolchain, compiler, python):
    values = {
        "HIA_TOOLCHAIN_ROOT": str(toolchain),
        "TRNM_HIA_PREPARE_BACKEND": "selfhost",
        "TRNM_HIA_PREPARE_COMPILER": compiler["path"],
        "TRNM_HIA_PREPARE_COMPILER_SHA256": compiler["sha256"],
        "TRNM_HIA_PYTHON": str(python),
    }
    require(all(value and "\n" not in value and "\r" not in value
                for value in values.values()), "noncanonical environment value")
    return values


def prepare(toolchain, output, runner_temp, github_env=None):
    require(not sys.flags.optimize, "unoptimized Python is required")
    runtime = Path(runner_temp).resolve(strict=True)
    toolchain = Path(toolchain).absolute()
    output = Path(output).absolute()
    require(toolchain.resolve(strict=True) == toolchain and toolchain.is_dir()
            and toolchain.is_relative_to(runtime) and not toolchain.is_relative_to(ROOT),
            "toolchain must be a canonical RUNNER_TEMP checkout outside Chain")
    require(output.parent.resolve(strict=True) == output.parent
            and output.is_relative_to(runtime) and not output.is_relative_to(ROOT)
            and not output.is_relative_to(toolchain)
            and not output.exists() and not output.is_symlink(),
            "use a fresh RUNNER_TEMP output outside both sources")
    if github_env is not None:
        github_env = Path(github_env).absolute()
        require(github_env.parent.resolve(strict=True) == github_env.parent
                and github_env.is_relative_to(runtime) and not github_env.is_relative_to(ROOT)
                and not github_env.is_relative_to(toolchain) and not github_env.is_symlink()
                and (not github_env.exists() or github_env.is_file()),
                "GitHub environment file is not an external regular runtime file")
    output.mkdir(mode=0o700)
    result = {"schema": "trnm.hia-component-build-environment.v1", "status": "FAIL",
              "backend": "selfhost", "production_activation": False,
              "full_cold_qualification": False, "whole_chain_native": False}
    recovery_bytes = RECOVERY.read_bytes()
    lock_bytes = (ROOT / "hia/toolchain.lock.json").read_bytes()
    compiler_directory = output / "compiler"
    python = Path(sys.executable).resolve(strict=True)
    command = [str(python), "-B", str(RECOVERY), "--hepta", str(toolchain),
               "--output", str(compiler_directory)]
    try:
        lock = json.loads(lock_bytes, object_pairs_hook=unique)
        require(lock["repository"] == "TrillionniumFoundation/Hepta"
                and lock["revision"] == HEPTA and lock["target"] == "x86_64-linux-gnu",
                "locked upstream compiler source differs")
        (output / "command.json").write_text(json.dumps(command, indent=2) + "\n")
        with (output / "recovery.stdout").open("wb") as stdout, \
                (output / "recovery.stderr").open("wb") as stderr:
            completed = subprocess.run(command, cwd=ROOT,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                stdout=stdout, stderr=stderr, timeout=600, check=False)
        result["recovery_exit"] = completed.returncode
        require(completed.returncode == 0, "original compiler recovery failed")
        compiler = verify_recovery(compiler_directory, read_json(compiler_directory / "result.json"))
        require(RECOVERY.read_bytes() == recovery_bytes
                and (ROOT / "hia/toolchain.lock.json").read_bytes() == lock_bytes,
                "compiler helper or source lock changed during preparation")
        values = selected_environment(toolchain, compiler, python)
        result.update(status="READY_FOR_NATIVE_COMPONENT_BUILD", compiler=compiler,
                      environment=values,
                      recovery_helper_sha256=hashlib.sha256(recovery_bytes).hexdigest(),
                      toolchain_lock_sha256=hashlib.sha256(lock_bytes).hexdigest())
        (output / "environment.json").write_text(json.dumps(values, indent=2) + "\n")
        if github_env is not None:
            with github_env.open("a") as stream:
                stream.write("".join(name + "=" + value + "\n" for name, value in values.items()))
    except Exception as error:
        result.update(status="FAIL", failure=str(error))
        raise
    finally:
        (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--toolchain", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--github-env", type=Path)
    arguments = parser.parse_args()
    report = prepare(arguments.toolchain, arguments.output, os.environ["RUNNER_TEMP"],
                     arguments.github_env)
    print(json.dumps({"status": report["status"], "compiler": report["compiler"]}, sort_keys=True))


if __name__ == "__main__":
    main()
