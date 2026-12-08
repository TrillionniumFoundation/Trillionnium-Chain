import hashlib,json,os,subprocess,time
from pathlib import Path
root=Path('/home/qq/chain-supply-chain-06bb')
setup=json.loads((root/'setup.json').read_text());db=root/'advisory-db';tool=root/'cargo-audit'
assert hashlib.sha256(tool.read_bytes()).hexdigest()==setup['binary_sha256']
assert subprocess.check_output(['/usr/bin/git','-C',str(db),'rev-parse','HEAD'],text=True).strip()==setup['advisory_commit']
env=os.environ.copy();env['CARGO_HOME']=str(root/'cargo-home')
expected={'native':('trillionnium/Cargo.lock','ec9579d6471ee53e9494423c36fdc51baed76f3563e1c6727ba2bfd876e177da'),'fuzz':('tests/fuzz/Cargo.lock','00d729611b9d2314630863472321e69c5cb7c7cdde643e4c0901c036d4e25694')}
records=[]
for label,(relative,sha) in expected.items():
 lock=root/'resolver-a1ec'/relative;assert hashlib.sha256(lock.read_bytes()).hexdigest()==sha
 args=[str(tool),'audit','--file',str(lock),'--db',str(db),'--no-fetch','--no-yanked','--deny','warnings','--json']
 t=time.monotonic_ns();p=subprocess.run(args,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30,check=False)
 (root/('after-'+label+'.json')).write_bytes(p.stdout);(root/('after-'+label+'.stderr')).write_bytes(p.stderr)
 result=json.loads(p.stdout)
 rec={'label':label,'argv':args,'exit_code':p.returncode,'elapsed_ns':time.monotonic_ns()-t,'stdout_sha256':hashlib.sha256(p.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(p.stderr).hexdigest(),'lock_sha256':sha,'input_unchanged':hashlib.sha256(lock.read_bytes()).hexdigest()==sha,'advisories':result['vulnerabilities']['count'],'warnings':result['warnings'],'settings':result['settings']}
 records.append(rec);print(json.dumps(rec),flush=True)
(root/'after-audit-receipt.json').write_text(json.dumps({'advisory_head':setup['advisory_commit'],'tool_binary_sha256':setup['binary_sha256'],'scope':'Advisory-only supplement; does not substitute original cargo-deny full-feature frozen licenses/bans/sources/yanked gate','records':records},indent=2)+'\n')
old=(root/'resolver-receipt.json').read_bytes()
(root/'resolver-receipt-scope-correction.json').write_text(json.dumps({'receipt_sha256':hashlib.sha256(old).hexdigest(),'field':'compiler_invocations','correction':'The emitted 0 is not an instrumented count. Only cargo update and version commands were requested; no cargo build/test command was requested. Cargo may invoke rustc for metadata/version probing. Do not quote this as zero actual compiler subprocesses.'},indent=2)+'\n')

