"""Archive completed carrier evidence; leave source trees and original outputs untouched."""
from pathlib import Path
import hashlib, io, json, os, stat, tarfile

BASE = Path('/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223')
V2 = BASE / 'cli-carrier-final-c-v2'
ARCHIVE = BASE / 'cli-carrier-c-evidence-v1.tar.xz'
MANIFEST = BASE / 'cli-carrier-c-evidence-v1.manifest.json'
RECEIPT = BASE / 'cli-carrier-c-evidence-v1.receipt.json'
ROOTS = ('cli-carrier-donor-prepare-v1', 'cli-carrier-donor-repair-v1',
         'cli-carrier-final-c-v1', 'cli-carrier-final-c-v2',
         'cli-carrier-final-c-v1-preflight', 'cli-carrier-final-c-v2-preflight')
SIDECARS = ('cli-carrier-final-c-v1-controller.py', 'cli-carrier-final-c-v1-settings.json',
            'cli-carrier-final-c-v2-controller.py', 'cli-carrier-final-c-v2-settings.json',
            'cli-carrier-final-c-v1-tool-inspection.json', 'cli-carrier-final-c-v1-tool-descriptors.json',
            'cli-carrier-final-c-v2-runtime-status.json', 'cli-carrier-final-c-v2-runtime-start.json',
            'cli-carrier-final-c-v2-runtime-process-output.json')

def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False)+'\n').encode()

def pin(path):
    assert path.resolve(strict=True) == path and not path.is_symlink()
    with path.open('rb') as source:
        before = os.fstat(source.fileno())
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        sha, size = hashlib.sha256(), 0
        for block in iter(lambda: source.read(1048576), b''):
            sha.update(block); size += len(block)
        after = os.fstat(source.fileno())
    keys = ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
    assert all(getattr(before,k) == getattr(after,k) for k in keys) and size == before.st_size
    return {'bytes':size, 'sha256':sha.hexdigest()}

assert BASE.resolve(strict=True) == BASE
for path in (ARCHIVE, MANIFEST, RECEIPT):
    assert not path.exists() and not path.is_symlink()
assert pin(V2/'summary.json') == {'bytes':9751, 'sha256':'2ca692209d432c0bd05189dcf0890d5092ea95676d47ee8da814a051bda483a4'}
summary = json.loads((V2/'summary.json').read_bytes())
assert summary['status'] == 'PASS' and summary['completed_stages'] == summary['passed_stages'] == 7
assert summary['control_methods_passed'] == 24 and all(summary['guards'].values()) and not summary['errors']
publication = json.loads((V2/'publication.after.json').read_bytes())
binary = V2/'qualification/source_carrier_v3'
assert pin(binary) == publication['source_carrier_v3']
assert pin(V2/'qualification/manifest.json') == publication['manifest.json']
selected = []
for name in ROOTS:
    root = BASE/name
    assert root.resolve(strict=True) == root and root.is_dir()
    for directory, directories, files in os.walk(root, followlinks=False):
        current = Path(directory)
        assert not current.is_symlink()
        if current == V2/'qualification':
            directories.remove('delivered')
        assert all(not (current/child).is_symlink() for child in directories)
        selected.extend(current/child for child in files if current/child != binary)
selected += [BASE/name for name in SIDECARS]
assert len(selected) == len(set(selected))
rows = [{'path':p.relative_to(BASE).as_posix(), 'remote_path':str(p),
         'mode':stat.S_IMODE(p.stat().st_mode), **pin(p)} for p in sorted(selected)]
manifest = {
    'schema':'trnm.audit.carrier-c-evidence-delivery.v1',
    'source_commit':'384220a665ef27bd830a0e873829c550fefea9b0',
    'donor_commit':'d7624f818394c5d365f5d610dbd125396aa3cf7d',
    'v2_job_id':'1a2a340d6ac-d253-13896', 'v2_status':'PASS',
    'v1_job_id':'1a2a3399437-d253-137ee', 'v1_status':'FAIL',
    'files':rows, 'file_count':len(rows), 'copied_bytes':sum(r['bytes'] for r in rows),
    'all_completed_command_stdout_stderr_json_retained':True,
    'omitted_from_transfer_only':[
        {'path':str(binary), **publication['source_carrier_v3'],
         'reason':'Actual large native carrier remains at its original remote path; independently rehashed before packing.'},
        {'path':str(V2/'qualification/delivered'), 'payload_files':11232, 'payload_bytes':211647619,
         'manifest':{'path':str(V2/'qualification/manifest.json'), **publication['manifest.json']},
         'reason':'Duplicate source payload retained unchanged remotely; its complete original manifest and readback logs are included.'}],
    'archive_metadata':'Original file bytes and modes preserved. Archive uid/gid/names/timestamps normalized.',
    'source_delivery_only':True, 'legacy_files_consumers_migrated':False,
    'current_worker_or_node_qualified':False, 'whole_chain_native':False, 'production_activation':False,
}
raw_manifest = encode(manifest)
with MANIFEST.open('xb') as destination:
    destination.write(raw_manifest)
with ARCHIVE.open('xb') as destination:
    with tarfile.open(fileobj=destination, mode='w:xz', preset=6) as archive:
        for row in rows:
            path = BASE/row['path']
            assert pin(path) == {k:row[k] for k in ('bytes','sha256')}
            info = tarfile.TarInfo(row['path'])
            info.size, info.mode, info.mtime = row['bytes'], row['mode'], 0
            with path.open('rb') as source:
                archive.addfile(info, source)
            assert pin(path) == {k:row[k] for k in ('bytes','sha256')}
        info = tarfile.TarInfo('delivery-manifest.json')
        info.size, info.mode, info.mtime = len(raw_manifest), 0o600, 0
        archive.addfile(info, io.BytesIO(raw_manifest))
receipt = {'schema':'trnm.audit.carrier-c-archive-receipt.v1', 'status':'CREATED',
           'archive':{'path':str(ARCHIVE), **pin(ARCHIVE)},
           'manifest':{'path':str(MANIFEST), **pin(MANIFEST)},
           'file_count':len(rows), 'member_count':len(rows)+1,
           'source_or_original_evidence_changed':False,
           'large_native_and_duplicate_payload_retained_remote':True}
with RECEIPT.open('xb') as destination:
    destination.write(encode(receipt))
print(json.dumps(receipt, sort_keys=True))
