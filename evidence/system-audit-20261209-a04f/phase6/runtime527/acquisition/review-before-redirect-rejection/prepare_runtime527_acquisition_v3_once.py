"""Create only a fresh, private source/input directory. No network or installs."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

WORKFLOW='trnm-a04fb8df-runtime527-offline-cpu312-03'
ROOT=Path('/home/qq/chain-a04f-runtime527-wheelcache-03')
CAPSULE_SHA256='84339e94b465b577dcedd9c288f9ff13c4600eb99cccb1524fdd159843a6675e'
raw=sys.stdin.buffer.read(131073)
if len(raw)>131072 or hashlib.sha256(raw).hexdigest()!=CAPSULE_SHA256:
    raise RuntimeError('exact new source preparation capsule required')
value=json.loads(raw)
if value['workflow_id']!=WORKFLOW or value['private_root']!=str(ROOT):
    raise RuntimeError('preparation workflow identity differs')
if ROOT.exists() or ROOT.is_symlink():
    raise RuntimeError('private target already exists; inspect the original preparation instead of replaying')
expected={'source/acquire_runtime527_ai395_v3_once.py','source/runtime527-acquisition-native-v3-input.json'}
if set(value['files'])!=expected:
    raise RuntimeError('wrong prepared source roster')
decoded={}
for name,entry in value['files'].items():
    data=base64.b64decode(entry['base64'],validate=True)
    if len(data)!=entry['bytes'] or hashlib.sha256(data).hexdigest()!=entry['sha256']:
        raise RuntimeError('prepared source bytes differ')
    decoded[name]=data
ROOT.mkdir(mode=0o700)
for directory in ('source','inputs','evidence'):
    (ROOT/directory).mkdir(mode=0o700)
for name,data in decoded.items():
    with (ROOT/name).open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    (ROOT/name).chmod(0o600)
receipt=dict(schema='trnm-runtime527-private-preparation-v3',workflow_id=WORKFLOW,
    private_root=str(ROOT),capsule_sha256=CAPSULE_SHA256,input_sha256=value['input_sha256'],
    files={name:{key:entry[key] for key in ('bytes','sha256')} for name,entry in value['files'].items()},
    partial_file_present=False,network_fetch_executed=False,model_tests_executed=False)
with (ROOT/'prepared.json').open('x') as stream:
    json.dump(receipt,stream,sort_keys=True,indent=2)
    stream.write('\n')
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps(receipt,sort_keys=True),flush=True)
