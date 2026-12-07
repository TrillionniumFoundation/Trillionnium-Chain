import pathlib,json,subprocess,hashlib,os,time,datetime,platform,signal
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'metadata';out=stage/'native-attempt-02';assert not out.exists();out.mkdir()
parent='ed6f5b661a7c73d884a7f88b83ae39a02d1438c2';expected=json.loads((stage/'SOURCE_MANIFEST.json').read_text())
env=os.environ.copy();env.update({'RUSTUP_HOME':'/home/qq/.rustup','CARGO_HOME':str(root/'cargo'),'CARGO_TARGET_DIR':str(root/'target'),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_TEST_DEBUG':'0','CARGO_PROFILE_DEV_DEBUG':'0','CARGO_TERM_COLOR':'never','PYTHONDONTWRITEBYTECODE':'1'});env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];os.nice(10)
def run(name,cmd,timeout=1200):
 started=time.monotonic();rec={'command':cmd,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 (out/(name+'.command.json')).write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n');print(json.dumps({'start':name}),flush=True);timed=False
 with (out/(name+'.log')).open('wb') as log:
  child=subprocess.Popen(cmd,cwd=repo,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  try:rc=child.wait(timeout=timeout)
  except subprocess.TimeoutExpired:
   timed=True;os.killpg(child.pid,signal.SIGTERM)
   try:rc=child.wait(timeout=10)
   except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);rc=child.wait()
 raw=(out/(name+'.log')).read_bytes();rec.update(exit_code=rc,timed_out=timed,elapsed_seconds=time.monotonic()-started,log_bytes=len(raw),log_sha256=hashlib.sha256(raw).hexdigest(),finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
 (out/(name+'.receipt.json')).write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n');print(json.dumps(rec),flush=True);print(raw[-14000:].decode('utf-8','replace'),flush=True)
 assert rc==0 and not timed;return rec
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==parent
for entry in expected:assert hashlib.sha256((repo/entry['path']).read_bytes()).hexdigest()==entry['sha256'],entry['path']
run('preflight',['bash','scripts/project-preflight.sh'])
run('sparse-include',['git','sparse-checkout','add','/evidence/native-hepta-metadata-admission-20261207-5ff3/'])
changed=set()
for entry in expected:
 prior=subprocess.run(['git','rev-parse',parent+':'+entry['path']],cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 if prior.returncode!=0 or prior.stdout.strip()!=entry['git_blob']:changed.add(entry['path'])

subprocess.run(['git','add','--sparse','--',*[e['path'] for e in expected]],cwd=repo,check=True)
assert set(subprocess.check_output(['git','diff','--cached','--name-only'],cwd=repo,text=True).splitlines())==changed
msg=stage/'COMMIT_MESSAGE.txt';msg.write_text('refactor(chain): separate native head metadata admission from evaluation\n\nPreserve exact original codec checks and output wire. A private admitted pair\nand panel identity can be checked before an owned worker without repeating\nQ24 matrix work in the parent. Bounded parameters may still fail output range.\nNo live capability, target/process join, current Evaluation or settlement.\nExecution pending on this immutable source checkpoint.\n')
run('commit',['git','-c','user.name=ChatGPT','-c','user.email=chatgpt@users.noreply.github.com','commit','--file',str(msg)])
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip();tree=subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=repo,text=True).strip()
ident={'source_head':head,'source_tree':tree,'parent':parent,'files':expected,'changed_paths':sorted(changed),'host':'ai395','platform':platform.platform(),'rustc':subprocess.check_output(['rustc','--version','--verbose'],cwd=repo,env=env,text=True),'cargo':subprocess.check_output(['cargo','--version'],cwd=repo,env=env,text=True),'environment':{k:env[k] for k in ['RUSTUP_HOME','CARGO_HOME','CARGO_TARGET_DIR','CARGO_BUILD_JOBS','CARGO_INCREMENTAL','CARGO_PROFILE_TEST_DEBUG','CARGO_PROFILE_DEV_DEBUG']}}
(stage/'COMMIT_IDENTITY.json').write_text(json.dumps(ident,sort_keys=True,indent=2)+'\n');(out/'environment.json').write_text(json.dumps(ident,sort_keys=True,indent=2)+'\n');print(json.dumps({'head':head,'tree':tree}),flush=True)
run('native-tests',['cargo','test','--locked','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--example','hepta_head_target','--example','hepta_head_process','--','--nocapture'])
run('strict-clippy',['cargo','clippy','--locked','--profile','test','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--example','hepta_head_target','--example','hepta_head_process','--','-D','warnings'])
source=repo/'evidence/native-hepta-panel-grading-20261207-5ff3/cli-attempt-01/native-gen3-known-training-refusal'
worker=source/'worker-request.json';pin=hashlib.sha256(worker.read_bytes()).hexdigest()
cmd=['cargo','run','--locked','--profile','test','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--example','hepta_head_grade','--','predict',str(worker),pin,str(source/'pair-contract.json'),str(source/'parent.json'),str(source/'candidate.json')]
started=time.monotonic();p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300);(out/'external-prediction.stdout').write_bytes(p.stdout);(out/'external-prediction.stderr').write_bytes(p.stderr)
previous=repo/'evidence/native-hepta-panel-grading-20261207-5ff3/cli-attempt-01/04-native-gen3-predict.stdout';old=previous.read_bytes()
rec={'command':cmd,'exit_code':p.returncode,'seconds':time.monotonic()-started,'stdout_bytes':len(p.stdout),'stdout_sha256':hashlib.sha256(p.stdout).hexdigest(),'stderr_bytes':len(p.stderr),'stderr_sha256':hashlib.sha256(p.stderr).hexdigest(),'reference_path':str(previous.relative_to(repo)),'reference_sha256':hashlib.sha256(old).hexdigest(),'same_exact_stdout_bytes':p.stdout==old,'source_head':head,'scope':'Historical native gen2/gen3 arithmetic output equivalence; no current source permission or new independent utility.'}
(out/'external-prediction.receipt.json').write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n');print(json.dumps(rec),flush=True);assert p.returncode==0 and p.stdout==old,p.stderr.decode()
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
for entry in expected:assert hashlib.sha256((repo/entry['path']).read_bytes()).hexdigest()==entry['sha256'],entry['path']
print(json.dumps({'complete':True,'source_head':head,'source_tree':tree,'source_unchanged':True,'old_native_stdout_bytes_exact':True}),flush=True)
