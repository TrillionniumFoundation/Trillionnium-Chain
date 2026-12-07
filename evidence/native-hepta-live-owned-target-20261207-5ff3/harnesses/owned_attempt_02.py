import pathlib,json,hashlib,subprocess,os,time,datetime,signal,shutil,sqlite3,struct,stat
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'live';out=stage/'owned-attempt-02';assert not out.exists();out.mkdir()
elf=json.loads((stage/'deployment-attempt-01/ELF_IDENTITY.json').read_text());head=elf['source_head'];binary=pathlib.Path(elf['path'])
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==head
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
def sha(raw):return hashlib.sha256(raw).hexdigest()
assert sha(binary.read_bytes())==elf['sha256']
identities=[json.loads(p.read_text()) for p in [stage/'COMMIT_IDENTITY.json',*stage.glob('source-fix-*/COMMIT_IDENTITY.json')]]
identity=next(x for x in identities if x['source_head']==head)
for e in identity['files']:assert sha((repo/e['path']).read_bytes())==e['sha256']
env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1';env['CARGO_TERM_COLOR']='never';os.nice(10)
def wire(value,sort=False):return json.dumps(value,sort_keys=sort,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def pretty(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n')
receipts=[]
def run(name,args,expected=0,timeout=90):
 cmd=[str(binary),*map(str,args)];started=time.monotonic();timed=False
 with (out/(name+'.stdout')).open('wb') as stdout,(out/(name+'.stderr')).open('wb') as stderr:
  child=subprocess.Popen(cmd,cwd=repo,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
  try:rc=child.wait(timeout=timeout)
  except subprocess.TimeoutExpired:
   timed=True;os.killpg(child.pid,signal.SIGTERM)
   try:rc=child.wait(timeout=10)
   except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);rc=child.wait()
 rec={'name':name,'command':cmd,'source_head':head,'elf_sha256':elf['sha256'],'exit_code':rc,'expected_exit':expected,'timed_out':timed,'elapsed_seconds':time.monotonic()-started}
 for suffix in ['stdout','stderr']:
  raw=(out/(name+'.'+suffix)).read_bytes();rec[suffix+'_bytes']=len(raw);rec[suffix+'_sha256']=sha(raw)
 receipts.append(rec);pretty(out/'receipts.json',receipts);print(json.dumps(rec),flush=True)
 if rc!=expected or timed:print((out/(name+'.stderr')).read_text(errors='replace'),flush=True)
 assert rc==expected and not timed
 return (out/(name+'.stdout')).read_bytes()
def obj(name,args,expected=0):
 raw=run(name,args,expected);return json.loads(raw) if raw else None
def tree(path):
 result={}
 for f in sorted(path.rglob('*')):
  assert not f.is_symlink()
  if f.is_file():result[str(f.relative_to(path))]={'bytes':f.stat().st_size,'sha256':sha(f.read_bytes())}
 return result
def checkpoint(case):
 with sqlite3.connect(f'file:{case}/target/target.sqlite?mode=ro',uri=True) as db:
  seq,digest=db.execute('SELECT sequence,root FROM head_target_meta WHERE singleton=1').fetchone()
 return {'sequence':seq,'root':bytes(digest).hex()}
def attempts(case):
 return sorted(p.name for p in (case/'target/process-owner/attempts').iterdir())
def child_job(case):
 return case/'target/process-owner/attempts'/('20'*32)/'owned'
cases=out/'cases';cases.mkdir();sources=out/'external-inputs';sources.mkdir()
fixture=repo/'trillionnium/crates/trnm-pon-node/tests/fixtures/hepta_dense_head_v1'
parent=(fixture/'parent-artifact.json').read_bytes();candidate=(fixture/'candidate-artifact.json').read_bytes()
assert sha(parent)=='85faff104332293e0db9ae604f5422729088c3bf0cca5535cad5144af134388b'
assert sha(candidate)=='10b17ffaa25088dbb610bd91d4e942af6755470c6fa2b743e5e1e16e06b91f50'
pair=json.loads((fixture/'replay-contract.json').read_bytes());retention=[0]*14;retention[4]=1<<24
pair['rows']=[{'request_id':'live-future-interface','input_q24':[0]*14},{'request_id':'live-retention-interface','input_q24':retention}]
pair_raw=wire(pair)
worker={'profile':'trnm-hepta-head-panel-input-v1','pair_contract_sha256':list(hashlib.sha256(pair_raw).digest()),'panels':[{'panel':'future','request_ids':['live-future-interface']},{'panel':'retention','request_ids':['live-retention-interface']}]}
for name,raw in [('parent',parent),('candidate',candidate),('pair',pair_raw),('worker',wire(worker))]:(sources/(name+'.json')).write_bytes(raw)
pretty(sources/'PROVENANCE.json',{'scope':'Exact historical native gen1/gen2 artifacts; two explicitly synthetic feature rows and later synthetic declared labels only. No current grant, prospective usefulness or publication is asserted.','original_parent_sha256':sha(parent),'original_candidate_sha256':sha(candidate),'input_files':tree(sources)})
normal=cases/'normal'
prepared=obj('01-normal-prepare',['prepare',normal,sources]);assert prepared['status']=='PREPARED_DEVELOPMENT_TARGET' and prepared['target_checkpoint']['sequence']==0
admitted=prepared['admitted_input'];assert admitted['profile']=='trnm-hepta-head-panel-identity-v1'
for forbidden in ['prediction','useful','authorized','reward']:assert forbidden not in admitted
labeldir=out/'retained-declared-labels';labeldir.mkdir()
exposure={'profile':'trnm-hepta-head-known-inputs-v1','input_context_digest':admitted['pair']['input_context_digest'],'known_input_digests':[admitted['rows'][1]['input_digest']]}
exposure_raw=wire(exposure);(labeldir/'known-inputs.json').write_bytes(exposure_raw)
keys=['pair_contract_sha256','parent_sha256','candidate_sha256','parent_generation','candidate_generation','parent_binding_digest','candidate_binding_digest','candidate_ids','input_context_digest']
plan={'profile':'trnm-hepta-head-retained-labels-v1','worker_request_sha256':admitted['worker_request_sha256'],'pair':{k:admitted['pair'][k] for k in keys},'known_inputs_sha256':list(hashlib.sha256(exposure_raw).digest()),'action_rule':'argmax-lowest-unless-abstain-v1','rows':[{'panel':r['panel'],'request_id':r['request_id'],'input_digest':r['input_digest'],'expected_action_id':'route:b' if i==0 else 'route:a'} for i,r in enumerate(admitted['rows'])]}
plan_raw=wire(plan);(labeldir/'retained-labels.json').write_bytes(plan_raw)
pretty(labeldir/'SCOPE.json',{'scope':'Synthetic declared interface labels frozen before actual native worker. Same-user files, no independent owner or prospective usefulness.','plan_sha256':sha(plan_raw),'exposure_sha256':sha(exposure_raw),'not_worker_inputs':True})
fresh=obj('02-normal-fresh',['run',normal,'finish',labeldir/'retained-labels.json',sha(plan_raw),labeldir/'known-inputs.json',sha(exposure_raw)])
assert fresh['status']=='FRESH_UNQUALIFIED_COMPUTATION' and fresh['m12_unsettled'] and fresh['checkpoint']['sequence']==3
assert fresh['declared_label_grade']['future_success_count_delta']==1 and fresh['declared_label_grade']['old_parent_successes_preserved']
assert fresh['observed_process_cost']['cpu_ns']>0 and fresh['observed_process_cost']['requested_process_cpu_seconds']==1
job=child_job(normal);report=json.loads((job/'RESULT.json').read_bytes());native=json.loads((job/'native-output.json').read_bytes());dispatch=json.loads((job.parent/'DISPATCH.json').read_bytes())
assert native['prediction']==fresh['prediction'] and report['owned_observation']['cpu_ns']==fresh['observed_process_cost']['cpu_ns']
assert report['owned_observation']['wall_ns']==fresh['observed_process_cost']['wall_ns']
assert dispatch['binding']['nonce']==bytes(fresh['observed_process_cost']['nonce']).hex()
assert dispatch['binding']['request_sha256']==bytes(fresh['observed_process_cost']['request_sha256']).hex()
assert set(dispatch['request']['inputs'])=={'worker','pair','parent','candidate'}
for name in ['worker','pair','parent','candidate']:assert (job/'inputs'/(name+'.json')).read_bytes()==(sources/(name+'.json')).read_bytes()
before=tree(normal/'target/process-owner');before_checkpoint=checkpoint(normal)
history=obj('03-normal-cold-reentry',['run',normal,'finish']);assert history['status']=='HISTORICAL_ONLY' and history['history']['phase']=='complete'
assert tree(normal/'target/process-owner')==before and checkpoint(normal)==before_checkpoint
inspected=obj('04-normal-cold-inspect',['inspect',normal]);assert inspected['phase']=='complete' and inspected['prediction_sha256']==history['history']['prediction_sha256']
assert tree(normal/'target/process-owner')==before
crashes=[]
number=5
for phase in ['running','computed','complete']:
 case=cases/('crash-'+phase)
 obj(f'{number:02}-crash-{phase}-prepare',['prepare',case,sources]);number+=1
 run(f'{number:02}-crash-{phase}-exit',['run',case,phase],77);number+=1
 original=tree(case/'target/process-owner');snap=checkpoint(case)
 count=len(attempts(case));assert count==(0 if phase=='running' else 1)
 if phase!='running':assert (child_job(case)/'native-output.json').is_file()
 assert snap['sequence']==(3 if phase=='complete' else 2)
 result=obj(f'{number:02}-crash-{phase}-cold',['run',case,'finish']);number+=1
 assert result['status']=='HISTORICAL_ONLY' and result['history']['phase']==('complete' if phase=='complete' else 'running_unresolved')
 assert tree(case/'target/process-owner')==original and checkpoint(case)==snap
 crashes.append({'phase':phase,'actual_exit':77,'actual_owned_attempts':count,'recovery_phase':result['history']['phase'],'no_new_attempt_or_owner_file':True,'checkpoint':snap})
rollback=cases/'rollback'
obj('14-rollback-prepare',['prepare',rollback,sources])
assert all(not (rollback/('operation.sqlite'+s)).exists() for s in ['-wal','-shm','-journal'])
shutil.copytree(rollback/'node',rollback/'before-node');shutil.copyfile(rollback/'operation.sqlite',rollback/'before-operation.sqlite')
paid=obj('15-rollback-fresh',['run',rollback,'finish']);assert paid['status']=='FRESH_UNQUALIFIED_COMPUTATION' and paid['m12_unsettled']
target_before=tree(rollback/'target');cp=checkpoint(rollback)
(rollback/'node').rename(rollback/'after-node');(rollback/'operation.sqlite').rename(rollback/'after-operation.sqlite')
assert all(not (rollback/('operation.sqlite'+s)).exists() for s in ['-wal','-shm','-journal'])
shutil.copytree(rollback/'before-node',rollback/'node');shutil.copyfile(rollback/'before-operation.sqlite',rollback/'operation.sqlite')
assert tree(rollback/'target')==target_before
replayed=obj('16-rollback-owned-reentry',['run',rollback,'finish'])
assert replayed['status']=='HISTORICAL_ONLY' and replayed['history']['phase']=='complete' and checkpoint(rollback)==cp
assert tree(rollback/'target/process-owner')=={p.removeprefix('process-owner/'):v for p,v in target_before.items() if p.startswith('process-owner/')}
control=obj('17-rollback-original-owner-control',['control-begin',rollback]);assert control['actual_original_node_begin']=='New' and control['fresh_prediction'] is False
wrong=cases/'wrong-image'
obj('18-wrong-image-prepare',['prepare',wrong,sources])
ownerpath=wrong/'target/process-owner/OWNER.json';original=ownerpath.read_bytes();(out/'wrong-image-original-owner.json').write_bytes(original)
owner=json.loads(original);replacement=pathlib.Path('/usr/bin/true');raw=replacement.read_bytes()
owner['native']={'path':str(replacement),'sha256':list(hashlib.sha256(raw).digest()),'bytes':len(raw)}
ownerpath.write_bytes(wire(owner,sort=True));before=tree(wrong/'target/process-owner')
run('19-wrong-image-rehashed-refusal',['run',wrong,'finish'],1)
assert b'HEAD_LIVE_OWNER_BINDING' in (out/'19-wrong-image-rehashed-refusal.stderr').read_bytes()
assert checkpoint(wrong)['sequence']==0 and not attempts(wrong) and tree(wrong/'target/process-owner')==before
bad_sources=out/'synthetic-range-refusal-inputs';bad_sources.mkdir()
bad=json.loads(candidate);bad['weights_q24'][0]=8*(1<<24)
digest=hashlib.sha256();digest.update(b'hepta.neuron.cell-head.v1');cell=bad['cell_id'].encode();digest.update(struct.pack('>Q',len(cell)));digest.update(cell);digest.update(struct.pack('>Q',bad['generation']));digest.update(bytes(bad['encoder_digest']));digest.update(struct.pack('>Q',bad['input_width']));digest.update(struct.pack('>Q',bad['action_width']));digest.update(struct.pack('>q',bad['abstain_threshold_q24']))
for key in ['weights_q24','bias_q24']:
 digest.update(struct.pack('>Q',len(bad[key])))
 for n in bad[key]:digest.update(struct.pack('>q',n))
bad['head_digest']=list(digest.digest());bad_raw=wire(bad)
bad_pair=json.loads(pair_raw);bad_pair['candidate_sha256']=list(hashlib.sha256(bad_raw).digest());bad_pair['rows'][0]['input_q24'][0]=8*(1<<24)
binding=['cell-action-head-affine-q24-toward-zero-v1','witnessed-cell-sparse-activation-q24-v1',bad_pair['candidate_sha256'],bad_pair['source_profile_digest'],bad['input_width'],bad_pair['candidate_ids'],bad['cell_id'],bad['generation'],bad['generation'],bad['encoder_digest'],bad['head_digest'],bad['input_width']]
bad_pair['candidate_binding_digest']=list(hashlib.sha256(wire(binding)).digest());bad_pair_raw=wire(bad_pair)
bad_worker=json.loads(wire(worker));bad_worker['pair_contract_sha256']=list(hashlib.sha256(bad_pair_raw).digest())
for name,raw in [('parent',parent),('candidate',bad_raw),('pair',bad_pair_raw),('worker',wire(bad_worker))]:(bad_sources/(name+'.json')).write_bytes(raw)
pretty(bad_sources/'SCOPE.json',{'scope':'Synthetic adverse candidate derived only for numerical range refusal. Rehashed under exact original domain. This is not an upstream published/trained artifact or useful contribution.','source_candidate_sha256':sha(candidate),'adverse_candidate_sha256':sha(bad_raw)})
badcase=cases/'range-refusal'
obj('20-range-admission',['prepare',badcase,bad_sources])
refused=obj('21-range-actual-worker',['run',badcase,'finish'])
assert refused['status']=='REFUSED_UNSETTLED' and refused['m12_unsettled'] and refused['checkpoint']['sequence']==3
assert refused['observed_process_cost']['cpu_ns']>0
assert b'HEAD_OUTPUT_RANGE' in (child_job(badcase)/'owned/collector/stderr.log').read_bytes()
assert not (child_job(badcase)/'native-output.json').exists()
before=tree(badcase/'target/process-owner')
historical=obj('22-range-cold-refusal',['run',badcase,'finish'])
assert historical['status']=='HISTORICAL_ONLY' and historical['history']['phase']=='refused' and tree(badcase/'target/process-owner')==before
run('23-arbitrary-worker-option-refusal',['run',normal,'finish','--native-executable','/usr/bin/true'],1)
assert len(attempts(normal))==1
for e in identity['files']:assert sha((repo/e['path']).read_bytes())==e['sha256']
assert sha(binary.read_bytes())==elf['sha256'] and subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
summary={'schema':'trnm-hepta-head-live-owned-experiment-v1','source_head':head,'source_tree':identity['source_tree'],'elf':elf,'commands':len(receipts),'actual_owned_native_invocations':5,'normal_live_prediction':True,'normal_synthetic_declared_grade_delta':1,'normal_raw_wait4_cpu_ns':fresh['observed_process_cost']['cpu_ns'],'normal_raw_wall_ns':fresh['observed_process_cost']['wall_ns'],'three_fresh_process_crash_controls':crashes,'restored_node_m12_original_begin':'New','retained_target_refused_redispatch_after_node_m12_restore':True,'same_uid_owner_configuration_rehashed_different_executable_refused':True,'synthetic_valid_metadata_actual_numerical_refusal_once':True,'source_unchanged':True,'all_expected_outcomes_observed':True,'scope':'Actual fixed native execution joined to local target once fence and real Node/M12 begin. Historical native artifacts/synthetic declared labels. No current Evaluation owner, independent usefulness, full cost, adoption or settlement.'}
pretty(out/'SUMMARY.json',summary);pretty(out/'INPUT_AND_OWNER_FILE_MANIFEST.json',tree(out/'cases'))
print(json.dumps({'complete':True,**summary}),flush=True)
