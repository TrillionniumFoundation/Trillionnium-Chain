"""Emit the retained HIA proc parser and bind its ordinary Worker caller inputs."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import stat
import subprocess
import tempfile

from hia.platform.worker_proc_children_callable_v1 import static_build as native

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/worker_proc_children_consumer_v1/"
CRATE = "trillionnium/crates/trnm-worker-agent/"
LOADER = CRATE + "build_worker_proc_children.rs"
CALLER = CRATE + "src/command_runtime_exec.rs"
NATIVE = CRATE + "native/"
MANIFEST = "worker_proc_children_selfhost.manifest"
HEX = "worker_proc_children_selfhost.hex"
OUTPUTS = (MANIFEST, HEX)
COMPILER = {"bytes": 673903, "sha256": native.COMPILER_SHA256}
ARCHIVE = {"bytes": 55030, "sha256": "6ac2935e5cd07495d191b5299415db355dc1ca2c754c15a731da3ec067be04a5"}
TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
CHILD_SCAN_SHA256 = "0d5cb1268dbd2f82bb2f970f78a244b0734cac9ef40133d72c4119f38201b6a1"
OWNERSHIP_SHA256 = "19e624a2ea720fab35ff56942cd9e8202f5dbc82c99474ddc112eb0245a448d3"
SOURCES = tuple(sorted(set(native.ROSTER) | {
    ".github/workflows/hia-worker-proc-children-v1.yml",
    PREFIX + "publish.py", PREFIX + "qualify.py", PREFIX + "CONTRACT.md",
    "hia/tests/test_worker_proc_children_consumer.py",
    "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
    CRATE + "Cargo.toml", CRATE + "build.rs", LOADER, CRATE + "src/main.rs",
    CRATE + "src/command_runtime_proc_children_hia.rs",
    CRATE + "src/command_runtime_proc_children_tests.rs",
}))


def require(ok, message):
    if not ok:
        raise ValueError("Worker proc publication: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def relative(name):
    require(type(name) is str and name and PurePosixPath(name).as_posix() == name
            and not PurePosixPath(name).is_absolute() and ".." not in name.split("/")
            and not any(char in name for char in "\\\r\n\0 \t"), "noncanonical relative input")
    return name


def file_state(info):
    return tuple(getattr(info, key) for key in ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid",
                                               "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def read_file(path, limit=16 << 20):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "noncanonical or linked input")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
            "bounded single regular file required")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "input changed before read")
        raw = stream.read(limit + 1)
        require(len(raw) == before.st_size and len(raw) <= limit, "input extent changed")
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "input changed during read")
    require(file_state(path.lstat()) == file_state(before), "input path changed during read")
    return raw


def loader_sources(raw):
    matches = re.findall(rb"\bconst\s+SOURCES\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(matches) == 1, "one literal loader source roster required")
    text = matches[0].decode("utf-8")
    require(re.fullmatch(r'(?:\s*"[a-zA-Z0-9_./-]+"\s*,)*\s*', text) is not None,
            "loader source roster contains nonliteral tokens")
    names = tuple(relative(name) for name in re.findall(r'"([^"]+)"', text))
    require(names == SOURCES and len(names) == 32, "exact sorted 32-input loader roster required")
    require(not set(names).intersection(NATIVE + name for name in OUTPUTS), "publication cannot bind itself")
    return names


def source_names(root=ROOT):
    root = Path(root)
    names = loader_sources(read_file(root / LOADER))
    require(set(native.source_map(root)) <= set(names), "retained callable input was omitted")
    caller_contract(read_file(root / CALLER))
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
                b'                {\n'
                b'                    children.extend(super::super::native_proc_children::parse(&bytes)?);\n'
                b'                }\n')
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


def capture(root, names):
    return {name: identity(read_file(Path(root) / relative(name))) for name in names}


def source_modes(root, names):
    modes = {name: stat.S_IMODE((Path(root) / name).lstat().st_mode) for name in names}
    require(set(modes.values()) <= {0o644, 0o755}, "source mode is not a Git regular-file mode")
    return modes


def archive_member(raw):
    require(raw.startswith(b"!<arch>\n"), "native artifact is not an archive")
    offset, members = 8, []
    while offset < len(raw):
        member_offset = offset
        header = raw[offset:offset + 60]
        require(len(header) == 60 and header[58:] == b"`\n", "malformed archive member header")
        length = header[48:58].strip()
        require(length.isdigit(), "malformed archive member size")
        size = int(length); name = header[:16].decode("ascii").rstrip(); offset += 60
        require(offset + size <= len(raw), "truncated archive member")
        body = raw[offset:offset + size]; offset += size
        if size % 2:
            require(raw[offset:offset + 1] == b"\n", "noncanonical archive padding")
            offset += 1
        members.append((name, body, member_offset))
        require(len(members) <= 3, "unexpected archive member")
    require(offset == len(raw) and [row[0] for row in members] == ["/", "//", "/0"],
            "exact GNU long-name archive member roster required")
    index = members[0][1]
    require(len(index) >= 8 and int.from_bytes(index[:4], "big") == 1
            and int.from_bytes(index[4:8], "big") == members[2][2]
            and index[8:].rstrip(b"\0") == native.SYMBOL.encode("ascii"),
            "archive symbol index differs")
    require(members[1][1] == (native.MEMBER + "/\n").encode("ascii"), "archive long-name table differs")
    return members[2][1]


def inspect_archive(raw):
    require(identity(raw) == ARCHIVE, "qualified native archive bytes differ")
    obj = archive_member(raw)
    code = native.elf_object(obj, native.SYMBOL)
    return {"archive": identity(raw), "object": identity(obj), "text": identity(code),
            "symbol": native.SYMBOL, "member": native.MEMBER, "undefined_imports": [], "relocations": 0}


def manifest_bytes(sources, archive):
    require(tuple(sources) == SOURCES, "manifest source roster or order differs")
    for value in sources.values():
        require(set(value) == {"bytes", "sha256"} and type(value["bytes"]) is int
                and 0 <= value["bytes"] <= 16 << 20
                and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None,
                "manifest source identity is malformed")
    observed = inspect_archive(archive)["archive"]
    rows = ["trnm-worker-proc-children-selfhost-v1", "compiler " + COMPILER["sha256"],
            f"archive {observed['bytes']} {observed['sha256']}"]
    rows.extend(f"source {value['bytes']} {value['sha256']} {name}" for name, value in sources.items())
    return ("\n".join(rows) + "\n").encode()


def verify_existing(root=ROOT):
    root = Path(root); names = source_names(root)
    sources = capture(root, names); modes = source_modes(root, names)
    raw = read_file(root / NATIVE / HEX)
    require(len(raw) == ARCHIVE["bytes"] * 2 and re.fullmatch(rb"[0-9a-f]+", raw) is not None,
            "noncanonical archive hex")
    archive = bytes.fromhex(raw.decode("ascii"))
    require(read_file(root / NATIVE / MANIFEST) == manifest_bytes(sources, archive),
            "published source/archive manifest differs")
    require(capture(root, names) == sources and source_modes(root, names) == modes,
            "source changed during publication readback")
    return {"sources": sources, "source_modes": modes, "native": inspect_archive(archive),
            "outputs": {NATIVE + name: identity(read_file(root / NATIVE / name)) for name in OUTPUTS}}


def previous_files(root, names):
    result = {}
    for name in names:
        path = Path(root) / relative(name)
        result[name] = read_file(path) if path.exists() or path.is_symlink() else None
    return result


def install_files(root, files, baseline):
    require(set(files) == set(baseline) == {NATIVE + name for name in OUTPUTS}, "publication output roster differs")
    root = Path(root); staged, installed = {}, []
    try:
        require(previous_files(root, files) == baseline, "publication changed before installation")
        for name, raw in files.items():
            path = root / name
            require(path.parent.resolve(strict=True) == path.parent and path.parent.is_dir(),
                    "noncanonical publication parent")
            descriptor, temporary = tempfile.mkstemp(prefix=".worker-proc-", dir=path.parent)
            staged[name] = Path(temporary)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
        require(previous_files(root, files) == baseline, "publication changed while staging")
        for name in files:
            require(previous_files(root, [name])[name] == baseline[name], "publication changed during installation")
            os.replace(staged[name], root / name); installed.append(name)
        require(previous_files(root, files) == files, "installed publication readback differs")
    except BaseException:
        for name in reversed(installed):
            path = root / name
            require(read_file(path) == files[name], "refusing rollback over concurrent publication change")
            if baseline[name] is None:
                path.unlink()
            else:
                descriptor, temporary = tempfile.mkstemp(prefix=".worker-proc-rollback-", dir=path.parent)
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(baseline[name]); stream.flush(); os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
                os.replace(temporary, path)
        raise
    finally:
        for path in staged.values():
            path.unlink(missing_ok=True)


def toolchain_identity():
    root = Path(os.environ["HIA_TOOLCHAIN_ROOT"]).absolute()
    require(root.resolve(strict=True) == root, "canonical pinned toolchain root required")
    head = subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), "status", "--porcelain=v1", "--untracked-files=no"])
    require(head == TOOLCHAIN and not dirty, "clean pinned f33d toolchain required")
    return {"path": str(root), "commit": head, "tracked_clean": True}


def build(output, compiler=None, *, install=False):
    out = Path(output).absolute()
    require(out.resolve() == out and not out.exists() and not out.is_symlink()
            and not out.is_relative_to(ROOT), "fresh canonical external publication output required")
    out.mkdir(parents=True)
    result = {"schema": "trnm.worker-proc-children-consumer.publication.v1", "status": "FAIL",
              "profile": "selfhost", "installed": False, "ordinary_worker_selected": False,
              "whole_worker_qualified": False, "production_activation": False}
    try:
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "native Linux x86_64 producer required")
        require(native.ROOT == ROOT, "callable producer belongs to another checkout")
        preflight = subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT,
                                   capture_output=True, timeout=120)
        for label in ("stdout", "stderr"):
            (out / ("preflight." + label + ".raw")).write_bytes(getattr(preflight, label))
        result["preflight"] = {"returncode": preflight.returncode}
        require(preflight.returncode == 0, "project preflight refused")
        names = source_names(); sources = capture(ROOT, names); modes = source_modes(ROOT, names)
        result.update(source_before=sources, source_modes_before=modes)
        compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).absolute()
        compiler_raw = read_file(compiler)
        require(identity(compiler_raw) == COMPILER, "sealed native compiler identity differs")
        toolchain = toolchain_identity()
        result.update(compiler={"path": str(compiler), **COMPILER}, toolchain=toolchain)
        baseline = previous_files(ROOT, (NATIVE + name for name in OUTPUTS))
        built = native.build(out / "native", compiler=compiler, root=ROOT)
        require(built["status"] == "PASS_STATIC_BUILD" and built["original_declarations_sha256"] == native.ORIGINAL_DECLARATIONS
                and built["ordinary_worker_selected"] is False, "retained callable emission differs")
        require(built["source_map"] == {name: sources[name] for name in native.ROSTER}, "callable source interval differs")
        archive = read_file(out / "native" / native.ARCHIVE)
        result["native"] = inspect_archive(archive)
        files = {NATIVE + MANIFEST: manifest_bytes(sources, archive), NATIVE + HEX: archive.hex().encode()}
        publication = out / "publication"; publication.mkdir()
        for name, raw in files.items():
            path = publication / Path(name).name; path.write_bytes(raw); path.chmod(0o644)
            require(read_file(path) == raw, "generated publication readback differs")
        result["original_builder_receipt"] = {"path": "native/result.json", **identity(read_file(out / "native/result.json"))}
        require(read_file(compiler) == compiler_raw and toolchain_identity() == toolchain, "compiler/toolchain interval changed")
        result.update(source_after=capture(ROOT, names), source_modes_after=source_modes(ROOT, names))
        require(result["source_after"] == sources and result["source_modes_after"] == modes, "source interval changed during emission")
        if install:
            install_files(ROOT, files, baseline)
            require(verify_existing()["sources"] == sources, "installed source binding differs")
            result["installed"] = True
        result.update(status="EMITTED_AND_VALIDATED_PROC_CHILDREN_ARCHIVE", outputs={name: identity(raw) for name, raw in files.items()})
        return result
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        (out / "result.json").write_bytes(encoded(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.output, args.compiler, install=args.install)
    print(json.dumps({"status": result["status"], "installed": result["installed"], "output": str(args.output)}))


if __name__ == "__main__":
    main()
