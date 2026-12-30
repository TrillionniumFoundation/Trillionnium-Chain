"""Publish the tested HIA ID callable for the ordinary Oracle source and feed validators."""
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

from hia.platform.oracle_id_callable_v1 import static_build as native

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/oracle_id_consumer_v1/"
CRATE = "trillionnium/crates/trnm-oracle/"
LOADER = CRATE + "build.rs"
CALLER = CRATE + "src/lib.rs"
ADAPTER = CRATE + "src/id_hia.rs"
NATIVE = CRATE + "native/"
MANIFEST = "oracle_id_selfhost.manifest"
HEX = "oracle_id_selfhost.hex"
OUTPUTS = (MANIFEST, HEX)
COMPILER = {"bytes": 673903, "sha256": native.COMPILER_SHA256}
ARCHIVE = {"bytes": 33998, "sha256": "e7bf3cd1ebe6ef98d9ab4bc82c2ff96d5d3d06d03793fa8e6d8c3db3c8d27502"}
TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
ORIGINAL_CRATE = {"bytes": 137263, "sha256": "44a3913d7cbf682912147ef41e7f8be53e6130c1219a65ff9e1440ac697621ad"}
ADAPTER_SHA256 = "bdb9739f5702d9ba472b7cc45d34bd8e7cf85e16e34435db969fcedd4e97b790"
SOURCES = tuple(sorted(set(native.ROSTER) | {
    PREFIX + "publish.py", PREFIX + "qualify.py", PREFIX + "CONTRACT.md",
    "hia/tests/test_oracle_id_consumer.py", LOADER, ADAPTER,
}))


def require(ok, message):
    if not ok:
        raise ValueError("Oracle ID publication: " + message)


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
    require(names == SOURCES and len(names) == 31, "exact sorted 31-input loader roster required")
    require(not set(names).intersection(NATIVE + name for name in OUTPUTS), "publication cannot bind itself")
    return names


def source_names(root=ROOT):
    root = Path(root)
    names = loader_sources(read_file(root / LOADER))
    require(set(native.source_map(root)) <= set(names), "retained callable input was omitted")
    caller_contract(read_file(root / CALLER))
    require(identity(read_file(root / ADAPTER))["sha256"] == ADAPTER_SHA256,
            "reviewed ordinary Oracle adapter changed")
    return names


def caller_contract(raw):
    """Invert only the explicit selection wiring and retain the whole Rust crate."""
    wiring = (
        b'\n#[cfg(all(feature = "oracle-id-candidate", not(oracle_id_hia)))]\n'
        b'compile_error!("oracle-id-candidate requires the validated native build profile");\n'
        b'#[cfg(all(oracle_id_hia, not(feature = "oracle-id-candidate")))]\n'
        b'compile_error!("oracle_id_hia requires oracle-id-candidate");\n'
        b'#[cfg(oracle_id_hia)]\n'
        b'mod id_hia;\n'
        b'#[cfg(oracle_id_hia)]\n'
        b'use id_hia::{feed as validate_canonical_feed_id, source as validate_canonical_source_id};\n'
    )
    require(raw.count(wiring) == 1, "one exact ordinary Oracle selection block required")
    restored = raw.replace(wiring, b"", 1)
    guard = b"#[cfg(not(oracle_id_hia))]\n"
    require(restored.count(guard) == 3, "three original declaration guards required")
    for name in ("contains_non_canonical_id_chars", "validate_canonical_source_id",
                 "validate_canonical_feed_id"):
        selected = guard + b"fn " + name.encode() + b"("
        require(restored.count(selected) == 1, "one original guarded declaration required")
        restored = restored.replace(selected, b"fn " + name.encode() + b"(", 1)
    require(identity(restored) == ORIGINAL_CRATE,
            "original whole Oracle crate, validation order or tests changed")
    return {"restored_original_crate": identity(restored),
            "original_declarations_sha256": native.ORIGINAL_DECLARATIONS}


def capture(root, names):
    return {name: identity(read_file(Path(root) / relative(name))) for name in names}


