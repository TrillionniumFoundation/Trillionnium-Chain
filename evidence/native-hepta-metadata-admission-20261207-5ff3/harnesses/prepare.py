import pathlib,json,hashlib,subprocess,sys,os
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';out=root/'stage6'/'metadata';assert not out.exists();out.mkdir(parents=True)
data=json.loads(sys.argv[1]);old='11e3f0147ca29e7153598d4db7221840616bd787';parent='ed6f5b661a7c73d884a7f88b83ae39a02d1438c2';branch='feature/chain-hepta-metadata-admission-20261207-5ff3'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==old
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
env=os.environ.copy();env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];env['RUSTUP_HOME']='/home/qq/.rustup';env['CARGO_HOME']=str(root/'cargo');env['PYTHONDONTWRITEBYTECODE']='1'
def run(name,cmd):
 p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/(name+'.log')).write_bytes(p.stdout)
 print(json.dumps({'name':name,'exit_code':p.returncode,'bytes':len(p.stdout),'sha256':hashlib.sha256(p.stdout).hexdigest()}),flush=True);assert p.returncode==0,p.stdout.decode();return p.stdout
run('preflight-before-fetch',['bash','scripts/project-preflight.sh'])
run('fetch',['git','fetch','--depth=9','origin','feature/chain-hepta-owned-process-20261207-5ff3'])
assert subprocess.check_output(['git','rev-parse','FETCH_HEAD'],cwd=repo,text=True).strip()==parent
assert subprocess.check_output(['git','rev-parse',old+'^{tree}'],cwd=repo,text=True).strip()==subprocess.check_output(['git','rev-parse',parent+'^{tree}'],cwd=repo,text=True).strip()
run('branch',['git','switch','-c',branch,parent]);run('preflight',['bash','scripts/project-preflight.sh'])
for entry in data['files']:
 path=repo/entry['path']
 if entry['expected_sha256'] is None:assert not path.exists(),entry['path']
 else:assert hashlib.sha256(path.read_bytes()).hexdigest()==entry['expected_sha256'],entry['path']
 path.write_text(entry['content'])
run('format',['rustfmt','--edition','2021','--config','skip_children=true',*[e['path'] for e in data['files'] if e['path'].endswith('.rs')]])
inventory='trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs';map_path='config/pon/pq-corpus-current-source-v2.json';reader_path='scripts/ci/pq_corpus_current_v2.py'
old_map=(repo/map_path).read_bytes();old_reader=(repo/reader_path).read_text();mapping=json.loads(old_map)
def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
run('inventory-refresh',['python3','scripts/refresh_distributed_source_inventory.py'])
old_blobs=mapping['current_git_blob_map_sha256'];updated=[]
for path in [entry['path'] for entry in data['files']]+[inventory]:
 for section in ['replacements','additions']:
  if path in mapping[section]:
   raw=(repo/path).read_bytes();mapping[section][path]['current_git_blob']=blob(raw);mapping[section][path]['current_sha256']=hashlib.sha256(raw).hexdigest();updated.append(path)
frozen=json.loads((repo/'config/pon/pq-cross-branch-corpus-v1.json').read_text())['pinned_blobs'];blobs=dict(frozen)
for path,value in mapping['replacements'].items():blobs[path]=value['current_git_blob']
for path,value in mapping['additions'].items():blobs[path]=value['current_git_blob']
mapping['current_git_blob_map_sha256']=hashlib.sha256(json.dumps(blobs,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
raw=(json.dumps(mapping,sort_keys=True,indent=2)+'\n').encode();(repo/map_path).write_bytes(raw)
old_pin=hashlib.sha256(old_map).hexdigest();assert old_reader.count(old_pin)==1 and old_reader.count(old_blobs)==1
(repo/reader_path).write_text(old_reader.replace(old_pin,hashlib.sha256(raw).hexdigest()).replace(old_blobs,mapping['current_git_blob_map_sha256']))
run('inventory-check',['python3','scripts/refresh_distributed_source_inventory.py','--check']);run('source-check',['python3','scripts/ci/pq_corpus_current_v2.py']);run('diff-check',['git','diff','--check'])
files=[]
for path in [e['path'] for e in data['files']]+[inventory,map_path,reader_path]:
 raw=(repo/path).read_bytes();files.append({'path':path,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':blob(raw),'content':raw.decode()})
candidate={'schema':'trnm-hepta-metadata-admission-candidate-v1','status':'CODE_CANDIDATE_EXECUTION_PENDING','base_commit':parent,'branch':branch,'source_files':[{k:v for k,v in f.items() if k!='content'} for f in files],'scope':'Metadata-only exact native head and panel identity admission; no matrix evaluation in admission, no live owner result, no target/process join, no current Evaluation, independent usefulness or settlement.','source_correspondence_scope':'Original declared-path guard plus exact source inventory; remains HOLD, no release qualification.'}
cp='evidence/native-hepta-metadata-admission-20261207-5ff3/CANDIDATE.json';p=repo/cp;assert not p.exists();p.parent.mkdir(parents=True);p.write_text(json.dumps(candidate,sort_keys=True,indent=2)+'\n')
raw=p.read_bytes();files.append({'path':cp,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':blob(raw),'content':raw.decode()})
(out/'SOURCE_MANIFEST.json').write_text(json.dumps([{k:v for k,v in f.items() if k!='content'} for f in files],sort_keys=True,indent=2)+'\n')
raw=(json.dumps({'files':files,'parent':parent,'branch':branch},ensure_ascii=True,separators=(',',':'))+'\n').encode();(out/'SOURCE_BUNDLE.json').write_bytes(raw)
print(json.dumps({'files':candidate['source_files'],'updated_declared_map_entries':updated,'candidate':cp,'source_bundle_bytes':len(raw),'source_bundle_sha256':hashlib.sha256(raw).hexdigest()}),flush=True)
