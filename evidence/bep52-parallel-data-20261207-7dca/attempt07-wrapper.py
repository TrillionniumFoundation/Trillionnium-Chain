import os,pathlib,subprocess,time,json,hashlib,shutil,platform,collections
root=pathlib.Path.cwd();out=root/'trillionnium/target/bt-parallel-observations'
env=dict(os.environ);env['PATH']='/home/qq/.cargo/bin:'+env.get('PATH','');env['CARGO_BUILD_JOBS']='4';env['CARGO_TARGET_DIR']=str(root/'trillionnium/target/bt-parallel-build');env['CARGO_INCREMENTAL']='0'
assert shutil.disk_usage(root).free>8*1024**3
with (out/'attempt07-preflight.stdout.log').open('wb') as so,(out/'attempt07-preflight.stderr.log').open('wb') as se:
 p=subprocess.run(['bash','scripts/project-preflight.sh'],cwd=root,env=env,stdout=so,stderr=se,timeout=30)
assert p.returncode==0
build=json.loads((out/'attempt06-build-observation.json').read_text())
source=build['source'];binary=pathlib.Path(build['binary']['path'])
assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==sha for p,sha in source.items())
assert hashlib.sha256(binary.read_bytes()).hexdigest()==build['binary']['sha256']
def read(path):
 try:return pathlib.Path(path).read_text()
 except OSError as e:return str(e)
cgroup=read('/proc/self/cgroup'); cgpath=next((line.split(':',2)[2] for line in cgroup.splitlines() if line.startswith('0::')),None)
limits={}
if cgpath:
 for n in ('cpu.max','memory.max','memory.swap.max','pids.max'):
  limits[n]=read('/sys/fs/cgroup'+cgpath+'/'+n)
cpu=next((line.split(':',1)[1].strip() for line in read('/proc/cpuinfo').splitlines() if line.startswith('model name')),None)
environment={'schema':'trnm-bt-parallel-performance-environment-v1','uname':platform.uname()._asdict(),'python':platform.python_version(),'cpu_model':cpu,'cpu_affinity':sorted(os.sched_getaffinity(0)),'cgroup':cgroup,'cgroup_limits':limits,'requested_cpu_quota_percent':400,'requested_memory_max_bytes':17179869184,'tool_timeout_seconds':600,'binary_timeout_seconds':540,'disk_free_before_bytes':shutil.disk_usage(root).free,'cargo_incremental':'0','rustc':subprocess.check_output(['/home/qq/.cargo/bin/rustc','+1.95.0','-Vv'],text=True),'physical_fault_domains':1,'other_host_tasks_not_certified_absent':True,'binary':build['binary'],'source':source,'lock_sha256':hashlib.sha256((root/'trillionnium/Cargo.lock').read_bytes()).hexdigest()}
(out/'attempt07-environment.json').write_text(json.dumps(environment,indent=2)+'\n')
print(json.dumps({'event':'START','binary':build['binary'],'source_files':len(source),'binary_timeout_seconds':540,'same_source_as_build':True,'preflight_exit_code':p.returncode}),flush=True)
start=time.time()
with (out/'attempt07-performance.stdout.jsonl').open('wb') as so,(out/'attempt07-performance.stderr.log').open('wb') as se:
 try:p=subprocess.run([str(binary)],cwd=root,env=env,stdout=so,stderr=se,timeout=540);code=p.returncode;timeout=False
 except subprocess.TimeoutExpired:code=124;timeout=True
end=time.time()
records=[];parse_errors=[]
raw=(out/'attempt07-performance.stdout.jsonl').read_bytes()
for i,line in enumerate(raw.splitlines(),1):
 try:records.append(json.loads(line))
 except Exception as e:parse_errors.append({'line':i,'error':str(e)})
observations=[r for r in records if r.get('event')=='observation']
counts=dict(collections.Counter(r['observation']['status'] for r in observations))
source_equal=all(hashlib.sha256((root/p).read_bytes()).hexdigest()==sha for p,sha in source.items())
binary_equal=hashlib.sha256(binary.read_bytes()).hexdigest()==build['binary']['sha256']
receipt={'schema':'trnm-bt-parallel-performance-receipt-v1','start_unix_seconds':start,'end_unix_seconds':end,'elapsed_seconds':end-start,'exit_code':code,'timeout':timeout,'source':source,'binary':build['binary'],'source_unchanged':source_equal,'binary_unchanged':binary_equal,'stdout_bytes':len(raw),'stdout_sha256':hashlib.sha256(raw).hexdigest(),'stderr_sha256':hashlib.sha256((out/'attempt07-performance.stderr.log').read_bytes()).hexdigest(),'rows_by_event':dict(collections.Counter(r.get('event') for r in records)),'observations_status_counts':counts,'parse_errors':parse_errors,'disk_free_after_bytes':shutil.disk_usage(root).free,'qualification':'HOLD_NO_GO','production_activation':False,'pass_requires':'native exit 0, 48 distinct preregistered observations, all payload/wire gates, final owner checks, unchanged source and binary'}
receipt['status']='PASS_LOCAL_OBSERVATION' if code==0 and len(observations)==48 and counts=={'PASS_LOCAL_OBSERVATION':48} and not parse_errors and source_equal and binary_equal else 'FAILED_OBSERVATION'
(out/'attempt07-performance-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt),flush=True)
if receipt['status']!='PASS_LOCAL_OBSERVATION':
 print((out/'attempt07-performance.stderr.log').read_text(errors='replace')[-5000:],flush=True)
 raise SystemExit(code or 1)
