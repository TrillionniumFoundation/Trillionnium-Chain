"""Emit and atomically publish the two real native ordinary-Node decisions."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/mempool_durable_node_v1/"
CRATE = "trillionnium/crates/trnm-mempool/"
LOADER = CRATE + "durable_build.rs"
NATIVE = CRATE + "native/"
MANIFEST = "mempool_durable_selfhost.manifest"
COMPILER = {"bytes": 673903, "sha256": "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"}
BASE = "d2fdf1054ac7ad6682b5bdc7c538be4971284d7a"
ORIGINAL_OWNER = "trillionnium/crates/trnm-pon-node/src/store/mempool.rs"
ORIGINAL_OWNER_SHA256 = "9fa3e45e78b637d75d0e1f21b3a93f2b0bf01d17eadde725274dfffd461ab62c"
PRODUCTS = {
    "batch": {"hex": "mempool_durable_batch_selfhost.hex", "member": "mempool_batch.o",
              "symbol": "trnm_mempool_durable_batch_hia_v1", "bytes": 25122,
              "sha256": "03f7dbdebc7a10b27063c5506239517b7f631af28629fb4e4ff30bdd4c8e2fe4"},
    "gc": {"hex": "mempool_terminal_gc_selfhost.hex", "member": "selfhost.o",
           "symbol": "trnm_mempool_terminal_gc_hia_v1", "bytes": 19168,
           "sha256": "ac4c2a64673a9f4cbef052cd62a7a23a845fa7b2c88bd7ad989fa47ca94aaa2d"},
}
OUTPUTS = (MANIFEST, *(row["hex"] for row in PRODUCTS.values()))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def relative(name):
    require(isinstance(name, str) and name and PurePosixPath(name).as_posix() == name
            and not PurePosixPath(name).is_absolute() and ".." not in name.split("/")
            and not any(c in name for c in "\\\r\n\0 "), "noncanonical source path")
    return name


def file_state(value):
    return tuple(getattr(value, k) for k in ("st_dev", "st_ino", "st_mode", "st_nlink",
                                           "st_size", "st_mtime_ns", "st_ctime_ns"))


def read_file(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, "noncanonical or linked input")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "input must be one regular file")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "input changed before read")
        raw = stream.read()
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "input changed during read")
    require(file_state(path.lstat()) == file_state(before), "input changed after read")
    return raw


def loader_sources(raw):
    matches = re.findall(rb"\bconst\s+SOURCES\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(matches) == 1, "one literal loader source roster required")
    body = matches[0].decode("utf-8")
    require(re.fullmatch(r'(?:\s*"[a-zA-Z0-9_./-]+"\s*,)*\s*', body) is not None,
            "loader source roster must contain only literal paths")
    names = tuple(relative(name) for name in re.findall(r'"([^"]+)"', body))
    require(names and names == tuple(sorted(set(names))), "loader source roster order or uniqueness differs")
    required = {LOADER, ORIGINAL_OWNER, CRATE + "Cargo.toml", CRATE + "build.rs", CRATE + "src/lib.rs",
                "trillionnium/crates/trnm-pon-node/Cargo.toml", "hia/components.json", "hia/toolchain.lock.json",
                "hia/tools/toolchain.py", "rust-toolchain.toml", "hia/tests/test_mempool_durable_node_publication.py",
                "config/systemd/trnmponpublic.slice", "scripts/ci/public_host_ci_observation.py",
                "trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs",
                "trillionnium/crates/trnm-pon-node/tests/support/current_elf_host.rs",
                *(PREFIX + name for name in ("publish.py", "qualify.py", "test_runner.py", "README.md"))}
    require(required <= set(names), "loader omitted required ordinary-Node sources")
    require(not set(names).intersection(NATIVE + name for name in OUTPUTS), "publication cannot bind itself")
    return names


def source_names(root=ROOT):
    from hia.platform.mempool_durable_batch_v1 import build as batch
    from hia.platform.mempool_terminal_gc_v1 import static_build as gc
    names = loader_sources(read_file(Path(root) / LOADER))
    required = set(gc.INPUTS) | {"hia/platform/mempool_durable_batch_v1/" + n for n in batch.SOURCES}
    require(required <= set(names), "loader omitted an original native producer input")
    return names


def capture(root, names):
    return {name: identity(read_file(Path(root) / relative(name))) for name in names}


def archive_member(raw, expected):
    require(raw[:8] == b"!<arch>\n", "native artifact is not an archive")
    at, members = 8, {}
    while at < len(raw):
        header = raw[at:at + 60]
        require(len(header) == 60 and header[58:] == b"`\n", "malformed archive header")
        length = header[48:58].strip()
        require(length.isdigit(), "malformed archive member size")
        size = int(length); name = header[:16].decode("ascii").rstrip()
        at += 60
        require(at + size <= len(raw), "truncated archive member")
        body = raw[at:at + size]; at += size
        if size % 2:
            require(raw[at:at + 1] == b"\n", "noncanonical archive padding"); at += 1
        if name == "/":
            continue
        require(name.endswith("/") and name[:-1] == expected and expected not in members,
                "unexpected or duplicate archive member")
        members[expected] = body
    require(at == len(raw) and set(members) == {expected}, "archive member roster differs")
    return members[expected]


def native_text(raw, public_symbol):
    require(len(raw) >= 64, "short native ELF")
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(head[0] == b"\x7fELF\x02\x01\x01" + bytes(9) and head[1:4] == (1, 62, 1), "native ELF target differs")
    offset, count, names = head[6], head[12], head[13]
    require(head[8] == 64 and head[11] == 64 and 0 < count <= 1024 and names < count
            and offset + count * 64 <= len(raw), "native ELF section geometry differs")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, offset + i * 64) for i in range(count)]
    def payload(row):
        require(row[1] != 8 and row[4] + row[5] <= len(raw), "native section outside object")
        return raw[row[4]:row[4] + row[5]]
    def string(table, start):
        require(start < len(table) and b"\0" in table[start:], "native string table differs")
        return table[start:table.index(0, start)].decode("ascii")
    strings = payload(sections[names]); table = {}
    for index, row in enumerate(sections):
        name = string(strings, row[0])
        require(name not in table, "duplicate native section")
        table[name] = (index, row)
        require(row[1] not in (4, 9) or row[5] == 0, "native object contains relocations")
    require(".text" in table and ".symtab" in table, "native text or symbols absent")
    text_index, text_row = table[".text"]
    require(text_row[1:3] == (1, 6), "native text must be immutable executable code")
    sym = table[".symtab"][1]
    require(sym[9] == 24 and sym[5] % 24 == 0 and sym[6] < count, "native symbol table differs")
    strings = payload(sections[sym[6]]); symbols = payload(sym); public = []
    for at in range(0, len(symbols), 24):
        name, info, _, section, value, size = struct.unpack_from("<IBBHQQ", symbols, at)
        name = string(strings, name)
        require(not name or section != 0, "native object contains undefined imports")
        if info >> 4 == 1 and section:
            require(section == text_index and value + size <= text_row[5], "native export outside text")
            public.append(name)
    require(public == [public_symbol], "native public symbol roster differs")
    return payload(text_row)


def inspect_archive(raw, label):
    product = PRODUCTS[label]
    require(identity(raw) == {k: product[k] for k in ("bytes", "sha256")}, "qualified native archive bytes differ")
    obj = archive_member(raw, product["member"])
    text = native_text(obj, product["symbol"])
    return {"archive": identity(raw), "object": identity(obj), "text": identity(text),
            "member": product["member"], "symbol": product["symbol"], "undefined_imports": [], "relocations": 0}


def manifest_bytes(sources, archives):
    require(tuple(sources) == tuple(sorted(sources)), "manifest source order differs")
    rows = ["trnm-mempool-durable-selfhost-v1", "compiler " + COMPILER["sha256"]]
    for label in PRODUCTS:
        value = inspect_archive(archives[label], label)["archive"]
        rows.append(f"archive {label} {value['bytes']} {value['sha256']}")
    rows.extend(f"source {row['bytes']} {row['sha256']} {name}" for name, row in sources.items())
    return ("\n".join(rows) + "\n").encode()


def verify_existing(root=ROOT):
    root = Path(root); names = source_names(root); sources = capture(root, names); archives = {}
    for label, row in PRODUCTS.items():
        raw = read_file(root / NATIVE / row["hex"])
        require(raw and len(raw) % 2 == 0 and re.fullmatch(b"[0-9a-f]+", raw), "noncanonical archive hex")
        archives[label] = bytes.fromhex(raw.decode())
    require(read_file(root / NATIVE / MANIFEST) == manifest_bytes(sources, archives), "published source/archive manifest differs")
    return {"sources": sources, "archives": {label: inspect_archive(raw, label) for label, raw in archives.items()}}


def previous_files(root, names):
    result = {}
    for name in names:
        path = Path(root) / relative(name)
        result[name] = read_file(path) if path.exists() or path.is_symlink() else None
    return result


def install_files(root, files, baseline):
    """Replace only named generated files, refusing a changed publication interval."""
    root = Path(root)
    require(set(files) == set(baseline), "publication baseline roster differs")
    staged, installed = {}, []
    try:
        require(previous_files(root, files) == baseline, "publication changed before installation")
        for name, raw in files.items():
            path = root / relative(name)
            require(path.parent.resolve() == path.parent and path.parent.is_dir(), "publication parent differs")
            fd, temporary = tempfile.mkstemp(prefix=".hia-publish-", dir=path.parent)
            staged[name] = Path(temporary)
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
        require(previous_files(root, files) == baseline, "publication changed while staging")
        for name in files:
            require(previous_files(root, [name])[name] == baseline[name], "publication changed during installation")
            os.replace(staged[name], root / name)
            installed.append(name)
        require(previous_files(root, files) == files, "installed publication bytes differ")
    except BaseException:
        for name in reversed(installed):
            path = root / name
            require(read_file(path) == files[name], "refusing rollback over concurrent publication change")
            if baseline[name] is None:
                path.unlink()
            else:
                fd, temporary = tempfile.mkstemp(prefix=".hia-rollback-", dir=path.parent)
                with os.fdopen(fd, "wb") as stream:
                    stream.write(baseline[name]); stream.flush(); os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
                os.replace(temporary, path)
        raise
    finally:
        for path in staged.values():
            if path.exists():
                path.unlink()


def build(output, compiler=None, *, install=False):
    from hia.platform.mempool_durable_batch_v1 import build as batch
    from hia.platform.mempool_terminal_gc_v1 import static_build as gc
    out = Path(output).absolute()
    require(out.resolve() == out and not out.exists() and not out.is_symlink()
            and not out.is_relative_to(ROOT), "fresh canonical external publication output required")
    compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).absolute()
    compiler_raw = read_file(compiler)
    require(identity(compiler_raw) == COMPILER, "sealed compiler identity differs")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT,
                   check=True, capture_output=True, timeout=120)
    names = source_names(); sources = capture(ROOT, names)
    anchor = subprocess.run(["git", "show", BASE + ":" + ORIGINAL_OWNER], cwd=ROOT,
                            check=True, capture_output=True, timeout=30).stdout
    require(identity(anchor)["sha256"] == ORIGINAL_OWNER_SHA256, "historical Rust owner identity differs")
    baseline = previous_files(ROOT, (NATIVE + name for name in OUTPUTS))
    out.mkdir(parents=True)
    result = {"schema": "trnm.mempool-durable-node.publication.v1", "status": "FAIL",
              "compiler": COMPILER, "source_map": sources,
              "historical_owner": {"commit": BASE, "path": ORIGINAL_OWNER, **identity(anchor)},
              "profile": "selfhost", "ordinary_node_execution_qualified": False,
              "whole_chain_native": False, "installed": False}
    try:
        batch_archive, _ = batch.build(out / "batch", compiler=compiler)
        gc_result = gc.build(out / "gc", compiler=compiler)
        archives = {"batch": read_file(batch_archive),
                    "gc": read_file(Path(gc_result["backends"]["selfhost"]["archive"]["path"]))}
        result["archives"] = {label: inspect_archive(raw, label) for label, raw in archives.items()}
        files = {NATIVE + MANIFEST: manifest_bytes(sources, archives)}
        files.update({NATIVE + PRODUCTS[label]["hex"]: raw.hex().encode() for label, raw in archives.items()})
        publication = out / "publication"; publication.mkdir()
        for name, raw in files.items():
            (publication / Path(name).name).write_bytes(raw)
        require(capture(ROOT, names) == sources and read_file(compiler) == compiler_raw,
                "source or compiler changed during native emission")
        result["outputs"] = {name: identity(raw) for name, raw in files.items()}
        result["original_builder_receipts"] = {
            name: {"path": relative(path), **identity(read_file(out / path))}
            for name, path in (("batch", "batch/manifest.json"), ("gc", "gc/result.json"))}
        if install:
            install_files(ROOT, files, baseline)
            require(verify_existing()["sources"] == sources, "installed source interval differs")
            result["installed"] = True
        result["status"] = "EMITTED_AND_VALIDATED_NATIVE_ARCHIVES"
        return result
    finally:
        (out / "result.json").write_bytes(encoded(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.output, args.compiler, install=args.install)
    print(json.dumps({"status": result["status"], "installed": result["installed"], "output": str(args.output)}))


if __name__ == "__main__":
    main()
