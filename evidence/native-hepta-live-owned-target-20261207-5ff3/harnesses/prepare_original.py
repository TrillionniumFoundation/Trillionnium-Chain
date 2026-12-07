import pathlib,json,hashlib,subprocess,sys,os,datetime
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'live';assert not stage.exists();stage.mkdir()
parent='b008799dfd1ee37239439498274dd18f229856e3';branch='feature/chain-hepta-live-owned-target-20261207-5ff3'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==parent
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
files=[e for arg in sys.argv[1:] for e in json.loads(arg)]
env=os.environ.copy();env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];env['RUSTUP_HOME']='/home/qq/.rustup';env['CARGO_HOME']=str(root/'cargo');env['PYTHONDONTWRITEBYTECODE']='1'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def pretty(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
def run(name,cmd):
 p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(stage/(name+'.log')).write_bytes(p.stdout)
 print(json.dumps({'name':name,'exit_code':p.returncode,'bytes':len(p.stdout),'sha256':sha(p.stdout)}),flush=True);assert p.returncode==0,p.stdout.decode();return p.stdout
run('preflight-before-branch',['bash','scripts/project-preflight.sh'])
run('branch',['git','switch','-c',branch])
run('preflight',['bash','scripts/project-preflight.sh'])
for e in files:
 path=repo/e['path']
 if e['expected_sha256'] is None:assert not path.exists(),str(path)
 else:assert sha(path.read_bytes())==e['expected_sha256'],str(path)
 path.write_text(e['content'])
run('format',['rustfmt','--edition','2021','--config','skip_children=true',*[e['path'] for e in files if e['path'].endswith('.rs')]])
for e in files:
 if e['path'].endswith('.py'):compile((repo/e['path']).read_bytes(),e['path'],'exec')
run('source-inventory',['python3','scripts/refresh_distributed_source_inventory.py','--check'])
prefix='evidence/native-hepta-live-owned-target-20261207-5ff3';dest=repo/prefix;assert not dest.exists();dest.mkdir()
candidate={'schema':'trnm-hepta-live-owned-target-candidate-v1','status':'EXECUTION_PENDING','source_parent':parent,'branch':branch,'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'implementation':'Concrete current-ELF/Python/embedded adapter owner with actual child image handshake, original sealed native execution and wait4 meter, shared target Intent/Running/Complete linear phases.','limits':['Local same-UID/kernel/dynamic dependencies trusted; no remote attestation.','No current Evaluation-purpose source/panel owner, future utility, cost completeness, adoption or settlement.','Existing declared roster does not enumerate new local head examples; HOLD is not new coverage.'],'scope':['Original target v1 schema and contract terms unchanged.','No arbitrary executable/caller callback/output archive acceptance.','Actual execution and all positive/negative evidence pending on immutable source.']}
pretty(dest/'CANDIDATE.json',candidate)
paths=[e['path'] for e in files]+[prefix+'/CANDIDATE.json'];manifest=[]
for path in paths:
 raw=(repo/path).read_bytes();manifest.append({'path':path,'bytes':len(raw),'sha256':sha(raw),'git_blob':blob(raw)})
pretty(stage/'SOURCE_MANIFEST.json',manifest)
pretty(stage/'SOURCE_BUNDLE.json',[dict(e,content=(repo/e['path']).read_text()) for e in manifest])
run('source-diff-check',['git','diff','--check'])
run('sparse-include',['git','sparse-checkout','add','/'+prefix+'/'])
subprocess.run(['git','add','--sparse','--',*paths],cwd=repo,check=True)
assert set(subprocess.check_output(['git','diff','--cached','--name-only'],cwd=repo,text=True).splitlines())==set(paths)
for e in manifest:assert subprocess.check_output(['git','show',':'+e['path']],cwd=repo)==(repo/e['path']).read_bytes()
msg=stage/'COMMIT_MESSAGE.txt';msg.write_text('feat(chain): join fixed live native owner to durable target phases\n\nFreeze actual current-ELF/Python ownership and anonymous live return binding,\nreuse the original sealed preexec collector/wait4 path, and retain Complete\nbefore releasing an opaque native prediction. Unknown or historical attempts\ncannot relaunch. Metadata admission performs no parent Q24 evaluation.\nNo source Evaluation permission, independent utility, complete cost or payment.\nExecution pending on this immutable source candidate.\n')
run('commit',['git','-c','user.name=ChatGPT','-c','user.email=chatgpt@users.noreply.github.com','commit','--file',str(msg)])
identity={'source_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'source_tree':subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=repo,text=True).strip(),'source_parent':parent,'branch':branch,'files':manifest}
pretty(stage/'COMMIT_IDENTITY.json',identity)
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
print(json.dumps({'complete':True,**{k:v for k,v in identity.items() if k!='files'},'files':len(manifest),'source_manifest_sha256':sha((stage/'SOURCE_MANIFEST.json').read_bytes()),'source_bundle_bytes':(stage/'SOURCE_BUNDLE.json').stat().st_size}),flush=True)
