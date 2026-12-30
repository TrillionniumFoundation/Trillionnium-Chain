"""Run the unchanged public test ELFs in the real, temporary fixed Host.

Cargo and rustc stay outside the constrained slice. Seven existing public
targets require this Host; other Cargo test ELFs execute normally. No CI marker
creates a Host, and no test selector, assertion, quota or native check changes.
The controller refuses every preexisting parent and removes only its own empty
runtime unit. Root executes fixed setup operations; test code runs as its caller.
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = Path(__file__).resolve()
UNIT = "trnmponpublic.slice"
UNIT_PATH = Path("/run/systemd/system") / UNIT
PARENT = Path("/sys/fs/cgroup") / UNIT
LOCK = Path("/run/trnmponpublic-ci-owner.lock")
UNIT_SHA = "74eb36a63559bf8603c15ddd3753a1db143684a2cefd84cce5aff10a76bbd622"
HOST_TARGETS = frozenset(("architecture_delivery_compare", "public_intake_v2", "public_cli",
                          "public_pool_cli", "mining_service_budget", "evaluation_sync_observation",
                          "native_node"))
SOURCE_NAMES = (
    "config/systemd/trnmponpublic.slice",
    "hia/platform/mempool_durable_node_v1/test_runner.py",
    "scripts/ci/public_host_ci_observation.py",
    "trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs",
    "trillionnium/crates/trnm-pon-node/tests/support/current_elf_host.rs",
)
ENV_NAMES = frozenset(("PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "TMPDIR",
                       "RUST_BACKTRACE", "CARGO_MANIFEST_DIR", "CARGO_MANIFEST_PATH",
                       "GITHUB_ACTIONS", "CI", "RUNNER_OS", "RUNNER_ARCH",
                       "LOCAL_POOL_V2_EVIDENCE_DIR", "TRNM_ARCHITECTURE_COMPARE_DIR",
                       "EVALUATION_SYNC_OBSERVATION_EVIDENCE_DIR"))


def need(ok, message):
    if not ok:
        raise ValueError("durable test Host: " + message)


def state(info):
    return tuple(getattr(info, key) for key in ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid",
                                               "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def identity(path, limit=512 << 20, *, links=1):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical file required")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == links and before.st_size <= limit,
         "bounded regular file with exact link count required")
    digest = hashlib.sha256()
    count = 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        need(state(os.fstat(stream.fileno())) == state(before), "file changed before read")
        while chunk := stream.read(1 << 20):
            count += len(chunk)
            need(count <= limit, "file grew beyond its bound")
            digest.update(chunk)
        need(count == before.st_size, "file extent differs from its complete read")
        need(state(os.fstat(stream.fileno())) == state(before), "file changed during read")
    need(state(path.lstat()) == state(before), "file path changed during read")
    return {"path": str(path), "bytes": before.st_size, "sha256": digest.hexdigest(),
            "device": before.st_dev, "inode": before.st_ino, "mode": stat.S_IMODE(before.st_mode),
            "uid": before.st_uid, "gid": before.st_gid, "links": before.st_nlink}


def cargo_identity(path, target):
    """Bind genuine Cargo ELF aliases without relaxing source-file admission."""
    path, target = Path(path).absolute(), Path(target).absolute()
    need(path.resolve(strict=True) == path and target.resolve(strict=True) == target
         and path.is_relative_to(target), "canonical Cargo artifact required")
    info = path.lstat()
    need(info.st_nlink in (1, 2), "unreviewed Cargo artifact aliases")
    peers = []
    if info.st_nlink == 2:
        parts = path.relative_to(target).parts
        need(parts[0] in ("debug", "release"), "Cargo artifact profile differs")
        if len(parts) == 2 and parts[1] == "trnm-pon-node":
            candidates = (path.parent / "deps").glob("trnm_pon_node-*")
            pattern = r"trnm_pon_node-[0-9a-f]{16}"
        elif len(parts) == 3 and parts[1] == "deps" and re.fullmatch(r"trnm_pon_node-[0-9a-f]{16}", parts[2]):
            candidates, pattern = [path.parent.parent / "trnm-pon-node"], r"trnm-pon-node"
        elif len(parts) == 4 and parts[1] == "build" and re.fullmatch(r"trnm-mempool-[0-9a-f]{16}", parts[2]):
            need(re.fullmatch(r"(?:build-script-build|build_script_build-[0-9a-f]{16})", parts[3]),
                 "unknown Cargo build-script artifact name")
            if parts[3] == "build-script-build":
                candidates = path.parent.glob("build_script_build-*")
                pattern = r"build_script_build-[0-9a-f]{16}"
            else:
                candidates, pattern = [path.parent / "build-script-build"], r"build-script-build"
        else:
            raise ValueError("durable test Host: unknown Cargo artifact hardlink shape")
        for peer in candidates:
            if peer == path or not re.fullmatch(pattern, peer.name) or peer.is_symlink():
                continue
            other = peer.lstat()
            if (other.st_dev, other.st_ino) == (info.st_dev, info.st_ino):
                need(peer.resolve(strict=True) == peer and state(other) == state(info), "Cargo alias differs")
                peers.append(peer)
        need(len(peers) == 1, "both exact Cargo hardlink names must be observed")
    result = identity(path, limit=2 << 30, links=info.st_nlink)
    for peer in peers:
        need(state(peer.lstat()) == state(path.lstat()), "Cargo alias changed during read")
    return result | {"cargo_hardlink_peer": str(peers[0]) if peers else None}


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with Path(path).open("wb") as stream:
        stream.write(raw)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def observer():
    spec = importlib.util.spec_from_file_location("durable_host_observation", ROOT / SOURCE_NAMES[2])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    need(module.UNIT_SHA256 == UNIT_SHA and module.PARENT == PARENT, "reviewed observer differs")
    return module


def process(pid):
    base = Path("/proc") / str(pid)
    info = base.stat()
    fields = (base / "stat").read_text().rsplit(") ", 1)[1].split()
    return {"pid": pid, "start_ticks": int(fields[19]), "uid": info.st_uid, "gid": info.st_gid}


def check_owner(expected):
    need(process(expected["pid"]) == expected, "owning controller ended or changed")


def properties():
    keys = ("ActiveState", "SubState", "FragmentPath", "SourcePath", "DropInPaths", "ControlGroup",
            "Transient", "Job")
    done = subprocess.run(["systemctl", "show", UNIT, "--no-pager", "--property=" + ",".join(keys)],
                          capture_output=True, check=True, timeout=30)
    rows = dict(line.split("=", 1) for line in done.stdout.decode().splitlines())
    need(set(rows) == set(keys), "systemd property roster differs")
    return rows


def absent_parent():
    for directory in ("/run/systemd/system", "/etc/systemd/system", "/usr/lib/systemd/system",
                      "/lib/systemd/system", "/usr/local/lib/systemd/system"):
        for suffix in ("", ".d"):
            path = Path(directory) / (UNIT + suffix)
            need(not path.exists() and not path.is_symlink(), "preexisting parent configuration")
    need(not PARENT.exists() and not PARENT.is_symlink(), "preexisting kernel parent")
    rows = properties()
    need(rows["ActiveState"] == "inactive" and rows["SubState"] == "dead"
         and rows["Transient"] == "no" and rows["Job"] in ("", "0")
         and all(rows[key] == "" for key in ("FragmentPath", "SourcePath", "DropInPaths", "ControlGroup")),
         "preexisting systemd parent owner")
    return rows


def empty_parent():
    return ((PARENT / "pids.current").read_text().strip() == "0"
            and "populated 0" in (PARENT / "cgroup.events").read_text().splitlines()
            and not any(path.is_dir() for path in PARENT.iterdir()))


LOCK_CREATE = """import os
p='/run/trnmponpublic-ci-owner.lock'
try: fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o444)
except FileExistsError: pass
else:
 try: os.fchmod(fd,0o444)
 finally: os.close(fd)
