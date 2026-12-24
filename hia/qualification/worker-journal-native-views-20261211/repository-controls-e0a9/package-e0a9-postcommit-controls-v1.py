#!/usr/bin/env python3
"""Preserve e0a9 exact-commit checks and normal publication observations."""
import base64, hashlib, importlib.util, json, os, pathlib, shutil, shlex, subprocess, time
BASE=pathlib.Path('/Users/qianqi')
STAGE=BASE/'chain-c70609a5-e0a9-postcommit-controls-staging-v1'
OUT=BASE/'chain-c70609a5-e0a9-postcommit-controls-package-v1'
HELPER=BASE/'chain-c70609a5-markdown-strict-package-helper-v1.py'
LABEL='e0a9-exact-repository-and-publication-evidence'
assert not STAGE.exists() and not OUT.exists()
STAGE.mkdir();OUT.mkdir()
started=time.monotonic()
def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return {'bytes':path.stat().st_size,'sha256':h.hexdigest()}
def stamp(path):
 s=path.lstat()
 return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def write(path,value):path.write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')
roots={
 'markdown_v1_failed':BASE/'chain-c70609a5-markdown-closure-evidence-e0a9-v1',
 'markdown_v2_pass':BASE/'chain-c70609a5-markdown-closure-evidence-e0a9-v2',
 'publication_v1_failed':BASE/'chain-c70609a5-third-batch-e0a9ffc2',
 'publication_v2_pass':BASE/'chain-c70609a5-third-batch-e0a9ffc2-v2',
}
roster={};not_duplicated=[]
for label,source in roots.items():
 target=STAGE/label;target.mkdir()
 for p in sorted(source.rglob('*')):
  assert not p.is_symlink(),str(p)
  if not p.is_file():continue
  before=stamp(p);identity=digest(p)
  rel=p.relative_to(source)
  row={'original':str(p),'relative':str(rel),'mode':oct(p.stat().st_mode&0o777),'identity':identity}
  if label=='publication_v1_failed' and str(rel)=='third-batch.bundle':
   assert identity=={'bytes':586683602,'sha256':'39954b5a680e8055bbd1eb2e09adcf8a2e0213a0644574e56011bd5951dee947'}
   row['reason']='Duplicate Git delivery representation remains intact at its original path; its exact commit/tree contents and delivery manifest are retained. This observation archive does not duplicate the already committed source and native-evidence payload.'
   row['original_preserved']=True
   not_duplicated.append(row)
  else:
   dst=target/rel;dst.parent.mkdir(parents=True,exist_ok=True)
   shutil.copy2(p,dst)
   assert digest(dst)==identity
   roster[label+'/'+str(rel)]=row
  assert stamp(p)==before,str(p)
scripts=STAGE/'executed_checker_sources';scripts.mkdir()
for name in ['chain-c70609a5-markdown-exact-e0a9-check-v1.py','chain-c70609a5-markdown-exact-e0a9-check-v2.py']:
 p=BASE/name;before=stamp(p);shutil.copy2(p,scripts/name);assert stamp(p)==before
 roster['executed_checker_sources/'+name]={'original':str(p),'identity':digest(p)}
remote_code="""import base64,hashlib,json,pathlib
base=pathlib.Path('/home/qq/trnm-chain-c70609a5')
root=base/'budget-current-graph-driver-preparation-v1'
out={}
for name in ['source-identity.json','report.json']:
 p=root/name;raw=p.read_bytes()
 out[name]={'original':str(p),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'base64':base64.b64encode(raw).decode()}
print(json.dumps(out))
"""
remote=subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=20','ai395-lan',
 'python3','-c',shlex.quote(remote_code)],capture_output=True,timeout=120)
(OUT/'source-identity-transfer.stderr.raw').write_bytes(remote.stderr)
assert remote.returncode==0
transferred=json.loads(remote.stdout)
identity_root=STAGE/'full_checkout_identity';identity_root.mkdir()
for name,row in transferred.items():
 raw=base64.b64decode(row['base64'],validate=True)
 assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
 (identity_root/name).write_bytes(raw)
 roster['full_checkout_identity/'+name]={k:v for k,v in row.items() if k!='base64'}
full=json.loads((identity_root/'source-identity.json').read_text())
assert full['tested_commit']=='e0a9ffc2090f96af0496e0bc2dafaf02c228fce9'
assert full['tracked_worktree_verified'] is True and full['tracked_entries']==46893
write(STAGE/'original-observation-roster.json',roster)
write(STAGE/'git-delivery-representation-not-duplicated.json',not_duplicated)
write(STAGE/'scope.json',{
 'commit':'e0a9ffc2090f96af0496e0bc2dafaf02c228fce9','parent':'c260bf5e6872ac4d2550ff88cbb583d1680880bb',
 'markdown_and_repository_gate':'PASS on exact committed source after preserved v1 missing-declared-input failure',
 'tracked_markdown':1844,'local_links_checked':10337,'missing_local_links':0,'repository_tests':58,
 'full_checkout_source_identity':'PASS in a separate fully materialized exact e0a9 checkout',
 'full_checkout_tracked_entries':46893,
 'normal_fast_forward_push':'PASS via administrator ProfHepta and existing configured SSH ProxyJump',
 'first_publication_attempt':'FAIL before push, exact missing compiler manifest preserved',
 'normal_push_ref':'refs/heads/feature/chain-hia-native','force_push':False,
 'hosted_ci_executed':False,'native_whole_chain_qualification_claimed':False,
 'original_observations_deleted':False,'native_semantic_payloads_omitted':False,
 'one_duplicate_delivery_bundle_not_recopied':not_duplicated,
})
assert digest(HELPER)['sha256']=='1a01151b4d4c251f9c1a62acc44dfe8ed466c517f482a113dbac3d02288a0ecf'
shutil.copy2(HELPER,OUT/'package_evidence.py')
spec=importlib.util.spec_from_file_location('strict_evidence',HELPER)
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
manifest=helper.package(OUT,LABEL,{'exact_commit_controls':STAGE})
if not isinstance(manifest,dict):manifest=json.loads((OUT/(LABEL+'.manifest.json')).read_text())
write(OUT/'producer-report.json',{'status':'PASS','archive':manifest['archive'],'seconds':time.monotonic()-started,
 'logical_root':str(STAGE),'original_observation_files':len(roster),'duplicate_delivery_representations':len(not_duplicated),
 'original_paths_preserved':True,'independent_readback_pending':True})
print(json.dumps({'status':'PASS','archive':manifest['archive'],'seconds':time.monotonic()-started},sort_keys=True))
