import pathlib,json,sys,subprocess,hashlib,os,time,datetime,platform,signal
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';out=root/'stage4'/'native-attempt-02';assert not out.exists();out.mkdir()
expected=json.loads(sys.argv[1]);env=os.environ.copy();env.update({'RUSTUP_HOME':'/home/qq/.rustup','CARGO_HOME':str(root/'cargo'),'CARGO_TARGET_DIR':str(root/'target'),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_TEST_DEBUG':'0'});env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];os.nice(10)
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()=='e3dced9803e91d8a3f98c0f573fe3d276d3a864d'
staged=set(subprocess.check_output(['git','diff','--cached','--name-only'],cwd=repo,text=True).splitlines());assert staged.issubset({f['path'] for f in expected})
for f in expected:assert hashlib.sha256((repo/f['path']).read_bytes()).hexdigest()==f['sha256'],f['path']
def run_capture(name,cmd,timeout=1200):
 start=time.monotonic();record={'command':cmd,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 (out/(name+'.command.json')).write_text(json.dumps(record,sort_keys=True,indent=2)+'\n');print(json.dumps({'event':'start','name':name}),flush=True)
 timed_out=False
 with (out/(name+'.log')).open('wb') as log:
  child=subprocess.Popen(cmd,cwd=repo,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  try:rc=child.wait(timeout=timeout)
  except subprocess.TimeoutExpired:
   timed_out=True;os.killpg(child.pid,signal.SIGTERM)
   try:rc=child.wait(timeout=10)
   except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);rc=child.wait()
 raw=(out/(name+'.log')).read_bytes();record.update({'exit_code':rc,'timed_out':timed_out,'elapsed_seconds':time.monotonic()-start,'log_sha256':hashlib.sha256(raw).hexdigest(),'log_bytes':len(raw),'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
 (out/(name+'.receipt.json')).write_text(json.dumps(record,sort_keys=True,indent=2)+'\n');print(json.dumps(record),flush=True);print(raw[-18000:].decode('utf-8','replace'),flush=True)
 if rc or timed_out:raise SystemExit(1)
 return record
run_capture('preflight',['bash','scripts/project-preflight.sh'])
run_capture('sparse-include',['git','sparse-checkout','add','--no-cone','/evidence/native-hepta-head-target-once-20261207-5ff3/'])
subprocess.run(['git','add','--sparse','--']+[f['path'] for f in expected],cwd=repo,check=True)
message='feat(chain): checkpoint local native head target once fence\n\nExecution pending. Compose actual Node/M12 begin with a separate local target\njournal and the fixed native worker. Current Hepta evaluation permission,\nindependent panels, physical cost/cap enforcement and settlement remain open.\n'
(root/'stage4/COMMIT_MESSAGE.txt').write_text(message)
run_capture('commit',['git','-c','user.name=ChatGPT','-c','user.email=chatgpt@users.noreply.github.com','commit','--file',str(root/'stage4/COMMIT_MESSAGE.txt')])
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip();tree=subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=repo,text=True).strip()
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
ident={'source_head':head,'source_tree':tree,'parent':'e3dced9803e91d8a3f98c0f573fe3d276d3a864d','source_files':expected,'host':'ai395','platform':platform.platform(),'rustc':subprocess.check_output(['rustc','--version','--verbose'],cwd=repo,env=env,text=True),'cargo':subprocess.check_output(['cargo','--version'],cwd=repo,env=env,text=True),'environment':{k:env[k] for k in ['RUSTUP_HOME','CARGO_HOME','CARGO_TARGET_DIR','CARGO_BUILD_JOBS','CARGO_INCREMENTAL','CARGO_PROFILE_TEST_DEBUG']},'publication':'Remote GitHub API returned403 rate limit; local immutable commit retained before executing tests. No alternate credentials used.','scope':'Actual local development Node/M12/target process-exit and two-store restore controls; no independent administrator, target rollback defense, current Hepta evaluation-purpose owner, physical meter or settlement.'}
(out/'environment.json').write_text(json.dumps(ident,sort_keys=True,indent=2)+'\n');(root/'stage4/COMMIT_IDENTITY.json').write_text(json.dumps(ident,sort_keys=True,indent=2)+'\n');print(json.dumps({'source_head':head,'source_tree':tree}),flush=True)
run_capture('test',['cargo','test','--locked','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--example','hepta_head_target','--','--nocapture'])
run_capture('clippy',['cargo','clippy','--locked','--profile','test','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--example','hepta_head_target','--','-D','warnings'])
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
for f in expected:assert hashlib.sha256((repo/f['path']).read_bytes()).hexdigest()==f['sha256']
print(json.dumps({'event':'complete','source_head':head,'source_clean':True}),flush=True)
