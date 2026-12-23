#!/usr/bin/env python3
"""Read exactly the twelve C V3 receipt paths; do not execute or repair artifacts."""
from pathlib import Path
import errno
import hashlib
import json
import os
import stat
import time

EVIDENCE = Path('/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223')
OUT = EVIDENCE / 'final-cli-native-384220a-v3'
TARGET = Path('/home/qian-qi/chain-audit-0fcd639f67e3-cli-native-384220a-v3-target')
RECEIPT = OUT / 'original-elf-identities.json'
RECEIPT_SHA = '1b75b512b2b7e10733cc339d9f0bbd7376edcd47287eb423070d0e8def8a295e'
DEST = EVIDENCE / 'final-cli-native-384220a-v3-artifact-observation-v1'


def require(value, message):
    if not value:
        raise ValueError(message)


def fields(value):
    return {name[3:]: getattr(value, name) for name in (
        'st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')}


def read_exact(path):
    require(path.is_absolute() and path.resolve() == path, 'Noncanonical path')
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'Regular single-link file required')
    digest, length = hashlib.sha256(), 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        require(fields(os.fstat(stream.fileno())) == fields(before), 'File replaced on open')
        while True:
            block = stream.read(4 * 1024 * 1024)
            if not block:
                break
            digest.update(block)
            length += len(block)
        require(fields(os.fstat(stream.fileno())) == fields(before), 'File changed during read')
    require(fields(path.lstat()) == fields(before) and length == before.st_size,
            'File changed after read')
    return {'state': 'available', 'bytes': length, 'sha256': digest.hexdigest(),
            'mode': stat.S_IMODE(before.st_mode), 'stat': fields(before)}


def observe(receipt):
    result = {}
    for role, row in sorted(receipt.items()):
        copies = {}
        for kind, key, base in (('capture', 'path', OUT), ('cargo', 'cargo_path', TARGET)):
            path = Path(row[key])
            require(path.is_relative_to(base) and path.resolve() == path, 'Path outside fixed namespace')
            record = {'path': str(path), 'expected_identity': row['identity']}
            try:
                actual = read_exact(path)
            except OSError as exc:
                record.update(state='ENOENT' if exc.errno == errno.ENOENT else 'other_error',
                              errno=exc.errno, error_type=type(exc).__name__)
            else:
                require({key: actual[key] for key in ('bytes', 'sha256')} == row['identity'],
                        'Available artifact differs from original receipt: ' + role + '/' + kind)
                record.update(actual)
            copies[kind] = record
        result[role] = copies
    return result


def main():
    require(not DEST.exists() and not DEST.is_symlink(), 'Fresh output directory required')
    receipt_pin = read_exact(RECEIPT)
    require(receipt_pin['bytes'] == 2708 and receipt_pin['sha256'] == RECEIPT_SHA,
            'Original C V3 artifact receipt differs')
    raw = RECEIPT.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == RECEIPT_SHA, 'Receipt changed during parse')
    receipt = json.loads(raw)
    require(set(receipt) == {profile + '/' + role for profile in ('default', 'selected')
                            for role in ('ordinary', 'unit', 'integration')}, 'Six original roles required')
    started = time.time_ns()
    before = observe(receipt)
    after = observe(receipt)
    require(before == after and read_exact(RECEIPT) == receipt_pin, 'Artifact observation changed')
    flattened = [item for copies in before.values() for item in copies.values()]
    counts = {state: sum(row['state'] == state for row in flattened)
              for state in ('available', 'ENOENT', 'other_error')}
    result = {
        'schema': 'chain-cli-native-c-v3-artifact-availability-v1',
        'source_commit': '384220a665ef27bd830a0e873829c550fefea9b0',
        'original_job': '1a2a34f2276-d253-139e2',
        'original_runtime_state': 'CANCELLED',
        'started_unix_ns': started, 'completed_unix_ns': time.time_ns(),
        'original_receipt': dict(receipt_pin, path=str(RECEIPT)),
        'artifacts': before, 'path_count': len(flattened), 'counts': counts,
        'both_observations_equal': True, 'available_content_double_read': True,
        'capture_available_count': sum(row['capture']['state'] == 'available' for row in before.values()),
        'cargo_available_count': sum(row['cargo']['state'] == 'available' for row in before.values()),
        'cargo_missing_count': sum(row['cargo']['state'] == 'ENOENT' for row in before.values()),
        'physical_availability_cause_established': False,
        'original_receipt_modified': False, 'artifact_files_modified': False,
        'repository_modified': False, 'project_code_executed': False,
        'signals_sent': False, 'tests_executed': 0,
        'complete_native_qualification': False,
    }
    DEST.mkdir(mode=0o700)
    encoded = (json.dumps(result, indent=2, sort_keys=True) + '\n').encode()
    with (DEST / 'inventory.json').open('xb') as stream:
        stream.write(encoded)
    print(json.dumps({'path': str(DEST / 'inventory.json'), 'bytes': len(encoded),
                      'sha256': hashlib.sha256(encoded).hexdigest(), 'counts': counts,
                      'capture_available_count': result['capture_available_count'],
                      'cargo_available_count': result['cargo_available_count'],
                      'cargo_missing_count': result['cargo_missing_count']}, sort_keys=True), flush=True)
    require(counts == {'available': 6, 'ENOENT': 6, 'other_error': 0}
            and result['capture_available_count'] == 6 and result['cargo_missing_count'] == 6,
            'Availability differs from exact prior stat observation; preserve inventory and stop')


if __name__ == '__main__':
    main()
