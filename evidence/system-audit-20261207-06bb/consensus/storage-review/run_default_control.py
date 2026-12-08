import os, subprocess, hashlib, json, time
from pathlib import Path
root=Path('/home/qian-qi/chain-storage-concurrency-06bb')
binary=root/'trnm_data_availability'
expected='b3581526437c543ec29dcc9ca7f2dc909f14fa6aa849f674b7f0905bc8907a37'
assert hashlib.sha256(binary.read_bytes()).hexdigest()==expected
env=os.environ.copy()
env['TMPDIR']=str(root/'tmp')
env.pop('RUST_TEST_THREADS',None)
env.pop('SQLITE_TMPDIR',None)
args=[str(binary),'bep52','--nocapture']
registration={'binary_sha256':expected,'source_manifest_sha256':'9a50a82de330d97dc5c9859313bbdd60358ce7b78f3b89a522c081cd48c5cb97','source_base':'dc4bbc311e9aaba73cd3b94fdc100d7fa9de3236','argv':args,'TMPDIR':env['TMPDIR'],'RUST_TEST_THREADS':env.get('RUST_TEST_THREADS'),'SQLITE_TMPDIR':env.get('SQLITE_TMPDIR'),'thread_count':'libtest default, no command-line override','cpu_quota_percent':200,'memory_max_bytes':8589934592,'build_reused_not_rebuilt':True,'scope':'single full focused117 control with quota-independent temp directory; all failures retained'}
(root/'full-default-registration.json').write_text(json.dumps(registration,indent=2)+'\n')
t=time.monotonic_ns()
try:
 p=subprocess.run(args,env=env,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60,check=False)
 out,err,code,timedout=p.stdout,p.stderr,p.returncode,False
except subprocess.TimeoutExpired as e:
 out,err,code,timedout=e.stdout or b'',e.stderr or b'',None,True
(root/'full-default.stdout').write_bytes(out)
(root/'full-default.stderr').write_bytes(err)
receipt={'registration':registration,'exit_code':code,'timed_out':timedout,'elapsed_ns':time.monotonic_ns()-t,'stdout_sha256':hashlib.sha256(out).hexdigest(),'stderr_sha256':hashlib.sha256(err).hexdigest()}
(root/'full-default.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))
print(out.decode(errors='replace'))
print(err.decode(errors='replace'))
