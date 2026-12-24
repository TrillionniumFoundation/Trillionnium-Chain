"""Independent native calloc census; no finality semantics in the observer.

Run with the frozen checkout's source hash. The runner captures the full native
build receipt, exact request hash and every forced allocation failure. It
writes only under the audit directory, never into the target checkout.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

parser=argparse.ArgumentParser()
parser.add_argument('--repo',type=Path,required=True)
parser.add_argument('--kind',choices=('typed','raw'),required=True)
parser.add_argument('--label',required=True)
parser.add_argument('--expected-source',required=True)
args=parser.parse_args()
repo=args.repo.resolve(strict=True)
audit=Path(__file__).resolve().parent
sys.path.insert(0,str(repo))
from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bundle import COMMITTEE,CONTEXT,FIXTURE,frame as typed_frame
kind='release_finality_bundle' if args.kind=='typed' else 'release_finality_bundle_wire'
source=repo/f'hia/src/consensus/{kind}.hepta'
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(source.read_bytes())==args.expected_source,'Source differs from specified frozen hash'
if args.kind=='typed':
    request_bytes=typed_frame(*(json.loads(x.read_bytes()) for x in (COMMITTEE,CONTEXT,FIXTURE)))
else:
    docs=[x.read_bytes() for x in (COMMITTEE,CONTEXT,FIXTURE)]
    request_bytes=b'RLFW0001'+struct.pack('<QQQ',*(len(d) for d in docs))+b''.join(docs)
request=audit/f'{args.label}-request.bin'
request.write_bytes(request_bytes)
observer_source=audit/'allocation-observer.c'
observer=audit/'allocation-observer'
compiled=subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-rdynamic',str(observer_source),'-ldl','-o',str(observer)],check=True,capture_output=True,timeout=30)
assert not compiled.stderr
reports=[]
for backend in ('selfhost','direct'):
    with NativeModule(source,byte_exports=('f0',),backend=backend) as native:
        def observe(index):
            done=subprocess.run([str(observer),str(native.library),str(request),'137',str(index)],check=True,capture_output=True,timeout=55)
            assert not done.stderr,done.stderr
            assert len(done.stdout)==32+137+len(request_bytes)+13
            rc,calls,denied,live=struct.unpack_from('<4Q',done.stdout)
            assert done.stdout[32+137:32+137+len(request_bytes)]==request_bytes,'Input changed'
            assert done.stdout[-13:]==b'\x6d'*13,'Scratch suffix changed'
            return rc,calls,denied,live,done.stdout[32:32+137]
        rc,count,denied,live,out=observe(0)
        assert (rc,denied,live)==(0,0,0),(backend,rc,denied,live)
        assert out[120:]==b'\xa5'*17
        success=out[:120].hex()
        rows=[]
        for failure in range(1,count+1):
            rc,calls,denied,live,out=observe(failure)
            assert (rc,calls,denied,live)==(4,failure,1,0),(backend,failure,rc,calls,denied,live)
            assert out==b'\xa5'*137,(backend,failure,'Partial output on refusal')
            rows.append({'fail_at':failure,'code':rc,'calls':calls,'denied':denied,'live':live})
        assert sha(source.read_bytes())==args.expected_source,'Source changed during audit'
        report={'label':args.label,'backend':backend,'source_sha256':args.expected_source,
                'observer_source_sha256':sha(observer_source.read_bytes()),'request_sha256':sha(request_bytes),
                'native_artifact_sha256':native.artifact_sha256,'build_receipt':native.receipt,
                'normal_success_output_hex':success,'native_callocs':count,'faults':rows,
                'input_unchanged':True,'output_atomic':True,'scratch_suffix_unchanged':True}
        reports.append(report)
        print(json.dumps({key:value for key,value in report.items() if key not in ('build_receipt','faults','normal_success_output_hex')}),flush=True)
(audit/f'{args.label}-allocation-observations.json').write_text(json.dumps(reports,indent=2)+'\n')
