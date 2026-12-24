#!/usr/bin/env python3
"""Bind Cargo's actual unpacked sources to the original published crate bytes.

No archive is extracted and no cache entry is repaired. Cargo 1.95 adds only
the observed seven-byte .cargo-ok marker to these original sources. Every
other regular file, including .cargo_vcs_info.json, must occur in its archive.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile
import tomllib

REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
REGISTRY_DIRECTORY = "index.crates.io-1949cf8c6b5b557f"
ORIGINAL_REGISTRY_SHA256 = "d76a7d7abbf730e641461380df58b2cca8258f2923380da0fb4d4eb4d39a3b8d"
DEFAULT_ACTIVE_SHA256 = "18cea03ce85b85dcc33ce132c1b72b6393449e38be67b60b57251685b2a46546"
CARGO_OK = b'{"v":1}'
BLOCK = 1 << 20


def require(ok, message):
    if not ok:
        raise ValueError("Registry source snapshot: " + message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def canonical(path, directory=False):
    path = Path(path)
    info = path.lstat()
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "linked or noncanonical path: " + str(path))
    if directory:
        require(stat.S_ISDIR(info.st_mode), "not a directory: " + str(path))
    else:
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                "linked or nonregular file: " + str(path))
    return info


def file_identity(path):
    before = canonical(path)
    h, count = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        opened = os.fstat(stream.fileno())
        require((opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino),
                "file replaced while opening: " + str(path))
        for raw in iter(lambda: stream.read(BLOCK), b""):
            h.update(raw)
            count += len(raw)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(tuple(getattr(before, k) for k in fields) == tuple(getattr(after, k) for k in fields)
            and count == before.st_size and canonical(path) == after,
            "file changed during read: " + str(path))
    return {"bytes": count, "sha256": h.hexdigest(), "executable": bool(before.st_mode & 0o111)}


def source_tree(root):
    canonical(root, directory=True)
    files, directories = {}, set()
    for parent, children, names in os.walk(root, followlinks=False):
        for name in children:
            path = Path(parent) / name
            canonical(path, directory=True)
            directories.add(path.relative_to(root).as_posix())
        for name in names:
            path = Path(parent) / name
            files[path.relative_to(root).as_posix()] = file_identity(path)
    return dict(sorted(files.items())), sorted(directories)


def audit_package(archive, source, label, checksum, *, active):
    """Read one immutable archive and compare every materialized source file."""
    archive, source = Path(archive), Path(source)
    require(re.fullmatch(r"[A-Za-z0-9_-]+-[0-9][A-Za-z0-9.+_-]*", label) is not None,
            "invalid locked package directory")
    archive_before = file_identity(archive)
    require(archive_before["sha256"] == checksum, "original archive digest differs: " + label)
    present = source.exists() or source.is_symlink()
    require(present or not active, "active registry source is absent: " + label)
    actual_files, actual_directories = source_tree(source) if present else ({}, [])
    expected_files, expected_directories, seen = {}, set(), set()
    with tarfile.open(archive, mode="r|gz") as stream:
        for member in stream:
            name = member.name[:-1] if member.isdir() and member.name.endswith("/") else member.name
            relative = PurePosixPath(name)
            require(not relative.is_absolute() and relative.as_posix() == name
                    and all(part not in ("", ".", "..") for part in relative.parts)
                    and relative.parts and relative.parts[0] == label
                    and "\\" not in name and "\0" not in name,
                    "noncanonical or escaping archive member: " + name)
            require(name not in seen, "duplicate archive member: " + name)
            seen.add(name)
            require(member.isfile() or member.isdir(), "linked or special archive member: " + name)
            require(not member.linkname and not member.issparse(), "linked or sparse archive member: " + name)
            inner = PurePosixPath(*relative.parts[1:])
            if len(relative.parts) == 1:
                require(member.isdir(), "package archive root is not a directory")
                continue
            short = inner.as_posix()
            require(short != ".cargo-ok", "archive shadows Cargo's generated completion marker")
            for parent in inner.parents:
                if parent.as_posix() != ".":
                    expected_directories.add(parent.as_posix())
            if member.isdir():
                expected_directories.add(short)
                continue
            extracted = stream.extractfile(member)
            require(extracted is not None, "missing regular archive payload: " + name)
            h, count = hashlib.sha256(), 0
            with extracted:
                for raw in iter(lambda: extracted.read(BLOCK), b""):
                    h.update(raw)
                    count += len(raw)
            require(count == member.size, "truncated archive payload: " + name)
            # Cargo normalizes writable/readable permission bits. Its actual
            # original 11,185 files preserve the four published executables.
            expected_files[short] = {"bytes": count, "sha256": h.hexdigest(),
                                     "executable": bool(member.mode & 0o111)}
            if present:
                require(short in actual_files and all(actual_files[short][key] == value
                        for key, value in expected_files[short].items()),
                        "actual source differs from original archive: " + label + "/" + short)
    require(expected_files and "Cargo.toml" in expected_files,
            "archive omitted its package manifest: " + label)
    require(not set(expected_files) & expected_directories, "archive file/directory collision")
    if present:
        require(set(actual_files) == set(expected_files) | {".cargo-ok"},
                "missing or extra actual source file: " + label)
        require(actual_directories == sorted(expected_directories),
                "missing or extra actual source directory: " + label)
        require(actual_files[".cargo-ok"] == {"bytes": len(CARGO_OK),
                "sha256": hashlib.sha256(CARGO_OK).hexdigest(), "executable": False},
                "Cargo 1.95 completion marker differs: " + label)
        after_files, after_directories = source_tree(source)
        require((after_files, after_directories) == (actual_files, actual_directories),
                "source changed during archive comparison: " + label)
    require(file_identity(archive) == archive_before, "archive changed during comparison: " + label)
    return {
        "archive": {"path": str(archive), **archive_before},
        "source": str(source), "active": active, "present": present,
        "archive_files": len(expected_files), "archive_members": len(seen),
        "archive_payload_sha256": digest(expected_files),
        "source_files": actual_files, "source_directories": actual_directories,
        "generated_marker": ".cargo-ok" if present else None,
        "cargo_checksum_manifest_trusted": False,
    }


def snapshot(root, cargo_home, metadata):
    """Capture current actual sources; default and native/PQ graphs are distinct."""
    root, cargo_home = Path(root), Path(cargo_home)
    canonical(root, directory=True)
    canonical(cargo_home, directory=True)
    lock_path = root / "trillionnium/Cargo.lock"
    lock_before = file_identity(lock_path)
    lock = tomllib.loads(lock_path.read_text())
    registry = []
    identities = set()
    for package in lock["package"]:
        key = (package["name"], package["version"], package.get("source"))
        require(key not in identities, "duplicate locked package")
        identities.add(key)
        if key[2] is None:
            continue
        require(key[2] == REGISTRY and re.fullmatch(r"[0-9a-f]{64}", package["checksum"]),
                "foreign registry or malformed original checksum")
        registry.append((key[0], key[1], key[2], package["checksum"]))
    registry.sort()
    require(len(registry) == 162 and digest(registry) == ORIGINAL_REGISTRY_SHA256,
            "original 162 registry identities/checksums changed")
    active = sorted((p["name"], p["version"], p["source"])
                    for p in metadata["packages"] if p["source"] is not None)
    all_packages = [row[:3] for row in registry]
    require(len(active) == len(set(active)) and (active == all_packages
            or len(active) == 157 and digest(active) == DEFAULT_ACTIVE_SHA256),
            "metadata is neither the actual original default nor native/PQ registry domain")
    cache_root = cargo_home / "registry/cache" / REGISTRY_DIRECTORY
    source_root = cargo_home / "registry/src" / REGISTRY_DIRECTORY
    canonical(cache_root, directory=True)
    canonical(source_root, directory=True)
    labels = {name + "-" + version for name, version, _, _ in registry}
    actual_labels = {path.name for path in source_root.iterdir()}
    require(actual_labels <= labels, "unlocked package appeared in actual registry sources")
    for package in metadata["packages"]:
        if package["source"] is not None:
            expected = source_root / (package["name"] + "-" + package["version"]) / "Cargo.toml"
            require(package["manifest_path"] == str(expected), "metadata selected another actual source root")
    active = set(active)
    packages = {}
    for name, version, source, checksum in registry:
        label = name + "-" + version
        packages[label] = audit_package(cache_root / (label + ".crate"), source_root / label,
                                        label, checksum, active=(name, version, source) in active)
    require(file_identity(lock_path) == lock_before, "lock changed during source capture")
    require({path.name for path in source_root.iterdir()} == actual_labels,
            "actual package roster changed during capture")
    return {
        "schema": "trnm.hia.original-registry-source-snapshot.v1",
        "lock": {"path": str(lock_path), **lock_before},
        "cargo_home": str(cargo_home), "registry_source_root": str(source_root),
        "locked_registry_packages": 162, "active_registry_packages": len(active),
        "materialized_registry_packages": sum(row["present"] for row in packages.values()),
        "original_registry_sha256": ORIGINAL_REGISTRY_SHA256,
        "packages": packages, "read_only": True,
        "compiled_registry_sources_qualified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(snapshot(args.root, args.cargo_home, json.loads(args.metadata.read_bytes())), sort_keys=True))


if __name__ == "__main__":
    main()
