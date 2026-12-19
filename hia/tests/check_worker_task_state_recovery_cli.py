"""Partially write a real Worker snapshot, then restart without skipping its ID.

Only temporary local state is used. The fault is a per-child Linux file-size
limit, not a replacement writer, intercepted syscall, or production hook.
"""
from contextlib import contextmanager
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile

from hia.platform.auth_delta_candidate.run_signed_h1 import toolchain
from hia.tests.check_worker_task_state_normal_cli import PROFILE, ROOT, build
from hia.tests.check_worker_workflow_display_cli import bound


MAX = (1 << 64) - 1
LIMIT = 23
MODIFY, MOVED_FROM, MOVED_TO, CREATE, DELETE, OVERFLOW = (
    0x0002, 0x0040, 0x0080, 0x0100, 0x0200, 0x4000
)
MASK = MODIFY | MOVED_FROM | MOVED_TO | CREATE | DELETE
EVENT = struct.Struct("=iIII")
TMP_NAME = re.compile(r"\.state\.json\.[0-9a-f]{32}\.tmp\Z")
LIMIT_EXEC = """import os, resource, signal, sys
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
cap, action, binary, *argv = sys.argv[1:]
cap = int(cap)
resource.setrlimit(resource.RLIMIT_FSIZE, (cap, cap))
signal.signal(signal.SIGXFSZ, signal.SIG_IGN if action == 'error' else signal.SIG_DFL)
os.execve(binary, [binary, *argv], os.environ)
"""


def format_state(task_id):
    return f'{{\n  "last_task_id": {task_id}\n}}\n'.encode()


def snapshot(path):
    info = path.lstat()
    bound(stat.S_ISREG(info.st_mode), "Snapshot or sidecar is not a regular file")
    raw = path.read_bytes()
    return (info.st_dev, info.st_ino, stat.S_IMODE(info.st_mode), raw)


