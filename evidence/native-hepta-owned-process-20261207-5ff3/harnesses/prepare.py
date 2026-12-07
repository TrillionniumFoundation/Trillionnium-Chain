import pathlib,json,hashlib,subprocess,sys,os,ast
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';out=root/'stage5'/'owned';assert not out.exists();out.mkdir()
data=json.loads(sys.argv[1]);parent='9f9d8830824f923767147ba40e6c3add5e0277c1';branch='feature/chain-hepta-owned-process-20261207-5ff3'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==parent
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
env=os.environ.copy();env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];env['RUSTUP_HOME']='/home/qq/.rustup';env['CARGO_HOME']=str(root/'cargo')
def run(name,cmd):
 p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/(name+'.log')).write_bytes(p.stdout)
 print(json.dumps({'name':name,'exit_code':p.returncode,'bytes':len(p.stdout),'sha256':hashlib.sha256(p.stdout).hexdigest()}),flush=True);assert p.returncode==0,p.stdout.decode();return p.stdout
run('preflight',['bash','scripts/project-preflight.sh']);run('branch',['git','switch','-c',branch])
for f in data['files']:
 path=repo/f['path'];assert not path.exists();path.write_text(f['content'])
 if path.suffix=='.py':ast.parse(f['content'],filename=f['path'])
run('format',['rustfmt','--edition','2021','--config','skip_children=true',data['files'][0]['path']])
inventory='trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs';map_path='config/pon/pq-corpus-current-source-v2.json';reader_path='scripts/ci/pq_corpus_current_v2.py'
old_map=(repo/map_path).read_bytes();old_reader=(repo/reader_path).read_text();m=json.loads(old_map)
def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
run('inventory-refresh',['python3','scripts/refresh_distributed_source_inventory.py'])
old_blobs=m['current_git_blob_map_sha256'];raw=(repo/inventory).read_bytes();m['replacements'][inventory]['current_git_blob']=blob(raw);m['replacements'][inventory]['current_sha256']=hashlib.sha256(raw).hexdigest()
frozen=json.loads((repo/'config/pon/pq-cross-branch-corpus-v1.json').read_text())['pinned_blobs'];blobs=dict(frozen)
for p,v in m['replacements'].items():blobs[p]=v['current_git_blob']
for p,v in m['additions'].items():blobs[p]=v['current_git_blob']
m['current_git_blob_map_sha256']=hashlib.sha256(json.dumps(blobs,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
raw=(json.dumps(m,sort_keys=True,indent=2)+'\n').encode();(repo/map_path).write_bytes(raw)
old_pin=hashlib.sha256(old_map).hexdigest();assert old_reader.count(old_pin)==1 and old_reader.count(old_blobs)==1
(repo/reader_path).write_text(old_reader.replace(old_pin,hashlib.sha256(raw).hexdigest()).replace(old_blobs,m['current_git_blob_map_sha256']))
run('inventory-check',['python3','scripts/refresh_distributed_source_inventory.py','--check'])
run('source-check',['python3','scripts/ci/pq_corpus_current_v2.py'])
run('diff-check',['git','diff','--check'])
files=[]
for path in [f['path'] for f in data['files']]+[inventory,map_path,reader_path]:
 raw=(repo/path).read_bytes();files.append({'path':path,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':blob(raw),'content':raw.decode()})
for path,pin in [('scripts/dev_owned_evaluation.py','280e4d127f2168ca085e540ebc95f608fc35768d09df463f921303393c775d81'),('scripts/w1_owned_process_collector_v1.py','781dcb4a9c9807652a278f74464e521fc85546ed4c6c9549ceab54bbe414ddaf'),('scripts/dev_owned_wait4_timeval.py','79996cac255461c3b51ccc07397b8cbf16259f250097a04f07c20e6f01d64998')]:
 assert hashlib.sha256((repo/path).read_bytes()).hexdigest()==pin
candidate={'schema':'trnm-hepta-head-owned-process-candidate-v1','status':'CODE_CANDIDATE_EXECUTION_PENDING','base_commit':parent,'branch':branch,'source_files':[{k:v for k,v in f.items() if k!='content'} for f in files],'original_owned_measurement_collector_raw_wait4_unchanged':True,'scope':'Fixed pre-exec per-process seconds CPU ceiling and actual owned wait4 observation. No Node/M12 join, nanosecond/task-tree cap, full cost, Evaluation-purpose, labels, FinalUse or settlement.'}
cp='evidence/native-hepta-owned-process-20261207-5ff3/CANDIDATE.json';p=repo/cp;assert not p.exists();p.parent.mkdir(parents=True);p.write_text(json.dumps(candidate,sort_keys=True,indent=2)+'\n')
raw=p.read_bytes();files.append({'path':cp,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':blob(raw),'content':raw.decode()})
(out/'SOURCE_MANIFEST.json').write_text(json.dumps([{k:v for k,v in f.items() if k!='content'} for f in files],sort_keys=True,indent=2)+'\n')
raw=(json.dumps({'files':files,'parent':parent,'branch':branch},ensure_ascii=True,separators=(',',':'))+'\n').encode();(out/'SOURCE_BUNDLE.json').write_bytes(raw)
print(json.dumps({'files':candidate['source_files'],'candidate':cp,'source_bundle_bytes':len(raw),'source_bundle_sha256':hashlib.sha256(raw).hexdigest()}),flush=True)
