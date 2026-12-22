#!/usr/bin/env python3
"""One bounded native storage qualification; no build, retry or target access."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time
import traceback

EVENT = Path("/tmp/hepta-chain-shared-history-native-d01ae8c518bc-v1")
CONTROL = EVENT / "control"
SOURCE = EVENT / "source"
OUT = EVENT / "execution-v1"
START_MONO = time.monotonic()
RECEIVED_SIGNAL = None

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def regular_bytes(path):
    meta = path.lstat()
    if not stat.S_ISREG(meta.st_mode):
        raise ValueError("not a regular file: " + str(path))
    return path.read_bytes()

def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    temporary = path.with_name(path.name + ".writing")
    with temporary.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def require(condition, message):
    if not condition:
        raise ValueError(message)

def on_signal(signum, frame):
    global RECEIVED_SIGNAL
    RECEIVED_SIGNAL = signum

def cgroup_current():
    entries = Path("/proc/self/cgroup").read_text().splitlines()
    matches = [row.split(":", 2)[2] for row in entries if row.startswith("0::")]
    require(len(matches) == 1, "one unified cgroup required")
    return Path("/sys/fs/cgroup") / matches[0].lstrip("/")

def cpu_usage(group):
    rows = dict(line.split() for line in (group / "cpu.stat").read_text().splitlines())
    return int(rows["usage_usec"])

def memory_available():
    rows = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        rows[key] = int(value.split()[0]) * 1024
    return rows["MemAvailable"]

def source_identity(manifest):
    expected = {row["path"]: row for row in manifest["files"]}
    actual = set()
    for path in SOURCE.rglob("*"):
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        require(stat.S_ISREG(mode), "source contains non-regular entry")
        actual.add(path.relative_to(SOURCE).as_posix())
    require(actual == set(expected), "source path set differs")
    checked = []
    for name, row in sorted(expected.items()):
        path = SOURCE / name
        raw = regular_bytes(path)
        require(len(raw) == row["bytes"] and sha(raw) == row["sha256"],
                "source bytes differ: " + name)
        require(stat.S_IMODE(path.stat().st_mode) == int(row["mode"], 8),
                "source mode differs: " + name)
        checked.append({"path": name, "bytes": len(raw), "sha256": sha(raw)})
    return {"files": checked, "count": len(checked),
            "sha256_of_rows": sha(json.dumps(checked, sort_keys=True).encode())}

def binary_identity(plan):
    path = Path(plan["binary"])
    raw = regular_bytes(path)
    meta = path.stat()
    require(len(raw) == 1192208 and sha(raw) == plan["binary_sha256"], "native binary differs")
    require(os.access(path, os.X_OK), "native binary is not executable")
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw),
            "dev": meta.st_dev, "ino": meta.st_ino, "mode": oct(stat.S_IMODE(meta.st_mode))}

def stop_child(child):
    if child is None or child.poll() is not None:
        return
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        child.wait(timeout=3)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        child.wait(timeout=3)

def parse_cases(expected, text):
    cases = []
    pattern = re.compile(r"^test_[^ ]+ \(([^)]+)\) \.\.\. (ok|FAIL|ERROR|skipped .*)$", re.M)
    for match in pattern.finditer(text):
        cases.append({"id": match.group(1), "outcome": match.group(2)})
    ids = [row["id"] for row in cases]
    return {"cases": cases, "expected": expected, "missing": sorted(set(expected) - set(ids)),
            "unexpected": sorted(set(ids) - set(expected)),
            "duplicates": sorted({name for name in ids if ids.count(name) > 1}),
            "passed": sum(row["outcome"] == "ok" for row in cases),
            "skipped": sum(row["outcome"].startswith("skipped") for row in cases)}

def main():
    OUT.mkdir(mode=0o700, exist_ok=False)
    result = {"schema": "chain-history-native-gate-result-v1", "qualification_pass": False,
              "functional_started": False, "errors": [], "stop_reason": None}
    child = None
    group = None
    cpu_start = None
    manifest = None
    plan = None
    expected = []
    before_source = None
    before_binary = None
    streams = []
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    save(OUT / "START.json", {"schema": "chain-history-native-gate-start-v1",
         "pid": os.getpid(), "time_unix_ns": time.time_ns(), "phase": "admission",
         "control_freeze_sha256": os.environ.get("HEPTA_CHAIN_CONTROL_FREEZE_SHA"),
         "functional_started": False, "no_build": True})
    try:
        freeze_raw = regular_bytes(CONTROL / "CONTROL_FREEZE_V1.json")
        require(sha(freeze_raw) == os.environ["HEPTA_CHAIN_CONTROL_FREEZE_SHA"], "control freeze differs")
        freeze = json.loads(freeze_raw)
        for row in freeze["files"]:
            raw = regular_bytes(CONTROL / row["path"])
            require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "control input differs")
        plan = json.loads(regular_bytes(CONTROL / "EXECUTION_PLAN_V1.json"))
        manifest_raw = regular_bytes(CONTROL / "EXECUTION_SOURCE_MANIFEST.json")
        require(sha(manifest_raw) == plan["source_manifest_sha256"], "source manifest differs")
        manifest = json.loads(manifest_raw)
        roster = json.loads(regular_bytes(CONTROL / "AST_TEST_ROSTER_V1.json"))
        expected = sorted(module + "." + name for module, names in roster["modules"].items() for name in names)
        require(len(expected) == len(set(expected)) == plan["expected_tests"] == 90, "frozen roster differs")
        require(plan["event_root"] == str(EVENT), "execution event differs")
        require(Path(__file__).resolve() == CONTROL / "run_native_gate_v1.py", "control location differs")
        for path in EVENT.iterdir():
            require("RETIRED" not in path.name.upper(), "current event has retirement marker")
        before_source = source_identity(manifest)
        require(before_source["count"] == 53, "execution closure count")
        before_binary = binary_identity(plan)
        require(os.getpriority(os.PRIO_PROCESS, 0) >= 15, "nice priority not enforced")
        allowed = sorted(os.sched_getaffinity(0))
        cpus = [cpu for cpu in allowed if cpu > 0]
        require(bool(cpus), "no nonzero CPU available")
        chosen = 1 if 1 in cpus else cpus[0]
        os.sched_setaffinity(0, {chosen})
        require(os.sched_getaffinity(0) == {chosen}, "CPU affinity not enforced")
        group = cgroup_current()
        quota, period = (group / "cpu.max").read_text().split()
        require(quota != "max" and 0 < int(quota) <= int(period), "one-CPU quota not enforced")
        memory_limit = (group / "memory.max").read_text().strip()
        require(memory_limit != "max" and int(memory_limit) == 536870912, "512 MiB job limit not enforced")
        mem = memory_available()
        disk = shutil.disk_usage(EVENT)
        require(mem >= 2 * 1024**3 and disk.free >= 1024**3, "fresh capacity admission failed")
        cpu_start = cpu_usage(group)
        result["admission"] = {"cpu": chosen, "cgroup": str(group), "cpu_max": [quota, period],
             "memory_max": int(memory_limit), "mem_available": mem, "disk_free": disk.free,
             "nice": os.getpriority(os.PRIO_PROCESS, 0),
             "memory_events_start": (group / "memory.events").read_text()}
        save(OUT / "ADMISSION.json", result["admission"])
        save(OUT / "SOURCE_BEFORE.json", before_source)
        save(OUT / "BINARY_BEFORE.json", before_binary)
        require(RECEIVED_SIGNAL is None, "external signal before test launch")
        stdout = (OUT / "stdout.log").open("xb")
        stderr = (OUT / "stderr.log").open("xb")
        streams = [stdout, stderr]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", TRNM_CHECKPOINT_BIN=plan["binary"])
        def child_limits():
            resource.setrlimit(resource.RLIMIT_FSIZE, (16777216, 16777216))
        child = subprocess.Popen(plan["command"], cwd=SOURCE / "qualification/trajectory-useful-learning",
                                 env=env, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                 start_new_session=True, preexec_fn=child_limits)
        result["functional_started"] = True
        result["child_pid"] = child.pid
        result["command"] = plan["command"]
        save(OUT / "LAUNCHED.json", {"child_pid": child.pid, "time_unix_ns": time.time_ns(),
             "command": plan["command"], "cwd": str(SOURCE / "qualification/trajectory-useful-learning")})
        while child.poll() is None:
            reason = None
            if RECEIVED_SIGNAL is not None:
                reason = "received_signal_" + str(RECEIVED_SIGNAL)
            elif time.monotonic() - START_MONO >= 360:
                reason = "wall_budget"
            elif cpu_usage(group) - cpu_start >= 240_000_000:
                reason = "aggregate_cgroup_cpu_budget"
            elif any(os.fstat(stream.fileno()).st_size > 8 * 1024**2 for stream in streams):
                reason = "log_budget"
            if reason is not None:
                result["stop_reason"] = reason
                stop_child(child)
                break
            time.sleep(0.1)
        result["child_exit_code"] = child.wait()
    except BaseException as error:
        result["errors"].append({"type": type(error).__name__, "message": str(error),
                                 "traceback": traceback.format_exc()})
    finally:
        try:
            stop_child(child)
        except BaseException as error:
            result["errors"].append({"cleanup": str(error)})
        for stream in streams:
            try:
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
            except BaseException as error:
                result["errors"].append({"log_sync": str(error)})
    # Finalize even a denied admission, failed child, or observed signal.
    result["received_signal"] = RECEIVED_SIGNAL
    result["wall_seconds"] = time.monotonic() - START_MONO
    result["child_usage"] = dict(zip(("user_seconds", "system_seconds", "maxrss_kib"),
        (resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime,
         resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
         resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)))
    if group is not None:
        try:
            result["cgroup_cpu_seconds_since_admission"] = None if cpu_start is None else (cpu_usage(group) - cpu_start) / 1e6
            result["memory_events_end"] = (group / "memory.events").read_text()
            result["cgroup_memory_peak_bytes"] = int((group / "memory.peak").read_text())
        except BaseException as error:
            result["errors"].append({"cost_readback": str(error)})
    if manifest is not None:
        try:
            after_source = source_identity(manifest)
            save(OUT / "SOURCE_AFTER.json", after_source)
            result["source_unchanged"] = after_source == before_source
        except BaseException as error:
            result["source_unchanged"] = False
            result["errors"].append({"source_readback": str(error)})
    if plan is not None:
        try:
            after_binary = binary_identity(plan)
            save(OUT / "BINARY_AFTER.json", after_binary)
            result["binary_unchanged"] = after_binary == before_binary
        except BaseException as error:
            result["binary_unchanged"] = False
            result["errors"].append({"binary_readback": str(error)})
    text = ""
    logs = []
    for name in ("stdout.log", "stderr.log"):
        path = OUT / name
        if path.exists():
            raw = regular_bytes(path)
            text += raw.decode("utf-8", errors="replace") + "\n"
            logs.append({"path": name, "bytes": len(raw), "sha256": sha(raw)})
            if len(raw) > 8 * 1024**2:
                result["stop_reason"] = result["stop_reason"] or "log_budget"
    cases = parse_cases(expected, text)
    save(OUT / "CASE_RESULTS.json", cases)
    result["test_counts"] = {"expected": len(expected), "observed": len(cases["cases"]),
                             "passed": cases["passed"], "skipped": cases["skipped"]}
    result["logs"] = logs
    result["wall_seconds"] = time.monotonic() - START_MONO
    if group is not None and cpu_start is not None:
        try:
            result["cgroup_cpu_seconds_since_admission"] = (cpu_usage(group) - cpu_start) / 1e6
        except BaseException as error:
            result["errors"].append({"final_cpu_readback": str(error)})
    result["cost_sampling_phase"] = "after child/source/case checks, before final RESULT/manifest fsync; H authority includes finalization"
    cpu = result.get("cgroup_cpu_seconds_since_admission")
    if result["wall_seconds"] > 360:
        result["stop_reason"] = result["stop_reason"] or "wall_budget"
    if cpu is not None and cpu > 240:
        result["stop_reason"] = result["stop_reason"] or "aggregate_cgroup_cpu_budget"
    result["qualification_pass"] = (
        result["functional_started"] and result.get("child_exit_code") == 0
        and result["source_unchanged"] and result["binary_unchanged"]
        and not result["errors"] and result["stop_reason"] is None and RECEIVED_SIGNAL is None
        and len(expected) == 90 and len(cases["cases"]) == 90 and cases["passed"] == 90
        and not cases["missing"] and not cases["unexpected"] and not cases["duplicates"])
    result["external_acceptance"] = "Also requires authoritative H exit 0, not cancelled/timed_out, and exact output manifest."
    result["runner_finished"] = True
    save(OUT / "RESULT.json", result)
    files = []
    for path in sorted(OUT.iterdir()):
        if path.is_file():
            raw = regular_bytes(path)
            files.append({"path": path.name, "bytes": len(raw), "sha256": sha(raw)})
    save(OUT / "OUTPUT_MANIFEST.json", {"schema": "chain-history-gate-output-v1", "files": files})
    print(json.dumps({"qualification_pass": result["qualification_pass"], "functional_started": result["functional_started"],
          "child_exit_code": result.get("child_exit_code"), "test_counts": result["test_counts"],
          "stop_reason": result["stop_reason"], "errors": result["errors"], "output": str(OUT),
          "result_sha256": sha(regular_bytes(OUT / "RESULT.json"))}, sort_keys=True), flush=True)
    return 0 if result["qualification_pass"] else 1

if __name__ == "__main__":
    sys.exit(main())
