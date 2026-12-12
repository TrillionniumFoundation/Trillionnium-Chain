import hashlib,json,struct,subprocess
from pathlib import Path
root=Path(__file__).resolve().parent
build=Path('/tmp/finality-load-exact-final')
raw=b'{"a":-0,"a":0}'
request=root/'document.bin';request.write_bytes(raw)
sha=lambda value:hashlib.sha256(value).hexdigest()
reports=[]
for label,count in [('load',1),('segments',3)]:
 for backend in ('selfhost','direct'):
  library=build/f'{label}-{backend}.so'
  receipt=json.loads((build/f'{label}-{backend}.json').read_text())
  assert receipt['artifact_sha256']==sha(library.read_bytes())
  observer=root/(label+'-allocation-observer')
  rows=[]
  for fail in range(count+1):
   args=[str(observer),str(library),str(request)]
   if label=='load':args+=['137']
   args+=[str(fail)]
   done=subprocess.run(args,check=True,capture_output=True,timeout=30)
   assert not done.stderr,done.stderr
   status,calls,denied,live=struct.unpack_from('<4Q',done.stdout)
   assert (status,calls,denied,live)==((4,fail,1,0) if fail else (24,count,0,0)),(label,backend,fail,status,calls,denied,live)
   if label=='load':
    assert len(done.stdout)==32+137+len(raw)+13
    assert done.stdout[32:32+137]==b'\xa5'*137
    assert done.stdout[32+137:32+137+len(raw)]==raw
    assert done.stdout[-13:]==b'\x6d'*13
   else:
    assert done.stdout[32:]==raw
   rows.append(dict(fail_at=fail,status=status,allocations=calls,denied=denied,live=live))
  report=dict(result='PASS',kernel=label,backend=backend,artifact_sha256=sha(library.read_bytes()),
   build_receipt=receipt,observer_source_sha256=sha((root/(label+'-allocation-observer.c')).read_bytes()),
   observer_sha256=sha(observer.read_bytes()),original_bytes_sha256=sha(raw),observations=rows,
   input_segments_all_unchanged=True,output_unchanged=True,all_live_allocations_after=0,
   independent_agent_review=False)
  reports.append(report)
  print(json.dumps({k:v for k,v in report.items() if k not in ('build_receipt','observations')},sort_keys=True),flush=True)
(root/'allocation-observations.json').write_text(json.dumps(reports,sort_keys=True,indent=2)+'\n')
