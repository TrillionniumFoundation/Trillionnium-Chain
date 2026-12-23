"""Verify and expose the completed C source-gate archive; no project execution."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import shutil
import tarfile

BASE = Path('/workspace/scratch/0fcd639f67e3/audit_evidence/source-gates-384220a-v1-transfer')
DEST = Path('/workspace/scratch/0fcd639f67e3/audit_evidence/source-gates-384220a-v1-delivery')
SIZE = 2988654
SHA = '215d116db7dce7b7ba68803435226e546039a705a8209a75435f6ec8b582a463'
HEAD = '384220a665ef27bd830a0e873829c550fefea9b0'


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    assert not DEST.exists()
    archive = BASE / 'transfer.tar.gz'
    with archive.open('xb') as stream:
        for offset in range(0, SIZE, 65536):
            raw = (BASE / 'chunks' / ('part-' + str(offset))).read_bytes()
            assert len(raw) == min(65536, SIZE - offset)
            stream.write(raw)
    raw = archive.read_bytes()
    assert identity(raw) == {'bytes': SIZE, 'sha256': SHA}
    payload = {}
    with tarfile.open(archive, 'r:gz') as stream:
        for member in stream:
            path = PurePosixPath(member.name)
            assert member.isfile() and not path.is_absolute() and '..' not in path.parts
            assert path.as_posix() == member.name and member.name not in payload
            content = stream.extractfile(member).read()
            assert len(content) == member.size and member.mode == 0o644
            payload[member.name] = content
    manifest = json.loads(payload['remote-transfer-manifest.json'])
    assert set(payload) == set(manifest['payload_files']) | {'remote-transfer-manifest.json'}
    assert len(payload) == 92 and manifest['exact_input_count'] == 66
    assert manifest['code_head'] == HEAD and manifest['archive_operation_git_metadata_unchanged']
    for name, pin in manifest['payload_files'].items():
        assert identity(payload[name]) == pin, name
    summary = json.loads(payload['original/summary.json'])
    assert identity(payload['original/summary.json']) == {
        'bytes': 63170, 'sha256': '0ec9ee6dd7087606511dd1a51a936cd8e6e48be05bfe806265faf875a0d1e716'}
    assert summary['result'] == 'PASS' and summary['exit_code'] == 0
    assert summary['expected_head'] == summary['observed_head'] == HEAD
    assert summary['tests_executed'] == summary['expected_test_count'] == 102
    assert not summary['failed_stages'] and not summary['not_run_stages']
    methods = []
    stages = []
    for stage in summary['stages']:
        assert stage['result'] == 'PASS' and stage['exit_code'] == 0
        assert stage['source_manifest_sha256_after'] == summary['source_manifest_sha256']
        if stage['name'] != 'preflight':
            actual = stage['actual_tests']
            methods.extend(row['id'] for row in actual['entries'])
            stages.append({'name': stage['name'], 'reported_counts': actual['reported_counts']})
    assert len(methods) == len(set(methods)) == 102
    snapshot = json.loads(payload['original/source-inputs.json'])
    assert identity(payload['original/source-inputs.json'])['sha256'] == summary['source_manifest_sha256']
    assert len(snapshot) == summary['committed_paths'] == 54716
    assert sum(v['state'] == 'materialized' for v in snapshot.values()) == summary['materialized_paths'] == 15025
    assert sum(v['state'] == 'absent' for v in snapshot.values()) == summary['absent_paths'] == 39691
    for name, pin in manifest['exact_input_files'].items():
        value = payload['inputs/' + name]
        assert identity(value) == {k: pin[k] for k in ('bytes', 'sha256')}
        assert hashlib.sha1(b'blob ' + str(len(value)).encode() + b'\0' + value).hexdigest() == pin['git_blob']
    DEST.mkdir()
    shutil.copyfile(archive, DEST / 'source-gates-C-originals.tar.gz')
    compact_excluded = {'original/source-inputs.json'}
    for name, content in payload.items():
        if name in compact_excluded:
            continue
        path = DEST / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(content)
    report = {'status': 'ARCHIVE_AND_ALL_MEMBERS_VERIFIED', 'source_commit': HEAD,
              'archive': identity(raw), 'archive_members': len(payload),
              'all_member_bytes_verified': True, 'original_receipt_count': len(manifest['original_files']),
              'actual_methods': len(methods), 'distinct_actual_methods': len(set(methods)),
              'source_inputs': 66, 'stages': stages,
              'compact_view_exclusions': {name: {**identity(payload[name]),
                  'reason': 'Fully included in verified archive; not duplicated as a large expanded Git file.'}
                  for name in compact_excluded}, 'project_tests_run_by_verifier': 0}
    (DEST / 'archive-verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
