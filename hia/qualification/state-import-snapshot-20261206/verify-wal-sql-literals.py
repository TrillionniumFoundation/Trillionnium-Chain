"""Static check only: current SQL extraction against captured functions/wire."""
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import tarfile

BASE=Path('/workspace/scratch/1e67c7876368');ROOT=BASE/'Trillionnium-Chain'
sys.path.insert(0,str(ROOT))
from hia.platform.state_import_snapshot.qualification.build_wal_observer import captured_queries

def identity(path):
    raw=Path(path).read_bytes();return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

query_source=ROOT/'hia/platform/state_import_snapshot/qualification/build_wal_observer.py'
build_path=BASE/'snapshot-canonical-custody-20261206-v2/native/build.json'
part_path=Path('/tmp/trnm-row-stream-archive-parts-1e67c7876368/parts.json')
before={str(p):identity(p) for p in (Path(__file__).absolute(),query_source,build_path,part_path)}
parts=json.loads(part_path.read_text());digest=hashlib.sha256();total=0
for part in parts['parts']:
    path=Path(part['path']);actual=identity(path)
    assert actual=={key:part[key] for key in ('bytes','sha256')}
    before[str(path)]=actual
    with path.open('rb') as stream:
        for raw in iter(lambda:stream.read(1048576),b''):digest.update(raw);total+=len(raw)
assert total==parts['archive_bytes'] and digest.hexdigest()==parts['archive_sha256']

class Combined(io.RawIOBase):
    def __init__(self,parts):self.parts=iter(parts);self.current=None
    def read(self,size=-1):
        assert size>=0
        result=bytearray()
        while len(result)<size:
            if self.current is None:
                try:self.current=Path(next(self.parts)['path']).open('rb')
                except StopIteration:break
            block=self.current.read(size-len(result))
            if block:result.extend(block)
            else:self.current.close();self.current=None
        return bytes(result)
    def close(self):
        if self.current is not None:self.current.close();self.current=None
        super().close()

member='row-stream-focused-recovery-v1/sqlite-cold-full-provider/requests.raw'
wire=None
with Combined(parts['parts']) as stream,tarfile.open(fileobj=stream,mode='r|gz') as archive:
    for item in archive:
        if item.name==member:
            with archive.extractfile(item) as raw:wire=raw.read()
            break
assert wire is not None and len(wire)==17450 and hashlib.sha256(wire).hexdigest()=='1d08961803b2f8fc9e91fb2af151b5947e95a0b3f9415cc4a16045da3f98512c'
queries=[];at=0
while at<len(wire):
    op,size=struct.unpack_from('<2Q',wire,at);at+=16
    request=wire[at:at+size];assert len(request)==size;at+=size
    if op==5:
        _,length=struct.unpack_from('<2Q',request);assert length==len(request)-16
        queries.append(request[16:])
assert at==len(wire) and len(queries)==4
expected=captured_queries();build=json.loads(build_path.read_text());results=[]
assert [expected[key]['sql_bytes'] for key in ('begin','metadata','rows','commit')]==[14,1338,598,6]
for key,value in expected.items():
    actual=build['function_sources']['coordinator'][value['function']]
    assert actual=={'source':value['source'],'sha256':value['function_sha256']}
    raw=bytes.fromhex(value['sql_hex']);assert queries.count(raw)==1
    results.append({'name':key,**value,'actual_prior_wire_exact':True,'captured_function_exact':True})
after={path:identity(path) for path in before};assert after==before
report={'schema':'trnm.hia.snapshot-wal-sql-static-extraction-check.v1','status':'PASS',
    'scope':'Static current source extraction only; no new native/SQL execution or transfer of full qualification',
    'source_before':before,'source_after':after,'queries':results,
    'actual_prior_wire':{'archive_sha256':parts['archive_sha256'],'member':member,'bytes':len(wire),'sha256':hashlib.sha256(wire).hexdigest()},
    'runtime_executed':False,'full_snapshot_qualification':False}
out=BASE/'snapshot-wal-sql-static-check.json';out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print(json.dumps({'status':'PASS','widths':[r['sql_bytes'] for r in results],'functions_match':True,'actual_prior_wire_match':True,'runtime_executed':False}))
