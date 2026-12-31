from pathlib import Path
import os,sys,json,hashlib,subprocess,time,platform,traceback,stat
MOUNT=Path('/opt/trnm-849732-final-merged-20261230-r1')
ROOT=MOUNT/'final-source-r1/source';OUT=MOUNT/'arm9-output-r1';LOG=MOUNT/'evidence/arm9-launch-r1'
COMPILER=Path('/opt/trnm/hepta-62649')
RUST=Path('/opt/trnm/rustup/toolchains/1.95.0-aarch64-unknown-linux-gnu/bin')
PLATFORM=Path('/opt/trnm/task-inputs/platform.o');JOURNAL=Path('/opt/trnm/task-inputs/journal.bin')
assert not OUT.exists() and not LOG.exists();LOG.mkdir(parents=True,mode=0o700)
def ident(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def write(name,obj):
 raw=obj if isinstance(obj,bytes) else (json.dumps(obj,indent=2,sort_keys=True)+'\n').encode()
 with (LOG/name).open('xb') as f:f.write(raw)
 return ident(raw)
def cgroup():
 p=Path('/sys/fs/cgroup')
 return {n:(p/n).read_text().strip() for n in ['memory.current','memory.peak','memory.max','memory.events','memory.swap.max','pids.max','cpu.max']}
env=dict(os.environ,PATH=str(RUST)+':/usr/local/bin:/usr/bin:/bin',CARGO_HOME=str(MOUNT/'cargo-home-r2'),CARGO_NET_OFFLINE='true',CARGO_BUILD_JOBS='2',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C',GIT_NO_REPLACE_OBJECTS='1',GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0')
os.environ.update(env);sys.path.insert(0,str(ROOT))
def git(at,*args):return subprocess.run(['git','--no-replace-objects',*args],cwd=at,env=env,capture_output=True,check=True,timeout=30).stdout
from hia.platform.worker_proc_arm_source_v1 import publish as a
extraction=json.loads((MOUNT/'evidence/final-source-extraction-r1/result.json').read_bytes())
manifest_raw=(MOUNT/'final-source-r1/source-manifest.json').read_bytes();manifest=json.loads(manifest_raw)
assert extraction['status']=='PASS_COMPLETE_SOURCE_AND_ACTUAL_GIT_OBJECT_STORES_ON_ARM'
assert ident(manifest_raw)==extraction['source_manifest']
assert platform.system()=='Linux' and platform.machine()=='aarch64' and os.sysconf('SC_PAGE_SIZE')==4096
before=a.materialized_sources(ROOT);assert before==manifest['physical_sources']
assert git(ROOT,'rev-parse','HEAD').decode().strip()==manifest['head']
assert git(COMPILER,'rev-parse','HEAD').decode().strip()=='62649f3b05e84ef1309837de52958ca6df8fb923'
assert not git(COMPILER,'status','--porcelain','--untracked-files=no')
rustc=subprocess.check_output([str(RUST/'rustc'),'-vV'],env=env).decode()
assert 'release: 1.95.0' in rustc and '59807616e1fa2540724bfbac14d7976d7e4a3860' in rustc
for path,expected in [(PLATFORM,{'bytes':23496,'sha256':'297812e7c7e3f46f8757164a66d67bd3934753cfbb1c0e0ef6d6510e7d021c77'}),(JOURNAL,{'bytes':20480,'sha256':'a6067e5a2165f8cc3ec4540861a7338b1ff631fef9ec7ab097e3b4faa6fa9d28'})]:
 s=path.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and stat.S_IMODE(s.st_mode)==0o600
 assert ident(path.read_bytes())==expected
cg=cgroup();assert cg['memory.max']=='6442450944' and cg['memory.swap.max']=='6442450944' and cg['pids.max']=='2048' and cg['cpu.max']=='200000 100000'
fs=os.statvfs(MOUNT);free=fs.f_bavail*fs.f_frsize;assert fs.f_blocks*fs.f_frsize==3221225472
space=extraction['space_gate'];needed=space['original_complete_output_budget']+space['new_retained_view_growth']+space['additional_metadata_reserve']
assert free>needed,'actual original complete output and retained-view tmpfs gate'
argv=[sys.executable,'-B','-m','hia.platform.worker_proc_arm_source_v1.publish','--output',str(OUT),'--compiler',str(COMPILER),'--rust-bin',str(RUST),'--platform-object',str(PLATFORM),'--journal-image',str(JOURNAL),'--workers','2','--install']
record={'schema':'trnm.worker-final-original-arm-nine-execution.v1','status':'RUNNING','cwd':str(ROOT),'argv':argv,'environment':{k:env[k] for k in ['PATH','CARGO_HOME','CARGO_NET_OFFLINE','CARGO_BUILD_JOBS','PYTHONDONTWRITEBYTECODE','LC_ALL','GIT_NO_REPLACE_OBJECTS','GIT_NO_LAZY_FETCH','GIT_OPTIONAL_LOCKS','GIT_TERMINAL_PROMPT']},'source_manifest':extraction['source_manifest'],'physical_source_manifest':extraction['physical_source_manifest'],'original_native_parameters_preserved':True,'physical_source_count':len(before),'cgroup_before':cg,'tmpfs_free_before':free,'tmpfs_reserved_original_remaining':needed,'rustc':rustc}
write('command.json',record);print(json.dumps({'phase':'STARTED_ACTUAL_NINE_ARM','cwd':str(ROOT),'output':str(OUT),'cgroup':cg,'tmpfs_available':free}),flush=True)
start=time.monotonic()
try:
 with (LOG/'stdout.raw').open('xb') as stdout,(LOG/'stderr.raw').open('xb') as stderr:
  p=subprocess.Popen(argv,cwd=ROOT,env=env,stdout=stdout,stderr=stderr)
  write('pid.json',{'pid':p.pid});code=p.wait()
 record.update(returncode=code,wall_seconds=time.monotonic()-start,stdout=ident((LOG/'stdout.raw').read_bytes()),stderr=ident((LOG/'stderr.raw').read_bytes()))
 result_raw=(OUT/'result.json').read_bytes();native=json.loads(result_raw)
 record['actual_native_result']={'path':str(OUT/'result.json'),**ident(result_raw)}
 assert code==0 and native['installed'] and native['carrier_count']==9 and native['file_count']==30
 assert set(native['files'])==set(a.OUTPUTS) and len(native['files'])==30
 after=a.materialized_sources(ROOT);expected=dict(before);output_pins={}
 for name,pin in native['files'].items():
  raw,mode=a.read(ROOT/name);canonical={k:pin[k] for k in ('bytes','sha256')}
  assert ident(raw)==canonical and mode==0o644
  expected[name]={**canonical,'mode':mode};output_pins[name]=canonical
 assert after==expected,'ARM actual installation changed anything outside exact30'
 write('physical-source-after.json',after)
 command=[sys.executable,'-B','-c',"import json;from hia.platform.worker_proc_arm_source_v1 import publish as p;print(json.dumps(p.verify_existing(),sort_keys=True))"]
 p=subprocess.run(command,cwd=ROOT,env=env,capture_output=True,timeout=600)
 write('current-reader.stdout.raw',p.stdout);write('current-reader.stderr.raw',p.stderr);assert p.returncode==0,'original ARM current reader'
 reader=json.loads(p.stdout);assert reader['outputs']==output_pins and reader['carrier_count']==9 and reader['file_count']==30
 for name,pin in reader['sources'].items():assert pin=={k:before[name][k] for k in ('bytes','sha256')},name
 assert a.materialized_sources(ROOT)==after
 assert not git(COMPILER,'status','--porcelain','--untracked-files=no')
 final_cg=cgroup()
 for counter in ('oom','oom_kill','oom_group_kill'):
  before_events=dict(line.split() for line in cg['memory.events'].splitlines());after_events=dict(line.split() for line in final_cg['memory.events'].splitlines())
  assert before_events[counter]==after_events[counter],'native cgroup OOM'
 record.update(status='PASS_ACTUAL_NINE_ARM_NATIVE_AND_ORIGINAL_CURRENT_READER',native_status=native['status'],output_count=30,current_external_source_count=len(reader['sources']),source_interval_unchanged_except_exact_outputs=True,current_reader={'returncode':p.returncode,'stdout':ident(p.stdout),'stderr':ident(p.stderr)},files=output_pins,cgroup_after=final_cg,tmpfs_free_after=os.statvfs(MOUNT).f_bavail*os.statvfs(MOUNT).f_frsize,original_toolchain_tracked_source_unchanged=True)
except BaseException as error:record.update(status='FAIL_ACTUAL_ARM',error=str(error),traceback=traceback.format_exc(),wall_seconds=time.monotonic()-start,cgroup_after=cgroup())
write('result.json',record);print(json.dumps(record,sort_keys=True),flush=True)
raise SystemExit(0 if record['status'].startswith('PASS_') else 1)
