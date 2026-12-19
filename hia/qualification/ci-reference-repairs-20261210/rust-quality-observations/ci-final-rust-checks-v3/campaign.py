import hashlib,json,os,pathlib,signal,subprocess,time,traceback,sys
root=pathlib.Path.cwd();head='8bd9d146e536c571defbb7252f342af9ac5322fd'
assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==head
out=pathlib.Path(os.environ['TRNM_WORKER_CAMPAIGN_OUTPUT']);out.mkdir(mode=0o700)
sys.path.insert(0,str(root));from hia.tools import qualify
before=qualify.sources();(out/'sources-before.json').write_text(json.dumps(before,indent=2,sort_keys=True)+'\n')
env=dict(os.environ);env.update(TMPDIR='/tmp',RUNNER_TEMP=str(out),GITHUB_ENV=str(out/'github.env'),TRNM_CI_RECEIPT_DIR=str(out/'observations'),TRNM_PQ_SOURCE_ARCHIVE='/home/qq/trnm-hia-continuation-81b89/pq-fixture-observe-inputs-v1/provider-source-resume-v1/openssl-3.5.9.tar.gz')
(out/'github.env').write_text('')
stages=[];failure=None;started=time.monotonic();limit=2700
def run(name,argv):
 remaining=limit-(time.monotonic()-started)
 if remaining<=0:raise TimeoutError('Local 45-minute compile envelope exhausted before '+name)
 row={'name':name,'argv':argv,'timeout_seconds':remaining};stages.append(row);start=time.monotonic()
 (out/'progress.json').write_text(json.dumps({'stage':name,'elapsed_seconds':start-started})+'\n')
 expired=False
 with (out/(name+'.stdout.raw')).open('wb') as so,(out/(name+'.stderr.raw')).open('wb') as se:
  p=subprocess.Popen(argv,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=so,stderr=se,start_new_session=True)
  try:p.wait(timeout=remaining)
  except subprocess.TimeoutExpired:
   expired=True
   try:os.killpg(p.pid,signal.SIGTERM)
   except ProcessLookupError:pass
   try:p.wait(timeout=5)
   except subprocess.TimeoutExpired:
    try:os.killpg(p.pid,signal.SIGKILL)
    except ProcessLookupError:pass
    p.wait()
 row.update(exit_code=p.returncode,timed_out=expired,seconds=time.monotonic()-start)
 for stream in ('stdout','stderr'):
  path=out/(name+'.'+stream+'.raw')
  with path.open('rb') as f:row[stream]={'bytes':path.stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
 (out/'stages.json').write_text(json.dumps(stages,indent=2)+'\n')
 if expired or p.returncode:raise RuntimeError(name+' failed; actual streams retained')
try:
 run('preflight',['bash','scripts/project-preflight.sh'])
 run('rust-version',['rustc','--version','--verbose'])
 run('clippy-version',['cargo','clippy','--version'])
 run('format-version',['cargo','fmt','--version'])
 provider_root=root.parent/'ci-final-rust-checks-v2/qualification'
 provider=json.loads((provider_root/'observations/pq-provider/provider.json').read_text())
 assert provider['result']=='PREPARED_AND_SMOKE_VERIFIED' and provider['exit_code']==0 and provider['version']=='3.5.9'
 assert provider['source_archive_sha256_expected']=='603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a'
 assert provider['preparation_script_sha256']==hashlib.sha256((root/'scripts/ci/prepare_pq_provider.sh').read_bytes()).hexdigest()
 for item in provider['native_backend_inputs']:
  path=pathlib.Path(item['path']);assert path.is_file() and path.stat().st_size==item['bytes']
  with path.open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==item['sha256']
 exported=json.loads((provider_root/'provider-environment.json').read_text())
 assert set(exported)=={'OPENSSL_DIR','OPENSSL_STATIC','TRNM_PQ_OPENSSL','TRNM_PQ_OPENSSL_SHA256','TRNM_PQ_OPENSSL_VERSION','OPENSSL_CONF','OPENSSL_MODULES'}
 assert exported['OPENSSL_DIR']==provider['install_prefix'] and exported['TRNM_PQ_OPENSSL_SHA256']==provider['cli_sha256']
 assert exported['TRNM_PQ_OPENSSL_VERSION']=='3.5.9' and exported['OPENSSL_STATIC']=='1'
 env.update(exported)
 (out/'reused-provider-readback.json').write_text(json.dumps({'status':'EXACT_PREPARED_PROVIDER_BYTES_MATCH','original_receipt':provider,'source_preparation_rerun_in_this_attempt':False,'new_cold_build_claimed':False},indent=2)+'\n')
 (out/'provider-environment.json').write_text(json.dumps(exported,indent=2)+'\n')
 run('retained-prepared-provider-version',[exported['TRNM_PQ_OPENSSL'],'version'])
 run('exact-locked-cargo-graph',['cargo','metadata','--locked','--offline','--manifest-path','trillionnium/Cargo.toml','--all-features','--format-version','1'])
 run('original-workspace-format',['cargo','fmt','--manifest-path','trillionnium/Cargo.toml','--all','--','--check'])
 run('original-workspace-strict-clippy',['cargo','clippy','--locked','--offline','--manifest-path','trillionnium/Cargo.toml','--workspace','--all-targets','--all-features','--','-D','warnings'])
except BaseException as e:
 failure=repr(e);(out/'producer-failure.txt').write_text(traceback.format_exc())
after=qualify.sources();(out/'sources-after.json').write_text(json.dumps(after,indent=2,sort_keys=True)+'\n')
tree=subprocess.check_output(['git','rev-parse','HEAD:trillionnium'],text=True).strip()
lock=hashlib.sha256((root/'trillionnium/Cargo.lock').read_bytes()).hexdigest()
report={'status':'PASS' if failure is None and before==after else 'FAIL','base':head,'source_count':len(before),'source_equal':before==after,'original_rust_tree':tree,'original_cargo_lock_sha256':lock,'elapsed_seconds':time.monotonic()-started,'budget_seconds':2700,'failure':failure,'stages':stages,'existing_pinned_toolchain':True,'local_45_minute_compile_budget_not_hosted_180_minute_shard_claim':True,'original_provider_preparation_reexecuted':False,'provider_reused_from':'ci-final-rust-checks-v2','all_provider_input_bytes_verified_before_compile':True,'warm_cargo_target_reused':True,'all_retained_unit_tests_reexecuted':False,'full_rust_baseline_job_claimed':False,'hosted_ci_claimed':False}
assert tree=='738781c06b435f19267409b39bbda6eefcc90ca3' and lock=='6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f'
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report));raise SystemExit(0 if report['status']=='PASS' else 1)
