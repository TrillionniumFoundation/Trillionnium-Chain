"""Publish the explicit native AArch64 ordinary Worker child-parser inputs.

The retained x86_64 selector and both architecture-neutral Rust bindings remain
unchanged. This producer writes a fresh external candidate; it never edits a
source checkout or installs its outputs.
"""
from __future__ import annotations
import argparse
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

PREFIX = "hia/platform/worker_proc_children_aarch64_consumer_v1/"
ROOT = Path(__file__).resolve().parents[3]
CRATE = "trillionnium/crates/trnm-worker-agent/"
LOADER = CRATE + "build_worker_proc_children_aarch64.rs"
CALLER = CRATE + "src/command_runtime_exec.rs"
NATIVE = CRATE + "native/"
MANIFEST = NATIVE + "worker_proc_children_aarch64_direct.manifest"
HEX = NATIVE + "worker_proc_children_aarch64_direct.hex"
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
    LOADER: "1095df0dd63a36a0b7e8051f45311e9d0c93cd747ac07767450ec9ee7aed54e5",
    CRATE + "build_worker_proc_children.rs": "626bca500dea48e32960045cb72191b5a17b3a614208f4dabffadda923eb9fc5",
    "hia/platform/worker_proc_children_consumer_v1/binding.rs":
        "131d3784ce78cfe8e15f3413ff1b87f2cecbcf53133667fc93d6d080338f351d",
    "hia/platform/worker_proc_children_callable_v1/binding.rs":
        "131d3784ce78cfe8e15f3413ff1b87f2cecbcf53133667fc93d6d080338f351d",
}
SOURCES = (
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

def committed(root, entries, name):
    name = relative(name)
    raw, row = read(Path(root) / name)
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(entries.get(name) == ("100644", blob) and row["mode"] == 0o644,
            "actual committed non-executable source bytes/mode: " + name)
    return raw, row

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

def loader_sources(raw):
    found = re.findall(rb"\bconst\s+SOURCES\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(found) == 1, "one literal native loader roster")
    text = found[0].decode()
    require(re.fullmatch(r'(?:\s*"[a-zA-Z0-9_./-]+"\s*,)*\s*', text) is not None,
            "literal loader source records")
    names = tuple(relative(n) for n in re.findall(r'"([^"]+)"', text))
    require(names == SOURCES and len(names) == 54 and len(set(names)) == 54
            and not set(names).intersection(OUTPUTS), "complete sorted 54-input acyclic loader roster")
    return names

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


def snapshot(root, head):
    root = Path(root)
    require(Path(__file__).resolve(strict=True) == root / PREFIX / "publish.py",
            "publisher must execute its actual committed current path")
    view, entries = source_view(root, head)
    captured = {name: committed(root, entries, name) for name in SOURCES}
    require(loader_sources(captured[LOADER][0]) == SOURCES, "actual loader input roster")
    for name, wanted in SELECTOR_PINS.items():
        require(captured[name][1]["sha256"] == wanted, "explicit reviewed selector or retained binding changed: " + name)
    caller_contract(captured[CALLER][0])
    return view, entries, captured

def unchanged(root, head, view, entries, captured):
    require(source_view(root, head)[0] == view, "source HEAD/tree/index interval")
    for name, value in captured.items():
        require(committed(root, entries, name) == value, "complete source physical interval: " + name)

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

def manifest_bytes(sources, archive):
    require(tuple(sources) == SOURCES, "manifest exact source roster/order")
    for row in sources.values():
        require(type(row) is dict and set(row) == {"bytes", "sha256"}
                and type(row["bytes"]) is int and 0 <= row["bytes"] <= 16 << 20
                and type(row["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None,
                "typed source identity")
    inspect_archive(archive)
    rows = ["trnm-worker-proc-children-aarch64-direct-v1", "backend " + BACKEND,
            f"archive {ARCHIVE['bytes']} {ARCHIVE['sha256']}"]
    rows.extend(f"source {row['bytes']} {row['sha256']} {name}" for name, row in sources.items())
    return ("\n".join(rows) + "\n").encode()

def verify_existing(root, head):
    root = Path(root)
    view, entries, captured = snapshot(root, head)
    output = {name: committed(root, entries, name) for name in OUTPUTS}
    encoded_archive = output[HEX][0]
    require(len(encoded_archive) == ARCHIVE["bytes"] * 2
            and re.fullmatch(rb"[0-9a-f]+", encoded_archive) is not None, "canonical complete archive hex")
    archive = bytes.fromhex(encoded_archive.decode("ascii"))
    sources = {n: identity(v[0]) for n, v in captured.items()}
    require(output[MANIFEST][0] == manifest_bytes(sources, archive), "current source/archive publication")
    unchanged(root, head, view, entries, captured)
    for name, row in output.items():
        require(committed(root, entries, name) == row, "complete committed product interval")
    return {"sources": sources, "source_modes": {n: v[1]["mode"] for n, v in captured.items()},
            "outputs": {n: identity(v[0]) for n, v in output.items()},
            "output_modes": {n: v[1]["mode"] for n, v in output.items()},
            "native": inspect_archive(archive), "head": head, "tree": view["tree"],
            "committed_sources_verified": True, "committed_outputs_verified": True,
            "native_execution_repeated_by_this_verifier": False, "ordinary_worker_execution_claimed": False}

def build(root, head, compiler, output):
    root, compiler, out = Path(root), Path(compiler), Path(output)
    require(platform.system() == "Linux" and platform.machine() == "aarch64", "actual native Linux AArch64 producer")
    require(out.is_absolute() and out.resolve(strict=False) == out and not out.exists()
            and not out.is_relative_to(root) and not out.is_relative_to(compiler),
            "fresh external output; source checkout is never written")
    view, entries, captured = snapshot(root, head)
    out.mkdir()
    report = {"schema": "trnm.worker-proc-children-aarch64-consumer.publication.v1",
              "status": "FAIL", "head": head, "installed": False,
              "ordinary_worker_qualified": False, "production_activation": False}
    try:
        qualifier = load_committed(root, head, CALLABLE + "qualify.py", "_committed_arm_child_qualifier")
        qualification = qualifier.qualify(root, head, compiler, out / "callable")
        require(qualification["status"] == "PASS_ACTUAL_AARCH64_CALLABLE"
                and qualification["candidate_source_committed"] is True
                and same(qualification["retained_six_methods"],
                         {"tests": 6, "failures": 0, "errors": 0, "skipped": 0}),
                "actual committed callable and original six methods required")
        producer_raw = read_file(out / "callable/native/result.json")
        native = json.loads(producer_raw)
        require(native["candidate_source_committed"] is True and native["source_view"] == view
                and qualification["source_view"] == view, "actual callable source view")
        for name, row in native["source_map"].items():
            require(name in captured and same(row, {k: captured[name][1][k] for k in ("bytes", "sha256", "mode")}),
                    "undeclared callable production input")
        for name, row in qualification["qualification_sources"].items():
            require(name in captured and same(row, captured[name][1]), "undeclared callable qualification input")
        archive = read_file(out / "callable/native/libtrnm_worker_proc_children_hia.a")
        sources = {n: identity(v[0]) for n, v in captured.items()}
        files = {MANIFEST: manifest_bytes(sources, archive), HEX: archive.hex().encode()}
        folder = out / "publication"
        folder.mkdir()
        for name, raw in files.items():
            path = folder / Path(name).name
            with path.open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fchmod(stream.fileno(), 0o644)
                os.fsync(stream.fileno())
            require(read_file(path) == raw, "complete candidate publication readback")
        unchanged(root, head, view, entries, captured)
        report.update(status="PASS_CURRENT_COMMITTED_CALLABLE_AND_EXTERNAL_PUBLICATION",
                      source_view=view, sources=sources, source_modes={n: v[1]["mode"] for n, v in captured.items()},
                      source_physical={n: v[1] for n, v in captured.items()},
                      outputs={n: identity(v) for n, v in files.items()},
                      native=inspect_archive(archive),
                      callable_result={"path": "callable/native/result.json", **identity(producer_raw)},
                      callable_qualification={"path": "callable/report.json",
                                              **identity(read_file(out / "callable/report.json"))},
                      actual_callable_executed=True, source_interval_unchanged=True)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        (out / "result.json").write_bytes(encoded(report))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--head", required=True)
    parser.add_argument("--compiler", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = build(args.root, args.head, args.compiler, args.output)
    print(json.dumps({"status": result["status"], "result": str(args.output / "result.json")}))

if __name__ == "__main__":
    main()
