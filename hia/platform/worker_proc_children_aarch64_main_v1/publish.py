"""Publish the explicit native AArch64 ordinary Worker child-parser inputs.

The retained x86_64 selector and both architecture-neutral Rust bindings remain
unchanged. This producer writes a fresh external candidate; it never edits a
source checkout or installs its outputs.
"""
from __future__ import annotations
import argparse
import ast
import sys
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import stat
import struct
import subprocess
import traceback
import types

PREFIX = "hia/platform/worker_proc_children_aarch64_main_v1/"
RETAINED_PREFIX = "hia/platform/worker_proc_children_aarch64_consumer_v1/"
ROOT = Path(__file__).resolve().parents[3]
CRATE = "trillionnium/crates/trnm-worker-agent/"
LOADER = CRATE + "build_worker_proc_children_aarch64_main.rs"
RETAINED_LOADER = CRATE + "build_worker_proc_children_aarch64.rs"
CALLER = CRATE + "src/command_runtime_exec.rs"
NATIVE = CRATE + "native/"
MANIFEST = NATIVE + "worker_proc_children_aarch64_combined_direct.manifest"
HEX = NATIVE + "worker_proc_children_aarch64_combined_direct.hex"
OUTPUTS = (MANIFEST, HEX)
CALLABLE = "hia/platform/worker_proc_children_aarch64_v1/"
PROFILE = "TRNM_WORKER_PROC_CHILDREN_PROFILE"
PROFILE_VALUE = "aarch64-direct"
TARGET = "aarch64-unknown-linux-gnu"
BACKEND = "d21bd17a3d06a4d94c2ef3208afa6227aaae0d56e62f0d7325ca3b333ef3d95c"
ARCHIVE = {"bytes": 65424, "sha256": "b9a2f583fb32d8871c8244b2ccd61fda0cd7a4a890f86958058432af76e71720"}
MEMBERS = {
    "child-arm.o": {"bytes": 64048, "sha256": "7659a042c50523d6bdd460e089ad6a0d0b1b81f8082d79a2b8b6f4f8f0d71a80"},
    "child-abi.o": {"bytes": 1096, "sha256": "b75b1e8dc1024017c5ae9fed23d528438b3781a4c999957f372949ecf980c5c3"},
}
PUBLIC = "trnm_worker_proc_children_hia_v1"
BORROWED = "trnm_worker_proc_children_borrowed_aarch64_v1"
PHYSICAL = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
            "st_size", "st_mtime_ns", "st_ctime_ns")
CHILD_SCAN_SHA256 = "0d5cb1268dbd2f82bb2f970f78a244b0734cac9ef40133d72c4119f38201b6a1"
OWNERSHIP_SHA256 = "19e624a2ea720fab35ff56942cd9e8202f5dbc82c99474ddc112eb0245a448d3"
SELECTOR_PINS = {
    CRATE + "build.rs": "24fc67c8037da62ce1dbaf7c4670d45117fca5da3a8dba17935bbee5cd584079",
    RETAINED_LOADER: "1095df0dd63a36a0b7e8051f45311e9d0c93cd747ac07767450ec9ee7aed54e5",
    CRATE + "build_worker_proc_children.rs": "626bca500dea48e32960045cb72191b5a17b3a614208f4dabffadda923eb9fc5",
    "hia/platform/worker_proc_children_consumer_v1/binding.rs":
        "131d3784ce78cfe8e15f3413ff1b87f2cecbcf53133667fc93d6d080338f351d",
    "hia/platform/worker_proc_children_callable_v1/binding.rs":
        "131d3784ce78cfe8e15f3413ff1b87f2cecbcf53133667fc93d6d080338f351d",
}
RETAINED_SOURCES = (
    ".github/workflows/hia-worker-proc-children-v1.yml",
    "hia/components.json",
    "hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md",
    "hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py",
    "hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py",
    "hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py",
    "hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md",
    "hia/platform/worker_proc_children_aarch64_v1/__init__.py",
    "hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S",
    "hia/platform/worker_proc_children_aarch64_v1/abi_probe.c",
    "hia/platform/worker_proc_children_aarch64_v1/qualify.py",
    "hia/platform/worker_proc_children_aarch64_v1/static_build.py",
    "hia/platform/worker_proc_children_callable_v1/CONTRACT.md",
    "hia/platform/worker_proc_children_callable_v1/binding.rs",
    "hia/platform/worker_proc_children_callable_v1/static_build.py",
    "hia/platform/worker_proc_children_callable_v1/worker_proc_children.h",
    "hia/platform/worker_proc_children_consumer_v1/CONTRACT.md",
    "hia/platform/worker_proc_children_consumer_v1/binding.rs",
    "hia/platform/worker_proc_children_consumer_v1/coexist.py",
    "hia/platform/worker_proc_children_consumer_v1/publish.py",
    "hia/platform/worker_proc_children_consumer_v1/qualify.py",
    "hia/platform/worker_process_aarch64_v1/elf_binding.py",
    "hia/platform/worker_process_aarch64_v1/static_build.py",
    "hia/src/codec/json_primitives.hepta",
    "hia/src/worker_agent/audit_metadata_normalize.hepta",
    "hia/src/worker_agent/proc_children.hepta",
    "hia/src/worker_agent/proc_identity.hepta",
    "hia/tests/c_worker_proc_children_callable.c",
    "hia/tests/native_support.py",
    "hia/tests/rust_worker_proc_children.rs",
    "hia/tests/rust_worker_proc_children_callable.rs",
    "hia/tests/test_worker_proc_children.py",
    "hia/tests/test_worker_proc_children_aarch64_consumer.py",
    "hia/tests/test_worker_proc_children_callable.py",
    "hia/tests/test_worker_proc_children_coexist.py",
    "hia/tests/test_worker_proc_children_consumer.py",
    "hia/tests/test_worker_proc_identity.py",
    "hia/toolchain-targets.lock.json",
    "hia/toolchain.lock.json",
    "hia/tools/direct_target.py",
    "hia/tools/toolchain.py",
    "rust-toolchain.toml",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-worker-agent/Cargo.toml",
    "trillionnium/crates/trnm-worker-agent/build.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs",
    "trillionnium/crates/trnm-worker-agent/src/main.rs",
)

