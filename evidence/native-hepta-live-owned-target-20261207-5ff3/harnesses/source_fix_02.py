import pathlib,json,hashlib,subprocess,sys,os
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'live';out=stage/'source-fix-02';assert not out.exists();out.mkdir()
parent='c22d4142c181714a7ffacced2f5a2889e6c667f1';path='trillionnium/crates/trnm-pon-node/examples/support/hepta_head_target_owned.rs'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==parent
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
assert hashlib.sha256((repo/path).read_bytes()).hexdigest()=='5e6c16ee28084d5c872a1b8d446ef6b771842f029f1cb4ff299c9e25171c32b9'
env=os.environ.copy();env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];env['RUSTUP_HOME']='/home/qq/.rustup';env['CARGO_HOME']=str(root/'cargo')
def run(name,cmd):
 p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/(name+'.log')).write_bytes(p.stdout)
 print(json.dumps({'name':name,'exit_code':p.returncode,'bytes':len(p.stdout),'sha256':hashlib.sha256(p.stdout).hexdigest()}),flush=True);assert p.returncode==0,p.stdout.decode()
run('preflight',['bash','scripts/project-preflight.sh'])
(repo/path).write_text(sys.argv[1])
run('format',['rustfmt','--edition','2021','--config','skip_children=true',path])
run('inventory',['python3','scripts/refresh_distributed_source_inventory.py','--check'])
run('source-diff-check',['git','diff','--check'])
assert subprocess.check_output(['git','diff','--name-only'],cwd=repo,text=True).splitlines()==[path]
(out/'source.diff').write_bytes(subprocess.check_output(['git','diff','--',path],cwd=repo))
subprocess.run(['git','add','--sparse','--',path],cwd=repo,check=True)
msg=out/'COMMIT_MESSAGE.txt';msg.write_text('refactor(chain): keep owned target variants compact without lint exceptions\n\nBox the process observation and private fixed owner to satisfy strict Clippy\nlarge-enum checks. Preserve ownership, one-use consumption and wire bytes.\nKeep the actual passing native run and failed Clippy log from the parent.\nExecution remains pending on this immutable follow-up source.\n')
run('commit',['git','-c','user.name=ChatGPT','-c','user.email=chatgpt@users.noreply.github.com','commit','--file',str(msg)])
manifest=json.loads((stage/'SOURCE_MANIFEST.json').read_text())
for entry in manifest:
 raw=(repo/entry['path']).read_bytes();entry.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),git_blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())
identity={'source_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'source_tree':subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=repo,text=True).strip(),'source_parent':parent,'branch':'feature/chain-hepta-live-owned-target-20261207-5ff3','files':manifest}
(out/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n');(out/'COMMIT_IDENTITY.json').write_text(json.dumps(identity,sort_keys=True,indent=2)+'\n')
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
print(json.dumps({k:v for k,v in identity.items() if k!='files'}),flush=True)
