import pathlib,json,hashlib,subprocess,sys,os,datetime
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'live'
parent='b008799dfd1ee37239439498274dd18f229856e3';branch='feature/chain-hepta-live-owned-target-20261207-5ff3'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==parent
assert not (stage/'COMMIT_IDENTITY.json').exists()
payload=json.loads(sys.argv[1]);paths=payload['paths']
env=os.environ.copy();env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];env['RUSTUP_HOME']='/home/qq/.rustup';env['CARGO_HOME']=str(root/'cargo');env['PYTHONDONTWRITEBYTECODE']='1'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def pretty(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
def run(name,cmd):
 p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(stage/(name+'.log')).write_bytes(p.stdout)
 print(json.dumps({'name':name,'exit_code':p.returncode,'bytes':len(p.stdout),'sha256':sha(p.stdout)}),flush=True);assert p.returncode==0,p.stdout.decode();return p.stdout
run('resume-preflight',['bash','scripts/project-preflight.sh'])
(repo/'docs/development/HEPTA_HEAD_LIVE_OWNED_TARGET_V1.md').write_text(payload['doc'])
inventory='trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs';map_path='config/pon/pq-corpus-current-source-v2.json';reader_path='scripts/ci/pq_corpus_current_v2.py'
before=(repo/inventory).read_bytes();old_map=(repo/map_path).read_bytes();old_reader=(repo/reader_path).read_text();mapping=json.loads(old_map)
run('inventory-refresh',['python3','scripts/refresh_distributed_source_inventory.py'])
old_blobs=mapping['current_git_blob_map_sha256'];updated=[]
for path in [*paths,inventory]:
 for section in ['replacements','additions']:
  if path in mapping[section]:
   raw=(repo/path).read_bytes();mapping[section][path]['current_git_blob']=blob(raw);mapping[section][path]['current_sha256']=sha(raw);updated.append(path)
frozen=json.loads((repo/'config/pon/pq-cross-branch-corpus-v1.json').read_text())['pinned_blobs'];blobs=dict(frozen)
for section in ['replacements','additions']:
 for path,value in mapping[section].items():blobs[path]=value['current_git_blob']
mapping['current_git_blob_map_sha256']=sha(json.dumps(blobs,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode())
raw=(json.dumps(mapping,sort_keys=True,indent=2)+'\n').encode();(repo/map_path).write_bytes(raw)
old_pin=sha(old_map);assert old_reader.count(old_pin)==1 and old_reader.count(old_blobs)==1
(repo/reader_path).write_text(old_reader.replace(old_pin,sha(raw)).replace(old_blobs,mapping['current_git_blob_map_sha256']))
run('inventory-check',['python3','scripts/refresh_distributed_source_inventory.py','--check'])
guard=run('source-correspondence',['python3','scripts/ci/pq_corpus_current_v2.py'])
checked=json.loads(guard);assert checked['status']=='HOLD' and checked['current_declared_path_count']==2650 and checked['source_revision_bound'] is False
pretty(stage/'MAP_SCOPE.json',{'mapped_paths_refreshed':updated,'embedded_inventory_changed':before!=(repo/inventory).read_bytes(),'frozen_declared_path_count':2650,'source_revision_bound':False,'status':'HOLD','new_source_directly_declared':[p for p in paths if p in blobs],'new_source_not_directly_declared':[p for p in paths if p not in blobs]})
paths += [inventory,map_path,reader_path]
prefix='evidence/native-hepta-live-owned-target-20261207-5ff3';dest=repo/prefix;assert not dest.exists();dest.mkdir()
pretty(dest/'CANDIDATE.json',{'schema':'trnm-hepta-live-owned-target-candidate-v1','status':'EXECUTION_PENDING','source_parent':parent,'branch':branch,'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'implementation':'Concrete current-ELF/Python/embedded adapter owner with actual child image handshake, original sealed native execution and wait4 meter, shared target Intent/Running/Complete linear phases.','limits':['Local same-UID/kernel/dynamic dependencies trusted; no remote attestation.','No current Evaluation-purpose source/panel owner, future utility, cost completeness, adoption or settlement.','Embedded inventory list refreshed; separate2650-path declared guard remains HOLD outside new example file bodies.'],'scope':['Original target v1 schema and contract terms unchanged.','No arbitrary executable/caller callback/output archive acceptance.','Actual execution and all positive/negative evidence pending on immutable source.'],'prefreeze_observation':'Initial inventory check correctly rejected added source paths; inventory and its existing current-map pins refreshed under original rules. No Rust build/run preceded that refusal.'})
paths += [prefix+'/CANDIDATE.json'];manifest=[]
for path in paths:
 raw=(repo/path).read_bytes();manifest.append({'path':path,'bytes':len(raw),'sha256':sha(raw),'git_blob':blob(raw)})
pretty(stage/'SOURCE_MANIFEST.json',manifest);pretty(stage/'SOURCE_BUNDLE.json',[dict(e,content=(repo/e['path']).read_text()) for e in manifest])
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
print(json.dumps({'complete':True,**{k:v for k,v in identity.items() if k!='files'},'files':len(manifest),'source_manifest_sha256':sha((stage/'SOURCE_MANIFEST.json').read_bytes()),'mapped_paths_refreshed':updated,'source_bundle_bytes':(stage/'SOURCE_BUNDLE.json').stat().st_size}),flush=True)
