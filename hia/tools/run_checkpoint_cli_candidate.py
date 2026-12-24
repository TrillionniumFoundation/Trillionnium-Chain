"""Explicit Linux development checkpoint CLI client selection.

Only the existing ordinary journal-checkpoint client command is admitted.
The unchanged Rust default and any independently owned daemon are not selected
or installed here. Original/native authority and filesystem guards remain in
the actual qualified CLI; this tool only admits and selects its executable.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import sys

from hia.platform import build as platform_build
from hia.platform.checkpoint_store import build as checkpoint_build
from hia.platform.checkpoint_store import qualify

CLI = "trnm-external-node-checkpoint-v2"
REFUSED = 65


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_identity(raw, expected):
    return (type(expected) is dict and set(expected) == {"bytes", "sha256"}
            and type(expected["bytes"]) is int
            and expected["bytes"] == len(raw) and digest(raw) == expected["sha256"])


def expected_sha(value, label):
    need(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
         label + " must be an exact lowercase SHA-256")
    return value


def canonical_qualification(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path
         and path.is_dir() and not path.is_symlink(),
         "Qualification must be an existing canonical absolute directory")
    return path


def read_exact_artifact(path, expected):
    """Read one stable regular-file descriptor, then compare its exact bytes."""
    need(type(expected) is dict and set(expected) == {"bytes", "sha256"}
         and type(expected["bytes"]) is int and expected["bytes"] > 0,
         "Invalid qualified executable identity")
    expected_sha(expected["sha256"], "Qualified executable hash")
    need(path.resolve(strict=True) == path and not path.is_symlink(),
         "Qualified executable path is not canonical")
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == expected["bytes"],
             "Qualified executable extent or type differs")
        raw = bytearray()
        while len(raw) < expected["bytes"]:
            chunk = os.read(fd, min(1 << 20, expected["bytes"] - len(raw)))
            need(bool(chunk), "Qualified executable was truncated")
            raw.extend(chunk)
        need(not os.read(fd, 1), "Qualified executable grew during capture")
        after = os.fstat(fd)
        named = os.stat(path, follow_symlinks=False)
        identity = lambda value: (value.st_dev, value.st_ino, value.st_size,
                                  value.st_mtime_ns, value.st_ctime_ns, value.st_mode)
        need(identity(before) == identity(after) == identity(named),
             "Qualified executable identity changed during capture")
        raw = bytes(raw)
        need(exact_identity(raw, expected), "Qualified executable bytes differ")
        return raw
    finally:
        os.close(fd)


def admit(directory, qualification_sha256, source_set_sha256):
    """Return an immutable executable input only after complete qualification."""
    directory = canonical_qualification(directory)
    expected_sha(qualification_sha256, "Qualification receipt hash")
    expected_sha(source_set_sha256, "Source-set hash")
    raw = checkpoint_build.read(directory, "qualification.json")
    need(digest(raw) == qualification_sha256, "Selected qualification receipt differs")
    declared = checkpoint_build.decode(raw)
    need(declared.get("source_set_sha256") == source_set_sha256,
         "Selected qualification source set differs")
    observed = qualify.validate(directory)
    need(checkpoint_build.read(directory, "qualification.json") == raw
         and checkpoint_build.exact(observed, declared),
         "Qualification changed after independent readback")
    need(observed.get("status") == "PASS"
         and observed.get("production_activation") is False
         and observed.get("whole_node_replacement") is False
         and observed.get("power_failure_claimed") is False,
         "Qualification is not a completed development candidate")
    native_raw = checkpoint_build.read(directory, "native/build.json")
    need(exact_identity(native_raw, observed["reports"]["native"]),
         "Selected native build receipt differs")
    native = checkpoint_build.decode(native_raw)
    need(native.get("status") == "PASS" and native.get("source_set_sha256") == source_set_sha256,
         "Selected native build source set differs")
    artifact = native["artifacts"][CLI]
    expected = {key: artifact[key] for key in ("bytes", "sha256")}
    return read_exact_artifact(directory / "native" / CLI, expected)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development-candidate", action="store_true", required=True)
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--qualification-sha256", required=True)
    parser.add_argument("--source-set-sha256", required=True)
    parser.add_argument("command", choices=("journal-checkpoint",))
    parser.add_argument("socket_path")
    parser.add_argument("new_export_path")
    args = parser.parse_args(argv)
    fd = None
    try:
        raw = admit(args.qualification, args.qualification_sha256, args.source_set_sha256)
        fd = platform_build.sealed_executable(raw, "trnm-m03-development-cli")
        # The qualified static ELF is executed from the exact sealed bytes.
        # No shell, alternative executable, owner command, or Rust fallback.
        os.set_inheritable(fd, False)
        os.execve("/proc/self/fd/" + str(fd),
                  [CLI, args.command, args.socket_path, args.new_export_path],
                  dict(os.environ))
    except (ValueError, OSError, KeyError, TypeError) as error:
        print("checkpoint development CLI selection refused: " + str(error), file=sys.stderr)
        return REFUSED
    finally:
        if fd is not None:
            os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