def source_modes(root, names):
    modes = {name: stat.S_IMODE((Path(root) / name).lstat().st_mode) for name in names}
    require(set(modes.values()) <= {0o644, 0o755}, "source mode is not a Git regular-file mode")
    return modes


def archive_member(raw):
    return native.archive_object(raw)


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
    rows = ["trnm-oracle-id-selfhost-v1", "compiler " + COMPILER["sha256"],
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
        if path.exists() or path.is_symlink():
            raw = read_file(path)
            require(stat.S_IMODE(path.lstat().st_mode) == 0o644,
                    "publication output mode must be 0644")
            result[name] = raw
        else:
            result[name] = None
    return result


def install_files(root, files, baseline, validate):
    require(set(files) == set(baseline) == {NATIVE + name for name in OUTPUTS},
            "publication output roster differs")
    require(callable(validate), "transactional publication validator required")
    root = Path(root)
    require(root.resolve(strict=True) == root and root.is_dir(), "canonical repository root required")
    crate = root / CRATE
    require(crate.resolve(strict=True) == crate and crate.is_dir(), "canonical existing crate required")
    parent = root / NATIVE
    staged, installed, created_parent, succeeded = {}, [], None, False
    try:
        require(previous_files(root, files) == baseline, "publication changed before installation")
        if not parent.exists() and not parent.is_symlink():
            parent.mkdir(mode=0o755)
            parent.chmod(0o755)
            observed = parent.lstat()
            created_parent = (observed.st_dev, observed.st_ino)
        require(parent.resolve(strict=True) == parent and parent.is_dir(),
                "noncanonical publication parent")
        for name, raw in files.items():
            path = root / name
            require(path.parent == parent, "publication leaves its declared native directory")
            descriptor, temporary = tempfile.mkstemp(prefix=".oracle-id-", dir=parent)
            staged[name] = Path(temporary)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
        require(previous_files(root, files) == baseline, "publication changed while staging")
        for name in files:
            require(previous_files(root, [name])[name] == baseline[name],
                    "publication changed during installation")
            os.replace(staged[name], root / name); installed.append(name)
        require(previous_files(root, files) == files, "installed publication readback differs")
        require(validate() is True, "complete transactional publication validation refused")
        succeeded = True
    except BaseException:
        for name in reversed(installed):
            path = root / name
            require(previous_files(root, [name])[name] == files[name],
                    "refusing rollback over concurrent publication change")
            if baseline[name] is None:
                path.unlink()
            else:
                descriptor, temporary = tempfile.mkstemp(prefix=".oracle-id-rollback-", dir=parent)
                temporary = Path(temporary)
                try:
                    with os.fdopen(descriptor, "wb") as stream:
                        stream.write(baseline[name]); stream.flush()
                        os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
                    os.replace(temporary, path)
                finally:
                    temporary.unlink(missing_ok=True)
        raise
    finally:
        for path in staged.values():
            path.unlink(missing_ok=True)
        if not succeeded and created_parent is not None and parent.exists() and not parent.is_symlink():
            observed = parent.lstat()
            if ((observed.st_dev, observed.st_ino) == created_parent and parent.is_dir()
                    and not any(parent.iterdir())):
                parent.rmdir()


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
    result = {"schema": "trnm.oracle-id-consumer.publication.v1", "status": "FAIL",
              "profile": "selfhost", "installed": False, "ordinary_oracle_selected": False,
              "whole_oracle_qualified": False, "production_activation": False}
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
                and built["ordinary_oracle_selected"] is False, "retained callable emission differs")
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
            def validate_installed():
                observed = verify_existing()
                require(observed["sources"] == sources and observed["source_modes"] == modes,
                        "installed source binding or modes differ")
                return True
            install_files(ROOT, files, baseline, validate_installed)
            result["installed"] = True
        result.update(status="EMITTED_AND_VALIDATED_ORACLE_ID_ARCHIVE", outputs={name: identity(raw) for name, raw in files.items()})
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