HISTORY_MODULE = "hia/platform/worker_followup_main_profile_source_v1/source_history.py"
SOURCE_EPOCH_PATH = "hia/platform/worker_followup_main_profile_source_v1/source-transition.json"
S_HEAD = "346c5b06f8ed9e6ca99beb10f70a17a974268c18"
S_TREE = "e8d6626edb10940d4a28f12824003cfbc33da4f8"
RETAINED_PUBLISHER = {'bytes': 21440, 'sha256': '3fd4db4eba9e90c7c41c07a274c829b0cf656111a814e7273e3c09db13c56e27'}
RETAINED_OUTPUTS = (NATIVE + "worker_proc_children_aarch64_direct.manifest", NATIVE + "worker_proc_children_aarch64_direct.hex")
CALLERS = ('trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs')
PREVIOUS_OWN = ('hia/platform/worker_proc_children_aarch64_combined_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_combined_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/source_roster.py', 'hia/tests/test_worker_proc_children_aarch64_combined.py', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_combined.rs')
OWN = ('hia/platform/worker_proc_children_aarch64_main_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_main_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_main_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_main_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_main_v1/source_roster.py', 'hia/tests/test_worker_proc_children_aarch64_main.py', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_main.rs')
PREDECESSOR_HEAD = "059d803645cc4d5c5c185d654ce031dcdb662e48"
PREDECESSOR_TREE = "487a13061c8cecfd96cdad5b86c4937c5debf906"

def require(ok, message):
    if not ok:
        raise ValueError("Worker AArch64 child publication: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def same(left, right):
    return encoded(left) == encoded(right)


def relative(name):
    require(type(name) is str and name and PurePosixPath(name).as_posix() == name
            and not PurePosixPath(name).is_absolute() and ".." not in name.split("/")
            and not any(c in name for c in "\\\r\n\0 \t"), "canonical relative source required")
    return name


def file_state(info):
    return tuple(getattr(info, key) for key in PHYSICAL)


def read(path, limit=16 << 20):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "canonical unaliased path")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
            "bounded single regular source")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "source changed before read")
        raw = stream.read(limit + 1)
        require(len(raw) == before.st_size and file_state(os.fstat(stream.fileno())) == file_state(before),
                "source changed during read")
    require(file_state(path.lstat()) == file_state(before), "source path changed during read")
    return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode),
                 "physical": dict(zip(PHYSICAL, file_state(before)))}


def read_file(path, limit=16 << 20):
    return read(path, limit)[0]


def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(["git", "--no-replace-objects", "--no-lazy-fetch",
                             "-C", str(root), *args], env=env,
                            capture_output=True, timeout=120)
    require(result.returncode == 0 and not result.stderr, "actual Git observation: " + repr(args))
    return result.stdout


def source_view(root, head):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root
            and re.fullmatch(r"[0-9a-f]{40}", head) is not None, "actual canonical root and commit")
    require(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
            and git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip() == head
            and git(root, "status", "--porcelain=v1", "--untracked-files=all") == b"",
            "actual clean checkout and expected HEAD")
    entries = {}
    for raw in git(root, "ls-tree", "-rz", "--full-tree", head).split(b"\0"):
        if not raw:
            continue
        header, name = raw.split(b"\t", 1)
        mode, kind, oid = header.decode().split()
        name = name.decode()
        require(kind == "blob" and mode in ("100644", "100755") and name not in entries,
                "ordinary complete genuine Git tree")
        entries[name] = (mode, oid)
    return {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "logical_index": identity(git(root, "ls-files", "--stage", "-z")),
            "flags": identity(git(root, "ls-files", "-v", "-z"))}, entries


def load_committed(root, head, relative_path, name):
    view, entries = source_view(root, head)
    require(relative_path in SOURCES, "undeclared executable source")
    raw, before = committed(root, entries, relative_path)
    module = types.ModuleType(name)
    module.__file__ = str(Path(root) / relative_path)
    module.__package__ = ""
    exec(compile(raw, module.__file__, "exec", dont_inherit=True), module.__dict__)
    require(module.__file__ == str(Path(root) / relative_path)
            and committed(root, entries, relative_path) == (raw, before)
            and source_view(root, head)[0] == view, "fresh committed execution interval")
    return module


