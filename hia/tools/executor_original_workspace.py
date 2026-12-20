#!/usr/bin/env python3
"""Reconstruct the retained original executor workspace without changing its pins.

This is source preparation only. It does not compile or execute Rust or HIA,
and a successful reconstruction grants no native or service qualification.
The active checkout is observed separately from the immutable historical tree.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[2]
PINS = ROOT / 'hia/tests/oracles/executor_original_sources.json'
ORIGINAL_RUST_TREE = '738781c06b435f19267409b39bbda6eefcc90ca3'
SOURCE_PATHS = (
    'trillionnium/crates/trnm-executor/src/lib.rs',
    'trillionnium/crates/trnm-executor/Cargo.toml',
    'trillionnium/crates/trnm-types/src/lib.rs',
    'trillionnium/crates/trnm-types/Cargo.toml',
    'trillionnium/Cargo.toml',
    'trillionnium/Cargo.lock',
)
GIT_SOURCE_OVERRIDES = (
    'GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_OBJECT_DIRECTORY',
    'GIT_ALTERNATE_OBJECT_DIRECTORIES', 'GIT_REPLACE_REF_BASE',
)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def _unlinked(path, *, directory):
    path = Path(path).absolute()
    if '..' in path.parts or any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError('Aliased original workspace path')
    info = path.stat()
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError('Original workspace directory is missing')
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError('Original workspace source is not one regular file')
    return path


def _git(repository, *arguments):
    result = subprocess.run(
        ['git', '--no-replace-objects', '-C', str(repository), *arguments],
        capture_output=True, timeout=90, check=False,
        env={**os.environ, 'GIT_NO_LAZY_FETCH': '1', 'GIT_TERMINAL_PROMPT': '0'},
    )
    if result.returncode:
        raise ValueError('Frozen original Git input is unavailable: ' + arguments[0])
    return result.stdout


def _repository(repository):
    repository = _unlinked(repository, directory=True)
    for name in GIT_SOURCE_OVERRIDES:
        if os.environ.get(name):
            raise ValueError('Unbound original Git input: ' + name)
    actual = _git(repository, 'rev-parse', '--show-toplevel').decode().strip()
    if actual != str(repository):
        raise ValueError('Original source argument must be the checkout root')
    return repository


def _pins():
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError('Duplicate original source field')
        return result

    raw = _unlinked(PINS, directory=False).read_bytes()
    data = json.loads(raw, object_pairs_hook=unique)
    rows = data.get('sources') if isinstance(data, dict) else None
    if (not isinstance(data, dict) or data.get('schema') != 'trnm.hia.executor-original-sources.v1'
            or not isinstance(rows, list) or len(rows) != len(SOURCE_PATHS)):
        raise ValueError('Original executor source roster differs')
    result = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'path', 'bytes', 'sha256'}:
            raise ValueError('Malformed original executor source identity')
        path, size, digest = row['path'], row['bytes'], row['sha256']
        if (path not in SOURCE_PATHS or path in result or type(size) is not int
                or size < 0 or not isinstance(digest, str)
                or re.fullmatch(r'[0-9a-f]{64}', digest) is None):
            raise ValueError('Original executor source roster differs')
        result[path] = {'bytes': size, 'sha256': digest}
    if set(result) != set(SOURCE_PATHS):
        raise ValueError('Original executor source roster differs')
    return result, identity(raw)


def inspect_original_inputs(repository):
    """Bind both inputs; a maintained current lock never becomes the original."""
    repository = _repository(repository)
    pins, pin_identity = _pins()
    head = _git(repository, 'rev-parse', '--verify', 'HEAD^{commit}').decode().strip()
    current, original = {}, {}
    for path, expected in pins.items():
        raw = _git(repository, 'show', ORIGINAL_RUST_TREE + ':' + path.removeprefix('trillionnium/'))
        if identity(raw) != expected:
            raise ValueError('Frozen original source pin differs: ' + path)
        original[path] = identity(raw)
        active = _unlinked(repository / path, directory=False).read_bytes()
        if active != _git(repository, 'show', head + ':' + path):
            raise ValueError('Current executor input differs from its recorded commit: ' + path)
        current[path] = identity(active)
    return {
        'schema': 'trnm.hia.executor-original-input-binding.v1',
        'candidate_commit': head,
        'candidate_sources': current,
        'frozen_rust_tree': ORIGINAL_RUST_TREE,
        'frozen_sources': original,
        'pin_manifest': pin_identity,
        'preparer_source': identity(Path(__file__).read_bytes()),
        'current_graph_substituted': False,
        'missing_original_is_failure': True,
    }


def _tree_entries(repository):
    entries = {}
    raw = _git(repository, 'ls-tree', '-r', '-z', ORIGINAL_RUST_TREE)
    for record in raw.split(b'\0'):
        if not record:
            continue
        metadata, encoded = record.split(b'\t', 1)
        mode, kind, oid = metadata.decode('ascii').split()
        relative = encoded.decode('utf-8')
        pure = PurePosixPath(relative)
        if (mode not in ('100644', '100755') or kind != 'blob'
                or re.fullmatch(r'[0-9a-f]{40}', oid) is None
                or pure.is_absolute() or pure.as_posix() != relative
                or relative in ('', '.') or '..' in pure.parts
                or any(char in relative for char in '\r\n\0\\') or relative in entries):
            raise ValueError('Unsupported frozen original tree entry')
        entries[relative] = (mode, oid)
    if not entries:
        raise ValueError('Empty frozen original tree')
    return entries


def _archive_files(raw, expected):
    """Validate the complete archive before creating any source destination."""
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as archive:
        for member in archive:
            pure = PurePosixPath(member.name)
            if (pure.is_absolute() or '..' in pure.parts or not pure.parts
                    or pure.parts[0] != 'trillionnium'):
                raise ValueError('Noncanonical frozen original archive member')
            if member.isdir():
                continue
            relative = pure.relative_to('trillionnium').as_posix()
            if (not member.isfile() or member.name != 'trillionnium/' + relative
                    or relative not in expected or relative in files):
                raise ValueError('Unexpected frozen original archive member')
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError('Missing frozen original archive content')
            data = stream.read()
            oid = hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()
            if len(data) != member.size or oid != expected[relative][1]:
                raise ValueError('Frozen original archive bytes differ: ' + relative)
            files[relative] = data
    if set(files) != set(expected):
        raise ValueError('Incomplete frozen original archive')
    return files


def prepare_original_workspace(repository, destination):
    """Copy the exact historical Rust tree; never edit the active checkout."""
    repository = _repository(repository)
    binding = inspect_original_inputs(repository)
    destination = Path(destination).absolute()
    _unlinked(destination.parent, directory=True)
    if destination.exists() or destination.is_symlink():
        raise ValueError('Original workspace destination already exists')
    expected = _tree_entries(repository)
    archive = _git(repository, 'archive', '--format=tar', '--prefix=trillionnium/', ORIGINAL_RUST_TREE)
    try:
        files = _archive_files(archive, expected)
    except tarfile.TarError as error:
        raise ValueError('Invalid frozen original archive') from error
    if inspect_original_inputs(repository) != binding:
        raise ValueError('Original input binding changed during reconstruction')
    destination.mkdir(mode=0o700)
    for relative, raw in sorted(files.items()):
        path = destination / 'trillionnium' / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as handle:
            handle.write(raw)
        path.chmod(0o755 if expected[relative][0] == '100755' else 0o644)
    for path, expected_pin in binding['frozen_sources'].items():
        if identity(_unlinked(destination / path, directory=False).read_bytes()) != expected_pin:
            raise ValueError('Materialized original source pin differs: ' + path)
    if inspect_original_inputs(repository) != binding:
        raise ValueError('Original input binding changed during materialization')
    binding['materialized_workspace'] = str(destination)
    binding['materialized_files'] = len(files)
    binding['materialized_bytes'] = sum(map(len, files.values()))
    binding['archive'] = identity(archive)
    return binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    record = {'schema': 'trnm.hia.executor-original-preparation.v1', 'status': 'NOT_RUN',
              'original_execution': 'NOT_RUN', 'native_execution': 'NOT_RUN',
              'native_kernel_complete': False, 'whole_chain_native': False,
              'service_performance_qualified': False}
    exit_code = 1
    try:
        record['input_binding'] = prepare_original_workspace(args.repository, args.destination)
        record['status'] = 'SOURCE_PREPARED'
        exit_code = 0
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as error:
        record['status'] = 'FAIL'
        record['reason'] = str(error)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as handle:
        handle.write(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'status': record['status'], 'output': str(args.output),
                      'original_execution': 'NOT_RUN', 'native_execution': 'NOT_RUN'}))
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