@contextmanager
def observe(directory):
    """Read actual destination-directory create/modify/delete/rename events."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.inotify_init1.argtypes = (ctypes.c_int,)
    libc.inotify_init1.restype = ctypes.c_int
    libc.inotify_add_watch.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32)
    libc.inotify_add_watch.restype = ctypes.c_int
    fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "inotify_init1")
    try:
        watch = libc.inotify_add_watch(fd, os.fsencode(directory), MASK)
        if watch < 0:
            raise OSError(ctypes.get_errno(), "inotify_add_watch")

        def read():
            rows = []
            while True:
                try:
                    packet = os.read(fd, 65536)
                except BlockingIOError:
                    break
                bound(bool(packet), "Directory observation ended unexpectedly")
                offset = 0
                while offset < len(packet):
                    descriptor, event, cookie, length = EVENT.unpack_from(packet, offset)
                    offset += EVENT.size
                    bound(not event & OVERFLOW and descriptor == watch and offset + length <= len(packet),
                          "Directory event loss or malformed frame")
                    name = os.fsdecode(packet[offset:offset + length].split(b"\0", 1)[0])
                    offset += length
                    rows.append((name, event, cookie))
            return rows

        yield read
    finally:
        os.close(fd)


def call(binary, directory, runtime, fault=None):
    args = [str(binary), "pull-task", "--state", "state.json"]
    if fault is not None:
        args = [sys.executable, "-I", "-c", LIMIT_EXEC, str(LIMIT), fault, *args]
    return subprocess.run(args, cwd=directory, env=runtime, capture_output=True, timeout=10, check=False)


def success(result, expected):
    bound(result.returncode == 0 and result.stdout == f"[agent] pulled task_id={expected}\n".encode()
          and not result.stderr, f"Worker did not publish expected ID: {result!r}")


def temp_name(events):
    [name] = [name for name, event, _ in events if event & CREATE]
    bound(TMP_NAME.fullmatch(name) is not None, "Unexpected temporary name")
    return name


def order(events, expected):
    positions = [next(i for i, (n, flags, _) in enumerate(events)
                      if n == name and flags & mask)
                 for name, mask in expected]
    bound(positions == sorted(set(positions)), "Unexpected persistence event order")


def recover(binary, prior_rust, directory, runtime, mode, task_id):
    directory.mkdir(mode=0o700)
    state, lock = directory / "state.json", directory / ".state.json.snapshot.lock"
    # Seed a boundary input, then have an ordinary Rust Worker durably publish
    # the actual old canonical snapshot before the trial or candidate starts.
    state.write_text(json.dumps({"last_task_id": task_id - 1, "old-format-extra": True}))
    success(call(prior_rust, directory, runtime), task_id)
    prior, lock_prior = snapshot(state), snapshot(lock)
    bound(prior[2:] == (0o600, format_state(task_id)) and lock_prior[3] == b"",
          "Ordinary Rust did not seed the old snapshot")
    expected = task_id + 1
    expected_raw = format_state(expected)
    bound(len(expected_raw) > LIMIT, "Fault cap would not force the actual write to fail")
    with observe(directory) as trace:
        result = call(binary, directory, runtime, mode)
        first = trace()
    partial_name = temp_name(first)
    partial = directory / partial_name
    order(first, [(partial_name, CREATE), (partial_name, MODIFY)])
    bound(all(n == partial_name and not (flags & (MOVED_FROM | MOVED_TO)) for n, flags, _ in first),
          "Fault wrote a named state or lock instead of only temporary bytes")
    bound(snapshot(state) == prior and snapshot(lock) == lock_prior,
          "Partial write replaced or changed the published old snapshot/sidecar")
    if mode == "error":
        bound(result.returncode == 1 and not result.stdout and b"os error 27" in result.stderr,
              f"Expected a real EFBIG failure: {result!r}")
        order(first, [(partial_name, CREATE), (partial_name, MODIFY), (partial_name, DELETE)])
        bound(set(directory.iterdir()) == {state, lock}, "Ordinary error did not clean its temporary")
        residue, disposition = None, "cleaned-on-error"
    else:
        bound(result.returncode == -signal.SIGXFSZ and not result.stdout and not result.stderr,
              f"Expected actual kernel signal termination: {result!r}")
        bound(not any(flags & DELETE for _, flags, _ in first)
              and set(directory.iterdir()) == {state, lock, partial},
              "Signal trial did not leave exactly its uncommitted prefix")
        residue = snapshot(partial)
        bound(residue[2:] == (0o600, expected_raw[:LIMIT]),
              "Process died before storing the expected partial prefix")
        disposition = "orphan-prefix-not-promoted"

    # A separate exec has no cached handle or process state from the first attempt.
    with observe(directory) as trace:
        success(call(binary, directory, runtime), expected)
        second = trace()
    write_name = temp_name(second)
    bound(write_name != partial_name, "Retry reused the prior temporary name")
    order(second, [(write_name, CREATE), (write_name, MODIFY), (write_name, MOVED_FROM), ("state.json", MOVED_TO)])
    [moved] = [cookie for name, flags, cookie in second if name == write_name and flags & MOVED_FROM]
    [arrived] = [cookie for name, flags, cookie in second if name == "state.json" and flags & MOVED_TO]
    bound(moved and moved == arrived, "Retry state name was not the destination of the observed rename")
    after = snapshot(state)
    bound(after[:2] != prior[:2] and after[2:] == (0o600, expected_raw)
          and snapshot(lock) == lock_prior, "Retry did not persist the exact next ID on the original sidecar")

    later = call(binary, directory, runtime)
    if expected < MAX:
        success(later, expected + 1)
        bound(snapshot(state)[2:] == (0o600, format_state(expected + 1)),
              "Cold process did not observe the committed next ID")
        cold = "advanced"
    else:
        bound(later.returncode == 1 and not later.stdout and b"worker task identity exhausted" in later.stderr
              and snapshot(state) == after, "Cold exhaustion changed the committed maximum")
        cold = "exhausted-unchanged"
    bound(snapshot(lock) == lock_prior and set(directory.iterdir()) == (
        {state, lock} if residue is None else {state, lock, partial}),
        "Unexpected recovery filesystem effects")
    if residue is not None:
        bound(snapshot(partial) == residue, "Cold recovery interpreted, rewrote or promoted the orphan")
    return {"previous": task_id, "retry": expected, "fault": mode, "temporary": disposition,
            "partial_bytes_observed": len(residue[3]) if residue is not None else None,
            "old_snapshot_unchanged": True, "sidecar_unchanged": True, "cold": cold}


def main():
    bound(sys.platform == "linux", "This filesystem fault qualification requires Linux")
    cargo, compile_env, runtime = toolchain()
    compile_env.pop(PROFILE, None)
    runtime = {k: v for k, v in runtime.items() if not k.startswith("TRNM_")}
    runtime["PATH"] = ""
    head, tree = (subprocess.check_output(["git", "rev-parse", ref], cwd=ROOT).decode().strip()
                  for ref in ("HEAD", "HEAD:trillionnium"))
    bound(not subprocess.check_output(["git", "diff", "HEAD", "--", "trillionnium"], cwd=ROOT),
          "A patched Worker is not the normal checkout")
    with tempfile.TemporaryDirectory(prefix="trnm-worker-state-recovery-") as temp:
        root = Path(temp)
        target = root / "target"
        proof, expected = {}, None
        prior = root / "original-rust"
        for profile in ("default", "feature-unselected", "native"):
            env = dict(compile_env, **{PROFILE: "selfhost"}) if profile == "native" else compile_env
            binary, _ = build(cargo, target, env, profile)
            before = sha256(binary.read_bytes()).hexdigest()
            if profile == "default":
                shutil.copy2(binary, prior)
            prior_sha = sha256(prior.read_bytes()).hexdigest()
            rows = []
            for name, mode, last in (
                ("recoverable-decimal-carry", "error", 9999),
                ("process-death-terminal-boundary", "signal", MAX - 1),
            ):
                rows.append(recover(binary, prior, root / f"{profile}-{name}", runtime, mode, last))
            bound(sha256(binary.read_bytes()).hexdigest() == before
                  and sha256(prior.read_bytes()).hexdigest() == prior_sha, "Worker executable drifted")
            if expected is None:
                expected = rows
            bound(rows == expected, "Static and Rust Worker recovery differ")
            proof[profile] = {"binary_sha256": before, "cases": rows, "worker_processes": 8}
        bound(not subprocess.check_output(["git", "diff", "HEAD", "--", "trillionnium"], cwd=ROOT),
              "Tracked Worker source changed during replay")
        print(json.dumps({"source_commit": head, "rust_tree": tree, "original_rust_sha256": prior_sha,
                          "profiles": proof, "inotify": True, "per_child_rlimit_fsize": LIMIT,
                          "production": False, "submission": False, "system_crash_claimed": False,
                          "orphan_cleanup_claimed": False}, sort_keys=True))


if __name__ == "__main__":
    main()
