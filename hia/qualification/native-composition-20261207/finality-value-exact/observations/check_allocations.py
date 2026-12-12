from pathlib import Path
import hashlib,json,struct,subprocess,shutil
root=Path(__file__).resolve().parent
build=Path('/tmp/finality-value-exact-final')
source=Path('/tmp/finality-load-owner-audit/load-allocation-observer.c')
observer=Path('/tmp/finality-load-owner-audit/load-allocation-observer')
sha=lambda raw:hashlib.sha256(raw).hexdigest()
raw=b'RLFJ0001'+struct.pack('<2Q',7,0)+b'{\"a\":0,\"a\":1}'
request=root/'request.bin';request.write_bytes(raw)
shutil.copyfile(source,root/'allocation-observer.c')
reports=[]
for backend in ('selfhost','direct'):
 library=build/f'{backend}.so'
 receipt=json.loads((build/f'{backend}.json').read_text())
 assert receipt['artifact_sha256']==sha(library.read_bytes())
 rows=[]
 for fail in range(3):
  done=subprocess.run([str(observer),str(library),str(request),'137',str(fail)],capture_output=True,check=True,timeout=30)
  assert not done.stderr,done.stderr
  code,calls,denied,live=struct.unpack_from('<4Q',done.stdout)
  assert (code,calls,denied,live)==((4,fail,1,0) if fail else (24,2,0,0))
  assert len(done.stdout)==32+137+len(raw)+13
  assert done.stdout[32:169]==b'\xa5'*137
  assert done.stdout[169:169+len(raw)]==raw
  assert done.stdout[-13:]==b'\x6d'*13
  rows.append(dict(fail_at=fail,status=code,calls=calls,denied=denied,live=live))
 report=dict(result='PASS',backend=backend,artifact_sha256=sha(library.read_bytes()),build_receipt=receipt,
  source_sha256=sha(source.read_bytes()),observer_sha256=sha(observer.read_bytes()),request_sha256=sha(raw),
  observations=rows,all_live_allocations_after=0,all_failed_output_and_input_unchanged=True,scratch_suffix_unchanged=True,
  independent_agent_review=False)
 reports.append(report)
 print(json.dumps({k:v for k,v in report.items() if k not in ('build_receipt','observations')},sort_keys=True),flush=True)
(root/'allocation-observations.json').write_text(json.dumps(reports,sort_keys=True,indent=2)+'\n')
