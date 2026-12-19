"""Independent exact raw bundle negatives, including live native owner census."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

repo=Path(sys.argv[1]).resolve(strict=True)
expected_source=sys.argv[2]
audit=Path(__file__).resolve().parent
cases_dir=audit/'raw-counterexamples'
sys.path.insert(0,str(repo))
from hia.tests.native_support import NativeModule
sha=lambda b:hashlib.sha256(b).hexdigest()
source=repo/'hia/src/consensus/release_finality_bundle_wire.hepta'
assert sha(source.read_bytes())==expected_source
oracle=cases_dir/'oracle'
original=json.loads((cases_dir/'original-observation.json').read_text())
assert sha(oracle.read_bytes())==original['oracle_sha256']
result=subprocess.run([str(oracle)],check=True,text=True,capture_output=True,timeout=30)
assert not result.stderr
assert sha(result.stdout.encode())==original['oracle_stdout_sha256']
cases=[json.loads(line) for line in result.stdout.splitlines()]
assert cases==json.loads((cases_dir/'cases.json').read_text())
frames=[]
for case in cases:
    docs=[bytes.fromhex(case[name+'_hex']) for name in ('committee','context','bundle')]
    request=b'RLFW0001'+struct.pack('<QQQ',*(len(d) for d in docs))+b''.join(docs)
    path=cases_dir/(case['label']+'.bin')
    path.write_bytes(request)
    frames.append((case,path,request))
assert all(row[2][32:]==frames[0][2][32:] for row in frames[-2:]),'Boundary controls must preserve exact concatenated bytes'
observer=audit/'allocation-observer'
reports=[]
for backend in ('selfhost','direct'):
    with NativeModule(source,byte_exports=('f0',),backend=backend) as native:
        rows=[]
        for case,path,request in frames:
            got=subprocess.run([str(observer),str(native.library),str(path),'137','0'],check=True,capture_output=True,timeout=55)
            assert not got.stderr
            assert len(got.stdout)==32+137+len(request)+13
            status,calls,denied,live=struct.unpack_from('<4Q',got.stdout)
            expected=case['original_status']
            wanted=bytes.fromhex(case['original_output_hex'])
            assert status==expected or expected!=0 and status==1,(backend,case['label'],status,expected)
            assert (denied,live)==(0,0),(backend,case['label'],denied,live)
            assert got.stdout[32:32+137]==wanted+b'\xa5'*(137-len(wanted)),(backend,case['label'],'Output mismatch')
            assert got.stdout[32+137:32+137+len(request)]==request
            assert got.stdout[-13:]==b'\x6d'*13
            rows.append({'label':case['label'],'original_status':expected,'native_status':status,
                         'native_callocs':calls,'denied':denied,'live':live})
        assert sha(source.read_bytes())==expected_source
        report={'backend':backend,'source_sha256':expected_source,'artifact_sha256':native.artifact_sha256,
                'build_receipt':native.receipt,'original_observation_sha256':sha((cases_dir/'original-observation.json').read_bytes()),
                'actual_native_cases':len(rows),'cases':rows,'input_and_scratch_suffix_unchanged':True,
                'output_atomic':True,'all_semantic_refusals_drop_every_owner':True}
        reports.append(report)
        print(json.dumps({k:v for k,v in report.items() if k!='build_receipt'}),flush=True)
(audit/'frozen-raw-adversarial-observations.json').write_text(json.dumps(reports,indent=2)+'\n')