def caller_contract(raw):
    """Retain exact task-scan, whole-scan retry, deadline and pidfd ownership code."""
    scans = re.findall(rb"(?ms)^        fn child_ids\(deadline: Instant\) -> Result<\(BTreeSet<u32>, bool\)> \{\n.*?^        \}\n", raw)
    require(len(scans) == 1, "one ordinary child-list scan required")
    original_cfg = (b'                #[cfg(not(all(\n'
                    b'                    feature = "worker-proc-children-candidate",\n'
                    b'                    worker_proc_children_hia\n'
                    b'                )))]\n')
    selected = (b'                #[cfg(all(feature = "worker-proc-children-candidate", worker_proc_children_hia))]\n'
                b'                children.extend(super::super::native_proc_children::parse(&bytes)?);\n')
    require(scans[0].count(original_cfg) == scans[0].count(selected) == 1,
            "exact selected native call and original cfg required")
    restored = scans[0].replace(original_cfg, b"").replace(selected, b"")
    require(identity(restored)["sha256"] == CHILD_SCAN_SHA256,
            "original child scan, reader, NotFound or deadline handling changed")
    owners = []
    for name in ("vanished_after_pidfd_srch", "retry_malformed_proc_numbers", "reap", "reap_one_complete_scan"):
        found = re.findall(rb"(?ms)^        (?:pub\(super\) )?fn " + name.encode() + rb"\(.*?^        \}\n", raw)
        require(len(found) == 1, "one original ownership function required: " + name)
        owners.append(found[0])
    require(identity(b"".join(owners))["sha256"] == OWNERSHIP_SHA256,
            "original complete-scan retry, deadline or pidfd ownership changed")
    return {"original_child_scan_sha256": CHILD_SCAN_SHA256, "original_ownership_sha256": OWNERSHIP_SHA256}


def inspect_archive(raw):
    require(identity(raw) == ARCHIVE and raw.startswith(b"!<arch>\n"), "actual qualified complete AArch64 archive")
    members = {}
    offset = 8
    symbols = 0
    while offset < len(raw):
        header = raw[offset:offset + 60]
        require(len(header) == 60 and header[58:] == b"\x60\n", "complete ordinary ar header")
        name = header[:16].decode("ascii").rstrip(" ")
        size = int(header[48:58].decode("ascii").strip())
        body = raw[offset + 60:offset + 60 + size]
        require(len(body) == size and size >= 0, "complete ordinary ar member")
        if name == "/":
            symbols += 1
        else:
            require(name.endswith("/") and name[:-1] in MEMBERS and name[:-1] not in members,
                    "exact two-object member names")
            key = name[:-1]
            require(identity(body) == MEMBERS[key] and body[:7] == b"\x7fELF\x02\x01\x01"
                    and struct.unpack_from("<H", body, 18)[0] == 183, "full actual AArch64 member identity")
            members[key] = body
        offset += 60 + size + (size % 2)
    require(offset == len(raw) and symbols == 1 and tuple(members) == tuple(MEMBERS),
            "complete two-member archive and single symbol table")
    return {"archive": dict(ARCHIVE), "members": {n: identity(b) for n, b in members.items()},
            "target": TARGET, "public_symbol": PUBLIC, "borrowed_symbol": BORROWED}



