"""Build actual original public methods from the complete committed executor."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

from . import build as b

COMMIT = "a20a6c24e4e5ae888892f2923f74974f0356a587"
PREFIX = "trillionnium/crates/trnm-executor/src/"
CONFIGS = (
    ("debug", "0", "on", "on"),
    ("release", "3", "off", "off"),
    ("debug-wrapping", "0", "on", "off"),
    ("release-checked", "3", "off", "on"),
)


def git(*args):
    value = subprocess.run(["git", *args], cwd=b.ROOT, capture_output=True, timeout=60)
    b.require(value.returncode == 0, "original committed owner unavailable: " + value.stderr.decode(errors="replace"))
    return value.stdout


def original_tree(output):
    b.require(git("rev-parse", COMMIT + "^{commit}").decode().strip() == COMMIT,
              "exact original commit required")
    tree = git("rev-parse", COMMIT + "^{tree}").decode().strip()
    rows = git("ls-tree", "-rz", COMMIT, "--", PREFIX).split(b"\0")
    files = {}
    for row in rows:
        if not row:
            continue
        meta, raw_name = row.split(b"\t", 1)
        mode, kind, oid = meta.decode().split()
        name = raw_name.decode()
        b.require(mode == "100644" and kind == "blob" and name.startswith(PREFIX),
                  "original executor source geometry changed")
        if not name.endswith(".rs"):
            continue
        relative = name[len(PREFIX):]
        b.relative(relative)
        raw = git("cat-file", "blob", oid)
        b.require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == oid,
                  "original Git blob identity changed")
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        path.chmod(0o644)
        files[name] = {"git_blob": oid, **b.identity(raw)}
    b.require(PREFIX + "lib.rs" in files and PREFIX + "aggressive_profile.rs" in files,
              "complete original owner and imported module required")
    return {"commit": COMMIT, "tree": tree, "files": files,
            "source": str(output / "lib.rs"), "whole_original_owner_included": True}


def cargo_identity(path, target):
    """Accept only Cargo aliases completely contained in this private target."""
    path, target = Path(path), Path(target)
    b.require(path.is_absolute() and path.resolve() == path and path.is_relative_to(target)
              and target.resolve() == target, "Cargo artifact outside canonical private target")
    before = path.lstat()
    b.require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= 256 << 20,
              "Cargo artifact must be a bounded regular file")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        b.require(b.file_state(os.fstat(stream.fileno())) == b.file_state(before), "Cargo artifact changed before read")
        raw = stream.read()
        b.require(b.file_state(os.fstat(stream.fileno())) == b.file_state(before), "Cargo artifact changed during read")
    aliases = []
    if before.st_nlink > 1:
        for directory, dirs, files in os.walk(target, followlinks=False):
            dirs[:] = [name for name in dirs if not (Path(directory) / name).is_symlink()]
            for name in files:
                candidate = Path(directory) / name
                info = candidate.lstat()
                if (info.st_dev, info.st_ino) == (before.st_dev, before.st_ino):
                    b.require(stat.S_ISREG(info.st_mode) and b.file_state(info) == b.file_state(before),
                              "Cargo alias changed")
                    aliases.append(candidate.relative_to(target).as_posix())
        b.require(len(aliases) == before.st_nlink, "Cargo artifact has an unowned hard-link alias")
    else:
        aliases = [path.relative_to(target).as_posix()]
    b.require(b.file_state(path.lstat()) == b.file_state(before), "Cargo artifact changed after read")
    return {"path": str(path), **b.identity(raw), "mode": stat.S_IMODE(before.st_mode),
            "aliases": sorted(aliases)}


def compile_oracles(output, command, env, target):
    original = original_tree(output / "original-owner")
    cargo_env = dict(env, CARGO_TARGET_DIR=str(target), CARGO_BUILD_JOBS="2")
    stdout = command("original-types", ["cargo", "build", "--locked", "--offline",
        "--manifest-path", "trillionnium/Cargo.toml", "-p", "trnm-types", "--lib",
        "--message-format=json"], env=cargo_env, timeout=600)
    messages = [json.loads(line) for line in stdout.splitlines() if line.startswith(b"{")]
    artifacts = [value for value in messages if value.get("reason") == "compiler-artifact"]
    types = [Path(name) for value in artifacts if value.get("target", {}).get("name") == "trnm_types"
             for name in value.get("filenames", []) if name.endswith(".rlib")]
    b.require(len(types) == 1, "one actual Cargo trnm_types artifact required")
    dependencies = {str(Path(name).parent) for value in artifacts for name in value.get("filenames", [])}
    dependencies.add(str(types[0].parent))
    dependencies.add(str(target / "debug/deps"))
    for name in dependencies:
        path = Path(name)
        b.require(path.is_dir() and path.resolve() == path and path.is_relative_to(target),
                  "actual Cargo dependency directory escaped target")
    identity = cargo_identity(types[0], target)
    rustc = Path(env.get("RUSTC", "rustc"))
    oracle_env = dict(env, TRNM_EXECUTOR_SOURCE=original["source"])
    oracles = {}
    for name, opt, assertions, overflow in CONFIGS:
        path = output / ("original-" + name)
        argv = [str(rustc), "--edition=2021", "-Dwarnings", "--check-cfg=cfg(profile_actual)", "--check-cfg=cfg(test)",
                "-C", "opt-level=" + opt, "-C", "debug-assertions=" + assertions,
                "-C", "overflow-checks=" + overflow, b.ROOT / b.PREFIX / "oracle.rs",
                "--extern", "trnm_types=" + str(types[0])]
        for directory in sorted(dependencies):
            argv += ["-L", "dependency=" + directory]
        argv += ["-o", path]
        command("compile-original-" + name, argv, env=oracle_env, timeout=240)
        oracles[name] = {"path": str(path), **b.identity(b.read_file(path)),
                         "opt_level": opt, "debug_assertions": assertions, "overflow_checks": overflow}
    b.require(cargo_identity(types[0], target) == identity, "actual dependency changed during original compile")
    for name, row in original["files"].items():
        b.require(b.identity(b.read_file(output / "original-owner" / name[len(PREFIX):]))
                  == {key: row[key] for key in ("bytes", "sha256")}, "original owner interval changed")
    return {"original": original, "cargo_types": identity,
            "actual_dependency_directories": sorted(dependencies), "oracles": oracles}
