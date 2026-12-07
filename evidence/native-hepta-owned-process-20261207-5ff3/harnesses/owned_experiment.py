import pathlib,json,hashlib,subprocess,os,time,datetime,signal,shutil,sys
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage5'/'owned';out=stage/'owned-attempt-01';assert not out.exists();out.mkdir()
head='d08a0621a43e21827c1318187256b970b4975525';assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==head
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
env=os.environ.copy();env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];env['RUSTUP_HOME']='/home/qq/.rustup';env['PYTHONDONTWRITEBYTECODE']='1'
python=str(pathlib.Path(sys.executable).resolve());script=str(repo/'scripts/dev_hepta_head_owned.py')
elf=json.loads((stage/'ELF_IDENTITY.json').read_text());binary=pathlib.Path(elf['path']);assert hashlib.sha256(binary.read_bytes()).hexdigest()==elf['sha256']
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def pretty(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n')
receipts=[]
def run(name,cmd,expected,timeout=30):
 started=time.monotonic();rec={'name':name,'command':cmd,'source_head':head,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 pretty(out/(name+'.command.json'),rec);timed=False
 with (out/(name+'.stdout')).open('wb') as stdout,(out/(name+'.stderr')).open('wb') as stderr:
  child=subprocess.Popen(cmd,cwd=repo,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
  try:rc=child.wait(timeout=timeout)
  except subprocess.TimeoutExpired:
   timed=True;os.killpg(child.pid,signal.SIGTERM)
   try:rc=child.wait(timeout=5)
   except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);rc=child.wait()
 so=(out/(name+'.stdout')).read_bytes();se=(out/(name+'.stderr')).read_bytes()
 rec.update(exit_code=rc,timed_out=timed,elapsed_seconds=time.monotonic()-started,stdout_bytes=len(so),stdout_sha256=sha(so),stderr_bytes=len(se),stderr_sha256=sha(se),expected_exit=expected,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
 receipts.append(rec);pretty(out/(name+'.receipt.json'),rec);pretty(out/'receipts.json',receipts);print(json.dumps(rec),flush=True)
 assert not timed and rc==expected,(name,rc,se.decode('utf-8','replace')[-10000:])
 return so,se
p=subprocess.run(['bash','scripts/project-preflight.sh'],cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/'preflight.log').write_bytes(p.stdout);assert p.returncode==0
source=repo/'evidence/native-hepta-panel-grading-20261207-5ff3/cli-attempt-01/native-gen3-known-training-refusal'
materials=out/'materials';materials.mkdir();native=materials/'native-gen3';native.mkdir()
roles={'worker':'worker-request.json','pair':'pair-contract.json','parent':'parent.json','candidate':'candidate.json'}
ident=[]
for role,name in roles.items():
 raw=(source/name).read_bytes();(native/name).write_bytes(raw);ident.append({'role':role,'source_path':str((source/name).relative_to(repo)),'bytes':len(raw),'sha256':sha(raw)})
assert sha((native/'parent.json').read_bytes())=='10b17ffaa25088dbb610bd91d4e942af6755470c6fa2b743e5e1e16e06b91f50'
assert sha((native/'candidate.json').read_bytes())=='0ad7061e67085f0ae212ecd01f6bd832c1be08a3a5132fe39f733efadbdfdf63'
pretty(out/'PRODUCER_BOUNDARY.json',{'upstream_evidence_commit':'0eeb9b34e476bca592b528e55aec21c9d3ce96e7','retained_chain_material_commit':'e3dced9803e91d8a3f98c0f573fe3d276d3a864d','source_files':ident,'scope':'Historical original native gen2/gen3 payloads; known authored training/retention rows. Original grants expired/ancestors revoked. This is actual process and arithmetic measurement, not current Evaluation permission or independent future utility.','current_source_permission':False,'settlement':False})
def make_request(name,material,executable=binary,seconds=1):
 value={'schema':'trnm-hepta-head-owned-request-v1','cpu_ceiling_seconds':seconds,'wall_limit_ns':10_000_000_000,'native_executable':{'path':str(executable),'sha256':sha(executable.read_bytes())},'inputs':{role:{'path':str(material/file),'sha256':sha((material/file).read_bytes())} for role,file in roles.items()}}
 raw=canonical(value);path=out/(name+'.request.json');assert not path.exists();path.write_bytes(raw);return value,path,sha(raw)
def argv(path,pin,job):return [python,script,'run','--request',str(path),'--request-sha256',pin,'--out',str(job)]
def tree_pins(directory):return {str(p.relative_to(directory)):sha(p.read_bytes()) for p in sorted(directory.rglob('*')) if p.is_file()}
def observation(job):
 report=json.loads((job/'RESULT.json').read_text());m=json.loads((job/'owned/MEASUREMENT_RESULT.json').read_text());c=json.loads((job/'owned/collector/result.json').read_text());k=json.loads((job/'KERNEL_PREEXEC.json').read_text()) if (job/'KERNEL_PREEXEC.json').exists() else None
 return {'job':str(job),'status':report['status'],'cpu_ns':m['cpu_ns'],'wall_ns':m['wall_ns'],'collector_pid':m['collector_pid'],'raw_wait4':m['caller_wait4'],'root_returncode':c['root_returncode'],'collector_cause':c['cause'],'collector_command_success':c['command_success_before_handoff'],'root_pid':c['root_identity']['pid'],'kernel':k,'native_output_sha256':report['native_output_sha256'],'authority':{key:report[key] for key in ['evaluation_purpose_authorized','current_hepta_source_permission','independent_label_owner','full_task_tree_cpu_cap','nanosecond_contract_cap','cost_completeness_verified','final_use_authorized','adoption_authorized','settlement_authorized','useful_work_authorized','production_activation']}}
value,request_path,request_pin=make_request('01-native',native);job=out/'01-native-job'
so,se=run('01-native',argv(request_path,request_pin,job),0);result=json.loads(so);assert result['status']=='COMPLETED_OUTPUT_SHAPE'
native_output=json.loads((job/'native-output.json').read_text())
parent_prediction=repo/'evidence/native-hepta-panel-grading-20261207-5ff3/cli-attempt-01/04-native-gen3-predict.stdout'
assert canonical(native_output['prediction'])==canonical(json.loads(parent_prediction.read_bytes()))
normal=observation(job);assert normal['cpu_ns']>0 and normal['kernel']['installed_cpu_seconds']==1 and normal['root_pid']==native_output['process_id']==normal['kernel']['process_id']
assert native_output['process_cpu_before_input_ns']>=normal['kernel']['cpu_before_exec_ns'];assert not any(normal['authority'].values())
pretty(out/'01-native-observation.json',normal)
so,se=run('02-cold-inspect',[python,script,'inspect','--out',str(job),'--request-sha256',request_pin],0)
cold=json.loads(so);assert cold['historical_owned_readback']['command_success'] is False
before=tree_pins(job);so,se=run('03-same-job-refusal',argv(request_path,request_pin,job),1);assert b'HEAD_OWNED_NEW_PRIVATE_JOB_REQUIRED' in se and tree_pins(job)==before
bad=materials/'bad-head';shutil.copytree(native,bad)
candidate=json.loads((bad/'candidate.json').read_bytes());candidate['head_digest']=[9]*32;(bad/'candidate.json').write_bytes(json.dumps(candidate,separators=(',',':')).encode())
pair=json.loads((bad/'pair-contract.json').read_bytes());pair['candidate_sha256']=list(hashlib.sha256((bad/'candidate.json').read_bytes()).digest());(bad/'pair-contract.json').write_bytes(json.dumps(pair,separators=(',',':')).encode())
worker=json.loads((bad/'worker-request.json').read_bytes());worker['pair_contract_sha256']=list(hashlib.sha256((bad/'pair-contract.json').read_bytes()).digest());(bad/'worker-request.json').write_bytes(json.dumps(worker,separators=(',',':')).encode())
_,bad_path,bad_pin=make_request('04-bad-head',bad);badjob=out/'04-bad-head-job'
so,se=run('04-bad-head',argv(bad_path,bad_pin,badjob),1);badobs=observation(badjob)
assert badobs['status']=='FAILED' and badobs['native_output_sha256'] is None and badobs['cpu_ns']>0
assert b'HEAD_PARAMETER_DIGEST' in (badjob/'owned/collector/stderr.log').read_bytes()
pretty(out/'04-bad-head-observation.json',badobs)
control=out/'controls';control.mkdir();busy_source=control/'noncooperative.rs'
busy_source.write_text('fn main() {\n    let mut value = 1_u64;\n    loop {\n        value = std::hint::black_box(value.wrapping_mul(6364136223846793005).wrapping_add(1));\n    }\n}\n')
busy=control/'noncooperative'
run('05-busy-build',['rustc','--edition','2021','-C','opt-level=2','-C','debuginfo=0',str(busy_source),'-o',str(busy)],0,120)
pretty(control/'ELF_IDENTITY.json',{'path':str(busy),'bytes':busy.stat().st_size,'sha256':sha(busy.read_bytes()),'source_sha256':sha(busy_source.read_bytes()),'purpose':'Actual noncooperative bounded-memory CPU negative control; never native model output or useful work.'})
busy_observations=[]
for seconds,label in [(1,'06-busy-one'),(2,'07-busy-two')]:
 _,path,pin=make_request(label,native,busy,seconds);bjob=out/(label+'-job')
 so,se=run(label,argv(path,pin,bjob),1);observed=observation(bjob)
 assert observed['status']=='FAILED' and observed['root_returncode']==-9 and observed['collector_cause'] is None and observed['native_output_sha256'] is None and observed['cpu_ns']>0
 assert observed['kernel']['installed_cpu_seconds']==seconds and not any(observed['authority'].values())
 pretty(out/(label+'-observation.json'),observed);busy_observations.append(observed)
_,inherit_path,inherit_pin=make_request('08-inherited',native,binary,30);inherit_job=out/'08-inherited-job'
wrapper='import os,resource,sys;resource.setrlimit(resource.RLIMIT_CPU,(2,2));os.execve(sys.executable,[sys.executable,*sys.argv[1:]],dict(os.environ))'
so,se=run('08-inherited',[python,'-c',wrapper,*argv(inherit_path,inherit_pin,inherit_job)[1:]],0)
inherited=observation(inherit_job);iprocess=json.loads((inherit_job/'native-output.json').read_text())
assert inherited['kernel']['requested_cpu_seconds']==30 and inherited['kernel']['installed_cpu_seconds']==2
assert iprocess['kernel_process_cpu_seconds']==2 and iprocess['process_cpu_before_input_ns']>=inherited['kernel']['cpu_before_exec_ns']
assert canonical(iprocess['prediction'])==canonical(native_output['prediction'])
pretty(out/'08-inherited-observation.json',inherited)
badrequest=dict(value,labels=[{'expected_action':'a'}]);raw=canonical(badrequest);path=out/'09-label-injection.request.json';path.write_bytes(raw);labeljob=out/'09-label-injection-job'
so,se=run('09-label-injection',argv(path,sha(raw),labeljob),1);assert b'HEAD_OWNED_REQUEST_FIELDS' in se and not labeljob.exists()
copyjob=out/'10-history-copy-job';shutil.copytree(job,copyjob)
so,se=run('10-history-copy-inspect',[python,script,'inspect','--out',str(copyjob),'--request-sha256',request_pin],0)
assert json.loads(so)['historical_owned_readback']['command_success'] is False
r=json.loads((copyjob/'RESULT.json').read_text());r['owned_observation']['cpu_ns']=float(r['owned_observation']['cpu_ns']);(copyjob/'RESULT.json').write_bytes(canonical(r)+b'\n')
so,se=run('11-history-float-refusal',[python,script,'inspect','--out',str(copyjob),'--request-sha256',request_pin],1);assert b'HEAD_OWNED_HISTORY_OBSERVATION' in se
kerneljob=out/'12-history-kernel-job';shutil.copytree(job,kerneljob);k=json.loads((kerneljob/'KERNEL_PREEXEC.json').read_text());k['cpu_before_exec_ns']+=1;(kerneljob/'KERNEL_PREEXEC.json').write_bytes(canonical(k)+b'\n')
so,se=run('12-history-kernel-refusal',[python,script,'inspect','--out',str(kerneljob),'--request-sha256',request_pin],1);assert b'HEAD_OWNED_HISTORY_KERNEL' in se
authjob=out/'13-history-authority-job';shutil.copytree(job,authjob);r=json.loads((authjob/'RESULT.json').read_text());r['final_use_authorized']=True;(authjob/'RESULT.json').write_bytes(canonical(r)+b'\n')
so,se=run('13-history-authority-refusal',[python,script,'inspect','--out',str(authjob),'--request-sha256',request_pin],1);assert b'HEAD_OWNED_HISTORY_AUTHORITY' in se
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
for f in json.loads((stage/'SOURCE_MANIFEST.json').read_text()):assert sha((repo/f['path']).read_bytes())==f['sha256']
summary={'source_head':head,'all_expected_outcomes_observed':True,'commands':len(receipts),'actual_owned_invocations':5,'native_dense_successes':2,'native_dense_refusals':1,'noncooperative_busy_terminations':2,'same_job_retry_launched':False,'same_original_prediction':True,'cold_history_fresh_command_success':False,'normal_cpu_ns':normal['cpu_ns'],'normal_wall_ns':normal['wall_ns'],'normal_kernel_seconds':normal['kernel']['installed_cpu_seconds'],'normal_same_pid':normal['root_pid'],'normal_preexec_cpu_ns':normal['kernel']['cpu_before_exec_ns'],'normal_native_preinput_cpu_ns':native_output['process_cpu_before_input_ns'],'inherited_requested_seconds':30,'inherited_actual_seconds':2,'busy_observations':[{'kernel_seconds':b['kernel']['installed_cpu_seconds'],'cpu_ns':b['cpu_ns'],'wall_ns':b['wall_ns'],'root_returncode':b['root_returncode'],'collector_cause':b['collector_cause']} for b in busy_observations],'scope':'Actual fixed preexec kernel seconds guard plus original owned wait4 cost observations. CPU meter includes collector/reaped descendants and excludes adapter/caller/GPU; guard covers same-process shim/native only. No ns/task-tree cap, real Evaluation owner, independent utility, Node/M12 join, FinalUse or settlement.'}
pretty(out/'SUMMARY.json',summary);print(json.dumps({'complete':True,'summary':summary}),flush=True)
