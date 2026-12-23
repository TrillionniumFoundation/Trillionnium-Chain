import json, hashlib, tarfile, os
from pathlib import Path, PurePosixPath
base=Path('/workspace/scratch/0fcd639f67e3/audit_evidence/source-gates-a5-v1-transfer')
dest=Path('/workspace/scratch/0fcd639f67e3/chain/docs/audit/20261223-functional-0fcd/evidence/source-gates-a5-v1')
assert not dest.exists()
archive=base/'transfer.tar.gz'
with archive.open('xb') as f:
    for n in range(0,2942301,65536):
        f.write((base/('part-'+str(n))).read_bytes())
raw=archive.read_bytes()
assert len(raw)==2942301
assert hashlib.sha256(raw).hexdigest()=='cd366306595d653b4bea7a763e320e946f51ebd852c153e509b9b6ccbb00398a'
payload={}
with tarfile.open(archive,mode='r:gz') as t:
    for m in t:
        p=PurePosixPath(m.name)
        assert m.isfile() and not p.is_absolute() and '..' not in p.parts
        assert m.name not in payload and str(p)==m.name
        data=t.extractfile(m).read()
        assert len(data)==m.size
        payload[m.name]=data
assert len(payload)==83
manifest=json.loads(payload['remote-transfer-manifest.json'])
assert set(payload)==set(manifest['payload_files'])|{'remote-transfer-manifest.json'}
for path,record in manifest['payload_files'].items():
    data=payload[path]
    assert len(data)==record['bytes']
    assert hashlib.sha256(data).hexdigest()==record['sha256'],path
assert manifest['exact_input_count']==58
assert len(manifest['original_files'])==23
dest.mkdir()
for path,data in sorted(payload.items()):
    out=dest/path
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('xb') as f:f.write(data)
    os.chmod(out,0o644)
print(json.dumps({'result':'EXTRACTED_VERIFIED_BYTES','destination':str(dest),'files':len(payload),'bytes':sum(map(len,payload.values())),'archive_sha256':hashlib.sha256(raw).hexdigest()}))
