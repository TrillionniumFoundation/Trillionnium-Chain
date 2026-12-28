"""Explicit operator-owned process measurement, separate from funded evaluation.

This fresh entry runs the existing standalone Linux collector. It never imports
its subreaper into a caller, writes legacy COST/DELIVERY, or authorizes payment.
The operator's wall cap is independent of per-arm timeouts and CPU allowances.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time
import types

PROFILE = "trnm-development-owned-evaluation-profile-v2"
INTENT = "trnm-development-owned-evaluation-intent-v2"
RESULT = "trnm-development-owned-evaluation-result-v2"
RAW_PROFILE = "trnm-development-owned-evaluation-profile-v3"
RAW_INTENT = "trnm-development-owned-evaluation-intent-v3"
RAW_RESULT = "trnm-development-owned-evaluation-result-v3"
RAW_WAIT4 = "dev_owned_wait4_timeval.py"
RAW_WAIT4_SHA256 = "79996cac255461c3b51ccc07397b8cbf16259f250097a04f07c20e6f01d64998"
SCOPE = "local-operator-execution-only"
COLLECTOR = "w1_owned_process_collector_v1.py"
COLLECTOR_SHA256 = "781dcb4a9c9807652a278f74464e521fc85546ed4c6c9549ceab54bbe414ddaf"
PROFILE_FIELDS = set(("schema scope request_sha256 wall_limit_ns cleanup_grace_ms max_processes "
    "max_log_bytes command_sha256 cwd environment executable_sha256 supervisor_executable_sha256 "
    "collector_source_sha256 measurement_source_sha256 supervisor_environment supervisor_isolation_flags").split())
SUPERVISOR_ENV = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "PYTHONDONTWRITEBYTECODE": "1"}
SUPERVISOR_FLAGS = ["-I", "-S", "-B"]
ENV_KEYS = {"PATH", "LANG", "LC_ALL", "TMPDIR", "RAYON_NUM_THREADS", "RUST_LOG", "RISC0_HOME",
            "PYTHONDONTWRITEBYTECODE"}
FALSE_FLAGS = {key: False for key in ("execution_authenticated", "funded_contract_bound",
    "cpu_budget_enforced", "cost_completeness_verified", "payment_authorized",
    "final_use_authorized", "production_activation", "may_dispatch_again")}
CPU_SCOPE = "wait4 owned collector PID plus descendants it reaped; excludes caller preparation and GPU"
INTENT_FIELDS = set(("schema scope profile profile_sha256 command started_monotonic_ns "
    "deadline_monotonic_ns boot_id owner_identity").split()) | set(FALSE_FLAGS)
RESULT_FIELDS = set(("schema scope status profile_sha256 operator_intent_sha256 collector_returncode "
    "collector_pid collector_identity caller_completed_monotonic_ns error_type cpu_ns wall_ns cpu_scope "
    "collector_wait_domain_reaped collector_command_success collector_result_sha256 gpu_ns "
    "result_is_pre_handoff_snapshot").split()) | set(FALSE_FLAGS)
# Keep the Popen owner alive if the kernel does not deliver a terminal status
# within the original cleanup bound. Such an invocation remains UNKNOWN.
_UNREAPED = []


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return sha(canonical(value))


def hex_pin(value):
    return (type(value) is str and len(value) == 64 and value != "0" * 64
            and all(c in "0123456789abcdef" for c in value))


def integer(value, low, high):
    return type(value) is int and low <= value <= high


def decode(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate operator JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: require(False, "nonfinite operator JSON"))


def opened(path, limit, *, executable=False):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= limit,
                "bounded nonempty regular operator input required")
        raw = bytearray()
        while len(raw) <= limit:
            block = os.read(fd, min(65536, limit + 1 - len(raw)))
            if not block:
                break
            raw.extend(block)
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                and len(raw) == before.st_size, "operator input changed during read")
        if executable:
            require(raw[:4] == b"\x7fELF" and before.st_mode & 0o111, "operator executable must be ELF")
        os.lseek(fd, 0, os.SEEK_SET)
        return fd, bytes(raw)
    except BaseException:
        os.close(fd)
        raise


def read_bytes(path, limit=16 * 1024 * 1024):
    fd, raw = opened(path, limit)
    os.close(fd)
    return raw


def read_json(path):
    return decode(read_bytes(path))


def validate_profile(profile, expected, command, cwd, *, live=True):
    raw_epoch = type(profile) is dict and profile.get("schema") == RAW_PROFILE
    fields = PROFILE_FIELDS | {"caller_wait4_abi", "caller_wait4_source_sha256"} if raw_epoch else PROFILE_FIELDS
    require(type(profile) is dict and set(profile) == fields,
            "explicit complete operator profile required")
    require(hex_pin(expected) and digest(profile) == expected, "independently retained operator profile differs")
    require(profile["schema"] == (RAW_PROFILE if raw_epoch else PROFILE) and profile["scope"] == SCOPE,
            "operator profile namespace differs")
    if raw_epoch:
        require(profile["caller_wait4_source_sha256"] == RAW_WAIT4_SHA256, "raw wait4 source differs")
        module = raw_wait4_module()
        module.validate_abi(profile["caller_wait4_abi"])
        if live:
            require(module.runtime_abi() == profile["caller_wait4_abi"], "live raw wait4 ABI differs")
    require(type(profile["supervisor_environment"]) is dict and profile["supervisor_environment"] == SUPERVISOR_ENV
            and type(profile["supervisor_isolation_flags"]) is list
            and profile["supervisor_isolation_flags"] == SUPERVISOR_FLAGS, "isolated supervisor profile differs")
    for key in ("request_sha256", "command_sha256", "executable_sha256", "supervisor_executable_sha256",
                "collector_source_sha256", "measurement_source_sha256"):
        require(hex_pin(profile[key]), "invalid operator source or request pin")
    require(profile["collector_source_sha256"] == COLLECTOR_SHA256, "unreviewed process collector")
    for key, low, high in (("wall_limit_ns", 1, 86400_000_000_000), ("cleanup_grace_ms", 100, 30000),
                          ("max_processes", 4, 4096), ("max_log_bytes", 1024, 16 * 1024 * 1024)):
        require(integer(profile[key], low, high), "invalid explicit operator limit: " + key)
    require(type(command) is list and 1 <= len(command) <= 512
            and all(type(x) is str and "\x00" not in x for x in command)
            and sum(len(x) for x in command) <= 65536
            and Path(command[0]).is_absolute() and ".." not in Path(command[0]).parts
            and (not live or not Path(command[0]).is_symlink())
            and digest(command) == profile["command_sha256"], "operator command differs")
    cwd = Path(cwd)
    require(cwd.is_absolute() and ".." not in cwd.parts
            and (not live or (cwd.is_dir() and str(cwd) == str(cwd.resolve())))
            and profile["cwd"] == str(cwd), "operator working directory differs")
    env = profile["environment"]
    require(type(env) is dict and set(env) <= ENV_KEYS
            and all(type(v) is str and "\x00" not in v and len(v) <= 4096 for v in env.values()),
            "explicit bounded payload environment required")


def _collector(raw):
    require(sha(raw) == COLLECTOR_SHA256, "process collector source changed")
    module = types.ModuleType("_verified_owned_evaluation_collector")
    module.__file__ = str(Path(__file__).with_name(COLLECTOR))
    # Execute only the fixed reviewed repository source, never profile text.
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def raw_wait4_module(raw=None):
    if raw is None:
        raw = read_bytes(Path(__file__).with_name(RAW_WAIT4), 1024 * 1024)
    require(sha(raw) == RAW_WAIT4_SHA256, "raw wait4 reviewed source changed")
    module = types.ModuleType("_verified_owned_wait4_timeval")
    module.__file__ = str(Path(__file__).with_name(RAW_WAIT4))
    # Only this fixed reviewed helper is executable. Archived sources are data.
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def _wait(child, pidfd, deadline, grace_ns, *, cancelled=False, raw_waiter=None):
    cleanup_start = min(time.monotonic_ns(), deadline) if cancelled else deadline
    # The collector owns the original execution deadline. The caller watches
    # its remaining cleanup window instead of racing that same deadline with
    # another cancellation. Neither interval can qualify late command success.
    stop = cleanup_start if cancelled else deadline + grace_ns // 2
    kill = cleanup_start + grace_ns // 2 if cancelled else deadline + 3 * grace_ns // 4
    terminal_limit = cleanup_start + grace_ns
    sent = set()
    while True:
        pid, status, usage = (raw_waiter.poll(child.pid) if raw_waiter is not None
                              else os.wait4(child.pid, os.WNOHANG))
        if pid:
            require(pid == child.pid, "operator wait ownership changed")
            child.returncode = os.waitstatus_to_exitcode(status)
            return child.returncode, usage
        now = time.monotonic_ns()
        for when, signum in ((stop, signal.SIGTERM), (kill, signal.SIGKILL)):
            if pidfd is not None and now >= when and signum not in sent:
                sent.add(signum)
                try:
                    signal.pidfd_send_signal(pidfd, signum)
                except ProcessLookupError:
                    pass
        if now >= terminal_limit:
            _UNREAPED.append(child)
            return None, None
        time.sleep(min(.01, max(0, terminal_limit - now) / 1e9))


def unknown_readback():
    return dict(terminal_state="unknown", collector_wait_domain_reaped=False,
                command_success=False, deadline_qualified=False)


def _collector_binding(collector, directory, intent, code, completed):
    readback = collector.read_result(directory, code, observed_boot_id=intent["boot_id"],
                                     observed_completed_monotonic_ns=completed)
    if readback["terminal_state"] != "observed":
        return readback
    observed = collector.read_json(directory / "intent.json")
    profile = intent["profile"]
    env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "PYTHONDONTWRITEBYTECODE": "1"}
    env.update(profile["environment"])
    require(observed["command"] == intent["command"] and observed["cwd"] == profile["cwd"]
            and observed["environment"] == env
            and observed["executable_sha256"] == profile["executable_sha256"]
            and observed["original_deadline_monotonic_ns"] == intent["deadline_monotonic_ns"]
            and observed["original_boot_id"] == intent["boot_id"]
            and observed["max_log_bytes_per_stream"] == profile["max_log_bytes"]
            and observed["max_process_records"] == profile["max_processes"]
            and observed["cleanup_grace_seconds"] == profile["cleanup_grace_ms"] / 1000,
            "collector differs from frozen operator intent")
    require(collector.same_identity(observed["owner_identity"], intent["owner_identity"])
            and observed["collector_identity"]["parent"] == intent["owner_identity"]["pid"]
            and intent["started_monotonic_ns"] <= observed["started_monotonic_ns"]
            < intent["deadline_monotonic_ns"], "collector owner or original clock differs")
    return readback


def measure_owned(output, command, cwd, profile, expected_profile_sha256):
    """Measure one new invocation; never retry or write funded COST/DELIVERY.

    Only the surviving collector's owned/adopted wait domain is covered.
    SIGKILL/crash, lost ownership or unconfirmed cleanup remain UNKNOWN.
    CPU includes the collector and descendants it reaped, not full physical cost.
    """
    started = time.monotonic_ns()
    validate_profile(profile, expected_profile_sha256, command, cwd)
    require(sys.platform == "linux" and callable(getattr(os, "wait4", None))
            and callable(getattr(os, "pidfd_open", None))
            and callable(getattr(signal, "pidfd_send_signal", None)), "owned Linux process APIs required")
    output = Path(output)
    require(output.is_absolute() and str(output.parent) == str(output.parent.resolve()),
            "absolute unredirected operator output required")
    handles = []
    raw_epoch = profile["schema"] == RAW_PROFILE
    raw_module = raw_waiter = None
    try:
        sources = [
            (Path(__file__), "measurement_source_sha256", 1024 * 1024, False),
            (Path(__file__).with_name(COLLECTOR), "collector_source_sha256", 1024 * 1024, False),
            (Path(sys.executable).resolve(), "supervisor_executable_sha256", 512 * 1024 * 1024, True),
            (Path(command[0]), "executable_sha256", 512 * 1024 * 1024, True),
        ]
        if raw_epoch:
            sources.append((Path(__file__).with_name(RAW_WAIT4), "caller_wait4_source_sha256", 1024 * 1024, False))
        for path, key, limit, executable in sources:
            fd, raw = opened(path, limit, executable=executable)
            handles.append(fd)
            require(sha(raw) == profile[key], "operator source or executable pin differs: " + key)
            if key == "collector_source_sha256":
                collector = _collector(raw)
            elif key == "caller_wait4_source_sha256":
                raw_module = raw_wait4_module(raw)
                raw_waiter = raw_module.OwnedWait4(profile["caller_wait4_abi"])
        deadline = started + profile["wall_limit_ns"]
        boot = collector.boot_id()
        require(time.monotonic_ns() < deadline, "operator wall cap expired before launch")
        output.mkdir(parents=False, exist_ok=False)
        intent = dict(schema=RAW_INTENT if raw_epoch else INTENT, scope=SCOPE, profile=profile, profile_sha256=expected_profile_sha256,
                      command=command, started_monotonic_ns=started, deadline_monotonic_ns=deadline,
                      boot_id=boot, owner_identity=collector.process_identity(os.getpid(), boot), **FALSE_FLAGS)
        collector.write_new(output / "OPERATOR_INTENT.json", intent)
        args = [str(Path(sys.executable).resolve()), *profile["supervisor_isolation_flags"], f"/proc/self/fd/{handles[1]}",
                "--out", str(output / "collector"), "--deadline-monotonic-ns", str(deadline),
                "--deadline-boot-id", boot, "--cleanup-grace-seconds", str(profile["cleanup_grace_ms"] / 1000),
                "--executable-sha256", profile["executable_sha256"], "--cwd", str(cwd),
                "--max-log-bytes", str(profile["max_log_bytes"]), "--max-processes", str(profile["max_processes"])]
        for key, value in sorted(profile["environment"].items()):
            args += ["--env", key + "=" + value]
        args += ["--", *command]
        wait_options = {"raw_waiter": raw_waiter} if raw_epoch else {}
        code = usage = child = pidfd = identity = None
        error = None
        original = None
        with (output / "collector-launch.stdout").open("xb") as stdout, (output / "collector-launch.stderr").open("xb") as stderr:
            try:
                child = subprocess.Popen(args, cwd=cwd, stdout=stdout, stderr=stderr,
                    executable=f"/proc/self/fd/{handles[2]}", pass_fds=(handles[1], handles[2]),
                    start_new_session=True, env=profile["supervisor_environment"])
                identity = collector.process_identity(child.pid, boot)
                require(identity["parent"] == os.getpid(), "collector is not this caller's child")
                pidfd = collector.stable_pidfd(identity, boot)
                code, usage = _wait(child, pidfd, deadline, profile["cleanup_grace_ms"] * 1_000_000,
                                    **wait_options)
            except BaseException as failure:
                error, original = type(failure).__name__, failure
                if child is not None and child.returncode is None and not isinstance(failure, ChildProcessError):
                    try:
                        # A missing birth identity forbids signalling a guessed
                        # PID, but does not abandon our already owned wait4 PID.
                        # Its collector retains the original deadline/cleanup.
                        code, usage = _wait(child, pidfd, deadline, profile["cleanup_grace_ms"] * 1_000_000,
                                            cancelled=pidfd is not None, **wait_options)
                    except BaseException as cleanup:
                        _UNREAPED.append(child)
                        failure.add_note("owned collector cleanup remains unknown: " + type(cleanup).__name__)
            finally:
                if pidfd is not None:
                    os.close(pidfd)
        completed = time.monotonic_ns()
        readback = unknown_readback()
        try:
            if code is not None and identity is not None:
                readback = _collector_binding(collector, output / "collector", intent, code, completed)
                if readback["terminal_state"] == "observed":
                    require(identity is not None and collector.same_identity(
                        identity, readback["result"]["collector_identity"]), "collector birth identity differs")
        except (OSError, ValueError, TypeError, KeyError) as failure:
            error = error or type(failure).__name__
            readback = unknown_readback()
        status = ("COMPLETED" if readback["command_success"] and error is None else
                  "FAILED" if readback["collector_wait_domain_reaped"] and error is None else "UNKNOWN")
        result = dict(schema=RAW_RESULT if raw_epoch else RESULT, scope=SCOPE, status=status, profile_sha256=expected_profile_sha256,
            operator_intent_sha256=sha(read_bytes(output / "OPERATOR_INTENT.json")),
            collector_returncode=code, collector_pid=None if child is None else child.pid,
            collector_identity=identity,
            caller_completed_monotonic_ns=completed, error_type=error,
            cpu_ns=None if usage is None else (raw_module.cpu_ns(usage) if raw_epoch
                                                else round((usage.ru_utime + usage.ru_stime) * 1e9)),
            wall_ns=completed - started, cpu_scope=CPU_SCOPE,
            collector_wait_domain_reaped=readback["collector_wait_domain_reaped"],
            collector_command_success=readback["command_success"],
            collector_result_sha256=(sha(read_bytes(output / "collector/result.json"))
                                     if (output / "collector/result.json").is_file() else None),
            gpu_ns=None, result_is_pre_handoff_snapshot=True, **FALSE_FLAGS)
        if raw_epoch:
            result["caller_wait4"] = usage
        collector.write_new(output / "MEASUREMENT_RESULT.json", result)
        if time.monotonic_ns() >= deadline:
            collector.write_new(output / "LATE_HANDOFF.json", {"schema": result["schema"] + "/late-handoff",
                "deadline_monotonic_ns": deadline, "observed_monotonic_ns": time.monotonic_ns()})
        if original is not None:
            raise original
        checked = verify_owned_readback(output, expected_profile_sha256, observed_returncode=code,
            observed_boot_id=boot, observed_completed_monotonic_ns=time.monotonic_ns())
        # Reading bounded evidence is still operator work. Its completion must
        # not inherit the earlier pre-read timestamp as a successful handoff.
        if time.monotonic_ns() >= deadline:
            if not os.path.lexists(output / "LATE_HANDOFF.json"):
                collector.write_new(output / "LATE_HANDOFF.json", {"schema": result["schema"] + "/late-handoff",
                    "deadline_monotonic_ns": deadline, "observed_monotonic_ns": time.monotonic_ns()})
            checked["command_success"] = checked["caller_handoff_within_wall_cap"] = False
        return checked
    finally:
        for fd in handles:
            os.close(fd)


def verify_owned_readback(output, expected_profile_sha256, *, observed_returncode=None,
                          observed_boot_id=None, observed_completed_monotonic_ns=None):
    """Recompute retained statements; supplied caller observations are not attestations."""
    output = Path(output)
    intent_raw = read_bytes(output / "OPERATOR_INTENT.json")
    intent, result = decode(intent_raw), read_json(output / "MEASUREMENT_RESULT.json")
    raw_epoch = type(intent) is dict and intent.get("schema") == RAW_INTENT
    result_fields = RESULT_FIELDS | {"caller_wait4"} if raw_epoch else RESULT_FIELDS
    require(type(intent) is dict and set(intent) == INTENT_FIELDS
            and type(result) is dict and set(result) == result_fields, "operator record fields differ")
    require(intent.get("schema") == (RAW_INTENT if raw_epoch else INTENT)
            and result.get("schema") == (RAW_RESULT if raw_epoch else RESULT)
            and intent.get("scope") == result.get("scope") == SCOPE, "operator readback namespace differs")
    profile = intent["profile"]
    require(type(profile) is dict and profile.get("schema") == (RAW_PROFILE if raw_epoch else PROFILE),
            "operator profile epoch differs")
    validate_profile(profile, expected_profile_sha256, intent["command"], profile["cwd"], live=False)
    require(intent["profile_sha256"] == result["profile_sha256"] == expected_profile_sha256
            and result["operator_intent_sha256"] == sha(intent_raw), "operator readback pin differs")
    for key in FALSE_FLAGS:
        require(intent.get(key) is False and result.get(key) is False, "operator authority cannot be promoted")
    start, deadline, completed = (intent["started_monotonic_ns"], intent["deadline_monotonic_ns"],
                                  result["caller_completed_monotonic_ns"])
    require(integer(start, 1, 2**63 - 1) and type(deadline) is int and deadline == start + profile["wall_limit_ns"]
            and type(completed) is int and completed >= start and type(result["wall_ns"]) is int
            and result["wall_ns"] == completed - start, "operator original clock differs")
    require(result["collector_returncode"] is None or integer(result["collector_returncode"], -64, 255),
            "operator terminal code differs")
    require(result["cpu_ns"] is None or integer(result["cpu_ns"], 0, 2**64 - 1), "operator CPU statement differs")
    require((result["collector_returncode"] is None) is (result["cpu_ns"] is None)
            and (result["collector_pid"] is None or integer(result["collector_pid"], 1, 2**31 - 1))
            and (result["collector_returncode"] is None or result["collector_pid"] is not None)
            and (result["error_type"] is None or type(result["error_type"]) is str)
            and result["cpu_scope"] == CPU_SCOPE, "operator terminal or measurement scope differs")
    if raw_epoch:
        observation = result["caller_wait4"]
        require((observation is None) is (result["cpu_ns"] is None), "raw wait4 availability differs")
        if observation is not None:
            module = raw_wait4_module()
            require(module.cpu_ns(observation) == result["cpu_ns"]
                    and observation["abi"] == profile["caller_wait4_abi"]
                    and observation["requested_pid"] == observation["returned_pid"] == result["collector_pid"]
                    and os.waitstatus_to_exitcode(observation["status"]) == result["collector_returncode"]
                    and start <= observation["observed_monotonic_ns"] <= completed,
                    "raw wait4 CPU, ownership or original clock differs")
    require(result.get("gpu_ns") is None and result.get("result_is_pre_handoff_snapshot") is True,
            "operator cost/handoff scope differs")
    collector = _collector(read_bytes(Path(__file__).with_name(COLLECTOR), 1024 * 1024))
    collector.valid_identity(intent["owner_identity"], intent["boot_id"])
    raw_result = output / "collector/result.json"
    require(result["collector_result_sha256"] == (sha(read_bytes(raw_result)) if raw_result.is_file() else None),
            "collector result pin differs")
    identity = result["collector_identity"]
    if identity is not None:
        collector.valid_identity(identity, intent["boot_id"])
        require(identity["pid"] == result["collector_pid"] and identity["parent"] == intent["owner_identity"]["pid"],
                "actual collector identity differs")
    else:
        require(result["error_type"] is not None or result["collector_returncode"] is None,
                "missing collector identity cannot qualify a terminal record")
    readback = (_collector_binding(collector, output / "collector", intent, result["collector_returncode"], completed)
                if identity is not None else unknown_readback())
    if readback["terminal_state"] == "observed":
        collector.valid_identity(result["collector_identity"], intent["boot_id"])
        require(readback["result"]["collector_identity"]["pid"] == result["collector_pid"]
                and collector.same_identity(result["collector_identity"], readback["result"]["collector_identity"]),
                "actual collector identity differs")
    for key, expected in (("collector_wait_domain_reaped", readback["collector_wait_domain_reaped"]),
                          ("collector_command_success", readback["command_success"])):
        require(type(result[key]) is bool and result[key] is expected, "collector derived state differs")
    status = ("COMPLETED" if readback["command_success"] and result["error_type"] is None else
              "FAILED" if readback["collector_wait_domain_reaped"] and result["error_type"] is None else "UNKNOWN")
    require(result["status"] == status, "operator status differs from collector")
    supplied = observed_boot_id is not None or observed_completed_monotonic_ns is not None or observed_returncode is not None
    handoff = False
    if supplied:
        require(type(observed_boot_id) is str and type(observed_completed_monotonic_ns) is int
                and (observed_returncode is None or type(observed_returncode) is int), "strict caller observation required")
        handoff = (observed_boot_id == intent["boot_id"] and completed <= observed_completed_monotonic_ns < deadline
                   and observed_returncode == result["collector_returncode"]
                   and not os.path.lexists(output / "LATE_HANDOFF.json"))
    return dict(schema=result["schema"] + "/readback", status=status, scope=SCOPE,
                collector_wait_domain_reaped=readback["collector_wait_domain_reaped"],
                command_success=status == "COMPLETED" and handoff, caller_handoff_within_wall_cap=handoff,
                cpu_ns=result["cpu_ns"], wall_ns=result["wall_ns"], gpu_ns=None, **FALSE_FLAGS)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--profile-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cwd", type=Path, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    result = measure_owned(args.out, command, args.cwd, read_json(args.profile), args.profile_sha256)
    print(json.dumps({key: result[key] for key in ("schema", "status", "command_success", "payment_authorized",
                                                  "final_use_authorized", "production_activation")}, sort_keys=True))
    return 0 if result["command_success"] else 125


if __name__ == "__main__":
    raise SystemExit(main())