def read_roster(path):
    """Parse only literal data; the source list cannot execute Python."""
    raw, physical = read(path)
    tree = ast.parse(raw, filename=str(path))
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue
        require(isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name), "literal roster assignments only")
        name = node.targets[0].id
        require(name not in values, "duplicate literal roster field")
        for literal in ast.walk(node.value):
            if isinstance(literal, ast.Dict):
                keys = []
                for key in literal.keys:
                    require(isinstance(key, ast.Constant) and type(key.value) is str,
                            "literal dictionary keys must be explicit strings")
                    keys.append(key.value)
                require(len(keys) == len(set(keys)), "duplicate nested literal dictionary key")
        values[name] = ast.literal_eval(node.value)
    require(set(values) == {"SCHEMA", "FROZEN", "SOURCES", "SOURCE_MODES",
                            "CURRENT_CALLERS", "SOURCE_EPOCH", "OWN"}, "complete explicit roster fields")
    require(values["SCHEMA"] == "trnm.worker-child-aarch64-main-roster.v1"
            and type(values["FROZEN"]) is bool, "roster version and exact frozen state")
    names = values["SOURCES"]
    require(type(names) is tuple and 54 < len(names) <= 2048
            and names == tuple(sorted(set(names)))
            and all(relative(name) == name for name in names)
            and set(RETAINED_SOURCES) <= set(names) and set(PREVIOUS_OWN) <= set(names)
            and not set(OUTPUTS) & set(names),
            "complete sorted old-plus-current acyclic source roster")
    modes = values["SOURCE_MODES"]
    require(type(modes) is dict and set(modes) == set(names)
            and all(type(v) is int and v in (0o600, 0o644, 0o755) for v in modes.values()),
            "complete exact source permissions")
    require(values["OWN"] == OWN and set(OWN) <= set(names), "all new execution source leaves")
    callers = values["CURRENT_CALLERS"]
    require(type(callers) is dict and set(callers) == set(CALLERS), "all three finite composed callers")
    for row in [*callers.values(), values["SOURCE_EPOCH"]]:
        require(type(row) is dict and set(row) == {"bytes", "sha256"}
                and type(row["bytes"]) is int and 0 <= row["bytes"] <= 16 << 20
                and type(row["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
                "typed fixed source identity")
    return values, raw, physical

def source_names(root):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root
            and Path(__file__).resolve(strict=True) == root / PREFIX / "publish.py",
            "source roster belongs to the actual current namespace")
    value, raw, _ = read_roster(root / PREFIX / "source_roster.py")
    require(value["FROZEN"] is True and raw == ROSTER_BYTES,
            "combined source roster remains explicitly UNFROZEN")
    return value["SOURCES"]

def held_committed(root, entries, name, mode):
    name = relative(name)
    require(type(mode) is int and mode in (0o600, 0o644, 0o755), "exact declared source mode")
    raw, row = read(Path(root) / name)
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    git_mode = "100755" if mode == 0o755 else "100644"
    require(entries.get(name) == (git_mode, blob) and row["mode"] == mode,
            "actual committed source bytes/mode/executable class: " + name)
    return raw, row

def committed(root, entries, name):
    require(name in SOURCE_MODES or name in OUTPUTS, "undeclared source or publication input")
    return held_committed(root, entries, name, SOURCE_MODES[name] if name in SOURCE_MODES else 0o644)

def loader_sources(raw):
    found = re.findall(rb"\bconst\s+SOURCES\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(found) == 1, "one literal combined native loader roster")
    body = found[0].decode()
    require(re.fullmatch(r'(?:\s*"[a-zA-Z0-9_./-]+"\s*,)*\s*', body), "literal native source names")
    names = tuple(relative(n) for n in re.findall(r'"([^"]+)"', body))
    require(names == SOURCES, "complete combined native loader input roster")
    modes = re.findall(rb"\bconst\s+SOURCE_MODES\s*:\s*&\[u32\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(modes) == 1 and re.fullmatch(rb"(?:\s*0o[0-7]{3}\s*,)*\s*", modes[0]),
            "literal exact loader permission roster")
    actual_modes = tuple(int(n, 8) for n in re.findall(rb"0o([0-7]{3})", modes[0]))
    require(actual_modes == tuple(SOURCE_MODES[n] for n in SOURCES), "complete loader source permissions")
    pins = re.findall(rb"\bconst\s+CURRENT_CALLERS\s*:\s*&\[\(&str,\s*usize,\s*&str\)\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(pins) == 1, "one exact finite caller pin set")
    literal = re.compile(rb'\(\s*"([a-zA-Z0-9_./-]+)"\s*,\s*([0-9]+)\s*,\s*"([0-9a-f]{64})"\s*,?\s*\)\s*,')
    rows = literal.findall(pins[0])
    require(literal.sub(b"", pins[0]).strip() == b"" and len(rows) == 3,
            "literal unique current caller identities")
    actual = {name.decode(): {"bytes": int(size), "sha256": sha.decode()} for name, size, sha in rows}
    require(len(actual) == 3 and same(actual, CURRENT_CALLERS), "finite current caller pins differ")
    for constant, expected in (
            ("SOURCE_EPOCH_BYTES", str(SOURCE_EPOCH["bytes"])),
            ("SOURCE_EPOCH_SHA256", '"' + SOURCE_EPOCH["sha256"] + '"')):
        item = re.findall(rb"\bconst\s+" + constant.encode() + rb"\s*:\s*[^=;]+\s*=\s*([^;]+);", raw)
        require(len(item) == 1 and item[0].strip().decode() == expected, "frozen source epoch loader identity")
    frozen = re.findall(rb"\bconst\s+SOURCE_EPOCH_FROZEN\s*:\s*bool\s*=\s*(true|false)\s*;", raw)
    require(frozen == [b"true" if ROSTER["FROZEN"] else b"false"], "loader and Python frozen state differ")
    path = re.findall(rb'\bconst\s+SOURCE_EPOCH_PATH\s*:\s*&str\s*=\s*"([^"]+)"\s*;', raw)
    require(path == [SOURCE_EPOCH_PATH.encode()] and SOURCE_EPOCH_PATH in SOURCES,
            "one fixed actual source epoch file path")
    return names

def exact_json(raw):
    def unique(pairs):
        value = dict(pairs)
        require(len(value) == len(pairs), "duplicate JSON result fields")
        return value
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))

def historical_s_admission(root):
    """The unchanged selector runs only in the genuine, clean S source domain."""
    root = Path(root)
    view, entries = source_view(root, S_HEAD)
    require(view["tree"] == S_TREE, "genuine complete S tree")
    names = tuple(sorted(set(RETAINED_SOURCES) | set(RETAINED_OUTPUTS)))
    captured = {name: held_committed(root, entries, name, 0o644) for name in names}
    require(identity(captured[RETAINED_PREFIX + "publish.py"][0]) == RETAINED_PUBLISHER,
            "unchanged S original publisher source")
    program = (
        "import json,pathlib,sys;root=pathlib.Path(sys.argv[1]);sys.path.insert(0,str(root));"
        "from hia.platform.worker_proc_children_aarch64_consumer_v1 import publish as p;"
        "assert pathlib.Path(p.__file__).resolve()==root/p.PREFIX/'publish.py';"
        "v=p.verify_existing(root,sys.argv[2]);"
        "print(json.dumps(v,sort_keys=True,allow_nan=False))")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("GIT_") and key not in ("PYTHONPATH", "PYTHONHOME")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
               GIT_TERMINAL_PROMPT="0", PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", LC_ALL="C")
    argv = [sys.executable, "-I", "-B", "-S", "-c", program, str(root), S_HEAD]
    process = subprocess.run(argv, cwd=root, env=env, capture_output=True, timeout=600)
    require(type(process.returncode) is int and process.returncode == 0
            and process.stderr == b"" and len(process.stdout) <= 16 << 20,
            "genuine unchanged S guard refused: " + process.stderr.decode(errors="replace")[:2048])
    value = exact_json(process.stdout)
    require(value["head"] == S_HEAD and value["tree"] == S_TREE
            and value["committed_sources_verified"] is True and value["committed_outputs_verified"] is True
            and value["native_execution_repeated_by_this_verifier"] is False
            and value["ordinary_worker_execution_claimed"] is False,
            "retained guard returned a different historical domain")
    require(same(value["sources"], {name: identity(captured[name][0]) for name in RETAINED_SOURCES})
            and same(value["source_modes"], {name: 0o644 for name in RETAINED_SOURCES})
            and same(value["outputs"], {name: identity(captured[name][0]) for name in RETAINED_OUTPUTS})
            and same(value["output_modes"], {name: 0o644 for name in RETAINED_OUTPUTS}),
            "complete unchanged S admission source/product map")
    require(same(value["native"], inspect_archive(bytes.fromhex(captured[RETAINED_OUTPUTS[1]][0].decode()))),
            "unchanged complete S machine evidence")
    for name, observed in captured.items():
        require(held_committed(root, entries, name, 0o644) == observed,
                "genuine S complete source/output physical interval")
    require(same(source_view(root, S_HEAD)[0], view), "genuine S HEAD/tree/index interval")
    return {"source_view": view, "source_states": {name: row[1] for name, row in captured.items()},
            "original_result": value,
            "execution": {"argv": argv, "cwd": str(root), "returncode": 0,
                          "stdout": identity(process.stdout), "stderr": identity(process.stderr),
                          "native_execution_repeated": False}}

def historical_s_unchanged(root, observation):
    root = Path(root)
    view, entries = source_view(root, S_HEAD)
    require(same(view, observation["source_view"]), "genuine S source view changed")
    for name, row in observation["source_states"].items():
        require(same(held_committed(root, entries, name, 0o644)[1], row),
                "genuine S source/output interval changed: " + name)


# Exact true K -> true J -> true b542 byte inverse for the new S consumer only.
# This is a source-only candidate. Existing S guard and all historical files stay unchanged.
K_TASK_DIRECTORY_CALLER = {'bytes': 39136, 'sha256': '71a192787e51786443e028d733899de7873fdd1c5e2bfe4f057a96024a499976'}
TASK_DIRECTORY_INVERSE = ({'edits': [{'count': 1, 'new': '#[cfg(all(\n    feature = "worker-task-directory-candidate",\n    worker_task_directory_hia,\n    not(worker_task_directory_aarch64_hia)\n))]\n#[path = "command_runtime_task_directory_hia.rs"]\nmod native_task_directory;\n\n#[cfg(all(\n    feature = "worker-task-directory-candidate",\n    worker_task_directory_aarch64_hia\n))]\n#[path = "command_runtime_task_directory_aarch64_hia.rs"]\nmod native_task_directory;\n', 'old': '#[cfg(all(feature = "worker-task-directory-candidate", worker_task_directory_hia))]\n#[path = "command_runtime_task_directory_hia.rs"]\nmod native_task_directory;\n'}], 'prior': {'bytes': 38894, 'sha256': '6df142741a6c157e6f5b1d727d7a04c234fc1d97f366a7c865a153f528f164d0'}, 'prior_path': 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs'}, {'edits': [{'new': '        #[cfg(test)]\n        mod children_selection_tests {\n            include!("command_runtime_proc_children_tests.rs");\n        }\n\n        #[cfg(all(\n            test,\n            feature = "worker-task-directory-candidate",\n            worker_task_directory_hia\n        ))]\n        mod task_directory_tests {\n            include!("command_runtime_task_directory_tests.rs");\n        }\n\n        #[cfg(test)]\n', 'old': '        #[cfg(test)]\n        mod children_selection_tests {\n            include!("command_runtime_proc_children_tests.rs");\n        }\n\n        #[cfg(test)]\n'}, {'new': '        use std::os::fd::AsFd;\n\n        fn child_ids(deadline: Instant) -> Result<(BTreeSet<u32>, bool)> {\n            #[cfg(all(\n                feature = "worker-task-directory-candidate",\n                worker_task_directory_hia\n            ))]\n            use super::super::native_task_directory::read_dir as task_directory_entries;\n            #[cfg(not(all(\n                feature = "worker-task-directory-candidate",\n                worker_task_directory_hia\n            )))]\n            use std::fs::read_dir as task_directory_entries;\n            let mut children = BTreeSet::new();\n            let mut changed_tasks = false;\n            for task in task_directory_entries("/proc/self/task")? {\n                anyhow::ensure!(\n                    Instant::now() < deadline,\n                    "worker descendant cleanup deadline"\n', 'old': '        use std::os::fd::AsFd;\n\n        fn child_ids(deadline: Instant) -> Result<(BTreeSet<u32>, bool)> {\n            let mut children = BTreeSet::new();\n            let mut changed_tasks = false;\n            for task in fs::read_dir("/proc/self/task")? {\n                anyhow::ensure!(\n                    Instant::now() < deadline,\n                    "worker descendant cleanup deadline"\n'}, {'new': '//! M10: the one bounded child-process collector used by the real Worker CLI.\nuse anyhow::Result;\nuse std::{process::Output, time::Duration};\n\n#[cfg(all(feature = "worker-task-directory-candidate", worker_task_directory_hia))]\n#[path = "command_runtime_task_directory_hia.rs"]\nmod native_task_directory;\n\n#[cfg(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia))]\n#[path = "command_runtime_bounded_read_hia.rs"]\n', 'old': '//! M10: the one bounded child-process collector used by the real Worker CLI.\nuse anyhow::Result;\nuse std::{process::Output, time::Duration};\n\n#[cfg(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia))]\n#[path = "command_runtime_bounded_read_hia.rs"]\n'}], 'prior': {'bytes': 38028, 'sha256': '81980008046edffeaef8d1a3f97ba5e3dc2a57135a18d98ab3eb8e41581f31d2'}})

def task_directory_caller_contract(raw):
    require(type(raw) is bytes and identity(raw) == K_TASK_DIRECTORY_CALLER,
            "exact genuine K composed caller")
    restored = raw
    for level, relation in enumerate(TASK_DIRECTORY_INVERSE):
        for edit in reversed(relation["edits"]):
            old, new = edit["old"].encode(), edit["new"].encode()
            require(set(edit) == ({"old", "new", "count"} if level == 0 else {"old", "new"}),
                    "exact original TaskDirectory edit schema")
            count = edit["count"] if level == 0 else 1
            require(type(count) is int and count == 1
                    and restored.count(new) == 1, "exact TaskDirectory inverse occurrence")
            restored = restored.replace(new, old, 1)
        require(identity(restored) == relation["prior"], "whole genuine TaskDirectory prior")
    return caller_contract(restored)


def snapshot(root, head, baseline_root, source_parent_root, incoming_root,
             publication_parent_root, subreaper_root, *, bounded_root, arm_child_root,
             subreaper_parent_root, node_parent_root, predecessor_root):
    root = Path(root)
    names = source_names(root)
    predecessor_view, _ = source_view(Path(predecessor_root), PREDECESSOR_HEAD)
    require(predecessor_view["tree"] == PREDECESSOR_TREE, "genuine fixed source predecessor tree")
    view, entries = source_view(root, head)
    captured = {name: committed(root, entries, name) for name in names}
    require(captured[PREFIX + "publish.py"] == (LOADED_SOURCE_BYTES, LOADED_SOURCE_PHYSICAL),
            "loaded publisher physical interval changed")
    require(captured[PREFIX + "source_roster.py"] == (ROSTER_BYTES, ROSTER_PHYSICAL),
            "loaded complete roster physical interval changed")
    loader_sources(captured[LOADER][0])
    require(same({name: identity(captured[name][0]) for name in CALLERS}, CURRENT_CALLERS),
            "current callers differ from the reviewed finite composition")
    for name, wanted in SELECTOR_PINS.items():
        if name != CRATE + "build.rs":
            require(captured[name][1]["sha256"] == wanted,
                    "retained original selector or binding changed: " + name)
    task_directory_caller_contract(captured[CALLER][0])
    history = load_committed(root, head, HISTORY_MODULE, "_current_main_arm_source_history")
    args = (root, head, Path(baseline_root), Path(source_parent_root), Path(incoming_root),
            Path(publication_parent_root), Path(subreaper_root))
    kwargs = {"bounded_root": Path(bounded_root), "arm_child_root": Path(arm_child_root),
              "subreaper_parent_root": Path(subreaper_parent_root), "node_parent_root": Path(node_parent_root),
              "predecessor_root": Path(predecessor_root)}
    historical = history.prepare_record(*args, **kwargs)
    contract = historical["view"]["source_contract"]
    require(contract["committed_source_verified"] is True
            and contract["all_four_source_ancestors_verified"] is True
            and same(contract["transition_identity"], SOURCE_EPOCH)
            and contract["roots"]["S"] == str(Path(arm_child_root))
            and contract["roots"]["predecessor"] == str(Path(predecessor_root))
            and contract["genuine_predecessor_verified"] is True,
            "complete exact current eleven-root source epoch")
    history_names = tuple(history.source_names(root))
    require(set(names) == set(RETAINED_SOURCES) | set(PREVIOUS_OWN) | set(OWN) | set(history_names),
            "old 54 and seven, actual complete history and all new executed sources")
    require(set(contract["current_sources"]) == set(history_names)
            and same(contract["current_sources"], {name: {key: captured[name][1][key]
                 for key in ("bytes", "sha256", "mode")} for name in history_names}),
            "full captured current sources equal genuine epoch admission")
    old_s = historical_s_admission(Path(arm_child_root))
    require(same(source_view(root, head)[0], view), "current admission Git interval")
    for name, observed in captured.items():
        require(committed(root, entries, name) == observed, "current admission source interval: " + name)
    return {"source_view": view, "entries": entries, "captured": captured,
            "history_module": history, "history_args": args, "history_kwargs": kwargs,
            "source_contract": historical["view"],
            "actual_source_contract_observation": historical["actual_source_contract_observation"],
            "retained_s": old_s, "predecessor_view": predecessor_view}

def unchanged(root, head, captured):
    require(same(source_view(root, head)[0], captured["source_view"]), "current source HEAD/tree/index interval")
    for name, value in captured["captured"].items():
        require(committed(root, captured["entries"], name) == value,
                "complete current source physical interval: " + name)
    captured["history_module"].verify_view(*captured["history_args"],
        view=captured["source_contract"], **captured["history_kwargs"])
    historical_s_unchanged(captured["history_kwargs"]["arm_child_root"], captured["retained_s"])
    require(same(source_view(captured["history_kwargs"]["predecessor_root"], PREDECESSOR_HEAD)[0],
                 captured["predecessor_view"]), "genuine predecessor source Git interval")

def manifest_bytes(sources, archive):
    require(ROSTER["FROZEN"] is True, "combined source roster remains explicitly UNFROZEN")
    require(tuple(sources) == SOURCES, "manifest exact complete source roster/order")
    for name, row in sources.items():
        require(type(row) is dict and set(row) == {"bytes", "sha256", "mode"}
                and type(row["bytes"]) is int and 0 <= row["bytes"] <= 16 << 20
                and type(row["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
                and type(row["mode"]) is int and row["mode"] == SOURCE_MODES[name],
                "typed whole source and exact permission")
    require(same({name: {key: sources[name][key] for key in ("bytes", "sha256")}
                  for name in CALLERS}, CURRENT_CALLERS), "exact finite caller identities")
    inspect_archive(archive)
    rows = ["trnm-worker-proc-children-aarch64-main-direct-v1", "backend " + BACKEND,
            f"source-epoch {SOURCE_EPOCH['bytes']} {SOURCE_EPOCH['sha256']}",
            f"archive {ARCHIVE['bytes']} {ARCHIVE['sha256']}"]
    rows.extend(f"source {row['bytes']} {row['sha256']} {row['mode']:04o} {name}"
                for name, row in sources.items())
    return ("\n".join(rows) + "\n").encode()

def verify_existing(root, head, baseline_root, source_parent_root, incoming_root,
                    publication_parent_root, subreaper_root, *, bounded_root, arm_child_root,
                    subreaper_parent_root, node_parent_root, predecessor_root):
    root = Path(root)
    snap = snapshot(root, head, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root,
        subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root,
        predecessor_root=predecessor_root)
    output = {name: committed(root, snap["entries"], name) for name in OUTPUTS}
    encoded_archive = output[HEX][0]
    require(len(encoded_archive) == ARCHIVE["bytes"] * 2
            and re.fullmatch(rb"[0-9a-f]+", encoded_archive), "canonical complete archive hex")
    archive = bytes.fromhex(encoded_archive.decode("ascii"))
    source_rows = {name: {key: value[1][key] for key in ("bytes", "sha256", "mode")}
                   for name, value in snap["captured"].items()}
    require(output[MANIFEST][0] == manifest_bytes(source_rows, archive),
            "complete current source/epoch/archive publication")
    unchanged(root, head, snap)
    for name, row in output.items():
        require(committed(root, snap["entries"], name) == row, "complete committed product physical interval")
    return {"sources": {name: {key: row[key] for key in ("bytes", "sha256")} for name, row in source_rows.items()},
            "source_modes": {name: row["mode"] for name, row in source_rows.items()},
            "outputs": {name: identity(row[0]) for name, row in output.items()},
            "output_modes": {name: row[1]["mode"] for name, row in output.items()},
            "native": inspect_archive(archive), "head": head, "tree": snap["source_view"]["tree"],
            "source_epoch": SOURCE_EPOCH, "source_contract": snap["source_contract"],
            "retained_s_guard": snap["retained_s"], "committed_sources_verified": True,
            "committed_outputs_verified": True, "native_execution_repeated_by_this_verifier": False,
            "ordinary_worker_execution_claimed": False}

def build(root, head, baseline_root, source_parent_root, incoming_root,
          publication_parent_root, subreaper_root, compiler, output, *, bounded_root,
          arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    root, compiler, out = Path(root), Path(compiler), Path(output)
    require(platform.system() == "Linux" and platform.machine() == "aarch64",
            "actual native Linux AArch64 producer")
    require(out.is_absolute() and out.resolve(strict=False) == out and not out.exists()
            and not out.is_relative_to(root) and not out.is_relative_to(compiler),
            "fresh external output; source checkout is never written")
    snap = snapshot(root, head, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root,
        subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root,
        predecessor_root=predecessor_root)
    out.mkdir()
    report = {"schema": "trnm.worker-child-aarch64-main.publication.v1",
              "status": "FAIL", "head": head, "installed": False,
              "ordinary_worker_qualified": False, "production_activation": False}
    try:
        qualifier = load_committed(root, head, CALLABLE + "qualify.py", "_committed_combined_arm_callable")
        qualification = qualifier.qualify(root, head, compiler, out / "callable")
        require(qualification["status"] == "PASS_ACTUAL_AARCH64_CALLABLE"
                and qualification["candidate_source_committed"] is True
                and same(qualification["retained_six_methods"],
                    {"tests": 6, "failures": 0, "errors": 0, "skipped": 0}),
                "actual committed current callable and original six methods")
        producer_raw = read_file(out / "callable/native/result.json")
        native = exact_json(producer_raw)
        require(native["candidate_source_committed"] is True
                and same(native["source_view"], snap["source_view"])
                and same(qualification["source_view"], snap["source_view"]),
                "actual current callable source domain")
        for name, row in native["source_map"].items():
            require(name in snap["captured"] and same(row, {key: snap["captured"][name][1][key]
                    for key in ("bytes", "sha256", "mode")}), "undeclared actual callable production input")
        for name, row in qualification["qualification_sources"].items():
            require(name in snap["captured"] and same(row, snap["captured"][name][1]),
                    "undeclared actual callable qualification input")
        archive = read_file(out / "callable/native/libtrnm_worker_proc_children_hia.a")
        sources = {name: {key: value[1][key] for key in ("bytes", "sha256", "mode")}
                   for name, value in snap["captured"].items()}
        files = {MANIFEST: manifest_bytes(sources, archive), HEX: archive.hex().encode()}
        folder = out / "publication"; folder.mkdir()
        for name, raw in files.items():
            path = folder / Path(name).name
            with path.open("xb") as stream:
                stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
            require(read_file(path) == raw, "whole external candidate readback")
        unchanged(root, head, snap)
        report.update(status="PASS_CURRENT_MAIN_CALLABLE_AND_EXTERNAL_PUBLICATION",
            source_view=snap["source_view"], source_epoch=SOURCE_EPOCH,
            source_contract=snap["source_contract"],
            actual_source_contract_observation=snap["actual_source_contract_observation"],
            retained_s_guard=snap["retained_s"],
            sources={name: {key: row[key] for key in ("bytes", "sha256")} for name, row in sources.items()},
            source_modes={name: row["mode"] for name, row in sources.items()},
            source_physical={name: value[1] for name, value in snap["captured"].items()},
            outputs={name: identity(raw) for name, raw in files.items()}, native=inspect_archive(archive),
            callable_result={"path": "callable/native/result.json", **identity(producer_raw)},
            callable_qualification={"path": "callable/report.json", **identity(read_file(out / "callable/report.json"))},
            actual_callable_executed=True, source_interval_unchanged=True)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        (out / "result.json").write_bytes(encoded(report))

def add_source_arguments(parser):
    for name in ("baseline-root", "source-parent-root", "incoming-root", "publication-parent-root",
                 "subreaper-root", "bounded-root", "arm-child-root", "subreaper-parent-root", "node-parent-root", "predecessor-root"):
        parser.add_argument("--" + name, required=True, type=Path)

def source_arguments(args):
    return {name: getattr(args, name) for name in (
        "baseline_root", "source_parent_root", "incoming_root", "publication_parent_root", "subreaper_root",
        "bounded_root", "arm_child_root", "subreaper_parent_root", "node_parent_root", "predecessor_root")}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--head", required=True)
    parser.add_argument("--compiler", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    add_source_arguments(parser)
    args = parser.parse_args()
    result = build(args.root, args.head, compiler=args.compiler, output=args.output, **source_arguments(args))
    print(json.dumps({"status": result["status"], "result": str(args.output / "result.json")}))


LOADED_SOURCE_BYTES, LOADED_SOURCE_PHYSICAL = read(Path(__file__).resolve())
ROSTER, ROSTER_BYTES, ROSTER_PHYSICAL = read_roster(Path(__file__).with_name("source_roster.py"))
SOURCES = ROSTER["SOURCES"]
SOURCE_MODES = ROSTER["SOURCE_MODES"]
CURRENT_CALLERS = ROSTER["CURRENT_CALLERS"]
SOURCE_EPOCH = ROSTER["SOURCE_EPOCH"]

if __name__ == "__main__":
    main()
