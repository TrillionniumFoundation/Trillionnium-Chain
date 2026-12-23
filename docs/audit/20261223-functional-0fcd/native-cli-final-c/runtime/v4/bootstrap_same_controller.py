from pathlib import Path
import hashlib, json, os, shutil, subprocess, tarfile

ROOT = Path('/home/qian-qi/chain-audit-0fcd639f67e3-20261223')
EVIDENCE = Path('/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223')
ARCHIVE = EVIDENCE / 'final-cli-native-controller-384220a-v3.tar.gz'
DIRECTORY = EVIDENCE / 'final-cli-native-controller-384220a-v4'
OUT = EVIDENCE / 'final-cli-native-384220a-v4'
TARGET = Path('/home/qian-qi/chain-audit-0fcd639f67e3-cli-native-384220a-v4-target')
HEAD = '384220a665ef27bd830a0e873829c550fefea9b0'
ARCHIVE_SHA = 'c04e6fff8869f0611436c00f10affedbcf3ce70a57462725fd20e87c160394eb'
PINS = {
 'run_final_cli_native_controller.py': '2bdb5edd4663e7ffa8b471288385f9b33ae3d3f3cf7c0568e99f5534f89d8348',
 'cli_native_guards.py': '5c55f0620ed3e84c9254d8ac175387c30b59771f66a0af79c5cb030c7a200aa7',
 'reference/a-artifact-inventory.json': '16095d060ac506c80197d3fab0224537bfec0949408b7a0b5439a5c31333d09a',
 'prepared-inputs/source-manifest.json': '52ddb48554f0152f49e778c41d12fa4b79dbc2fa88e5821927526fe352674a00',
 'prepared-inputs/audit-additions.json': '99b07ccb55ddf79131f128a1829781ad63a25deca8a5b4286362c158d9e0b0c9',
}

def ident(raw):
 return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def check(ok, message):
 if not ok: raise ValueError(message)

def write(path, raw):
 with path.open('xb') as stream: stream.write(raw)

def save(path, value):
 write(path, (json.dumps(value, indent=2, sort_keys=True)+'\n').encode())

def git_state():
 env={'HOME':'/home/qian-qi','PATH':'/usr/bin:/bin','GIT_OPTIONAL_LOCKS':'0','LC_ALL':'C.UTF-8','LANG':'C.UTF-8'}
 def git(*args):
  return subprocess.check_output(['/usr/bin/git','--no-optional-locks','--no-replace-objects',*args],cwd=ROOT,env=env,timeout=60)
 head=git('rev-parse','--verify','HEAD').decode().strip()
 status=git('status','--porcelain=v1','--untracked-files=no')
 check(head==HEAD and not status,'Expected clean committed C required')
 return {'head':head,'index':ident(git('ls-files','--stage','-z')),'tracked_status':ident(status)}

check(ROOT.is_dir() and ROOT.resolve()==ROOT and EVIDENCE.is_dir() and EVIDENCE.resolve()==EVIDENCE,'Canonical roots required')
for path in (DIRECTORY, OUT, TARGET):
 check(not path.exists() and not path.is_symlink() and path.resolve()==path,'Fresh path required: '+str(path))
before=git_state()
raw=ARCHIVE.read_bytes()
check(len(raw)==254750 and ident(raw)['sha256']==ARCHIVE_SHA,'Uploaded archive identity differs')
with tarfile.open(ARCHIVE,'r:gz') as tar:
 members=tar.getmembers()
 check(len(members)==len({m.name for m in members})==28,'Exact archive roster required')
 for member in members:
  p=Path(member.name)
  check(member.isfile() and member.mode==0o644 and not p.is_absolute() and '..' not in p.parts and p.as_posix()==member.name,'Unsafe archive member')
 manifest_raw=tar.extractfile('delivery-manifest.json').read()
 manifest=json.loads(manifest_raw)
 check(manifest['status']=='PREPARED_NOT_EXECUTED' and manifest['tests_executed']==0,'Expected preparation package')
 rows={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in manifest['files']}
 check(len(rows)==len(manifest['files'])==manifest['file_count']==27,'Exact delivery manifest required')
 rows['delivery-manifest.json']=ident(manifest_raw)
 check(set(rows)=={m.name for m in members},'Unlisted or missing archive member')
 payloads={m.name:tar.extractfile(m).read() for m in members}
 for name,data in payloads.items(): check(ident(data)==rows[name],'Archive bytes differ: '+name)
 for name,sha in PINS.items(): check(ident(payloads[name])['sha256']==sha,'Approved input differs: '+name)

DIRECTORY.mkdir(mode=0o700)
for name,data in sorted(payloads.items()):
 path=DIRECTORY/name
 path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 write(path,data)
 check(ident(path.read_bytes())==rows[name],'Materialized bytes differ: '+name)
original=json.loads((DIRECTORY/'reference/a-input-settings.json').read_bytes())
settings=dict(original);settings['cargo_target_root']=str(TARGET)
check({k for k in settings if settings[k]!=original[k]}=={'cargo_target_root'},'Unexpected environment change')
settings_path=DIRECTORY/'final-settings-384220a-v4.json'
save(settings_path,settings)
argv=['/usr/bin/python3','-B',str(DIRECTORY/'run_final_cli_native_controller.py'),str(ROOT),str(OUT),
 str(DIRECTORY/'prepared-inputs/source-manifest.json'),str(settings_path),'--expected-head',HEAD,
 '--audit-additions',str(DIRECTORY/'prepared-inputs/audit-additions.json'),'--integration-base',
 '4fc999640173c949c2bacf8e6544b8982c9047bb']
after=git_state();check(before==after,'HEAD/index changed during external setup')
report={'schema':'chain-cli-native-controller-bootstrap-v1','status':'READY_NOT_EXECUTED',
 'source_git_before':before,'source_git_after':after,'archive':ident(raw),'package_files':rows,
 'package_member_count':len(rows),'settings':ident(settings_path.read_bytes()),'settings_path':str(settings_path),
 'only_settings_change':'cargo_target_root','argv':argv,'cwd':str(ROOT),'out':str(OUT),'cargo_target_root':str(TARGET),
 'source_files':28,'audit_additions':30,'planned_stages':23,'tests_executed_by_bootstrap':0,'repository_modified':False,
 'resources_observed':{'logical_cpus':os.cpu_count(),'free_disk_bytes':shutil.disk_usage(TARGET.parent).free,
 'mem_total_kib':next(line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemTotal:'))}}
save(DIRECTORY/'bootstrap.json',report)
print(json.dumps(report,sort_keys=True),flush=True)
