import pathlib,json,subprocess,hashlib,os,time,datetime,platform,signal
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage5'/'primitive';out=stage/'native-attempt-01';assert not out.exists();out.mkdir()
parent='e40ea8da9fd1ee83d8c886fdbbd2ad6f4433e16d';expected=json.loads((stage/'SOURCE_MANIFEST.json').read_text())
env=os.environ.copy();env.update({'RUSTUP_HOME':'/home/qq/.rustup','CARGO_HOME':str(root/'cargo'),'CARGO_TARGET_DIR':str(root/'target'),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_TEST_DEBUG':'0'});env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];os.nice(10)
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
 (out/(name+'.receipt.json')).write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n');print(json.dumps(rec),flush=True);print(raw[-15000:].decode('utf-8','replace'),flush=True)
 assert rc==0 and not timed;return rec
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==parent
for f in expected:assert hashlib.sha256((repo/f['path']).read_bytes()).hexdigest()==f['sha256'],f['path']
packet='trillionnium/crates/trnm-pon-node/src/packet_observer_cli.rs'
old=subprocess.check_output(['git','show',parent+':'+packet],cwd=repo).decode();new=(repo/packet).read_text()
assert old[old.index('\nstruct OwnedChild {'):]==new[new.index('\nstruct OwnedChild {'):]
lib='trillionnium/crates/trnm-pon-node/src/lib.rs';oldlib=subprocess.check_output(['git','show',parent+':'+lib],cwd=repo).decode()
assert (repo/lib).read_text()==oldlib.replace('pub mod public_submit;\n','/// Absolute kernel CPU ceiling for an explicitly disposable process only.\npub mod process_cpu_ceiling;\npub mod public_submit;\n')
run('preflight',['bash','scripts/project-preflight.sh'])
run('sparse-include',['git','sparse-checkout','add','/evidence/shared-process-cpu-ceiling-20261207-5ff3/'])
subprocess.run(['git','add','--sparse','--']+[f['path'] for f in expected],cwd=repo,check=True)
staged=set(subprocess.check_output(['git','diff','--cached','--name-only'],cwd=repo,text=True).splitlines());assert staged=={f['path'] for f in expected}
message=stage/'COMMIT_MESSAGE.txt';message.write_text('refactor(chain): share original disposable process CPU ceiling\n\nPreserve packet observer limits, error meaning, supervisor and actual kill\ntests. Expose the same absolute kernel primitive for another fixed child.\nNo worker activation, nanosecond/task-tree cost cap or settlement.\nExecution pending on this immutable source checkpoint.\n')
run('commit',['git','-c','user.name=ChatGPT','-c','user.email=chatgpt@users.noreply.github.com','commit','--file',str(message)])
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip();tree=subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=repo,text=True).strip()
ident={'source_head':head,'source_tree':tree,'parent':parent,'files':expected,'platform':platform.platform(),'host':'ai395','rustc':subprocess.check_output(['rustc','--version','--verbose'],cwd=repo,env=env,text=True),'cargo':subprocess.check_output(['cargo','--version'],cwd=repo,env=env,text=True),'environment':{k:env[k] for k in ['RUSTUP_HOME','CARGO_HOME','CARGO_TARGET_DIR','CARGO_BUILD_JOBS','CARGO_INCREMENTAL','CARGO_PROFILE_TEST_DEBUG']},'packet_supervisor_and_tests_byte_identical':True,'lib_change_exactly_module_declaration':True}
(out/'environment.json').write_text(json.dumps(ident,sort_keys=True,indent=2)+'\n');(stage/'COMMIT_IDENTITY.json').write_text(json.dumps(ident,sort_keys=True,indent=2)+'\n');print(json.dumps({'head':head,'tree':tree}),flush=True)
run('new-native',['cargo','test','--locked','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--test','native_process_cpu_ceiling','--','--nocapture'])
run('retained-packet-native',['cargo','test','--locked','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--bin','trnm-pon-node','packet_observer_cli::tests::','--','--nocapture'])
run('strict-clippy',['cargo','clippy','--locked','--profile','test','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--bin','trnm-pon-node','--test','native_process_cpu_ceiling','--','-D','warnings'])
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
for f in expected:assert hashlib.sha256((repo/f['path']).read_bytes()).hexdigest()==f['sha256']
print(json.dumps({'complete':True,'source_head':head,'source_clean':True}),flush=True)
