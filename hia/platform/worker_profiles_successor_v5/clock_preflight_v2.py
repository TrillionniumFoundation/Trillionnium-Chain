"""Current clock-only audit receipt for the exact reviewed 30-member workspace.

The retained qualification_preflight.py and worker_clock/preflight.py keep
their original 28- and 29-package contracts. This successor retains both exact
capsules and admits only the reviewed new bridge package.
"""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import tomllib

COMMAND = ["bash", "scripts/project-preflight.sh", "--audit"]
SCHEMA = "trnm.worker-clock-named-audit.v2"
ROSTER = "hia/platform/worker_profiles_successor_v5/clock_workspace_roster_v2.json"
PREVIOUS_ROSTER = "hia/platform/worker_clock/workspace-roster-v1.json"
PREVIOUS_HELPER = "hia/platform/worker_clock/preflight.py"
HELPER = "hia/platform/worker_profiles_successor_v5/clock_preflight_v2.py"
LEGACY = "hia/platform/qualification_preflight.py"
ROSTER_IDENTITY = {"bytes": 4513, "sha256": "60f8cb94b4b6b07610758d92b16d0221610aee1362b1600d450c8a3c94deb9a4"}
PREVIOUS_ROSTER_IDENTITY = {"bytes": 4073, "sha256": "02474d29d6d99fc66f632689fab061151b3b4a8e5c3c0899b42631225d18f809"}
PREVIOUS_HELPER_IDENTITY = {"bytes": 13548, "sha256": "92156cfe1ed70f683c946933a04c29e0fbd3a4c3aeda7446a98bef44c32e0b79"}
REVIEWED_ADDED_PACKAGE = {"name": "trnm-pq-public-verify-bridge", "path": "trillionnium/crates/trnm-pq-public-verify-bridge", "version": "0.1.0"}
LEGACY_IDENTITY = {"bytes": 1904, "sha256": "5e870ef20c2feb0eeb2408398172e6089b2143a9b5d1163326fea76e70d21c2a"}
FIXED_SOURCES = (ROSTER, HELPER, LEGACY, PREVIOUS_ROSTER, PREVIOUS_HELPER, "PROJECT_ID", "PROJECT_BOUNDARY.json",
                 "scripts/project-preflight.sh", "scripts/ci/project_boundary.py",
                 "config/portability-inventory-v1.json", "trillionnium/Cargo.toml")
_LOADED_SOURCE = Path(__file__).read_bytes()


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def same_identity(raw, expected):
    return (type(expected) is dict and set(expected) == {"bytes", "sha256"}
            and type(expected["bytes"]) is int and expected["bytes"] >= 0
            and type(expected["sha256"]) is str
            and re.fullmatch(r"[0-9a-f]{64}", expected["sha256"]) is not None
            and identity(raw) == expected)


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "Duplicate clock audit JSON key")
        value[key] = item
    return value


def document(raw):
    try:
        return json.loads(raw, object_pairs_hook=unique)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid clock audit JSON") from error


def relative(name):
    require(type(name) is str and bool(name), "Missing clock audit source path")
    pure = PurePosixPath(name)
    require(not pure.is_absolute() and pure.as_posix() == name
            and all(part not in ("", ".", "..") for part in name.split("/"))
            and not any(char in name for char in "\\\r\n\0"),
            "Noncanonical clock audit source path")
    return pure


def directory(path):
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts,
            "Clock audit directory must be canonical and absolute")
    try:
        for item in (path, *path.parents):
            require(stat.S_ISDIR(item.lstat().st_mode), "Aliased clock audit directory")
    except OSError as error:
        raise ValueError("Missing clock audit directory") from error
    return path


def read_source(root, name):
    """Read a regular, singly linked file without following a path alias."""
    root = directory(root)
    path = root / relative(name)
    directory(path.parent)
    try:
        before = path.lstat()
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                "Missing, nonregular or aliased clock audit source: " + name)
        descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as stream:
            opened = os.fstat(stream.fileno())
            require((opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino),
                    "Clock audit source changed while opening: " + name)
            raw = stream.read()
            after = os.fstat(stream.fileno())
        directory(path.parent)
        current = path.lstat()
        fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
        require(all(getattr(before, field) == getattr(after, field) == getattr(current, field)
                    for field in fields) and len(raw) == before.st_size,
                "Clock audit source changed while reading: " + name)
        return raw
    except OSError as error:
        raise ValueError("Unreadable clock audit source: " + name) from error


