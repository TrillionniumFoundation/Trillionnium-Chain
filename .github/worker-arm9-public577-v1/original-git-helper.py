from pathlib import Path
import os,sys,json,hashlib,stat,subprocess,ast,time,traceback,shutil
B=Path('/home/qian-qi/trnm-native-worker-current-v64-private-849732-r1');S=B/'source';O=B/'original-worker-v12-pipeline-r2';T=Path('/home/qian-qi/chain-v48-849732-hepta-f33d8da-r1');D=Path('/home/qian-qi/trnm-native-genuine-worker-donor-849732-r1/qualification-source-r2')
H='e40198fb3ab54890e56bc6d306a1c099c50f1edf';TREE='c5cc1e39cb5aa24c531a357cae5d1383c5c038d5'
os.umask(0o022);O.mkdir(exist_ok=False);(O/'private-tmp').mkdir()
E={k:v for k,v in os.environ.items() if not k.startswith(('GIT_','PYTHON','HIA_','TRNM_')) and k not in ('LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH','CARGO_TARGET_DIR','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER')}
E.update(GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_NO_REPLACE_OBJECTS='1',GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(O/'private-tmp'),HIA_TOOLCHAIN_ROOT=str(T),LC_ALL='C',LANG='C',LANGUAGE='C')
for f in ast.parse(Path('/home/qian-qi/trnm-native-genuine-worker-donor-restoration-r3.py').read_bytes()).body:
 if isinstance(f,ast.FunctionDef) and f.name in ('pin','blob','fs','read','capture','save'):exec(compile(ast.Module(body=[f],type_ignores=[]),'<original-source-helper>','exec'))
def gitstate(root):
 result={}
 for name,args,allowed in [('head',['rev-parse','HEAD'],(0,)),('tree',['rev-parse','HEAD^{tree}'],(0,)),('branch',['symbolic-ref','--quiet','HEAD'],(0,1)),('stage',['ls-files','--stage','-z'],(0,)),('flags',['ls-files','-v','-z'],(0,)),('refs',['show-ref'],(0,1))]:
  p=subprocess.run(['git',*args],cwd=root,env=E,capture_output=True,timeout=60)
  assert p.returncode in allowed and (not p.stderr or (name=='branch' and p.returncode==1))
  result[name]={'returncode':p.returncode,**pin(p.stdout)}
 index=(root/'.git/index');raw,state=read(index);result['index']={**pin(raw),'state':state}
 return result
commands=[]
def run(label,args,cwd=S,check=True,timeout=None,env=None):
 folder=O/'commands'/label;folder.mkdir(parents=True)
 start=time.monotonic()
 with (folder/'stdout.raw').open('xb') as out,(folder/'stderr.raw').open('xb') as err:
  p=subprocess.run(list(map(str,args)),cwd=cwd,env=E if env is None else env,stdout=out,stderr=err,timeout=timeout)
  out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
 row={'argv':list(map(str,args)),'cwd':str(cwd),'exit_code':p.returncode,'seconds':time.monotonic()-start,'timeout_seconds':timeout,'stdout':pin(read(folder/'stdout.raw')[0]),'stderr':pin(read(folder/'stderr.raw')[0])}
 save(folder/'command.json',row);commands.append(row);print(json.dumps({'completed':label,'exit_code':p.returncode,'seconds':row['seconds']},sort_keys=True),flush=True)
 if check:assert p.returncode==0,(label,p.returncode,read(folder/'stderr.raw')[0][-5000:].decode(errors='replace'))
 return p.returncode
def rev(root,name):
 return subprocess.check_output(['git','rev-parse',name],cwd=root,env=E,timeout=30).decode().strip()
before=capture(S);sg=gitstate(S);donor=capture(D);dg=gitstate(D);tools=capture(T);tg=gitstate(T)
assert len(before)==16336 and rev(S,'HEAD')==H and rev(S,'HEAD^{tree}')==TREE
result={'schema':'trnm.private-current-worker-complete-original-pipeline.v1','status':'FAIL','head':H,'tree':TREE,'source':str(S),'base_epoch':'10cb977cbe800b282ba304f63ddc96b3f181f2ba','historical_v42_positive_controls_completed':False,'whole_matrix_qualified':False,'production_activation':False,'native_started':False}
save(O/'source-before.json',before);save(O/'git-before.json',sg);save(O/'donor-before.json',donor);save(O/'donor-git-before.json',dg);save(O/'toolchain-before.json',tools);save(O/'toolchain-git-before.json',tg)
try:
 run('original-dev-preflight',['bash','scripts/project-preflight.sh','--dev'])
 statuses=[]
 statuses.append(run('current-additive-controls',[sys.executable,'-B','scripts/ci/test_hia_current_profiles_current_v48_v64.py','-v'],check=False))
 statuses.append(run('current-release-controls',[sys.executable,'-B','scripts/ci/test_hia_release_unsigned_current_v64.py','-v'],check=False))
 statuses.append(run('original-complete-repository',[sys.executable,'-B','scripts/ci/check_repository.py'],check=False))
 assert statuses==[0,0,0],('source-control-failures',statuses)
 run('current-workflow-source-before',[sys.executable,'-B','scripts/ci/hia_current_profiles_workflow_current_v48_v64.py','--expected-head',H,'--phase','before','--output',O/'workflow-source-before.json'])
 result['current_source_controls_passed']=True
 run('original-current-input-prepare',[sys.executable,'-B','scripts/ci/hia_exact_ci_inputs_current_v48_v64.py','prepare','--root',S,'--hepta',T,'--expected-head',H,'--output',O/'inputs','--inputs',B/'original-input-runtime-r2'])
 prepared=json.loads(read(O/'inputs/inputs.json')[0]);assert prepared['status']=='PASS' and prepared['expected_head']==H
 result['input_receipt']=pin(read(O/'inputs/inputs.json')[0])
 result['native_started']=True
 run('complete-original-worker-v12',[sys.executable,'-B','scripts/ci/run_current_profile_v48_v64_worker_current_v12.py','--inputs',O/'inputs/inputs.json','--expected-head',H,'--donor',D,'--output',O/'worker','--target-dir',B/'original-worker-v12-target-r2'])
 observed=json.loads(read(O/'worker/result.json')[0])
 assert observed['status']=='PASS' and observed['full_worker_accepted'] is True
 result.update(status='PASS_COMPLETE_ORIGINAL_WORKER_V12_PRIVATE_10CB_EPOCH',worker_receipt=pin(read(O/'worker/result.json')[0]),full_worker_accepted=True)
except BaseException as error:
 result.update(error=repr(error),traceback=traceback.format_exc())
finally:
 try:
  after=capture(S);ag=gitstate(S);ad=capture(D);adg=gitstate(D);at=capture(T);atg=gitstate(T)
  save(O/'source-after.json',after);save(O/'git-after.json',ag)
  assert after==before and ag==sg and ad==donor and adg==dg and at==tools and atg==tg
  result['source_donor_toolchain_full_physical_git_interval_unchanged']=True
 except BaseException as e:
  result.update(status='FAIL',interval_error=repr(e),interval_traceback=traceback.format_exc())
 result['commands']=commands
 identity=save(O/'result.json',result);print(json.dumps({'status':result['status'],'result':str(O/'result.json'),**identity},sort_keys=True),flush=True)
raise SystemExit(0 if result['status'].startswith('PASS_') else 1)
