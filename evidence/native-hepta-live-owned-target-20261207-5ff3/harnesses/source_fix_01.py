import pathlib,json,hashlib,subprocess,sys,os
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'live';out=stage/'source-fix-01';assert not out.exists();out.mkdir()
parent='d06d1b78ae421735e90eb6cac7c7b8eb54da6c0e';path='trillionnium/crates/trnm-pon-node/examples/hepta_head_owned_target.rs'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==parent
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
assert hashlib.sha256((repo/path).read_bytes()).hexdigest()=='1705870373b7f7acc2d94566d76efb1d47dfba6be2731cb2e1d1178d0c708c65'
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
msg=out/'COMMIT_MESSAGE.txt';msg.write_text('fix(chain): convert development driver wire and hex errors explicitly\n\nPreserve the first actual compile failure. Convert WireError through Debug\nand hex/key parsing through explicit strings at the development driver only.\nNo owner, kernel cap, journal, fixed worker or permission behavior changes.\nExecution remains pending on this follow-up source.\n')
run('commit',['git','-c','user.name=ChatGPT','-c','user.email=chatgpt@users.noreply.github.com','commit','--file',str(msg)])
manifest=json.loads((stage/'SOURCE_MANIFEST.json').read_text())
for entry in manifest:
 raw=(repo/entry['path']).read_bytes();entry.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),git_blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())
identity={'source_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'source_tree':subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=repo,text=True).strip(),'source_parent':parent,'branch':'feature/chain-hepta-live-owned-target-20261207-5ff3','files':manifest}
(out/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n');(out/'COMMIT_IDENTITY.json').write_text(json.dumps(identity,sort_keys=True,indent=2)+'\n')
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
print(json.dumps({k:v for k,v in identity.items() if k!='files'}),flush=True)