def capture_roster(root):
    root = directory(root)
    raw = {name: read_source(root, name) for name in FIXED_SOURCES}
    require(same_identity(raw[ROSTER], ROSTER_IDENTITY), "Versioned clock workspace roster changed")
    require(same_identity(raw[LEGACY], LEGACY_IDENTITY), "Retained audit preflight changed")
    require(same_identity(raw[PREVIOUS_ROSTER], PREVIOUS_ROSTER_IDENTITY)
            and same_identity(raw[PREVIOUS_HELPER], PREVIOUS_HELPER_IDENTITY),
            "Retained 29-member clock capsule changed")
    require(raw[HELPER] == _LOADED_SOURCE, "Executing clock audit helper differs from captured source")
    roster = document(raw[ROSTER])
    require(type(roster) is dict and set(roster) == {
        "schema", "source_commit", "inventory", "inventory_schema", "workspace", "packages",
        "predecessor", "reviewed_added_package"},
        "Clock workspace roster fields differ")
    require(roster["schema"] == "trnm.worker-clock-workspace-roster.v2"
            and roster["source_commit"] == "c6cc005c9bb30a6051c1392f9c910ea6c5ea10e5"
            and roster["predecessor"] == PREVIOUS_ROSTER_IDENTITY
            and roster["reviewed_added_package"] == REVIEWED_ADDED_PACKAGE
            and roster["inventory"] == "config/portability-inventory-v1.json"
            and roster["inventory_schema"] == "trnm-portability-inventory-v1"
            and roster["workspace"] == "trillionnium/Cargo.toml",
            "Clock workspace roster schema differs")
    rows = roster["packages"]
    previous = document(raw[PREVIOUS_ROSTER])
    require(type(rows) is list and len(rows) == 30
            and len(previous["packages"]) == 29
            and rows == sorted(previous["packages"] + [REVIEWED_ADDED_PACKAGE], key=lambda row: row["name"]),
            "Exact one-member clock workspace transition differs")
    names, paths = [], []
    for row in rows:
        require(type(row) is dict and set(row) == {"name", "path", "version"}
                and type(row["name"]) is str and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", row["name"])
                and row["path"] == "trillionnium/crates/" + row["name"]
                and type(row["version"]) is str and bool(row["version"]),
                "Malformed named clock workspace member")
        relative(row["path"])
        names.append(row["name"])
        paths.append(row["path"])
    require(names == sorted(set(names)) and len(set(paths)) == len(paths),
            "Duplicate or unordered clock workspace roster")
    inventory = document(raw[roster["inventory"]])
    require(type(inventory) is dict and inventory.get("schema") == roster["inventory_schema"]
            and type(inventory.get("packages")) is list,
            "Portability inventory schema differs")
    actual = []
    for row in inventory["packages"]:
        require(type(row) is dict and type(row.get("package")) is str
                and type(row.get("path")) is str, "Malformed portability package")
        relative(row["path"])
        actual.append((row["package"], row["path"]))
    expected = list(zip(names, paths))
    require(len(actual) == len(set(actual)) and sorted(actual) == expected,
            "Named portability inventory differs from clock roster")
    try:
        workspace = tomllib.loads(raw[roster["workspace"]].decode("utf-8"))["workspace"]
        members = workspace["members"]
    except (KeyError, TypeError, UnicodeError, tomllib.TOMLDecodeError) as error:
        raise ValueError("Invalid clock Cargo workspace") from error
    require(type(members) is list and all(type(member) is str for member in members)
            and len(members) == len(set(members))
            and sorted(members) == sorted("crates/" + name for name in names)
            and workspace.get("exclude", []) == [],
            "Named Cargo workspace differs from clock roster")
    for row in rows:
        name = row["path"] + "/Cargo.toml"
        raw[name] = read_source(root, name)
        try:
            package = tomllib.loads(raw[name].decode("utf-8"))["package"]
        except (KeyError, TypeError, UnicodeError, tomllib.TOMLDecodeError) as error:
            raise ValueError("Invalid named Cargo package: " + name) from error
        require(type(package) is dict and package.get("name") == row["name"]
                and package.get("version") == row["version"],
                "Cargo package name or version differs from clock roster: " + name)
    return {"schema": "trnm.worker-clock-named-source.v2", "root": str(root),
            "roster": roster, "packages": names,
            "source": {name: identity(value) for name, value in sorted(raw.items())}}


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True) + "\n")


