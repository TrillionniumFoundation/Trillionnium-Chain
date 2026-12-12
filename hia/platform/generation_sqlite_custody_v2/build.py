"""Build a sealed qualification observer from the exact upstream SQLite TU."""
from pathlib import Path
import platform
import subprocess

from hia.platform.task_kernel.build_provider import (
    AMALGAMATION, DEPENDENCY_MANIFEST, FLAGS, HEADER, UPSTREAM_BUILD,
    environment_fence, identity, need,
)

HERE = Path(__file__).resolve().parent


def build(dependency, output):
    import os

    need(platform.system() == "Linux" and platform.machine() == "x86_64"
         and platform.libc_ver()[0] == "glibc", "Unsupported custody observation target")
    environment_fence(os.environ)
    need(dependency.name == "libsqlite3-sys-0.39.1", "Unexpected SQLite dependency")
    upstream = {
        dependency / "sqlite3/sqlite3.c": AMALGAMATION,
        dependency / "sqlite3/sqlite3.h": HEADER,
        dependency / "Cargo.toml": DEPENDENCY_MANIFEST,
        dependency / "build.rs": UPSTREAM_BUILD,
    }
    carrier, exports = HERE / "provider.c", HERE / "exports.map"
    tools = tuple(Path("/usr/bin", item).resolve(strict=True) for item in ("cc", "nm"))
    inputs = {*upstream, carrier, exports, *tools, Path(__file__).resolve()}
    before = {p: identity(p) for p in inputs}
    need(all(before[p]["sha256"] == sha for p, sha in upstream.items()),
         "Locked SQLite amalgamation or build identity changed")
    amalgamation = dependency / "sqlite3/sqlite3.c"
    need(not any(c in str(amalgamation) for c in '\\"\r\n'), "Invalid pinned include path")
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
    run = lambda argv: subprocess.run([str(x) for x in argv], check=True, capture_output=True,
                                      env=env, timeout=90).stdout
    need(run([tools[0], "-dumpmachine"]).strip() in (b"x86_64-linux-gnu", b"x86_64-unknown-linux-gnu"),
         "Unexpected C target")
    run([tools[0], "-std=c11", "-O0", "-fPIC", "-fno-common", "-fno-strict-aliasing",
         "-ffunction-sections", "-fdata-sections", *("-D" + name for name in FLAGS),
         '-DTRNM_SQLITE_AMALGAMATION="' + str(amalgamation) + '"',
         "-shared", "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--gc-sections",
         "-Wl,--version-script=" + str(exports), carrier, "-ldl", "-lm", "-lpthread", "-o", output])
    observed = {line.split()[-1] for line in run([tools[1], "-D", "--defined-only", output]).decode().splitlines()}
    need(observed == {"trnm_custody_" + name for name in (
        "sourceid", "compileoption", "new", "db_open", "db_close", "sample", "free",
        "hold_sidecars", "sample_sidecars", "read_head", "end_read", "read_wal_mark", "read_wal_header")},
        "Unexpected observer artifact export")
    environment_fence(os.environ)
    need(before == {p: identity(p) for p in inputs}, "Custody artifact input changed")
    return identity(output)["sha256"]
