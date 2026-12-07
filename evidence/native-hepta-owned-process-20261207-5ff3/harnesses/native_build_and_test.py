import pathlib,json,subprocess,hashlib,os,time,datetime,platform,signal
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage5'/'owned';out=stage/'native-attempt-01';assert not out.exists();out.mkdir()
parent='9f9d8830824f923767147ba40e6c3add5e0277c1';expected=json.loads((stage/'SOURCE_MANIFEST.json').read_text())
env=os.environ.copy();env.update({'RUSTUP_HOME':'/home/qq/.rustup','CARGO_HOME':str(root/'cargo'),'CARGO_TARGET_DIR':str(root/'target'),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_TEST_DEBUG':'0','CARGO_PROFILE_DEV_DEBUG':'0','CARGO_TERM_COLOR':'never','PYTHONDONTWRITEBYTECODE':'1'});env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];os.nice(10)
def run(name,cmd,timeout=1200):
 start=time.monotonic();rec={'command':cmd,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 (out/(name+'.command.json')).write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n');print(json.dumps({'start':name}),flush=True)
 timed=False
 with (out/(name+'.log')).open('wb') as log:
  child=subprocess.Popen(cmd,cwd=repo,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  try:rc=child.wait(timeout=timeout)
  except subprocess.TimeoutExpired:
   timed=True;os.killpg(child.pid,signal.SIGTERM)
   try:rc=child.wait(timeout=10)
   except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);rc=child.wait()
 raw=(out/(name+'.log')).read_bytes();rec.update(exit_code=rc,timed_out=timed,elapsed_seconds=time.monotonic()-start,log_bytes=len(raw),log_sha256=hashlib.sha256(raw).hexdigest(),finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
 (out/(name+'.receipt.json')).write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n');print(json.dumps(rec),flush=True)
 if name!='binary-build':print(raw[-16000:].decode('utf-8','replace'),flush=True)
 assert rc==0 and not timed;return rec
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==parent
for f in expected:assert hashlib.sha256((repo/f['path']).read_bytes()).hexdigest()==f['sha256'],f['path']
run('preflight',['bash','scripts/project-preflight.sh'])
run('sparse-include',['git','sparse-checkout','add','/evidence/native-hepta-owned-process-20261207-5ff3/'])
subprocess.run(['git','add','--sparse','--']+[f['path'] for f in expected],cwd=repo,check=True)
assert set(subprocess.check_output(['git','diff','--cached','--name-only'],cwd=repo,text=True).splitlines())=={f['path'] for f in expected}
msg=stage/'COMMIT_MESSAGE.txt';msg.write_text('feat(chain): checkpoint fixed owned native head process\n\nUse the unchanged original collector/raw wait4 owner. A fixed preexec shim\ninstalls an absolute kernel process CPU limit before sealed native ELF exec;\nthe no-label dense child retains the same PID and cumulative CPU envelope.\nNo Node/M12 join, task-tree/ns cap, current Evaluation purpose or settlement.\nExecution pending on this immutable source checkpoint.\n')
run('commit',['git','-c','user.name=ChatGPT','-c','user.email=chatgpt@users.noreply.github.com','commit','--file',str(msg)])
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip();tree=subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=repo,text=True).strip()
ident={'source_head':head,'source_tree':tree,'parent':parent,'files':expected,'host':'ai395','platform':platform.platform(),'rustc':subprocess.check_output(['rustc','--version','--verbose'],cwd=repo,env=env,text=True),'cargo':subprocess.check_output(['cargo','--version'],cwd=repo,env=env,text=True),'python':sys.version if False else subprocess.check_output(['python3','--version'],cwd=repo,env=env,text=True),'environment':{k:env[k] for k in ['RUSTUP_HOME','CARGO_HOME','CARGO_TARGET_DIR','CARGO_BUILD_JOBS','CARGO_INCREMENTAL','CARGO_PROFILE_TEST_DEBUG','CARGO_PROFILE_DEV_DEBUG','PYTHONDONTWRITEBYTECODE']}}
(out/'environment.json').write_text(json.dumps(ident,sort_keys=True,indent=2)+'\n');(stage/'COMMIT_IDENTITY.json').write_text(json.dumps(ident,sort_keys=True,indent=2)+'\n');print(json.dumps({'head':head,'tree':tree}),flush=True)
run('python-admission',['python3','scripts/test_dev_hepta_head_owned.py','-v'])
run('native-tests',['cargo','test','--locked','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--example','hepta_head_process','--','--nocapture'])
run('strict-clippy',['cargo','clippy','--locked','--profile','test','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--example','hepta_head_process','--','-D','warnings'])
run('binary-build',['cargo','build','--locked','--message-format=json-render-diagnostics','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--example','hepta_head_process'])
records=[json.loads(line) for line in (out/'binary-build.log').read_text().splitlines() if line.startswith('{')]
artifacts=[v for v in records if v.get('reason')=='compiler-artifact' and v['target']['name']=='hepta_head_process' and v.get('executable')]
assert len(artifacts)==1
binary=pathlib.Path(artifacts[0]['executable']);raw=binary.read_bytes();stat=binary.stat();assert raw[:4]==b'\x7fELF'
elf={'path':str(binary),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'device':stat.st_dev,'inode':stat.st_ino,'source_head':head,'source_tree':tree,'cargo_compiler_artifact':artifacts[0]}
(stage/'ELF_IDENTITY.json').write_text(json.dumps(elf,sort_keys=True,indent=2)+'\n');(out/'ELF_IDENTITY.json').write_text(json.dumps(elf,sort_keys=True,indent=2)+'\n')
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
for f in expected:assert hashlib.sha256((repo/f['path']).read_bytes()).hexdigest()==f['sha256']
print(json.dumps({'complete':True,'source_head':head,'source_clean':True,'elf':{k:v for k,v in elf.items() if k!='cargo_compiler_artifact'}}),flush=True)