def _execute(root):
    """Retain the real command outcome; kill its process group at the deadline."""
    try:
        process = subprocess.Popen(COMMAND, cwd=root, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=True)
    except OSError as error:
        return b"", b"", None, False, repr(error)
    timed_out = False
    try:
        stdout, stderr = process.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        stdout, stderr = process.communicate()
    return stdout, stderr, process.returncode, timed_out, None


def run_audit(root, output):
    root = directory(root)
    output = Path(output)
    directory(output.parent)
    require(not output.exists() and not output.is_symlink(), "Clock audit output already exists")
    output.mkdir(mode=0o700)
    before = capture_roster(root)
    save(output / "source-before.json", before)
    for name, expected in before["source"].items():
        raw = read_source(root, name)
        require(same_identity(raw, expected), "Clock audit source changed before execution: " + name)
        target = output / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with target.open("xb") as stream:
            stream.write(raw)
    stdout, stderr, code, timed_out, launch_error = _execute(root)
    for name, raw in (("stdout.raw", stdout), ("stderr.raw", stderr)):
        with (output / name).open("xb") as stream:
            stream.write(raw)
    try:
        after = capture_roster(root)
    except (ValueError, OSError) as error:
        after = {"status": "REFUSED", "reason": str(error)}
    save(output / "source-after.json", after)
    receipt = {"schema": SCHEMA, "argv": COMMAND, "cwd": str(root), "exit_code": code,
               "timed_out": timed_out, "timeout_seconds": 30, "launch_error": launch_error,
               "stdout": identity(stdout), "stderr": identity(stderr),
               "source_before": identity(read_source(output, "source-before.json")),
               "source_after": identity(read_source(output, "source-after.json"))}
    save(output / "receipt.json", receipt)
    result = require_audit(root, output)
    save(output / "validated.json", result)
    return result


def require_audit(root, output):
    root, output = directory(root), directory(output)
    receipt = document(read_source(output, "receipt.json"))
    require(type(receipt) is dict and set(receipt) == {
        "schema", "argv", "cwd", "exit_code", "timed_out", "timeout_seconds",
        "launch_error", "stdout", "stderr", "source_before", "source_after"},
        "Clock audit receipt schema differs")
    require(receipt["schema"] == SCHEMA and receipt["argv"] == COMMAND
            and receipt["cwd"] == str(root) and type(receipt["timeout_seconds"]) is int
            and receipt["timeout_seconds"] == 30 and type(receipt["exit_code"]) is int
            and receipt["exit_code"] == 0 and receipt["timed_out"] is False
            and receipt["launch_error"] is None,
            "Clock audit command, directory, deadline or success differs")
    raw = {}
    for key, name in (("stdout", "stdout.raw"), ("stderr", "stderr.raw"),
                      ("source_before", "source-before.json"), ("source_after", "source-after.json")):
        raw[key] = read_source(output, name)
        require(same_identity(raw[key], receipt[key]), "Clock audit receipt byte binding differs: " + name)
    before, after = document(raw["source_before"]), document(raw["source_after"])
    require(before == after == capture_roster(root), "Clock audit named source drift")
    for capture in (before, after):
        for name, expected in capture["source"].items():
            require(same_identity(read_source(root, name), expected),
                    "Clock audit source identity type or bytes differ: " + name)
    for name, expected in before["source"].items():
        require(same_identity(read_source(output / "source", name), expected),
                "Clock audit retained source snapshot differs: " + name)
    result = document(raw["stdout"])
    require(type(result) is dict and result.get("result") == "PASS"
            and result.get("mode") == "--audit" and result.get("project") == "trillionnium-chain"
            and type(result.get("packages")) is int and result["packages"] == len(before["packages"])
            and result.get("remote_policy_mutated") is False and not raw["stderr"],
            "Read-only named clock audit result differs")
    return {"schema": SCHEMA, "status": "PASS", "mode": "--audit", "timeout_seconds": 30,
            "packages": before["packages"], "package_count": len(before["packages"]),
            "roster": ROSTER_IDENTITY, "source": before["source"],
            "receipt": identity(read_source(output, "receipt.json")), "source_unchanged": True}
