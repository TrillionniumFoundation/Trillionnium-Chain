"""Run the ordinary Worker with the source-bound HIA bounded File reader."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import traceback

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/worker_bounded_read_consumer_v1/"
_spec = importlib.util.spec_from_file_location("_bounded_consumer_current_publication", ROOT / PREFIX / "publish.py")
publish = importlib.util.module_from_spec(_spec)
_publication_bytes = (ROOT / PREFIX / "publish.py").read_bytes()
exec(compile(_publication_bytes, str(ROOT / PREFIX / "publish.py"), "exec"), publish.__dict__)
need = publish.require
FEATURE = "worker-bounded-read-candidate"
PROFILE = "TRNM_WORKER_BOUNDED_READ_PROFILE"
SYMBOLS = ("trnm_worker_bounded_read_exact_step_hia_v1", "trnm_worker_bounded_read_exact_once_v1")
METHODS = ("command_runtime_exec::unix::descendant_owner::bounded_read_selection_tests::bounded_reader_matches_original_bytes_limit_and_typed_errors",
           "command_runtime_exec::unix::descendant_owner::bounded_read_selection_tests::bounded_reader_closes_owned_descriptors_and_reads_live_proc")
OBJECTS = {
    "worker-bounded-read-step.o": {"bytes": 26160, "sha256": "f04092bd3e041113809955a3176154b277bd8eb8cf96954d3a46f95dfd84d470"},
    "worker-bounded-read-transport.o": {"bytes": 736, "sha256": "547997c5676cb33a7c41f8fc431d8939145e254f585273330823e034e101dda8"},
}

def state(value):
    return tuple(getattr(value, key) for key in publish.PHYSICAL)


def artifact_identity(path, limit=512 << 20, *, links=1):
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
            "uid": before.st_uid, "gid": before.st_gid, "links": before.st_nlink,
            "physical": list(state(before))}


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
        if len(parts) == 2 and parts[1] == "trnm-worker-agent":
            candidates = (path.parent / "deps").glob("trnm_worker_agent-*")
            pattern = r"trnm_worker_agent-[0-9a-f]{16}"
        elif len(parts) == 3 and parts[1] == "deps" and re.fullmatch(r"trnm_worker_agent-[0-9a-f]{16}", parts[2]):
            candidates, pattern = [path.parent.parent / "trnm-worker-agent"], r"trnm-worker-agent"
        elif len(parts) == 4 and parts[1] == "build" and re.fullmatch(r"trnm-worker-agent-[0-9a-f]{16}", parts[2]):
            need(re.fullmatch(r"(?:build-script-build|build_script_build-[0-9a-f]{16})", parts[3]),
                 "unknown Cargo build-script artifact name")
            if parts[3] == "build-script-build":
                candidates = path.parent.glob("build_script_build-*")
                pattern = r"build_script_build-[0-9a-f]{16}"
            else:
                candidates, pattern = [path.parent / "build-script-build"], r"build-script-build"
        else:
            raise ValueError("Worker proc qualifier: unknown Cargo artifact hardlink shape")
        for peer in candidates:
            if peer == path or not re.fullmatch(pattern, peer.name) or peer.is_symlink():
                continue
            other = peer.lstat()
            if (other.st_dev, other.st_ino) == (info.st_dev, info.st_ino):
                need(peer.resolve(strict=True) == peer and state(other) == state(info), "Cargo alias differs")
                peers.append(peer)
        need(len(peers) == 1, "both exact Cargo hardlink names must be observed")
    result = artifact_identity(path, limit=2 << 30, links=info.st_nlink)
    for peer in peers:
        need(state(peer.lstat()) == state(path.lstat()), "Cargo alias changed during read")
    return result | {"cargo_hardlink_peer": str(peers[0]) if peers else None}

def executable_text(raw):
    publish.require(len(raw) >= 64, "short ordinary Worker ELF")
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    publish.require(head[0][:7] == b"\x7fELF\x02\x01\x01" and head[1] in (2, 3)
                    and head[2] == 62 and head[11] == 64, "ordinary Worker ELF target differs")
    offset, count, names = head[6], head[12], head[13]
    publish.require(0 < count <= 4096 and names < count and offset + count * 64 <= len(raw),
                    "ordinary Worker section geometry differs")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, offset + i * 64) for i in range(count)]
    def payload(row):
        publish.require(row[4] + row[5] <= len(raw), "ordinary Worker section outside ELF")
        return raw[row[4]:row[4] + row[5]]
    strings = payload(sections[names]); matches = []
    for row in sections:
        publish.require(row[0] < len(strings) and b"\0" in strings[row[0]:], "ordinary Worker section name differs")
        if strings[row[0]:strings.index(0, row[0])] == b".text":
            publish.require(row[1:3] == (1, 6), "ordinary Worker text flags differ")
            matches.append(payload(row))
    publish.require(len(matches) == 1, "one ordinary Worker text section required")
    return matches[0]


def object_text(raw):
    publish.require(len(raw) >= 64, "short ordinary Worker ELF")
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    publish.require(head[0][:7] == b"\x7fELF\x02\x01\x01" and head[1] == 1
                    and head[2] == 62 and head[11] == 64, "ordinary Worker ELF target differs")
    offset, count, names = head[6], head[12], head[13]
    publish.require(0 < count <= 4096 and names < count and offset + count * 64 <= len(raw),
                    "ordinary Worker section geometry differs")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, offset + i * 64) for i in range(count)]
    def payload(row):
        publish.require(row[4] + row[5] <= len(raw), "ordinary Worker section outside ELF")
        return raw[row[4]:row[4] + row[5]]
    strings = payload(sections[names]); matches = []
    for row in sections:
        publish.require(row[0] < len(strings) and b"\0" in strings[row[0]:], "ordinary Worker section name differs")
        if strings[row[0]:strings.index(0, row[0])] == b".text":
            publish.require(row[1:3] == (1, 6), "ordinary Worker text flags differ")
            matches.append(payload(row))
    publish.require(len(matches) == 1, "one ordinary Worker text section required")
    return matches[0]


def symbol_offset(raw, wanted):
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    rows = [struct.unpack_from("<IIQQQQIIQQ", raw, head[6] + index * 64) for index in range(head[12])]
    def payload(row):
        need(row[1] != 8 and row[4] + row[5] <= len(raw), "ELF symbol section extent differs")
        return raw[row[4]:row[4] + row[5]]
    def string(table, offset):
        need(0 <= offset < len(table) and b"\0" in table[offset:], "ELF symbol string differs")
        return table[offset:table.index(0, offset)]
    names = payload(rows[head[13]])
    texts = [(index, row) for index, row in enumerate(rows) if string(names, row[0]) == b".text"]
    need(len(texts) == 1, "one executable text section required")
    text_index, text = texts[0]
    tables = [row for row in rows if row[1] == 2]
    need(len(tables) == 1, "one actual unstripped Cargo symbol table required")
    table = tables[0]
    need(table[9] == 24 and table[5] % 24 == 0 and table[6] < len(rows), "ELF symbol table shape differs")
    names = payload(rows[table[6]]); entries = payload(table); matches = []
    for offset in range(0, len(entries), 24):
        name, info, other, section, address, size = struct.unpack_from("<IBBHQQ", entries, offset)
        if string(names, name) == wanted.encode("ascii"):
            need(info >> 4 == 1 and other == 0 and section == text_index
                 and text[3] <= address < text[3] + text[5], "ordinary native export identity differs")
            matches.append(address - text[3])
    need(len(matches) <= 1, "duplicate ordinary native export")
    return matches[0] if matches else None


def rust_tests(raw):
    rows = re.findall(rb"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", raw)
    need(sorted(rows) == [(b"446", b"0", b"0", b"0", b"0"), (b"5", b"0", b"0", b"0", b"0"), (b"5", b"0", b"0", b"0", b"0")],
         "all ordinary Worker tests, with no ignored, filtered or measured methods")
    passed = re.findall(rb"(?m)^test ([A-Za-z0-9_:]+) \.\.\. ok\r?$", raw)
    names = sorted(name.decode() for name in passed)
    need(len(names) == 456 and set(METHODS).issubset(names), "all named retained and new read methods")
    return {"summaries": [[int(x) for x in row] for row in rows], "passed_names": names}

def keep_cargo(path, target, output):
    before = cargo_identity(path, target)
    raw = path.read_bytes()
    need(publish.identity(raw) == {key: before[key] for key in ("bytes", "sha256")}, "complete Cargo artifact")
    need(cargo_identity(path, target) == before, "Cargo artifact interval")
    with output.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fchmod(stream.fileno(), 0o600)
        os.fsync(stream.fileno())
    need(publish.read(output, 2 << 30)[0] == raw, "independent complete Cargo artifact")
    return raw, before, {"path": str(output), **publish.identity(raw)}


def loader_controls(default_executable, selected_executable, root, output, rustc):
    """Exercise actual Cargo build scripts on complete source-only, non-Git fixtures."""
    import hashlib
    import json
    import os
    import re
    from pathlib import Path
    import signal
    import stat
    import subprocess
    import time
    import traceback
    sources = (
        "AGENTS.md",
        "config/portability-inventory-v1.json",
        "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
        "hia/components.json",
        "hia/platform/worker_bounded_read_consumer_v1/CONTRACT.md",
        "hia/platform/worker_bounded_read_consumer_v1/__init__.py",
        "hia/platform/worker_bounded_read_consumer_v1/publish.py",
        "hia/platform/worker_bounded_read_consumer_v1/qualify.py",
        "hia/platform/worker_bounded_read_exact_v1/CONTRACT.md",
        "hia/platform/worker_bounded_read_exact_v1/__init__.py",
        "hia/platform/worker_bounded_read_exact_v1/adapter.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/Cargo.toml.in",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/allocation.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/build.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/observations.c",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/original.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/tests.rs",
        "hia/platform/worker_bounded_read_exact_v1/linux_x64.S",
        "hia/platform/worker_bounded_read_exact_v1/native_build.py",
        "hia/platform/worker_bounded_read_exact_v1/qualify.py",
        "hia/platform/worker_bounded_read_exact_v1/step.hepta",
        "hia/tests/test_worker_bounded_read_consumer.py",
        "hia/tests/test_worker_bounded_read_exact_source.py",
        "hia/toolchain.lock.json",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "scripts/project-preflight.sh",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_bounded_read.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
    )
    products = (
        "trillionnium/crates/trnm-worker-agent/native/worker_bounded_read_exact_selfhost.manifest",
        "trillionnium/crates/trnm-worker-agent/native/worker_bounded_read_exact_selfhost.hex",
    )
    root, output, rustc = Path(root), Path(output), Path(rustc)
    default_executable, selected_executable = Path(default_executable), Path(selected_executable)
    keys = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
            "st_size", "st_mtime_ns", "st_ctime_ns")
    held = {}
    report = {"schema": "trnm.worker-bounded-read-loader-controls.v1", "status": "FAIL",
              "product_source_root": str(root), "source_only_fixtures": True,
              "fixtures_have_git_history": False, "ordinary_worker_execution_claimed": False,
              "commands": [], "cases": []}

    def need(ok, message):
        if not ok:
            raise ValueError("bounded-read loader controls: " + message)

    def pin(raw):
        return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def state(st):
        return [getattr(st, key) for key in keys]

    def cargo_peers(path, info):
        need(path.parent.parent.name == "build"
             and path.parent.parent.parent.name in ("debug", "release")
             and re.fullmatch(r"trnm-worker-agent-[0-9a-f]{16}", path.parent.name)
             and re.fullmatch(r"(?:build-script-build|build_script_build-[0-9a-f]{16})", path.name),
             "actual Cargo custom-build profile/directory/name required")
        need(info.st_nlink in (1, 2), "unreviewed Cargo build-script links")
        if info.st_nlink == 1:
            return {}
        if path.name == "build-script-build":
            candidates = path.parent.glob("build_script_build-*")
            pattern = r"build_script_build-[0-9a-f]{16}"
        else:
            candidates = [path.parent / "build-script-build"]
            pattern = r"build-script-build"
        peers = {}
        for peer in candidates:
            if peer == path or not re.fullmatch(pattern, peer.name) or peer.is_symlink():
                continue
            other = peer.lstat()
            if (other.st_dev, other.st_ino) == (info.st_dev, info.st_ino):
                need(peer.parent == path.parent and peer.resolve(strict=True) == peer
                     and stat.S_ISREG(other.st_mode) and state(other) == state(info),
                     "actual Cargo alias differs")
                peers[str(peer)] = state(other)
        need(len(peers) == 1, "both exact same-directory Cargo hardlink names required")
        return peers

    def read(path, maximum=32 << 20, retain=False, build_script=False):
        path = Path(path)
        need(path.is_absolute() and path.resolve(strict=True) == path, "unaliased actual file")
        st = path.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_size <= maximum, "bounded regular actual file")
        aliases = cargo_peers(path, st) if build_script else {}
        need(build_script or st.st_nlink == 1, "actual source/compiler must remain single-link")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            need(state(os.fstat(fd)) == state(st), "input changed before read")
            parts, size = [], 0
            while True:
                part = os.read(fd, min(1 << 20, maximum + 1 - size))
                if not part:
                    break
                parts.append(part)
                size += len(part)
                need(size <= maximum, "oversized input")
            raw = b"".join(parts)
            need(size == st.st_size and state(os.fstat(fd)) == state(st)
                 and state(path.lstat()) == state(st), "input changed during read")
            row = {**pin(raw), "mode": stat.S_IMODE(st.st_mode), "physical": state(st)}
            if build_script:
                need(cargo_peers(path, path.lstat()) == aliases, "Cargo alias interval changed")
                row["cargo_hardlink_peers"] = aliases
            if retain:
                need(str(path) not in held, "duplicate actual input")
                held[str(path)] = (raw, row, fd, maximum, build_script)
                fd = None
            return raw, row
        finally:
            if fd is not None:
                os.close(fd)

    def unchanged():
        for name, (raw, row, fd, maximum, build_script) in held.items():
            need(state(os.fstat(fd)) == row["physical"]
                 and read(name, maximum, build_script=build_script) == (raw, row),
                 "actual source/compiler/executable changed: " + name)

    def encode(value):
        return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

    def put(path, raw, mode=0o600):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        need(path.parent.resolve(strict=True) == path.parent, "aliased fixture parent")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
        actual, row = read(path, max(32 << 20, len(raw)))
        need(actual == raw and row["mode"] == mode, "fixture copy differs")
        return {"path": str(path), **row}

    def save():
        (output / "report.json").write_bytes(encode(report))

    def execute(label, executable, fixture, environment):
        started = time.monotonic()
        process = subprocess.Popen([str(executable)], cwd=fixture, env=environment,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=True)
        timed = False
        try:
            stdout, stderr = process.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            timed = True
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            stdout, stderr = process.communicate(timeout=5)
        row = {"label": label, "argv": [str(executable)], "cwd": str(fixture),
               "returncode": process.returncode, "timed_out": timed, "timeout_seconds": 60,
               "elapsed_seconds": time.monotonic() - started,
               "stdout": put(output / (label + ".stdout.raw"), stdout),
               "stderr": put(output / (label + ".stderr.raw"), stderr)}
        report["commands"].append(row)
        save()
        need(not timed, "actual build-script fixture timeout: " + label)
        return row, stdout, stderr

    need(root.is_absolute() and root.resolve(strict=True) == root, "canonical actual product root")
    need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
         and output.resolve(strict=False) == output and not output.exists()
         and not output.is_relative_to(root), "fresh external output")
    need(len(sources) == 36 and tuple(sorted(set(sources))) == sources, "exact source roster")
    need(default_executable != selected_executable, "distinct actual Cargo build scripts")
    output.mkdir(mode=0o700)
    try:
        dr, dp = read(default_executable, 512 << 20, True, True)
        sr, sp = read(selected_executable, 512 << 20, True, True)
        need(len(dr) >= 64 and len(sr) >= 64 and dr[:6] == sr[:6] == b"\x7fELF\x02\x01"
             and int.from_bytes(dr[18:20], "little") == int.from_bytes(sr[18:20], "little") == 62
             and dp["physical"][:2] != sp["physical"][:2]
             and dp["mode"] & 0o111 and sp["mode"] & 0o111,
             "two distinct executable ELF build scripts")
        _, rp = read(rustc, 512 << 20, True)
        wrong_rustc = rustc.with_name("rustfmt").resolve(strict=True)
        _, wp = read(wrong_rustc, 512 << 20, True)
        need(rp["mode"] & 0o111 and wp["mode"] & 0o111, "actual executable tools")
        actual = {}
        for name in (*sources, *products):
            body, row = read(root / name, retain=True)
            mode = 0o755 if name == "scripts/project-preflight.sh" else 0o644
            need(row["mode"] == mode, "actual declared mode differs: " + name)
            actual[name] = (body, row)
        manifest_name, archive_name = products
        raw_hex = actual[archive_name][0]
        need(len(raw_hex) == 54600 and all(c in b"0123456789abcdef" for c in raw_hex),
             "complete actual canonical archive hex")
        archive = bytes.fromhex(raw_hex.decode())
        need(pin(archive) == {"bytes": 27300, "sha256":
             "e83ba5d137e7200c0154771fe8d305cc6157bd9ab5257530279dc3d7a4a02bfb"},
             "actual complete qualified archive")
        target_source = "hia/platform/worker_bounded_read_exact_v1/adapter.rs"
        need(target_source in actual, "fixed declared source mutation target")
        report.update(actual_inputs={n: row for n, (_, row) in actual.items()},
                      executables={"default": {"path": str(default_executable), **dp},
                                   "selected": {"path": str(selected_executable), **sp}},
                      rustc={"path": str(rustc), **rp},
                      wrong_rustc={"path": str(wrong_rustc), **wp}, archive=pin(archive))
        base = {k: v for k, v in os.environ.items()
                if not k.startswith(("GIT_", "CARGO_", "PYTHON", "TRNM_"))
                and k not in ("HOST", "TARGET", "RUSTC", "OUT_DIR", "RUSTFLAGS", "RUSTDOCFLAGS",
                              "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTC_BOOTSTRAP",
                              "LD_PRELOAD", "LD_LIBRARY_PATH")}
        base.update(HOST="x86_64-unknown-linux-gnu", TARGET="x86_64-unknown-linux-gnu",
                    RUSTC=str(rustc), LC_ALL="C", RUST_BACKTRACE="0")
        cases = [
            ("selected-complete", "selected", "none", {}, True, True, ()),
            ("default-no-profile", "default", "none",
             {"TRNM_WORKER_BOUNDED_READ_PROFILE": None}, True, False, ()),
            ("default-profile", "default", "none", {}, False, False,
             ("requires worker-bounded-read-candidate",)),
            ("selected-no-profile", "selected", "none",
             {"TRNM_WORKER_BOUNDED_READ_PROFILE": None}, False, False, ("without fallback",)),
            ("selected-wrong-profile", "selected", "none",
             {"TRNM_WORKER_BOUNDED_READ_PROFILE": "direct"}, False, False, ("without fallback",)),
            ("wrong-host", "selected", "none", {"HOST": "aarch64-unknown-linux-gnu"},
             False, False, ("Worker bounded read host",)),
            ("wrong-target", "selected", "none", {"TARGET": "aarch64-unknown-linux-gnu"},
             False, False, ("Worker bounded read target",)),
            ("source-byte", "selected", "source-byte", {}, False, False,
             ("Worker bounded read source binding changed",)),
            ("source-private-mode", "selected", "private-mode", {}, False, False,
             ("Worker bounded read source mode changed",)),
            ("source-executable-mode", "selected", "executable-mode", {}, False, False,
             ("Worker bounded read source mode changed",)),
            ("source-symlink", "selected", "symlink", {}, False, False,
             ("noncanonical Worker bounded read source",)),
            ("source-hardlink", "selected", "hardlink", {}, False, False,
             ("nonregular, multiply linked or oversized",)),
            ("source-missing", "selected", "missing", {}, False, False,
             ("noncanonical Worker bounded read source",)),
            ("archive-byte", "selected", "archive-byte", {}, False, False,
             ("Worker bounded read qualified archive identity changed",)),
            ("archive-uppercase", "selected", "archive-uppercase", {}, False, False,
             ("noncanonical Worker bounded read archive hex",)),
            ("archive-extent", "selected", "archive-extent", {}, False, False,
             ("Worker bounded read archive hex geometry",)),
            ("manifest-header", "selected", "manifest-header", {}, False, False,
             ("Worker bounded read manifest header",)),
            ("manifest-roster", "selected", "manifest-roster", {}, False, False,
             ("Worker bounded read manifest roster differs",)),
            ("missing-rustc", "selected", "none", {"RUSTC": None}, False, False,
             ("selected actual Rust compiler",)),
            ("actual-non-rust-tool", "selected", "none", {"RUSTC": str(wrong_rustc)},
             False, False, ("actual Rust compiler version command failed",
                            "exact qualified Rust 1.95.0 commit and host")),
        ]
        for label, flavor, mutation, overrides, accepted, active, messages in cases:
            unchanged()
            directory = output / label
            fixture = directory / "source-only-fixture"
            fixture.mkdir(parents=True, mode=0o700)
            copies = {}
            for name, (body, row) in actual.items():
                copies[name] = put(fixture / name, body, row["mode"])
            need(not (fixture / ".git").exists(), "fixture must not pretend to be a Git checkout")
            copied = put(directory / "complete-input-copy.json", encode(copies))
            target = fixture / target_source
            archive_path = fixture / archive_name
            manifest_path = fixture / manifest_name
            if mutation == "source-byte":
                target.write_bytes(actual[target_source][0] + b"\n")
            elif mutation == "private-mode":
                target.chmod(0o600)
            elif mutation == "executable-mode":
                target.chmod(0o755)
            elif mutation in ("symlink", "hardlink"):
                alias = directory / "owned-alias-source"
                put(alias, actual[target_source][0], 0o644)
                target.unlink()
                if mutation == "symlink":
                    target.symlink_to(alias)
                else:
                    os.link(alias, target)
            elif mutation == "missing":
                target.unlink()
            elif mutation == "archive-byte":
                changed = bytearray(raw_hex)
                changed[0] = ord("0") if changed[0] != ord("0") else ord("1")
                archive_path.write_bytes(changed)
            elif mutation == "archive-uppercase":
                changed = bytearray(raw_hex)
                position = next(i for i, value in enumerate(changed) if value in b"abcdef")
                changed[position] -= 32
                archive_path.write_bytes(changed)
            elif mutation == "archive-extent":
                archive_path.write_bytes(raw_hex + b"\n")
            elif mutation == "manifest-header":
                rows = actual[manifest_name][0].split(b"\n")
                rows[0] = b"trnm-worker-bounded-read-selfhost-invalid"
                manifest_path.write_bytes(b"\n".join(rows))
            elif mutation == "manifest-roster":
                manifest_path.write_bytes(actual[manifest_name][0] + b"source 0 " + b"0" * 64
                                          + b" undeclared\n")
            else:
                need(mutation == "none", "unknown fixture mutation")
            out_dir = directory / "cargo-output"
            out_dir.mkdir(mode=0o700)
            environment = dict(base, CARGO_MANIFEST_DIR=str(
                fixture / "trillionnium/crates/trnm-worker-agent"), OUT_DIR=str(out_dir),
                TRNM_WORKER_BOUNDED_READ_PROFILE="selfhost")
            for key, value in overrides.items():
                if value is None:
                    environment.pop(key, None)
                else:
                    environment[key] = value
            executable = selected_executable if flavor == "selected" else default_executable
            row, stdout, stderr = execute(label, executable, fixture, environment)
            need((row["returncode"] == 0) == accepted, "wrong acceptance: " + label)
            need(not messages or any(message.encode() in stderr for message in messages),
                 "rejection was not the intended loader gate: " + label)
            staged = out_dir / "libtrnm_worker_bounded_read_exact.a"
            lines = stdout.splitlines()
            cfg = b"cargo::rustc-cfg=worker_bounded_read_hia"
            link = b"cargo::rustc-link-lib=static=trnm_worker_bounded_read_exact"
            if active:
                need(lines.count(cfg) == lines.count(link) == 1, "one exact native selection")
                native, native_pin = read(staged)
                need(native == archive, "complete staged qualified archive differs")
                staged_receipt = {"path": str(staged), **native_pin}
            else:
                need(cfg not in lines and link not in lines and not staged.exists(),
                     "rejected/default fixture selected the bounded reader")
                staged_receipt = None
            unchanged()
            report["cases"].append({
                "label": label, "status": "PASS", "mutation": mutation,
                "expected_acceptance": accepted, "actual_returncode": row["returncode"],
                "native_selected": active, "complete_initial_copy": copied,
                "declared_copy_count": len(copies), "fixture": str(fixture),
                "fixture_not_product_or_historical_root": True,
                "staged_archive": staged_receipt,
            })
            save()
        need(len(report["cases"]) == 20 and all(row["status"] == "PASS" for row in report["cases"]),
             "complete twenty actual loader fixtures required")
        unchanged()
        report.update(status="PASS_TWENTY_ACTUAL_BUILD_SCRIPT_FIXTURES", tests_run=20,
                      failures=0, skipped=0, actual_inputs_unchanged=True,
                      actual_compilers_and_build_scripts_unchanged=True,
                      complete_copies_per_fixture=38, source_root_mutated=False,
                      git_history_constructed=False)
    except BaseException:
        report["error"] = traceback.format_exc()
    finally:
        try:
            save()
        finally:
            for _, _, descriptor, _, _ in held.values():
                os.close(descriptor)
    need(report["status"] == "PASS_TWENTY_ACTUAL_BUILD_SCRIPT_FIXTURES",
         "actual loader fixtures failed; complete report and raw streams retained at " + str(output))
    return report

def run(root, head, rust_bin, output):
    root, rust_bin, output = map(Path, (root, rust_bin, output))
    need(root == ROOT == publish.ROOT and Path(__file__).resolve() == root / PREFIX / "qualify.py",
         "actual ordinary qualifier source root")
    need(output.is_absolute() and output.resolve(strict=False) == output
         and output.parent.resolve(strict=True) == output.parent and not output.exists()
         and not output.is_relative_to(root), "fresh external qualification")
    need(publish.read(root / PREFIX / "publish.py")[0] == _publication_bytes, "executed publication source bytes")
    before = publish.verify_existing(root, head)
    need(rust_bin.is_absolute() and rust_bin.resolve(strict=True) == rust_bin, "actual native Rust directory")
    tools = {name: rust_bin / name for name in ("rustc", "cargo", "cargo-clippy", "clippy-driver", "rustfmt")}
    tools_before = {name: artifact_identity(path) for name, path in tools.items()}
    output.mkdir(mode=0o700)
    (output / "tmp").mkdir(mode=0o700)
    target = output / "cargo-target"
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("GIT_") and not (key.startswith("TRNM_") and key.endswith("_PROFILE"))
           and key not in {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER",
                           "RUSTC_WORKSPACE_WRAPPER", "RUSTC_BOOTSTRAP", "CARGO_BUILD_TARGET",
                           "CARGO_BUILD_BUILD_DIR"}}
    need(not any(value for key, value in env.items() if key.startswith("CARGO_TARGET_") and key.endswith("_RUNNER")),
         "unbound Cargo test runner")
    env.update(PATH=str(rust_bin) + ":" + env.get("PATH", ""), RUSTC=str(tools["rustc"]),
               CARGO_TARGET_DIR=str(target), CARGO_BUILD_JOBS="2", RUST_TEST_THREADS="1",
               CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", RUST_BACKTRACE="0",
               RUST_LIB_BACKTRACE="0", PYTHONDONTWRITEBYTECODE="1", LC_ALL="C", TMPDIR=str(output / "tmp"))
    report = {"schema": "trnm.worker-bounded-read-consumer.qualification.v1", "status": "FAIL",
              "head": head, "source_before": before, "commands": [], "ordinary_worker_bounded_read_qualified": False,
              "whole_worker_qualified": False, "production_activation": False,
              "physical_arm64_qualified": False}
    def save():
        (output / "report.json").write_bytes(publish.encoded(report))
    def command(label, args, selected=False, *, cwd=root, timeout=2400, extra=None, success=True):
        current = dict(env)
        if selected:
            current[PROFILE] = "selfhost"
        if extra:
            current.update(extra)
        row = {"name": label, "argv": list(map(str, args)), "cwd": str(cwd), "timeout_seconds": timeout}
        report["commands"].append(row)
        timed_out = None
        try:
            result = subprocess.run(row["argv"], cwd=cwd, env=current, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as error:
            timed_out = error
            result = subprocess.CompletedProcess(row["argv"], -1, error.stdout or b"", error.stderr or b"")
        row["returncode"] = result.returncode
        row["timed_out"] = timed_out is not None
        for stream in ("stdout", "stderr"):
            raw = getattr(result, stream)
            path = output / (label + "." + stream + ".raw")
            with path.open("xb") as handle:
                handle.write(raw)
            row[stream] = {"path": str(path), **publish.identity(raw)}
        save()
        if timed_out is not None:
            raise timed_out
        need((result.returncode == 0) == success, "command outcome differs; original streams: " + label)
        return result
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh"], timeout=120)
        versions = command("rust-version", [tools["rustc"], "-Vv"], timeout=30).stdout
        need(b"release: 1.95.0\n" in versions and b"host: x86_64-unknown-linux-gnu\n" in versions
             and ("commit-hash: " + publish.RUST_COMMIT + "\n").encode() in versions, "pinned native Rust")
        cargo_version = command("cargo-version", [tools["cargo"], "--version"], timeout=30).stdout
        need(cargo_version.decode().split()[:2] == ["cargo", "1.95.0"], "pinned Cargo")
        report["versions"] = {"rustc": versions.decode(), "cargo": cargo_version.decode()}
        controls = command("publication-controls", [sys.executable, "-I", "-B",
                           root / "hia/tests/test_worker_bounded_read_consumer.py"], timeout=180)
        need(re.findall(rb"(?m)^Ran (\d+) tests? in ", controls.stderr) == [b"23"]
             and b"\nOK\n" in controls.stderr and b"skipped=" not in controls.stderr, "all 23 source controls")
        archive = bytes.fromhex(publish.read(root / publish.HEX)[0].decode("ascii"))
        publish.inspect_archive(archive)
        archive_path = output / "qualified-native.a"
        archive_path.write_bytes(archive)
        native_texts = {}
        for name, expected in OBJECTS.items():
            result = command("extract-" + name, ["/usr/bin/ar", "p", archive_path, name], timeout=60)
            need(publish.identity(result.stdout) == expected, "complete qualified archive member")
            native_texts[name] = object_text(result.stdout)
        report["native_texts"] = {name: publish.identity(raw) for name, raw in native_texts.items()}
        test_names = None
        loaders = {}
        report["ordinary_binaries"] = {}
        for selected in (False, True):
            label = "selected" if selected else "default"
            features = ["--features", FEATURE] if selected else []
            cargo = [tools["cargo"]]
            tests = command(label + "-tests", cargo + ["test", "--locked", "--offline", "-p", "trnm-worker-agent",
                            "--all-targets", *features], selected, cwd=root / "trillionnium")
            observed = rust_tests(tests.stdout)
            if test_names is None:
                test_names = observed["passed_names"]
            else:
                need(observed["passed_names"] == test_names, "same complete ordinary method roster")
            report[label + "_tests"] = observed
            command(label + "-strict-clippy", cargo + ["clippy", "--locked", "--offline", "-p", "trnm-worker-agent",
                    "--all-targets", *features, "--", "-D", "warnings"], selected, cwd=root / "trillionnium")
            built = command(label + "-binary", cargo + ["build", "--locked", "--offline", "-p", "trnm-worker-agent",
                            "--bin", "trnm-worker-agent", *features, "--message-format=json"], selected,
                            cwd=root / "trillionnium")
            binaries = []
            custom = set()
            for line in built.stdout.splitlines():
                message = json.loads(line)
                if message.get("reason") != "compiler-artifact" or message.get("manifest_path") != str(root / publish.CRATE / "Cargo.toml"):
                    continue
                need(message.get("features") == ([FEATURE] if selected else []), "exact ordinary feature selection")
                kind = message.get("target", {}).get("kind")
                if kind == ["custom-build"]:
                    custom.update(Path(path) for path in message["filenames"])
                elif kind == ["bin"] and message["target"]["name"] == "trnm-worker-agent" and message.get("executable"):
                    binaries.append(Path(message["executable"]))
            need(len(binaries) == len(custom) == 1, "one actual ordinary CLI and build script")
            binary = binaries[0]
            raw, original_pin, retained = keep_cargo(binary, target, output / (label + "-complete-worker-elf"))
            text = executable_text(raw)
            offsets = {}
            for name, symbol in zip(OBJECTS, SYMBOLS):
                code = native_texts[name]
                offset = symbol_offset(raw, symbol)
                need((offset is not None) == selected, "native symbol selection: " + symbol)
                if selected:
                    need(text[offset:offset + len(code)] == code,
                         "complete native implementation at its actual symbol")
                    if name == "worker-bounded-read-step.o":
                        need(text.count(code) == 1, "one complete HIA scheduling implementation")
                elif name == "worker-bounded-read-step.o":
                    need(code not in text, "default Worker must not contain the HIA scheduling implementation")
                offsets[symbol] = offset
            command(label + "-actual-cli", [binary, "--help"], selected, timeout=60)
            need(cargo_identity(binary, target) == original_pin, "CLI changed during actual execution")
            loader = next(iter(custom))
            _, loader_pin, loader_copy = keep_cargo(loader, target, output / (label + "-complete-build-script-elf"))
            loaders[label] = loader
            report["ordinary_binaries"][label] = {"actual": original_pin, "retained": retained,
                "complete_text": publish.identity(text), "symbols": offsets,
                "actual_loader": loader_pin, "retained_loader": loader_copy}
        report["actual_loader_controls"] = loader_controls(
            loaders["default"], loaders["selected"], root, output / "loader-fixtures", tools["rustc"])
        command("workspace-format", [tools["cargo"], "fmt", "--all", "--", "--check"],
                cwd=root / "trillionnium", timeout=180)
        need(publish.read(root / PREFIX / "publish.py")[0] == _publication_bytes, "executed publication source interval")
        report["source_after"] = publish.verify_existing(root, head)
        need(report["source_after"] == before, "complete declared source/output interval")
        need({name: artifact_identity(path) for name, path in tools.items()} == tools_before, "compiler tool interval")
        for row in report["commands"]:
            for stream in ("stdout", "stderr"):
                record = row[stream]
                need(publish.identity(publish.read(record["path"], 128 << 20)[0])
                     == {key: record[key] for key in ("bytes", "sha256")}, "complete original command stream")
        for value in report["ordinary_binaries"].values():
            for key in ("retained", "retained_loader"):
                record = value[key]
                need(publish.identity(publish.read(record["path"], 2 << 30)[0])
                     == {k: record[k] for k in ("bytes", "sha256")}, "complete retained actual ELF")
        report.update(status="PASS_ORDINARY_WORKER_NATIVE_BOUNDED_READ",
                      ordinary_worker_bounded_read_qualified=True, source_interval_unchanged=True,
                      tools_before=tools_before, source_controls=23,
                      original_and_selected_method_rosters_equal=True)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        save()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--rust-bin", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.root, args.head, args.rust_bin, args.output)
    print(json.dumps({"status": result["status"], "report": str(args.output / "report.json")}))

if __name__ == "__main__":
    main()
