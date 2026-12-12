#!/usr/bin/env python3
"""Package frozen evidence; explicitly record unretained mode000 fixture metadata."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import io
import json
import lzma
import os
import stat
import subprocess
import sys
import tarfile
import time

PART_BYTES = 64 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha_file(path):
    hasher = hashlib.sha256()
    size = 0
    with Path(path).open('rb') as stream:
        while raw := stream.read(1024*1024):
            size += len(raw)
            hasher.update(raw)
    return {'bytes': size, 'sha256': hasher.hexdigest()}


def save(path, row):
    with Path(path).open('x') as stream:
        json.dump(row, stream, sort_keys=True, indent=2)
        stream.write('\n')


def inventory(roots, excluded=()):
    rows, originals, cache = [], {}, {}
    omitted = {row["path"]: row for row in excluded}
    require(len(omitted) == len(excluded), "Duplicate fixture exclusion")
    skipped = set()
    def visit(path, name):
        st = path.lstat()
        if name in omitted:
            item = omitted[name]
            require(stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode) == item['mode']
                    and st.st_size == item['bytes'] and st.st_uid == item['uid'] and st.st_gid == item['gid']
                    and st.st_ino == item['inode'] and st.st_dev == item['device']
                    and st.st_mtime_ns == item['mtime_ns'] and st.st_ctime_ns == item['ctime_ns']
                    and item['sha256'] is None and item['absent_from_owner_retained_files'] is True,
                    'Unreadable live fixture metadata differs')
            allowed = {'general-worker-ubuntu2404-v4/hia-observations/worker-journal-file/qualification/cases/open-mode000/original/journal': (0, 21, 'hia-observations/worker-journal-file/qualification/qualification.json', 'retained_files', 'cases/open-mode000/original/journal'), 'general-worker-ubuntu2404-v4/hia-observations/worker-journal-file/qualification/cases/open-mode000/native/journal': (0, 21, 'hia-observations/worker-journal-file/qualification/qualification.json', 'retained_files', 'cases/open-mode000/native/journal'), 'general-worker-ubuntu2404-v5/hia-observations/worker-journal-file/qualification/cases/open-mode000/original/journal': (0, 21, 'hia-observations/worker-journal-file/qualification/qualification.json', 'retained_files', 'cases/open-mode000/original/journal'), 'general-worker-ubuntu2404-v5/hia-observations/worker-journal-file/qualification/cases/open-mode000/native/journal': (0, 21, 'hia-observations/worker-journal-file/qualification/qualification.json', 'retained_files', 'cases/open-mode000/native/journal'), 'general-worker-ubuntu2404-v5/observations/worker-journal-next-task/qualification/transactions/original/fixtures/state-no-read/state': (128, 19, 'observations/worker-journal-next-task/qualification/qualification.json', 'retained', 'transactions/original/fixtures/state-no-read/state'), 'general-worker-ubuntu2404-v5/observations/worker-journal-next-task/qualification/transactions/native/fixtures/state-no-read/state': (128, 19, 'observations/worker-journal-next-task/qualification/qualification.json', 'retained', 'transactions/native/fixtures/state-no-read/state')}
            require(name in allowed, 'Only the six exact V4/V5 unreadable live fixtures may omit payloads')
            mode, size, owner_name, key, fixture_relative = allowed[name]
            require(item['mode'] == mode and item['bytes'] == size and item['owner_qualification'] == owner_name and item['owner_retained_roster_key'] == key, 'Exact fixture/proof identity differs')
            owner_proof = roots[name.split('/', 1)[0]] / owner_name
            require(sha_file(owner_proof)['sha256'] == item['owner_qualification_sha256'], 'Original owner proof changed')
            relative = path.relative_to(owner_proof.parent).as_posix()
            retained = json.loads(owner_proof.read_text())[key]
            require(relative == fixture_relative and isinstance(retained, dict) and relative not in retained, 'Cannot omit a declared retained-evidence payload')
            skipped.add(name)
            return
        row = {'path': name, 'mode': stat.S_IMODE(st.st_mode)}
        signature = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_mode)
        if stat.S_ISREG(st.st_mode):
            row['kind'] = 'file'
            key = signature
            if key not in cache:
                cache[key] = sha_file(path)
            row.update(cache[key])
            now = path.lstat()
            require((now.st_dev, now.st_ino, now.st_size, now.st_mtime_ns, now.st_ctime_ns, now.st_mode) == signature,
                    'Frozen regular file changed while hashing: ' + name)
        elif stat.S_ISLNK(st.st_mode):
            row.update(kind='symlink', target=os.readlink(path))
        elif stat.S_ISDIR(st.st_mode):
            row['kind'] = 'directory'
        elif stat.S_ISFIFO(st.st_mode):
            row['kind'] = 'fifo'
        else:
            raise ValueError('Unexpected evidence node type: ' + name)
        rows.append(row)
        originals[name] = (path, signature)
        if row['kind'] == 'directory':
            for child in sorted(path.iterdir(), key=lambda p: os.fsencode(p.name)):
                visit(child, name + '/' + child.name)
    for name, source in sorted(roots.items()):
        pure = PurePosixPath(name)
        require(not pure.is_absolute() and '..' not in pure.parts and str(pure) == name,
                'Noncanonical archive root')
        visit(source, name)
    require(skipped == set(omitted), 'Declared unreadable live fixture was not found')
    require(len({row['path'] for row in rows}) == len(rows), 'Duplicate logical archive member')
    return rows, originals


class HashingReader:
    def __init__(self, stream):
        self.stream = stream
        self.hasher = hashlib.sha256()
        self.size = 0

    def read(self, size=-1):
        raw = self.stream.read(size)
        self.hasher.update(raw)
        self.size += len(raw)
        return raw


class PartReader(io.RawIOBase):
    def __init__(self, paths):
        self.paths = iter(paths)
        self.stream = None

    def readable(self):
        return True

    def readinto(self, buffer):
        while True:
            if self.stream is None:
                path = next(self.paths, None)
                if path is None:
                    return 0
                self.stream = Path(path).open('rb')
            count = self.stream.readinto(buffer)
            if count:
                return count
            self.stream.close()
            self.stream = None

    def close(self):
        if self.stream is not None:
            self.stream.close()
            self.stream = None
        super().close()


def verify_archive(out, manifest):
    parts = manifest['stored_parts']
    combined = hashlib.sha256()
    total = 0
    for row in parts:
        path = out / row['path']
        require(sha_file(path) == {key: row[key] for key in ('bytes', 'sha256')},
                'Stored part bytes differ: ' + row['path'])
        require(0 < row['bytes'] <= PART_BYTES and row['bytes'] < 100*1024*1024, 'Oversized archive part')
        with path.open('rb') as stream:
            while raw := stream.read(1024*1024):
                combined.update(raw)
                total += len(raw)
    require({'bytes': total, 'sha256': combined.hexdigest()} == manifest['archive'],
            'Ordered archive stream differs')
    member_path = out / manifest['members_manifest']['path']
    require(sha_file(member_path) == {key: manifest['members_manifest'][key] for key in ('bytes', 'sha256')},
            'Logical member manifest differs')
    member_document = json.loads(lzma.decompress(member_path.read_bytes()))
    rows = member_document['members']
    expected = {row['path']: row for row in rows}
    require(len(expected) == len(rows), 'Duplicate expected logical member')
    observed, payloads, hardlinks = {}, 0, 0
    with io.BufferedReader(PartReader([out / row['path'] for row in parts])) as joined:
        with lzma.LZMAFile(joined) as decoded:
            with tarfile.open(fileobj=decoded, mode='r|', encoding='utf-8', errors='surrogateescape') as archive:
                for member in archive:
                    name = member.name
                    require(name in expected and name not in observed, 'Unexpected/repeated archive member')
                    row = expected[name]
                    require(member.mode == row['mode'], 'Archive member permissions differ: ' + name)
                    if member.isreg():
                        require(row['kind'] == 'file' and member.size == row['bytes'],
                                'Regular payload shape differs: ' + name)
                        reader = archive.extractfile(member)
                        hasher, count = hashlib.sha256(), 0
                        while raw := reader.read(1024*1024):
                            hasher.update(raw)
                            count += len(raw)
                        require({'bytes': count, 'sha256': hasher.hexdigest()} ==
                                {key: row[key] for key in ('bytes', 'sha256')},
                                'Decoded payload differs from independently hashed original: ' + name)
                        payloads += 1
                    elif member.islnk():
                        require(row['kind'] == 'file' and member.linkname in observed,
                                'Internal hardlink does not reference an earlier verified member: ' + name)
                        target = expected[member.linkname]
                        require(target['kind'] == 'file' and
                                all(row[key] == target[key] for key in ('bytes', 'sha256', 'mode')),
                                'Logical linked file differs from independently hashed original: ' + name)
                        hardlinks += 1
                    elif member.isdir():
                        require(row['kind'] == 'directory', 'Directory shape differs')
                    elif member.issym():
                        require(row['kind'] == 'symlink' and row['target'] == member.linkname,
                                'Symbolic fixture metadata differs')
                    elif member.isfifo():
                        require(row['kind'] == 'fifo', 'FIFO fixture metadata differs')
                    else:
                        raise ValueError('Unexpected archived evidence type')
                    observed[name] = True
            while decoded.read(1024*1024):
                pass
    require(set(observed) == set(expected), 'Incomplete logical archive readback')
    require(payloads == manifest['unique_regular_payloads'] and hardlinks == manifest['hardlink_members'],
            'Archive payload/link inventory differs')
    return {'members': len(observed), 'unique_regular_payloads': payloads, 'hardlink_members': hardlinks,
            'all_logical_members_independently_read_back': True,
            'all_parts_reread_and_ordered_stream_sha256_verified': True,
            'xz_integrity_test_passed': True}


def package(out, label, roots, *, excluded=()):
    started = time.monotonic()
    out.mkdir(parents=True, exist_ok=True)
    final_manifest = out / (label + '.manifest.json')
    require(not final_manifest.exists(), 'Archive manifest already exists')
    rows, originals = inventory(roots, excluded)
    members_path = out / (label + '.members.json.xz')
    members_document = {'schema': 'trnm.complete-evidence-members.v1',
                        'source_roots': {name: str(path) for name, path in sorted(roots.items())},
                        'members': rows}
    with members_path.open('xb') as stream:
        stream.write(lzma.compress((json.dumps(members_document, sort_keys=True, indent=2)+'\n').encode(),
                                   preset=6))
    temporary = out / (label + '.tar.xz.building')
    xz_stderr = out / (label + '.xz.stderr.raw')
    commands = {'compression': ['xz', '-T2', '-6', '-c'], 'integrity': ['xz', '-t', str(temporary)]}
    unique, hardlinks = {}, 0
    with temporary.open('xb') as destination, xz_stderr.open('xb') as errors:
        process = subprocess.Popen(commands['compression'], stdin=subprocess.PIPE,
                                   stdout=destination, stderr=errors)
        try:
            with tarfile.open(fileobj=process.stdin, mode='w|', format=tarfile.PAX_FORMAT,
                              encoding='utf-8', errors='surrogateescape') as archive:
                for row in rows:
                    name = row['path']
                    path, signature = originals[name]
                    current = path.lstat()
                    require((current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns,
                             current.st_ctime_ns, current.st_mode) == signature,
                            'Frozen source changed before archival: ' + name)
                    member = tarfile.TarInfo(name)
                    member.uid = member.gid = 0
                    member.uname = member.gname = ''
                    member.mtime = 0
                    member.mode = row['mode']
                    if row['kind'] == 'file':
                        key = (row['bytes'], row['sha256'], row['mode'])
                        if key in unique:
                            member.type = tarfile.LNKTYPE
                            member.linkname = unique[key]
                            archive.addfile(member)
                            hardlinks += 1
                        else:
                            member.size = row['bytes']
                            unique[key] = name
                            with path.open('rb') as source:
                                reader = HashingReader(source)
                                archive.addfile(member, reader)
                                require(reader.size == row['bytes'] and reader.hasher.hexdigest() == row['sha256']
                                        and not source.read(1), 'Archived original payload changed')
                    elif row['kind'] == 'directory':
                        member.type = tarfile.DIRTYPE
                        archive.addfile(member)
                    elif row['kind'] == 'symlink':
                        member.type = tarfile.SYMTYPE
                        member.linkname = row['target']
                        archive.addfile(member)
                    else:
                        member.type = tarfile.FIFOTYPE
                        archive.addfile(member)
            process.stdin.close()
            require(process.wait() == 0, 'Bounded xz compression failed')
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    require(not xz_stderr.read_bytes(), 'Unexpected xz diagnostic')
    result = subprocess.run(commands['integrity'], capture_output=True, timeout=300)
    require(result.returncode == 0 and not result.stdout and not result.stderr, 'XZ integrity test failed')
    archive_identity = sha_file(temporary)
    parts = []
    with temporary.open('rb') as stream:
        while raw := stream.read(PART_BYTES):
            part = out / (label + '.tar.xz.part-' + f'{len(parts):02d}')
            with part.open('xb') as output:
                output.write(raw)
            parts.append({'path': part.name, **sha_file(part)})
    after, _ = inventory(roots, excluded)
    require(after == rows, 'Frozen original evidence changed during packaging')
    manifest = {'schema': 'trnm.complete-evidence-archive.v1',
                'status': 'ARCHIVE_EVERY_MEMBER_READ_BACK', 'archive': archive_identity,
                **archive_identity, 'stored_parts': parts, 'maximum_part_bytes': PART_BYTES,
                'members_manifest': {'path': members_path.name, **sha_file(members_path)},
                'members': len(rows), 'regular_bytes': sum(row.get('bytes', 0) for row in rows),
                'unique_regular_payloads': len(unique), 'hardlink_members': hardlinks,
                'source_roots': list(sorted(roots)), 'excluded': list(excluded),
                'encoding': 'tar internal hardlinks for byte-identical regular files with equal modes; xz -T2 -6',
                'readback_method': 'Forward-only decoding of every stored payload from reread ordered parts; '
                    'every internal hardlink matched to an earlier verified payload and its independently '
                    'hashed original logical file. Symbolic/FIFO fixture entries preserved as metadata.',
                'original_readable_inputs_unchanged_after_packaging': True,
                'excluded_fixture_metadata_unchanged_after_packaging': True,
                'all_declared_retained_evidence_payloads_archived': True,
                'commands': commands,
                'xz_version': subprocess.check_output(['xz', '--version'], text=True).splitlines()[0],
                'whole_chain_native': False, 'rust_retired': False, 'production_activation': False}
    manifest.update(verify_archive(out, manifest))
    manifest['concatenated_bytes_verified'] = True
    manifest['elapsed_seconds'] = time.monotonic()-started
    save(final_manifest, manifest)
    temporary.unlink()
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--label', required=True)
    parser.add_argument('--root', action='append', default=[])
    parser.add_argument('--read-only', action='store_true')
    args = parser.parse_args()
    require('/' not in args.label and args.label not in ('', '.', '..'), 'Invalid archive label')
    if args.read_only:
        proof = json.loads((args.directory / (args.label+'.manifest.json')).read_text())
        result = verify_archive(args.directory, proof)
    else:
        roots = {}
        for value in args.root:
            name, path = value.split('=', 1)
            require(name not in roots, 'Duplicate source root')
            roots[name] = Path(path).absolute()
        require(roots, 'No frozen evidence roots')
        proof = package(args.directory, args.label, roots)
        result = {'status': proof['status'], 'bytes': proof['bytes'], 'sha256': proof['sha256'],
                  'parts': len(proof['stored_parts']), 'members': proof['members'],
                  'unique_regular_payloads': proof['unique_regular_payloads'],
                  'hardlink_members': proof['hardlink_members'],
                  'elapsed_seconds': proof['elapsed_seconds']}
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
