from pathlib import Path,PurePosixPath
import os,sys,stat,json,hashlib,tarfile,gzip,subprocess,platform,time,traceback
MOUNT=Path('/opt/trnm-849732-final-20261230-r3')
DEST=MOUNT/'final-source-r1'
EXPECTED_ARCHIVE={"bytes":910675467,"sha256":"1711cf5cc0c4b2a036dd0a3cb63d08d69ad0057817aa20eb2f67a2ad5f4bedc9"}
EXPECTED_MANIFEST={"bytes":8060875,"sha256":"3c926a678ad6cdce4638744da6c92ddb2610369f30d326561600ed9157804235"}
EXPECTED_PHYSICAL={"bytes":3150909,"sha256":"a66f7078b9f41b49c538074e34249de1ef7d54ef661380b4462b201ed1c3b514"}
assert platform.system()=='Linux' and platform.machine()=='aarch64' and os.sysconf('SC_PAGE_SIZE')==4096
assert MOUNT.resolve(strict=True)==MOUNT and not DEST.exists()
def ident(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def cg():
 p=Path('/sys/fs/cgroup')
 return {n:(p/n).read_text().strip() for n in ['memory.current','memory.peak','memory.max','memory.events','memory.swap.max','pids.max','cpu.max']}
before_cgroup=cg()
assert before_cgroup['memory.max']=='6442450944' and before_cgroup['memory.swap.max']=='6442450944'
assert before_cgroup['pids.max']=='2048' and before_cgroup['cpu.max']=='200000 100000'
fs=os.statvfs(MOUNT);assert fs.f_blocks*fs.f_frsize==3221225472
DEST.mkdir(mode=0o700)
evidence=MOUNT/'evidence/final-source-extraction-r1';evidence.mkdir(parents=True,exist_ok=False)
def write(name,value):
 raw=value if isinstance(value,bytes) else (json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
 p=evidence/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(raw)
 return ident(raw)
def strict(pairs):
 result={}
 for k,v in pairs:
  assert k not in result,'duplicate manifest key'
  result[k]=v
 return result
class Digested:
 def __init__(self,stream):self.stream=stream;self.h=hashlib.sha256();self.count=0
 def read(self,n=-1):
  raw=self.stream.read(n);self.h.update(raw);self.count+=len(raw);return raw
reader=Digested(sys.stdin.buffer)
result={'schema':'trnm.worker-arm-complete-portable-source-extraction.v1','status':'FAIL','destination':str(DEST),'cgroup_before':before_cgroup}
started=time.monotonic()
try:
 with gzip.GzipFile(fileobj=reader,mode='rb') as gz:
  with tarfile.open(fileobj=gz,mode='r|') as tf:
   seen=set();manifest=None
   for member in tf:
    name=member.name;parts=PurePosixPath(name).parts
    assert member.isfile() and name not in seen and parts and name==str(PurePosixPath(name))
    assert not name.startswith('/') and '..' not in parts and '.' not in parts and '\\' not in name
    assert member.mode & 0o7000==0
    seen.add(name);src=tf.extractfile(member)
    if manifest is None:
     assert name=='source-manifest.json' and member.size==EXPECTED_MANIFEST['bytes']
     raw=src.read();assert ident(raw)==EXPECTED_MANIFEST
     manifest=json.loads(raw,object_pairs_hook=strict)
     assert manifest['source_bytes_modes_unchanged'] and manifest['root_git_context_and_index_unchanged']
     assert manifest['physical_source_manifest']==EXPECTED_PHYSICAL
     records=manifest['transport_records']
     predicted=sum(((r['bytes']+4095)//4096)*4096 for r in records.values())
     source_alloc=sum(((r['bytes']+4095)//4096)*4096 for n,r in records.items() if n.startswith('source/') and not n.startswith('source/.git/'))
     original_output=840548352
     view_growth=max(0,source_alloc-441208832)
     reserve=67108864
     free=os.statvfs(MOUNT).f_bavail*os.statvfs(MOUNT).f_frsize
     assert predicted+original_output+view_growth+reserve<free,'actual source and original output tmpfs budget insufficient'
     result['space_gate']={'free_before':free,'predicted_source_and_all_git_blocks':predicted,'predicted_source_blocks':source_alloc,'original_complete_output_budget':original_output,'new_retained_view_growth':view_growth,'additional_metadata_reserve':reserve,'remaining_after_reserved_budget':free-predicted-original_output-view_growth-reserve}
     with (DEST/name).open('xb') as dst:dst.write(raw)
     (DEST/name).chmod(member.mode)
     continue
    if name=='physical-source-manifest.json':expected={**EXPECTED_PHYSICAL,'mode':member.mode}
    else:assert name in records,name;expected=records[name]
    assert member.size==expected['bytes'] and member.mode==expected['mode'],name
    path=DEST/name;path.parent.mkdir(parents=True,exist_ok=True)
    for parent in path.parents:
     if parent==DEST:break
     assert parent.is_dir() and not parent.is_symlink()
    h=hashlib.sha256();count=0
    with path.open('xb') as dst:
     while True:
      chunk=src.read(1048576)
      if not chunk:break
      dst.write(chunk);h.update(chunk);count+=len(chunk)
    path.chmod(member.mode)
    assert {'bytes':count,'sha256':h.hexdigest()}=={k:expected[k] for k in ('bytes','sha256')},name
   assert seen==set(records)|{'source-manifest.json','physical-source-manifest.json'}
  while gz.read(1048576):pass
 while reader.read(1048576):pass
 assert {'bytes':reader.count,'sha256':reader.h.hexdigest()}==EXPECTED_ARCHIVE,'complete compressed transport bytes differ'
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',LC_ALL='C',GIT_NO_REPLACE_OBJECTS='1',GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0')
 source=DEST/'source';raw_context={}
 for key,args in {'head':['rev-parse','HEAD'],'stage':['ls-files','--stage'],'flags':['ls-files','-v'],'refs':['show-ref'],'status':['status','--porcelain','--untracked-files=all']}.items():
  p=subprocess.run(['git','--no-replace-objects',*args],cwd=source,env=env,capture_output=True,check=True,timeout=60)
  assert ident(p.stdout)==manifest['git_context'][key],key
  write('git-'+key+'.raw',p.stdout);raw_context[key]=ident(p.stdout)
 assert ident((source/'.git/index').read_bytes())==manifest['git_index']
 after={}
 for name,pin in manifest['physical_sources'].items():
  p=source/name;s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1,name
  with p.open('rb') as f:
   h=hashlib.sha256();count=0
   while True:
    chunk=f.read(1048576)
    if not chunk:break
    count+=len(chunk);h.update(chunk)
  actual={'bytes':count,'sha256':h.hexdigest(),'mode':stat.S_IMODE(s.st_mode)}
  assert actual==pin,name;after[name]=actual
 for name,pin in records.items():
  p=DEST/name;s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
  if name.startswith('source/') and not name.startswith('source/.git/'):continue
  h=hashlib.sha256();count=0
  with p.open('rb') as f:
   for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk);count+=len(chunk)
  assert {'bytes':count,'sha256':h.hexdigest(),'mode':stat.S_IMODE(s.st_mode)}==pin,name
 assert ident((json.dumps(after,indent=2,sort_keys=True)+'\n').encode())==EXPECTED_PHYSICAL
 p=subprocess.run(['bash','scripts/project-preflight.sh'],cwd=source,env=env,capture_output=True,timeout=120)
 write('preflight.stdout.raw',p.stdout);write('preflight.stderr.raw',p.stderr);assert p.returncode==0,'ARM copied-source preflight'
 result.update(status='PASS_COMPLETE_SOURCE_AND_ACTUAL_GIT_OBJECT_STORES_ON_ARM',source_root=str(source),physical_source_count=len(after),transport_record_count=len(records),archive=EXPECTED_ARCHIVE,source_manifest=EXPECTED_MANIFEST,physical_source_manifest=EXPECTED_PHYSICAL,head=manifest['head'],git_context=raw_context,cgroup_after=cg(),tmpfs_available_after=os.statvfs(MOUNT).f_bavail*os.statvfs(MOUNT).f_frsize,native_started=False)
except BaseException as error:
 result.update(error=str(error),traceback=traceback.format_exc(),cgroup_after=cg())
result['wall_seconds']=time.monotonic()-started
write('result.json',result)
print(json.dumps(result,sort_keys=True),flush=True)
raise SystemExit(0 if result['status'].startswith('PASS_') else 1)
