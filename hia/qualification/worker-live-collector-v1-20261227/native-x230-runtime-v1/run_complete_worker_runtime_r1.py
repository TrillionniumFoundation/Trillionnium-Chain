#!/usr/bin/env python3
"""Run all retained tests in exact Cargo ELFs; preserve each original observation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import signal
import stat
import subprocess
import time
import traceback


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         "one regular artifact required: " + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, key) == getattr(after, key) for key in fields),
         "artifact changed while reading: " + str(path))
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "mode": stat.S_IMODE(before.st_mode)}


def match(path, expected):
    actual = identity(path)
    keys = ("bytes", "sha256", "mode") if "mode" in expected else ("bytes", "sha256")
    need(all(actual[key] == expected[key] for key in keys), "artifact identity mismatch: " + str(path))
    return actual


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def run(config_path, output):
    config_path = config_path.resolve(strict=True)
    config_pin = identity(config_path)
    config = json.loads(config_path.read_bytes())
    need(config["schema"] == "trnm.worker-cloud-execution-request.v1", "request schema")
    need(config["mode_budget_seconds"] == 1200, "original 1200-second mode budget required")
    roles = ("unit", "flush_bounded_runtime", "private_submit_stdio")
    need(set(config["artifacts"]) == {*roles, "worker"}, "complete four-ELF roster required")
    need(platform.system() == "Linux" and platform.machine() == "x86_64", "native Linux x64 required")
    output = output.absolute()
    need(output.resolve() == output and not output.exists(), "fresh canonical output required")
    output.mkdir(mode=0o700, parents=True)
    result = {"schema": "trnm.worker-cloud-complete-runtime.v1", "status": "FAIL",
              "profile": config["profile"], "request": {"path": str(config_path), **config_pin},
              "commands": [], "all_tests_unfiltered": True, "outer_test_threads": 1,
              "internal_test_deadlines_and_concurrency_modified": False,
              "mode_budget_seconds": 1200, "durable_storage_qualified": False,
              "source_phase": config["source_phase"], "build_evidence": config["build_evidence"]}
    started = time.monotonic()
    try:
        before = {role: match(row["path"], row) for role, row in config["artifacts"].items()}
        result["artifact_before"] = before
        result["host"] = {"system": platform.system(), "machine": platform.machine(),
            "kernel": platform.release(), "glibc": platform.libc_ver(),
            "cpu_count": os.cpu_count(), "cpu_affinity_count": len(os.sched_getaffinity(0)),
            "load_before": os.getloadavg(), "soft_nofile": resource.getrlimit(resource.RLIMIT_NOFILE)[0],
            "page_bytes": os.sysconf("SC_PAGESIZE")}
        temporary = output / "tmp"
        temporary.mkdir(mode=0o700)
        result["temporary_storage"] = {"path": str(temporary), "free_bytes": shutil.disk_usage(temporary).free,
            "placement": "task-owned directory on native x230 /dev/shm tmpfs"}
        env = {key: value for key, value in os.environ.items()
               if not key.startswith("TRNM_") and key not in ("RUST_TEST_THREADS", "RUST_TEST_NOCAPTURE")}
        env.update(config["runtime_environment"])
        env.update(LC_ALL="C", LANG="C", CARGO_TERM_COLOR="never", PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(temporary))
        result["runtime_environment"] = {key: env.get(key) for key in
            ("LC_ALL", "LANG", "CARGO_TERM_COLOR", "PYTHONDONTWRITEBYTECODE", "TMPDIR")}
        result["explicit_profile_environment"] = config["runtime_environment"]
        cwd = Path(config["cwd"])
        need(cwd.is_absolute() and cwd.resolve() == cwd, "canonical runtime cwd required")
        cwd.mkdir(parents=True, exist_ok=True)
        cli = Path(config["cargo_bin_exe"])
        need(str(cli) == "/home/alex/chain-hia-c5bb-qualification-r1/cargo-target/debug/trnm-worker-agent",
             "unexpected compiled integration binary path")
        cli.parent.mkdir(parents=True, exist_ok=True)
        if cli.exists():
            match(cli, config["previous_worker"])
        else:
            need(config.get("previous_worker") is None, "prior owned CLI disappeared")
        raw = Path(config["artifacts"]["worker"]["path"]).read_bytes()
        staging = cli.with_name(".trnm-worker-agent-cloud-staging")
        with staging.open("xb") as stream:
            stream.write(raw)
        staging.chmod(config["artifacts"]["worker"]["mode"])
        os.replace(staging, cli)
        result["installed_worker"] = {"path": str(cli), **match(cli, config["artifacts"]["worker"])}

        def command(role, listing):
            executable = Path(config["artifacts"][role]["path"])
            match(executable, config["artifacts"][role])
            name = role + ("-list" if listing else "-complete")
            argv = [str(executable), "--list"] if listing else [str(executable), "--test-threads=1"]
            row = {"name": name, "argv": argv, "cwd": str(cwd), "returncode": None,
                   "timed_out": False, "executable": {"path": str(executable), **identity(executable)}}
            stdout_path, stderr_path = output / (name + ".stdout.raw"), output / (name + ".stderr.raw")
            remaining = config["mode_budget_seconds"] - (time.monotonic() - started)
            need(remaining > 0, "original mode time budget exhausted")
            at = time.monotonic()
            with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
                child = subprocess.Popen(argv, cwd=cwd, env=env, stdout=stdout, stderr=stderr,
                                         start_new_session=True)
                try:
                    row["returncode"] = child.wait(timeout=min(60, remaining) if listing else remaining)
                except subprocess.TimeoutExpired:
                    row["timed_out"] = True
                    os.killpg(child.pid, signal.SIGKILL)
                    row["returncode"] = child.wait()
            row["seconds"] = time.monotonic() - at
            row["stdout"] = {"path": str(stdout_path), **identity(stdout_path)}
            row["stderr"] = {"path": str(stderr_path), **identity(stderr_path)}
            row["executable_after"] = match(executable, config["artifacts"][role])
            result["commands"].append(row)
            save(output / (name + ".json"), row)
            print(json.dumps({"event": "command_completed", "profile": config["profile"],
                  "name": name, "returncode": row["returncode"], "seconds": row["seconds"],
                  "timed_out": row["timed_out"]}), flush=True)
            return row, stdout_path.read_text(errors="replace")

        expected = {}
        for role in roles:
            row, text = command(role, True)
            need(row["returncode"] == 0 and not row["timed_out"], "actual complete test listing failed")
            names = [line[:-6] for line in text.splitlines() if line.endswith(": test")]
            need(names and len(names) == len(set(names)), "missing or duplicate test inventory")
            need(len(names) >= 420 if role == "unit" else len(names) == 5, "original test roster reduced")
            expected[role] = names
        result["test_inventory"] = expected
        passed = []
        for role in roles:
            row, text = command(role, False)
            summaries = re.findall(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", text, re.M)
            final = summaries[-1] if summaries else None
            okay = (row["returncode"] == 0 and not row["timed_out"] and final is not None
                    and final[0] == "ok" and int(final[1]) == len(expected[role])
                    and all(int(value) == 0 for value in final[2:]))
            row.update(complete_test_summary=final, expected_test_count=len(expected[role]), passed=okay)
            passed.append(okay)
        result["artifact_after"] = {role: match(row["path"], row)
                                     for role, row in config["artifacts"].items()}
        need(result["artifact_after"] == before, "ELFs changed during complete execution")
        match(cli, config["artifacts"]["worker"])
        need(identity(config_path) == config_pin, "execution request changed")
        result["host"]["load_after"] = os.getloadavg()
        result["status"] = "PASS_COMPLETE_ORIGINAL_WORKER_RUNTIME" if all(passed) else "FAIL_ORIGINAL_WORKER_RUNTIME"
        result["total_tests"] = sum(len(names) for names in expected.values())
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        result["seconds"] = time.monotonic() - started
        save(output / "result.json", result)
    print(json.dumps({"status": result["status"], "profile": config["profile"],
                      "total_tests": result["total_tests"], "seconds": result["seconds"]}), flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    outcome = run(args.request, args.output)
    raise SystemExit(0 if outcome["status"] == "PASS_COMPLETE_ORIGINAL_WORKER_RUNTIME" else 1)
