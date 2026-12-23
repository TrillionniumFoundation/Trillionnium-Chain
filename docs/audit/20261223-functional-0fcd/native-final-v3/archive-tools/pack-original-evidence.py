from pathlib import Path
import json,hashlib,stat,tarfile,io,re
E=Path('/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223')
V=E/'final-native-qualification-v3'
J=Path('/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2a2df55b6-d253-12f1b')
OUT=E/'final-native-v3-transfer'
OUT.mkdir(exist_ok=True)
def sha(b):return hashlib.sha256(b).hexdigest()
def identity(p):
 s=p.stat();h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 t=p.stat();assert (s.st_ino,s.st_size,s.st_mtime_ns)==(t.st_ino,t.st_size,t.st_mtime_ns),str(p)
 return {'original_path':str(p),'bytes':t.st_size,'sha256':h.hexdigest(),'mode':stat.S_IMODE(t.st_mode)}
exit_bytes=(J/'exit.json').read_bytes();ex=json.loads(exit_bytes);w=json.loads((J/'exit.witness.json').read_text())
assert ex['job_id']=='1a2a2df55b6-d253-12f1b' and ex['exit_code']==0 and not ex['cancelled'] and not ex['timed_out']
assert ex['output_complete'] and ex['output_durable'] and w['exit_sha256']==sha(exit_bytes)
assert w['job_id']==ex['job_id'] and w['launch_nonce']==ex['launch_nonce']
for stream in ('stdout','stderr'):
 b=(J/(stream+'.log')).read_bytes()
 assert len(b)==ex['log_bytes'][stream]['seen']==ex['log_bytes'][stream]['stored']
 assert not ex['log_truncated'][stream] and ex['log_synced'][stream]
sraw=(V/'summary.json').read_bytes()
assert len(sraw)==67470 and sha(sraw)=='f17d6fa90fe2cf5c62b002aaa53801a82c4637c2fcbd9a41803b732064f56277'
s=json.loads(sraw)
assert s['status']=='PASS' and s['complete'] and s['all_passed'] and len(s['stages'])==s['planned_stages']==18
assert s['code_head']=='a5c88c2d22a23b5a613ad8369684fb3bd09b8362'
assert s['source_count']==2254 and s['manifest_files']==23
assert s['additional_native_methods_per_profile']==21 and s['additional_native_profile_executions']==42
assert not s['whole_chain_qualified'] and not s['production_activation'] and s['research_targets_executed']==0
for stage in s['stages']:
 assert stage['passed'] and not stage['errors'] and stage['command']['returncode']==0
 for side in ('before','after'):
  assert all(stage[side][k] for k in ('source_unchanged','git_unchanged','external_inputs_unchanged'))
before=json.loads((V/'sources.before.json').read_text());after=json.loads((V/'sources.after.json').read_text())
assert before['files']==after['sources'] and len(before['files'])==2254
assert all(before[k]==after[k] for k in ('git','tools','external_inputs'))
assert (V/'git.before.index.raw').read_bytes()==(V/'git.after.index.raw').read_bytes()
node=json.loads((V/'node-initialization/result.json').read_text())
assert node['status']=='PASS' and node['directory_sync_qualified'] and node['node_initialization_qualified']
assert node['source_interval_unchanged'] and node['native_interval_unchanged']
assert node['actual_cargo_artifacts']==6 and node['actual_cli_invocations']==8 and node['original_tests_per_profile']==5
assert not node['whole_node_qualified'] and not node['production_activation'] and node['research_targets_executed']==0
six={}
for mode in ('default','selected'):
 result=node['modes'][mode]
 assert result['strict_clippy']=='PASS' and set(result['artifacts'])=={'ordinary','unit','integration'}
 for role,row in result['artifacts'].items():
  expected={k:row[k] for k in ('bytes','sha256')}
  pairs={}
  for label in ('path','cargo_path'):
   p=Path(row[label]);x=identity(p)
   assert {k:x[k] for k in ('bytes','sha256')}==expected
   with p.open('rb') as f:assert f.read(4)==b'\x7fELF'
   pairs[label]=x
  six[mode+'/'+role]=pairs
st=json.loads((V/'standalone/report.json').read_text())
assert st['status']=='PASS' and st['rust_tests_passed']==8 and st['current_source_controls']['tests_passed']==14 and st['historical_source_tests']['tests_passed']==2
paths={}
for p in sorted(V.rglob('*')):
 if p.is_symlink():raise ValueError('Unexpected source symlink '+str(p))
 if p.is_file():paths['qualification/'+str(p.relative_to(V))]=p
