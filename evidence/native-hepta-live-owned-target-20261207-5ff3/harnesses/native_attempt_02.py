import pathlib,json,subprocess,hashlib,os,time,datetime,platform,signal
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'live';out=stage/'native-attempt-02';assert not out.exists();out.mkdir()
identity=json.loads((stage/'source-fix-01/COMMIT_IDENTITY.json').read_text());head=identity['source_head'];expected=identity['files']
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==head
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
env=os.environ.copy();env.update({'RUSTUP_HOME':'/home/qq/.rustup','CARGO_HOME':str(root/'cargo'),'CARGO_TARGET_DIR':str(root/'target'),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_TEST_DEBUG':'0','CARGO_PROFILE_DEV_DEBUG':'0','CARGO_TERM_COLOR':'never','PYTHONDONTWRITEBYTECODE':'1'});env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];os.nice(10)
def run(name,cmd,timeout=1200):
 started=time.monotonic();rec={'command':cmd,'source_head':head,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 (out/(name+'.command.json')).write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n');print(json.dumps({'start':name}),flush=True);timed=False
 with (out/(name+'.log')).open('wb') as log:
  child=subprocess.Popen(cmd,cwd=repo,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  try:rc=child.wait(timeout=timeout)
  except subprocess.TimeoutExpired:
   timed=True;os.killpg(child.pid,signal.SIGTERM)
   try:rc=child.wait(timeout=10)
   except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);rc=child.wait()
 raw=(out/(name+'.log')).read_bytes();rec.update(exit_code=rc,timed_out=timed,elapsed_seconds=time.monotonic()-started,log_bytes=len(raw),log_sha256=hashlib.sha256(raw).hexdigest(),finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
 (out/(name+'.receipt.json')).write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n');print(json.dumps(rec),flush=True);print(raw[-13500:].decode('utf-8','replace'),flush=True)
 assert rc==0 and not timed;return rec
for entry in expected:assert hashlib.sha256((repo/entry['path']).read_bytes()).hexdigest()==entry['sha256'],entry['path']
run('preflight',['bash','scripts/project-preflight.sh'])
environment={'source_head':head,'source_tree':identity['source_tree'],'host':'ai395','platform':platform.platform(),'rustc':subprocess.check_output(['rustc','--version','--verbose'],cwd=repo,env=env,text=True),'cargo':subprocess.check_output(['cargo','--version'],cwd=repo,env=env,text=True),'environment':{k:env[k] for k in ['RUSTUP_HOME','CARGO_HOME','CARGO_TARGET_DIR','CARGO_BUILD_JOBS','CARGO_INCREMENTAL','CARGO_PROFILE_TEST_DEBUG','CARGO_PROFILE_DEV_DEBUG']}}
(out/'environment.json').write_text(json.dumps(environment,sort_keys=True,indent=2)+'\n');print(json.dumps({'head':head,'tree':identity['source_tree']}),flush=True)
args=['--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--example','hepta_head_target','--example','hepta_head_process','--example','hepta_head_owned_target']
run('native-tests',['cargo','test','--locked',*args,'--','--nocapture'])
run('strict-clippy',['cargo','clippy','--locked','--profile','test',*args,'--','-D','warnings'])
run('binary-build',['cargo','build','--locked','--profile','test','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--example','hepta_head_owned_target'])
elf=root/'target/debug/examples/hepta_head_owned_target';raw=elf.read_bytes();assert raw.startswith(b'\x7fELF')
record={'path':str(elf),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'source_head':head,'source_tree':identity['source_tree'],'profile':'test; debug0; incremental0; jobs2'}
(stage/'ELF_IDENTITY.json').write_text(json.dumps(record,sort_keys=True,indent=2)+'\n')
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
for entry in expected:assert hashlib.sha256((repo/entry['path']).read_bytes()).hexdigest()==entry['sha256'],entry['path']
print(json.dumps({'complete':True,'source_head':head,'source_tree':identity['source_tree'],'source_unchanged':True,'elf':record}),flush=True)
