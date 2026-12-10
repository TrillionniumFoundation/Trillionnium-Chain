#!/usr/bin/env python3
"""Read-only exact-source correspondence to the retained bridge native run.

This does not execute Rust, fetch upstream source, or grant any qualification.
"""
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile

ROOT = Path(__file__).resolve().parents[2]
CRATE = Path('integrations/hepta-selected-cell-source-v1')
EVIDENCE = Path('evidence/system-audit-20261209-a04f/phase7/hepta-source-native')
ARCHIVES = {
    'native-result-01.tar.gz': '2916e9a20296a496f046289298403b7cbf277c7c6bb4b40a134a87368faf0515',
    'native-result-02.tar.gz': '27932ddecad010d6b776e96ae40eddc3c324120faa272d86328ce6bac22982ad',
    'native-result-03.tar.gz': 'a1c4a5fb84a749f2ab665e748db1a0a9545997205776363641e6492161390917',
}
SOURCE_RECEIPT_SHA256 = 'dacbdf145fc0a380af36afc63fd542bd931a7cd6e468bbafabf1f1c3177dd86a'
LOCK_SHA256 = 'abae3c91c4ec1a498ead142b8afa925ef5a14ed0c6eaf9971e6910ff2bf1d350'
PLAN_SHA256 = 'f2c6ea5b1038de66dedd0d58962f961cf1f24a4a92e80652fd232937c50b1ffa'
PINNED_FILES = (
    '.gitignore', 'Cargo.toml', 'src/lib.rs', 'src/descriptor.rs',
    'src/source_owner.rs', 'tests/common/mod.rs', 'tests/progress/mod.rs',
    'tests/source_root.rs',
)


class Invalid(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Invalid(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON key: ' + key)
        result[key] = value
    return result


def decode(raw):
    def invalid_constant(value):
        raise Invalid('non-finite JSON constant: ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant)


def read(root, relative, maximum=2 << 20):
    path = root / relative
    require(not relative.is_absolute() and '..' not in relative.parts, 'invalid relative path')
    for parent in [path, *path.parents]:
        if parent == root:
            break
        require(not parent.is_symlink(), 'source alias: ' + str(relative))
    require(path.is_file() and path.stat().st_size <= maximum, 'absent or oversized: ' + str(relative))
    with path.open('rb') as source:
        raw = source.read(maximum + 1)
    require(len(raw) <= maximum, 'source grew: ' + str(relative))
    return raw


def archive_files(raw):
    output = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
        members = archive.getmembers()
        require(len(members) < 100, 'archive member bound')
        require(sum(member.size for member in members) < 8 << 20, 'archive byte bound')
        for member in members:
            path = Path(member.name)
            require(not path.is_absolute() and '..' not in path.parts, 'archive path')
            if member.isdir():
                continue
            require(member.isfile() and not member.issym() and not member.islnk(), 'archive file kind')
            require(member.name not in output, 'duplicate archive member')
            stream = archive.extractfile(member)
            require(stream is not None, 'archive member missing')
            output[member.name] = stream.read()
    return output


def check(root=ROOT):
    root = Path(root).absolute()
    archives = {}
    for name, expected in ARCHIVES.items():
        raw = read(root, EVIDENCE / name)
        require(digest(raw) == expected, 'changed original execution archive: ' + name)
        archives[name] = archive_files(raw)
    first = decode(archives['native-result-01.tar.gz']['native-evidence-01/result.json'])
    second = decode(archives['native-result-02.tar.gz']['native-evidence-02/result.json'])
    require(first['status'] == 'FAILED' and first['tests_executed'] == 0, 'first failure missing')
    require(second['status'] == 'FAILED' and second['phase'] == 'strict_clippy'
            and second['passed'] == 22, 'second failure missing')
    native = archives['native-result-03.tar.gz']
    prefix = 'native-evidence-03/'
    before = native[prefix + 'initial-source-readback.json']
    after = native[prefix + 'terminal-source-readback.json']
    require(digest(before) == SOURCE_RECEIPT_SHA256 and after == before, 'source receipt drift')
    sources = decode(before)
    require(len(sources) == 2058, 'source denominator')
    for name in PINNED_FILES:
        raw = read(root, CRATE / name)
        expected = sources['checkout/' + (CRATE / name).as_posix()]
        require({'bytes': len(raw), 'sha256': digest(raw)} == expected,
                'current bridge differs from executed source: ' + name)
    require(digest(read(root, CRATE / 'Cargo.lock')) == LOCK_SHA256, 'combined lock drift')
    result = decode(native[prefix + 'result.json'])
    require(result['status'] == 'PASS_NATIVE_CONTRACT_ONLY', 'native result')
    for name in ('qualification', 'production_activation', 'consensus_authority', 'final_use_authority'):
        require(result.get(name) is False, 'unsupported authority: ' + name)
    require(result['tests_executed'] == result['passed'] == 22
            and result['failed'] == result['ignored'] == 0, 'native denominator')
    for name in ('cargo-test-compile', 'contract-tests', 'strict-clippy', 'candidate-format-check'):
        receipt = decode(native[prefix + name + '.receipt.json'])
        require(type(receipt['returncode']) is int and receipt['returncode'] == 0
                and not receipt.get('timeout'), 'command did not complete: ' + name)
    plan_raw = read(root, EVIDENCE / 'planned-tests-original.json')
    require(digest(plan_raw) == PLAN_SHA256, 'reviewed test plan drift')
    expected_names = {
        ('progress::' if row['path'].endswith('/progress/mod.rs') else '') + row['name']
        for row in decode(plan_raw)['tests']
    }
    stdout = native[prefix + 'contract-tests.stdout'].decode()
    names = re.findall(r'^test (.*?) \.\.\. ok$', stdout, re.MULTILINE)
    require(len(names) == 22 and set(names) == expected_names, 'actual test IDs')
    return {'status': 'PASS_SOURCE_AND_RETAINED_NATIVE_CORRESPONDENCE',
            'bridge_code_manifest_and_lock_files': len(PINNED_FILES) + 1,
            'original_native_tests': 22, 'tests_executed_by_this_readback': 0,
            'upstream_projection_reexecuted': False, 'qualification': False,
            'final_use_authority': False, 'prior_failures_retained': True}


if __name__ == '__main__':
    try:
        print(json.dumps(check(), indent=2))
    except (Invalid, OSError, KeyError, TypeError, tarfile.TarError) as error:
        raise SystemExit('hepta source/native correspondence failed: ' + str(error))
