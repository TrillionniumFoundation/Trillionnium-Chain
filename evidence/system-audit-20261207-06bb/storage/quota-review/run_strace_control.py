import os,subprocess,hashlib,json,time
from pathlib import Path
root=Path('/home/qian-qi/chain-storage-concurrency-06bb')
binary=root/'trnm_data_availability'
assert hashlib.sha256(binary.read_bytes()).hexdigest()=='b3581526437c543ec29dcc9ca7f2dc909f14fa6aa849f674b7f0905bc8907a37'
sel='cell::bep52_storage::peer::tests::native_tcp_4mib_pieces_use_16k_requests_and_preserve_two_original_cache_rows'
paths=['/tmp',str(root)]
mounts=[]
for line in Path('/proc/self/mountinfo').read_text().splitlines():
 fields=line.split()
 mp=fields[4].replace('\\040',' ')
 if any(p==mp or p.startswith(mp.rstrip('/')+'/') for p in paths):
  mounts.append(line)
env=os.environ.copy()
env['TMPDIR']='/tmp'
env.pop('RUST_TEST_THREADS',None)
env.pop('SQLITE_TMPDIR',None)
args=['/usr/bin/strace','-f','-qq','-yy','-e','trace=pwrite64,write,writev,pwritev,pwritev2,ftruncate,fsync,fdatasync','-e','status=failed','-o',str(root/'tmp-io.trace'),str(binary),'--exact','--nocapture','--test-threads=1',sel]
t=time.monotonic_ns()
p=subprocess.run(args,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45)
(root/'tmp-io.stdout').write_bytes(p.stdout)
(root/'tmp-io.stderr').write_bytes(p.stderr)
rec={'argv':args,'TMPDIR':'/tmp','elapsed_ns':time.monotonic_ns()-t,'exit_code':p.returncode,'mount_ancestry':mounts,'instrumentation':'strace logs failed writes/fsync/ftruncate only; timing perturbed','artifacts':{}}
for name in ['tmp-io.stdout','tmp-io.stderr','tmp-io.trace']:
 b=(root/name).read_bytes();rec['artifacts'][name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
(root/'tmp-io.json').write_text(json.dumps(rec,indent=2)+'\n')
print(json.dumps(rec))
print((root/'tmp-io.trace').read_text())