"""
UNIT_CREATE = """import hashlib,os,pathlib,sys
b=pathlib.Path(sys.argv[1]).read_bytes()
assert len(b)==325 and hashlib.sha256(b).hexdigest()=='74eb36a63559bf8603c15ddd3753a1db143684a2cefd84cce5aff10a76bbd622'
p='/run/systemd/system/trnmponpublic.slice'
fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o644)
try:
 os.fchmod(fd,0o644)
 with os.fdopen(fd,'wb',closefd=False) as f: f.write(b);f.flush();os.fsync(fd)
finally: os.close(fd)
"""
UNIT_REMOVE = """import hashlib,os,pathlib,stat,sys
p=pathlib.Path('/run/systemd/system/trnmponpublic.slice');s=p.lstat()
assert stat.S_ISREG(s.st_mode) and s.st_uid==s.st_gid==0 and s.st_nlink==1
assert s.st_dev==int(sys.argv[1]) and s.st_ino==int(sys.argv[2]) and stat.S_IMODE(s.st_mode)==0o644
assert hashlib.sha256(p.read_bytes()).hexdigest()=='74eb36a63559bf8603c15ddd3753a1db143684a2cefd84cce5aff10a76bbd622'
p.unlink()
"""


@contextlib.contextmanager
def host(root, output, target):
    root, output, target = map(lambda path: Path(path).absolute(), (root, output, target))
    need(root == ROOT and root.resolve() == root and os.getuid() != 0, "actual nonroot source controller required")
    need(output.resolve() == output and not output.exists() and not output.is_relative_to(ROOT),
         "fresh canonical external Host output required")
    need(target.resolve() == target and (not target.exists() or target.is_dir()) and not target.is_relative_to(ROOT),
         "actual external Cargo target directory required")
    need(not any(char.isspace() for char in str(SCRIPT) + sys.executable), "Cargo runner path whitespace")
    output.mkdir(parents=True)
    target.mkdir(parents=True, exist_ok=True)
    (output / "runs").mkdir()
    observation = observer()
    report = {"schema": "trnm.durable-node-test-host.v1", "status": "RUNNING", "commands": [],
              "root": str(root), "target": str(target), "sources": {name: identity(root / name) for name in SOURCE_NAMES},
              "controller": process(os.getpid()), "ci_markers_fabricated": False,
              "native_tests_skipped": False, "production_activation": False}
    lock_fd = None
    created = None
    provisioned = None
    error = None

    def command(argv):
        try:
            done = subprocess.run(argv, capture_output=True, timeout=45)
            code, stdout, stderr = done.returncode, done.stdout, done.stderr
        except subprocess.TimeoutExpired as failure:
            code, stdout, stderr = None, failure.stdout or b"", failure.stderr or b""
        prefix = "setup-" + str(len(report["commands"]))
        for label, raw in (("stdout", stdout), ("stderr", stderr)):
            (output / (prefix + "." + label + ".raw")).write_bytes(raw)
        report["commands"].append({"argv": argv, "returncode": code, "streams": prefix})
        write(output / "report.json", report)
        need(code == 0, "setup/cleanup command refused: " + prefix)

    try:
        command(["sudo", "-n", "/usr/bin/python3", "-I", "-S", "-c", LOCK_CREATE])
        lock_fd = os.open(LOCK, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
        lock_info = os.fstat(lock_fd)
        need(stat.S_ISREG(lock_info.st_mode) and lock_info.st_uid == lock_info.st_gid == 0
             and lock_info.st_nlink == 1 and lock_info.st_size == 0
             and stat.S_IMODE(lock_info.st_mode) == 0o444, "root-owned exclusive parent lock required")
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        need(state(LOCK.lstat()) == state(lock_info), "parent lock changed")
        report["original_systemd"] = absent_parent()
        report["before"] = observation.capture("local-durable-before-provision", "")
        need(report["sources"][SOURCE_NAMES[0]]["sha256"] == UNIT_SHA, "reviewed unit changed")
        command(["sudo", "-n", "/usr/bin/python3", "-I", "-S", "-c", UNIT_CREATE, str(root / SOURCE_NAMES[0])])
        created = identity(UNIT_PATH)
        need(created["uid"] == created["gid"] == 0 and created["mode"] == 0o644, "root unit ownership differs")
        report["created_unit"] = created
        command(["sudo", "-n", "systemctl", "daemon-reload"])
        command(["sudo", "-n", "systemctl", "start", UNIT])
        provisioned = observation.capture("local-durable-after-provision", "")
        need(not observation.validate(provisioned, inside=False, uid=os.getuid(), gid=os.getgid(), cwd=str(Path.cwd())),
             "actual reviewed fixed parent failed observation")
        need(empty_parent(), "parent has active children")
        report["provisioned"] = provisioned
        session = {"root": str(root), "output": str(output), "target": str(target), "controller": report["controller"],
                   "sources": report["sources"], "unit": created, "parent": provisioned}
        session_identity = write(output / "session.json", session)
        report["session"] = session_identity
        write(output / "report.json", report)
        python = Path(sys.executable).resolve(strict=True)
        yield {"CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUNNER": f"{python} {SCRIPT} --run",
               "TRNM_DURABLE_TEST_HOST_SESSION": str(output / "session.json"),
               "TRNM_DURABLE_TEST_HOST_SESSION_SHA256": session_identity["sha256"],
               "TRNM_DURABLE_TEST_TIMEOUT_SECONDS": "2400",
               "RUST_TEST_THREADS": "1"}
    except BaseException as failure:
        error = {"type": type(failure).__name__, "message": str(failure)}
        report["error"] = error
        raise
    finally:
        try:
            if created is not None:
                need(identity(UNIT_PATH) == created, "refuse cleanup of a replaced unit")
                if PARENT.exists():
                    deadline = time.monotonic() + 25
                    while not empty_parent() and time.monotonic() < deadline:
                        time.sleep(0.1)
                    before_cleanup = observation.capture("local-durable-before-cleanup", "")
                    report["before_cleanup"] = before_cleanup
                    need(empty_parent(),
                         "refuse cleanup of an occupied parent")
                    if provisioned is not None:
                        need(all(before_cleanup[key] == provisioned[key]
                                 for key in ("parent", "boot_id", "limits", "installed_unit_sha256")),
                             "refuse cleanup of changed parent identity or limits")
                    command(["sudo", "-n", "systemctl", "stop", UNIT])
                command(["sudo", "-n", "/usr/bin/python3", "-I", "-S", "-c", UNIT_REMOVE,
                         str(created["device"]), str(created["inode"])])
                command(["sudo", "-n", "systemctl", "daemon-reload"])
                report["after_systemd"] = absent_parent()
                report["after"] = observation.capture("local-durable-after-cleanup", "")
                report["owned_parent_removed"] = True
            need({name: identity(root / name) for name in SOURCE_NAMES} == report["sources"],
                 "Host source interval changed")
            report["runs"] = {path.parent.name: identity(path) for path in sorted((output / "runs").glob("*/result.json"))}
            report["status"] = "PASS_TEMPORARY_REAL_TEST_HOST" if error is None else "FAILED"
        except BaseException as cleanup_error:
            report["status"] = "FAILED"
            report["cleanup_error"] = {"type": type(cleanup_error).__name__, "message": str(cleanup_error)}
            raise
        finally:
            if lock_fd is not None:
                os.close(lock_fd)
            write(output / "report.json", report)


def session():
    path = Path(os.environ["TRNM_DURABLE_TEST_HOST_SESSION"])
    record = identity(path, 1 << 20)
    need(record["sha256"] == os.environ["TRNM_DURABLE_TEST_HOST_SESSION_SHA256"], "session bytes differ")
    value = json.loads(path.read_bytes())
    need(value["root"] == str(ROOT) and path == Path(value["output"]) / "session.json", "session source/output differs")
    check_owner(value["controller"])
    need({name: identity(ROOT / name) for name in SOURCE_NAMES} == value["sources"], "runner source changed")
    need(identity(UNIT_PATH) == value["unit"], "owned runtime unit changed")
    return value


def inside(request_path, request_sha256):
    need(identity(request_path, 1 << 20)["sha256"] == request_sha256, "service request bytes differ")
    request = json.loads(Path(request_path).read_bytes())
    value = session()
    need(request["controller"] == value["controller"], "service controller differs")
    need(Path.cwd() == Path(request["cwd"]) and (os.getuid(), os.getgid()) == (request["uid"], request["gid"]),
         "original test cwd/user differs")
    need(cargo_identity(request["argv"][0], value["target"]) == request["elf"], "test ELF changed before service")
    if request["cli_elf"] is not None:
        need(cargo_identity(request["cli_elf"]["path"], value["target"]) == request["cli_elf"], "CLI ELF changed before service")
    observation = observer()
    before = observation.capture("local-durable-inside-before", request["service"])
    need(not observation.validate(before, inside=True, uid=request["uid"], gid=request["gid"], cwd=request["cwd"]),
         "actual service Host verification failed")
    need(all(before[key] == value["parent"][key] for key in ("parent", "boot_id", "limits", "installed_unit_sha256")),
         "actual service parent differs from provision")
    status = Path("/proc/thread-self/status").read_text()
    need("CapAmb:\t0000000000000000\n" in status and os.getpriority(os.PRIO_PROCESS, 0) == 10,
         "actual service ambient capabilities or priority differ")
    folder = Path(request_path).parent
    write(folder / "inside-before.json", before)
    environment = dict(request["environment"], RUST_TEST_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    owners = {owner["pid"]: owner for owner in (value["controller"], request["cargo_owner"], request["runner_owner"])}
    pidfds = [os.pidfd_open(pid, 0) for pid in owners]
    child = None
    try:
        for owner in owners.values():
            check_owner(owner)
        child = subprocess.Popen(request["argv"], cwd=request["cwd"], env=environment)
        deadline = time.monotonic() + request["timeout_seconds"]
        while child.poll() is None:
            need(time.monotonic() < deadline, "original test ELF runtime exceeded")
            need(not select.select(pidfds, [], [], 0.1)[0], "owning Cargo/runner/controller ended during service")
        code = child.returncode
        after = observation.capture("local-durable-inside-after", request["service"])
        write(folder / "inside-after.json", after)
        need(not observation.validate(after, inside=True, uid=request["uid"], gid=request["gid"], cwd=request["cwd"], reference=before),
             "actual Host changed while original tests executed")
        need(cargo_identity(request["argv"][0], value["target"]) == request["elf"], "test ELF changed during service")
        if request["cli_elf"] is not None:
            need(cargo_identity(request["cli_elf"]["path"], value["target"]) == request["cli_elf"], "CLI ELF changed during service")
        return code
    finally:
        if child is not None and child.poll() is None:
            child.kill()
            child.wait()
        for pidfd in pidfds:
            os.close(pidfd)


def check_package_cwd(cwd):
    need(cwd.is_dir() and cwd.resolve(strict=True) == cwd
         and cwd in (ROOT, ROOT / "trillionnium",
                     ROOT / "trillionnium/crates/trnm-mempool",
                     ROOT / "trillionnium/crates/trnm-pon-node",
                     ROOT / "trillionnium/crates/trnm-sqlite-io-boundary"),
         "original package test cwd required")


def run(arguments):
    need(arguments, "Cargo test ELF argument required")
    value = session()
    timeout_text = os.environ.get("TRNM_DURABLE_TEST_TIMEOUT_SECONDS", "2400")
    need(timeout_text.isdecimal() and str(int(timeout_text)) == timeout_text
         and 1 <= int(timeout_text) <= 14400, "explicit bounded qualification timeout required")
    executable = Path(arguments[0]).absolute()
    target = Path(value["target"])
    need(executable.resolve(strict=True) == executable and executable.is_relative_to(target), "test ELF outside Cargo target")
    relative = executable.relative_to(target).parts
    need(len(relative) == 3 and relative[0] in ("debug", "release") and relative[1] in ("deps", "examples"),
         "original Cargo test artifact path required")
    matched = re.fullmatch(r"([A-Za-z0-9_]+)-[0-9a-f]{16}", relative[2])
    need(matched is not None and os.access(executable, os.X_OK), "original Cargo test ELF name required")
    elf = cargo_identity(executable, target)
    with executable.open("rb") as stream:
        header = stream.read(20)
        need(len(header) == 20 and header[:7] == b"\x7fELF\x02\x01\x01"
             and int.from_bytes(header[18:20], "little") == 62, "native x86_64 ELF required")
    cwd = Path.cwd().resolve(strict=True)
    check_package_cwd(cwd)
    folder = Path(value["output"]) / "runs" / (relative[2] + "-" + uuid.uuid4().hex)
    folder.mkdir()
    service = "trnm-durable-test-" + uuid.uuid4().hex + ".service"
    cli = target / relative[0] / "trnm-pon-node"
    request = {"controller": value["controller"], "argv": [str(executable), *arguments[1:]], "elf": elf,
               "cli_elf": cargo_identity(cli, target) if cli.exists() else None,
               "cargo_owner": process(os.getppid()), "runner_owner": process(os.getpid()),
               "timeout_seconds": int(timeout_text),
               "cwd": str(cwd), "uid": os.getuid(), "gid": os.getgid(), "service": service,
               "mode": "fixed-parent" if matched[1] in HOST_TARGETS else "original-direct",
               "environment": {key: val for key, val in os.environ.items() if key in ENV_NAMES}}
    request["environment"]["RUST_TEST_THREADS"] = "1"
    need(request["cargo_owner"]["uid"] == request["runner_owner"]["uid"] == value["controller"]["uid"],
         "original nonroot Cargo owner required")
    request_identity = write(folder / "request.json", request)
    if request["mode"] == "original-direct":
        command = request["argv"]
        environment = dict(os.environ, RUST_TEST_THREADS="1")
    else:
        command = ["sudo", "-n", "systemd-run", "--unit=" + service, "--wait", "--pipe", "--collect",
                   "--service-type=exec", "--expand-environment=no", "--slice=" + UNIT,
                   "--uid=" + str(os.getuid()), "--gid=" + str(os.getgid()), "--working-directory=" + str(cwd),
                   "--description=Trillionnium durable test " + request_identity["sha256"],
                   "--property=KillMode=control-group", "--property=TimeoutStopSec=20s",
                   "--property=RuntimeMaxSec=" + str(request["timeout_seconds"] + 5) + "s",
                   "--property=Nice=10", "--property=Delegate=no", "--property=NoNewPrivileges=yes",
                   "--property=CapabilityBoundingSet=", "--property=AmbientCapabilities=",
                   "--setenv=TRNM_DURABLE_TEST_HOST_SESSION=" + os.environ["TRNM_DURABLE_TEST_HOST_SESSION"],
                   "--setenv=TRNM_DURABLE_TEST_HOST_SESSION_SHA256=" + os.environ["TRNM_DURABLE_TEST_HOST_SESSION_SHA256"],
                   "--setenv=PYTHONDONTWRITEBYTECODE=1", str(Path(sys.executable).resolve()), str(SCRIPT),
                   "--inside", str(folder / "request.json"), request_identity["sha256"]]
        environment = None
    record = {"argv": command, "original": request, "status": "RUNNING"}
    write(folder / "result.json", record)
    lock = os.open(Path(value["output"]) / "runner.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        done = subprocess.run(command, cwd=cwd, env=environment, capture_output=True,
                              timeout=request["timeout_seconds"] + 30)
        for label, raw in (("stdout", done.stdout), ("stderr", done.stderr)):
            path = folder / (label + ".raw")
            path.write_bytes(raw)
            record[label] = identity(path)
            getattr(sys, label).buffer.write(raw)
            getattr(sys, label).buffer.flush()
        record.update(status="PASS" if done.returncode == 0 else "FAILED", returncode=done.returncode)
        need(cargo_identity(executable, target) == elf, "test ELF changed during Cargo execution")
        check_owner(value["controller"])
        return done.returncode
    except BaseException as error:
        record.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        if isinstance(error, subprocess.TimeoutExpired):
            for label in ("stdout", "stderr"):
                raw = getattr(error, label) or b""
                path = folder / (label + ".raw")
                path.write_bytes(raw)
                record[label] = identity(path)
                getattr(sys, label).buffer.write(raw)
                getattr(sys, label).buffer.flush()
        if request["mode"] == "fixed-parent":
            described = subprocess.run(["systemctl", "show", service, "--no-pager",
                                        "--property=Description,Slice,User,Group,ControlGroup"],
                                       capture_output=True, timeout=30)
            fields = dict(line.split("=", 1) for line in described.stdout.decode().splitlines() if "=" in line)
            expected = {"Description": "Trillionnium durable test " + request_identity["sha256"],
                        "Slice": UNIT, "User": str(request["uid"]), "Group": str(request["gid"]),
                        "ControlGroup": "/" + UNIT + "/" + service}
            if described.returncode == 0 and fields == expected:
                stopped = subprocess.run(["sudo", "-n", "systemctl", "stop", service], capture_output=True, timeout=30)
                record["owned_service_stop"] = {"returncode": stopped.returncode,
                                                  "stderr": stopped.stderr.decode(errors="replace")}
            else:
                record["owned_service_stop"] = {"attempted": False, "observed": fields,
                                                  "reason": "service already collected or exact ownership differs"}
        raise
    finally:
        os.close(lock)
        write(folder / "result.json", record)


if __name__ == "__main__":
    need(len(sys.argv) >= 3 and sys.argv[1] in ("--inside", "--run"), "explicit test-runner mode required")
    if sys.argv[1] == "--inside":
        need(len(sys.argv) == 4, "sealed service request required")
        sys.exit(inside(sys.argv[2], sys.argv[3]))
    sys.exit(run(sys.argv[2:]))