for name in ('child.json','exit.json','exit.witness.json','launch.json','owner-intent.json','request.json','started.json','stdout.log','stderr.log'):
 p=J/name
 if p.exists():paths['runtime-job/'+name]=p
assert json.loads((J/'request.json').read_text()).get('env',{})=={}
included={};excluded={}
for name,p in paths.items():
 x=identity(p);reason=None
 with p.open('rb') as f:magic=f.read(4)
 if p.name in ('git.before.index.raw','git.after.index.raw'):reason='Original raw Git index retained on desktop'
 elif 'historical-original-source-root' in p.parts:reason='Materialized historical source retained on desktop; identity receipts included'
 elif magic==b'\x7fELF' and x['bytes']>=1024*1024:reason='Large ELF retained on desktop; full binary identity recorded'
 if reason:excluded[name]={**x,'reason':reason}
 else:included[name]=x
assert sum(x['bytes'] for x in included.values())<=128*1024*1024,'Unexpected non-ELF output volume'
outcome={'schema':'native-v3-final-evidence-verification-v1','source_commit':s['code_head'],'controller_status':'PASS','stage_count':18,'all_stages_passed':True,'source_count':2254,'manifest_files':23,'source_git_tools_external_inputs_unchanged':True,'raw_indexes_equal':True,'runtime_exit_code':0,'runtime_cancelled':False,'runtime_timed_out':False,'runtime_exit_witness_matched':True,'runtime_log_bytes':ex['log_bytes'],'summary_identity':{'bytes':len(sraw),'sha256':sha(sraw)},'standalone_counts':{'rust':8,'current_source':14,'historical_source':2},'initialization_tests_per_mode':5,'initialization_cli_invocations':8,'additional_native_methods_per_mode':21,'additional_profile_executions':42,'broader_clippy':'PASS','directory_sync_qualified':True,'node_initialization_qualified':True,'whole_node_qualified':False,'whole_chain_qualified':False,'production_activation':False,'research_targets_executed':0,'six_original_and_copied_elf_identities':six,'stages':[{'stage':x['stage'],'passed':x['passed'],'returncode':x['command']['returncode'],'validation':x.get('validation',{})} for x in s['stages']],'scope':'Read-only validation and archival of final V3 only; no new compiler/tests, source/index/cache changes or source-gate access'}
ob=(json.dumps(outcome,indent=2)+'\n').encode();(OUT/'observed-outcome.json').write_bytes(ob)
paths['verification/observed-outcome.json']=OUT/'observed-outcome.json';included['verification/observed-outcome.json']=identity(OUT/'observed-outcome.json')
manifest={'schema':'native-v3-final-evidence-transfer-v1','source_commit':s['code_head'],'original_job':ex['job_id'],'original_status':'PASS','included_files':included,'excluded_files':excluded,'included_count':len(included),'excluded_count':len(excluded),'included_bytes':sum(x['bytes'] for x in included.values()),'excluded_bytes':sum(x['bytes'] for x in excluded.values()),'scope':outcome['scope'],'large_cargo_target_cache_scope':'Dedicated external cargo_root is outside this output-tree archive; six exact original Cargo artifact identities were independently verified against their copies and original qualifier records'}
mb=(json.dumps(manifest,indent=2)+'\n').encode();(OUT/'transfer-manifest.json').write_bytes(mb)
archive=OUT/'native-v3-final.tar.gz'
with tarfile.open(archive,'w:gz',compresslevel=6) as tar:
 for name in sorted(included):tar.add(paths[name],arcname=name,recursive=False)
 info=tarfile.TarInfo('transfer-manifest.json');info.size=len(mb);info.mode=0o600;tar.addfile(info,io.BytesIO(mb))
for name,x in {**included,**excluded}.items():
 assert identity(paths[name])=={k:v for k,v in x.items() if k!='reason'},name
receipt={'schema':'native-v3-final-pack-receipt-v1','status':'ARCHIVED_FINAL_FUNCTIONAL_PASS','whole_chain_qualified':False,'source_commit':s['code_head'],'archive':str(archive),'archive_identity':identity(archive),'included_count':len(included),'excluded_count':len(excluded),'included_bytes':manifest['included_bytes'],'excluded_bytes':manifest['excluded_bytes'],'raw_evidence_unchanged_during_pack':True,'six_original_and_copied_ELFs_match':True,'source2254_and_manifest23_verified':True,'original_runtime_job':ex['job_id'],'original_runtime_exit_code':0,'summary_identity':outcome['summary_identity'],'no_compiler_test_or_source_mutation':True}
(OUT/'pack-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))

