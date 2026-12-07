import pathlib,json,hashlib,subprocess,os,time,datetime,signal,shutil,sqlite3,struct,stat
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'live';out=stage/'owned-attempt-02';assert out.is_dir()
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
receipts=json.loads((out/'receipts.json').read_text());assert len(receipts)==15
assert not (out/'receipts-before-resume.json').exists();(out/'receipts-before-resume.json').write_bytes((out/'receipts.json').read_bytes())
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
 db=sqlite3.connect(f'file:{case}/target/target.sqlite?mode=ro',uri=True)
 try:seq,digest=db.execute('SELECT sequence,root FROM head_target_meta WHERE singleton=1').fetchone()
 finally:db.close()
 return {'sequence':seq,'root':bytes(digest).hex()}
def attempts(case):
 return sorted(p.name for p in (case/'target/process-owner/attempts').iterdir())
def child_job(case):
 return case/'target/process-owner/attempts'/('20'*32)/'owned'
cases=out/'cases';sources=out/'external-inputs';normal=cases/'normal';rollback=cases/'rollback'
parent=(sources/'parent.json').read_bytes();candidate=(sources/'candidate.json').read_bytes();pair_raw=(sources/'pair.json').read_bytes();pair=json.loads(pair_raw);worker=json.loads((sources/'worker.json').read_bytes())
fresh=json.loads((out/'02-normal-fresh.stdout').read_bytes());paid=json.loads((out/'15-rollback-fresh.stdout').read_bytes())
assert tree(rollback/'node')==tree(rollback/'before-node') and (rollback/'operation.sqlite').read_bytes()==(rollback/'before-operation.sqlite').read_bytes()
# Preserve and reproduce the read-only SQLite sidecar effect separately. The
# original pre-read whole-directory snapshot was not saved; do not fabricate it.
control_dir=out/'rollback-read-control';assert not control_dir.exists();control_dir.mkdir()
control_db=control_dir/'target.sqlite';shutil.copyfile(rollback/'target/target.sqlite',control_db)
before=tree(control_dir)
db=sqlite3.connect(f'file:{control_db}?mode=ro',uri=True)
with db:row=db.execute('SELECT sequence,root FROM head_target_meta WHERE singleton=1').fetchone()
after_read=tree(control_dir);db.close();after_close=tree(control_dir)
assert row[0]==3 and after_read['target.sqlite']==before['target.sqlite'] and 'target.sqlite-shm' in after_read and after_read['target.sqlite-wal']['bytes']==0
pretty(out/'ROLLBACK_HARNESS_RECONCILIATION.json',{'source_changed':False,'native_worker_reexecuted_to_resolve':False,'original_whole_directory_assertion':'FAILED_AND_RETAINED','original_pre_read_snapshot':'not persisted; not recreated or claimed recovered','read_control':{'before':before,'after_read':after_read,'after_explicit_close':after_close,'main_database_exact_bytes_unchanged':True},'current_node_exact_backup_bytes':True,'current_m12_exact_backup_bytes':True,'replacement_invariant':'actual original fresh checkpoint equals target owner inspect after Node/M12 restoration, and actual owner files remain unchanged across cold reentry'})
inspected=obj('15a-rollback-current-target-reconcile',['inspect',rollback])
assert inspected['phase']=='complete' and inspected['checkpoint']==paid['checkpoint']
cp=checkpoint(rollback);assert cp['sequence']==paid['checkpoint']['sequence'] and cp['root']==bytes(paid['checkpoint']['root']).hex()
target_before=tree(rollback/'target')
crashes=[]
for phase,receipt in [('running','07-crash-running-cold'),('computed','10-crash-computed-cold'),('complete','13-crash-complete-cold')]:
 case=cases/('crash-'+phase);result=json.loads((out/(receipt+'.stdout')).read_bytes());count=len(attempts(case))
 assert count==(0 if phase=='running' else 1) and result['status']=='HISTORICAL_ONLY'
 crashes.append({'phase':phase,'actual_exit':77,'actual_owned_attempts':count,'recovery_phase':result['history']['phase'],'no_new_attempt_or_owner_file':True,'checkpoint':checkpoint(case)})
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
summary={'schema':'trnm-hepta-head-live-owned-experiment-v1','source_head':head,'source_tree':identity['source_tree'],'elf':elf,'harness_failure_preserved':'whole target directory snapshot preceded a read-only WAL-mode SQLite open; separate read control reproduced sidecars without changing database bytes; continuation used actual original fresh checkpoint and owner file hashes','commands':len(receipts),'actual_owned_native_invocations':5,'normal_live_prediction':True,'normal_synthetic_declared_grade_delta':1,'normal_raw_wait4_cpu_ns':fresh['observed_process_cost']['cpu_ns'],'normal_raw_wall_ns':fresh['observed_process_cost']['wall_ns'],'three_fresh_process_crash_controls':crashes,'restored_node_m12_original_begin':'New','retained_target_refused_redispatch_after_node_m12_restore':True,'same_uid_owner_configuration_rehashed_different_executable_refused':True,'synthetic_valid_metadata_actual_numerical_refusal_once':True,'source_unchanged':True,'all_expected_outcomes_observed':True,'scope':'Actual fixed native execution joined to local target once fence and real Node/M12 begin. Historical native artifacts/synthetic declared labels. No current Evaluation owner, independent usefulness, full cost, adoption or settlement.'}
pretty(out/'SUMMARY.json',summary);pretty(out/'INPUT_AND_OWNER_FILE_MANIFEST.json',tree(out/'cases'))
print(json.dumps({'complete':True,**summary}),flush=True)
