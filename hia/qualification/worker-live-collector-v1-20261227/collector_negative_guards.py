#!/usr/bin/env python3
"""Exercise actual Cargo build guards, mutating only a new private source copy."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import time
import traceback

PROFILE = "TRNM_WORKER_COLLECTOR_PROFILE"
FEATURE = "worker-collector-candidate"
KERNEL = "hia/platform/worker_collector_v1/step.hepta"
MANIFEST = "trillionnium/crates/trnm-worker-agent/native/worker_collector_manifest.json"


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    p = Path(path)
    need(p.is_absolute() and p.resolve(strict=True) == p, "canonical input required")
    before = p.stat(follow_symlinks=False)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "one regular input required")
    raw = p.read_bytes()
    after = p.stat(follow_symlinks=False)
    need(all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")),
         "input changed during read")
    return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode)}


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def run_suite(a):
    root, output = a.source_root.resolve(strict=True), a.output.absolute()
    need(output.resolve() == output and not output.exists() and not output.is_relative_to(root),
         "fresh external output required")
    output.mkdir(parents=True, mode=0o700)
    result = {"schema": "trnm.collector-cargo-guard-review.v1", "status": "FAIL", "cases": [],
              "ordinary_worker_executed": False, "unsupported_target_executed": False,
              "source_mutation_only_private_copy": True}
    env = {k: v for k, v in os.environ.items()
           if not (k.startswith("TRNM_") and k.endswith("_PROFILE")) and not k.startswith("CARGO_FEATURE_")}
    env.update(LC_ALL="C", CARGO_TERM_COLOR="never", PYTHONDONTWRITEBYTECODE="1")
    target = a.target_dir.absolute() if a.target_dir else output / "cargo-target"
    need(not target.is_relative_to(root), "Cargo outputs must stay outside selected source")

    def command(name, argv, environment):
        folder = output / name
        folder.mkdir()
        row = {"name": name, "argv": list(map(str, argv)), "cwd": str(root),
               "profile": environment.get(PROFILE), "returncode": None, "timed_out": False}
        start = time.monotonic()
        stdout = stderr = b""
        try:
            p = subprocess.run(row["argv"], cwd=root, env=environment, capture_output=True,
                               timeout=a.timeout, check=False)
            row["returncode"], stdout, stderr = p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired as error:
            row["timed_out"] = True
            stdout, stderr = error.stdout or b"", error.stderr or b""
        finally:
            row["seconds"] = time.monotonic() - start
            for stream, raw in (("stdout", stdout), ("stderr", stderr)):
                path = folder / (stream + ".raw")
                path.write_bytes(raw)
                row[stream] = {"path": str(path), **identity(raw)}
            save(folder / "command.json", row)
        return row, (stdout + stderr).decode(errors="replace")

    def cargo(view, features=(), cross=None):
        argv = ["cargo", "+" + a.toolchain, "check", "--manifest-path",
                str(view / "trillionnium/Cargo.toml"), "--locked", "--offline", "--all-targets",
                "--no-default-features", "-p", "trnm-worker-agent", "--target-dir", str(target)]
        if features:
            argv += ["--features", ",".join(features)]
        if cross:
            argv += ["--target", cross]
        return argv

    def negative(name, argv, profile, expected):
        row, text = command(name, argv, {**env, PROFILE: profile})
        row.update(expected_diagnostic=expected,
                   passed=row["returncode"] not in (None, 0) and not row["timed_out"] and expected in text)
        result["cases"].append(row)
        return row

    try:
        sources = json.loads(read(root / MANIFEST)[0])["source_map"]
        before = {name: read(root / name) for name in sources}
        need(all(pin == sources[name] for name, (_, pin) in before.items()),
             "collector publication was stale before negative controls")
        row, _ = command("positive-selected-admission", cargo(root, (FEATURE,)), {**env, PROFILE: "selfhost"})
        row["passed"] = row["returncode"] == 0 and not row["timed_out"]
        result["cases"].append(row)
        need(row["passed"], "positive selected baseline did not compile; inspect original logs")
        negative("missing-feature", cargo(root), "selfhost",
                 "Worker collector profile requires --features worker-collector-candidate")
        negative("invalid-profile", cargo(root, (FEATURE,)), "not-a-supported-profile",
                 "unsupported Worker collector profile")
        row, installed = command("installed-rust-targets",
                                 ["rustup", "target", "list", "--installed", "--toolchain", a.toolchain], env)
        need(row["returncode"] == 0, "unable to observe actual installed Rust targets")
        if a.unsupported_target in installed.splitlines():
            negative("unsupported-target", cargo(root, (FEATURE,), a.unsupported_target), "selfhost",
                     "Worker collector target")
        else:
            result["cases"].append({
                "name": "unsupported-target", "passed": False, "status": "BLOCKED",
                "reason": "actual Rust target standard library is not installed",
                "prerequisite": ["rustup", "target", "add", "--toolchain", a.toolchain, a.unsupported_target]})
        view = output / "private-mutated-source"
        shutil.copytree(root, view, symlinks=True,
                        ignore=shutil.ignore_patterns(".git", "target", "__pycache__", ".pytest_cache"))
        original = read(view / KERNEL)[0]
        need(original == before[KERNEL][0] and original, "private kernel differs before mutation")
        changed = bytes([original[0] ^ 1]) + original[1:]
        (view / KERNEL).write_bytes(changed)
        need(len(original) == len(changed) and original != changed, "same-length private mutation")
        row = negative("source-mutation", cargo(view, (FEATURE,)), "selfhost", "Worker collector source SHA256")
        row["mutation"] = {"path": KERNEL, "before": identity(original), "after": identity(changed)}
        need(all(read(root / name) == item for name, item in before.items()),
             "selected source changed during guard suite")
        result["selected_source_unchanged"] = True
        result["status"] = "PASS" if all(row["passed"] for row in result["cases"]) else "FAIL_OR_BLOCKED"
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        save(output / "result.json", result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--target-dir", type=Path)
    p.add_argument("--toolchain", default="1.95.0")
    p.add_argument("--unsupported-target", default="aarch64-unknown-linux-gnu")
    p.add_argument("--timeout", type=int, default=1200)
    a = p.parse_args()
    result = run_suite(a)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
