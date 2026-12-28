"""Current native ARM qualification I/O; historical readers are unchanged."""
from pathlib import Path
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import time

ROOT = Path(__file__).resolve().parents[3]
TARGET = "aarch64-unknown-linux-gnu"
REVISION = "62649f3b05e84ef1309837de52958ca6df8fb923"
TREE = "189b18b3532ac745743e4deed2d560ec10250f27"


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path
         and stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         "canonical independent regular qualification input: " + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, key) == getattr(after, key) for key in fields),
         "qualification input changed during read: " + str(path))
    return raw, stat.S_IMODE(before.st_mode)


def ref(path):
    raw, mode = read(path)
    return {"path": str(path), "identity": identity(raw), "mode": mode}


def put(path, raw, mode=0o644):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(mode)
    need(read(path) == (raw, mode), "qualification output readback differs")
    return ref(path)


def jb(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def save(path, value):
    return put(path, jb(value))


def native():
    observed = {"system": platform.system(), "machine": platform.machine(),
                "page_bytes": os.sysconf("SC_PAGE_SIZE")}
    need(observed == {"system": "Linux", "machine": "aarch64", "page_bytes": 4096},
         "actual native Linux AArch64 with 4096-byte pages required")
    need(not any(os.environ.get(name) for name in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")),
         "uninjected native qualification runtime required")
    return observed


class Commands:
    """Retain every result, including expected failures; callers check outcomes."""

    def __init__(self, output):
        self.output = Path(output)
        self.rows = []

    def __call__(self, name, argv, *, cwd=None, timeout=60, env=None):
        need(re.fullmatch(r"[A-Za-z0-9_.-]+", name) is not None, "command label")
        arguments = [str(value) for value in argv]
        environment = dict(os.environ if env is None else env, LC_ALL="C", PYTHONDONTWRITEBYTECODE="1")
        directory = self.output / "commands" / (f"{len(self.rows):04d}-" + name)
        directory.mkdir(parents=True, exist_ok=False)
        executable = Path(shutil.which(arguments[0], path=environment.get("PATH")) or arguments[0]).resolve(strict=True)
        tool = ref(executable)
        row = {"name": name, "argv": arguments, "cwd": str(cwd or ROOT),
               "timeout_seconds": timeout, "started_monotonic_ns": time.monotonic_ns(),
               "tool_before": tool, "exit_code": None, "timed_out": False,
               "launch_error": None}
        try:
            result = subprocess.run(arguments, cwd=cwd or ROOT, env=environment,
                                    capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as error:
            row["timed_out"] = True
            result = subprocess.CompletedProcess(arguments, -1, error.stdout or b"", error.stderr or b"")
        except OSError as error:
            row["launch_error"] = repr(error)
            result = subprocess.CompletedProcess(arguments, -1, b"", b"")
        row.update(exit_code=result.returncode, finished_monotonic_ns=time.monotonic_ns(),
                   stdout=put(directory / "stdout.raw", result.stdout, 0o600),
                   stderr=put(directory / "stderr.raw", result.stderr, 0o600),
                   tool_after=ref(executable))
        self.rows.append(row)
        save(directory / "command.json", row)
        need(row["tool_before"] == row["tool_after"], "executed tool changed")
        need(not row["timed_out"] and row["launch_error"] is None, "native command did not complete: " + name)
        return result

    def ok(self, name, argv, **kwargs):
        result = self(name, argv, **kwargs)
        need(result.returncode == 0 and not result.stderr,
             "native command failed: " + name + "\n" + result.stderr.decode(errors="replace"))
        return result.stdout


def direct_api(compiler):
    import importlib.util
    import sys
    compiler = Path(compiler).resolve(strict=True)
    sys.path.insert(0, str(ROOT / "hia/tools"))
    name = "collector_current_arm_direct_target"
    spec = importlib.util.spec_from_file_location(name, ROOT / "hia/tools/direct_target.py")
    need(spec is not None and spec.loader is not None, "original direct API specification")
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    pin, _ = api._direct_target_contract(TARGET)
    actual, state = api._direct_target_checkout(pin, compiler)
    need(actual == compiler and state["revision"] == REVISION and state["tree"] == TREE
         and state["dirty"] == "", "exact clean original direct ARM compiler")
    return api, state
