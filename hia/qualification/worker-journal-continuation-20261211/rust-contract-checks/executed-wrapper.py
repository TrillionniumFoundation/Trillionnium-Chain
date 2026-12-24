from pathlib import Path
import hashlib,json,os,subprocess,time
root=Path.cwd()
out=root.parent/'first-batch-rust-contract-checks-v1'
out.mkdir(exist_ok=False)
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(name,value): (out/name).write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
paths=subprocess.check_output(['git','ls-files','-z','--','trillionnium']).decode().split('\0')
before={name:sha(root/name) for name in paths if name and (root/name).is_file()}
save('rust-source-before.json',before)
env=dict(os.environ)
env.update(CARGO_TARGET_DIR=str(out/'target'),CARGO_BUILD_JOBS='2',CARGO_INCREMENTAL='0',RUST_TEST_THREADS='1',CARGO_NET_OFFLINE='true')
commands=[
 ('preflight',['bash','scripts/project-preflight.sh','--audit'],120),
 ('format',['cargo','fmt','--manifest-path','trillionnium/Cargo.toml','--all','--','--check'],120),
 ('locked-graph',['cargo','metadata','--offline','--locked','--manifest-path','trillionnium/Cargo.toml','--format-version','1'],180),
 ('source-integrity',['python3','-B','scripts/ci/test_ci_source_integrity.py'],180),
 ('project-boundary',['python3','-B','scripts/ci/test_project_boundary.py'],300),
 ('worker-retained-tests',['cargo','test','--offline','--locked','--manifest-path','trillionnium/Cargo.toml','-p','trnm-worker-agent','--all-targets','--all-features'],1200),
 ('strict-clippy',['cargo','clippy','--offline','--locked','--manifest-path','trillionnium/Cargo.toml','--workspace','--all-targets','--all-features','--','-D','warnings'],1800)]
rows=[]
for name,argv,limit in commands:
 start=time.monotonic()
 try:
  p=subprocess.run(argv,capture_output=True,timeout=limit,env=env)
  stdout,stderr,code,timed=p.stdout,p.stderr,p.returncode,False
 except subprocess.TimeoutExpired as error:
  stdout,stderr,code,timed=error.stdout or b'',error.stderr or b'',None,True
 (out/(name+'.stdout.raw')).write_bytes(stdout)
 (out/(name+'.stderr.raw')).write_bytes(stderr)
 row={'name':name,'argv':argv,'cwd':str(root),'timeout_seconds':limit,'seconds':time.monotonic()-start,'exit_code':code,'timed_out':timed,'stdout_sha256':hashlib.sha256(stdout).hexdigest(),'stderr_sha256':hashlib.sha256(stderr).hexdigest(),'passed':code==0 and not timed}
 rows.append(row)
 save('commands.json',rows)
 print(json.dumps(row),flush=True)
 if code!=0: print(stderr.decode(errors='replace')[-3500:],flush=True)
after={name:sha(root/name) for name in paths if name and (root/name).is_file()}
save('rust-source-after.json',after)
receipt={'status':'PASS' if before==after and all(row['passed'] for row in rows) else 'FAIL','source_inputs':len(before),'rust_sources_unchanged':before==after,'commands':rows,'full_rust_runtime_shards_executed':False,'whole_chain_native':False}
save('receipt.json',receipt)
print(json.dumps(receipt),flush=True)
raise SystemExit(0 if receipt['status']=='PASS' else 1)
