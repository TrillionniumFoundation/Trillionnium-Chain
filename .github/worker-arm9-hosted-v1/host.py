#!/usr/bin/env python3
"""Public fixed-checkpoint preparation and unchanged original ARM9 execution.

The hosted runner and image are a new environment; no old image identity or old
native result is substituted. All writes belong to a fresh task directory.
"""
from __future__ import annotations
import argparse, base64, gzip, hashlib, io, json, os, platform, re, shutil, stat
import subprocess, sys, tarfile, time, traceback
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
MOUNT = '/opt/trnm-849732-final-merged-20261230-r1'
REPOSITORY = 'https://github.com/TrillionniumFoundation/Trillionnium-Chain.git'
ORIGINAL_DRIVER = {'bytes':7388,'sha256':'b5b7545b671c3e7193ba2aa04ad175afb64a7c9e63ee82c95a55158bd09ee77c'}
ORIGINAL_EXTRACTOR = {'bytes':7654,'sha256':'7c70f80e3423fea6ea7382c661be38e99bc986c54cbd12d950a1d1651538d50c'}
OLD_EXTRACTOR_VALUES = {
 "MOUNT=Path('/opt/trnm-849732-final-20261230-r3')": "MOUNT=Path('"+MOUNT+"')",
 'EXPECTED_ARCHIVE={"bytes":910675467,"sha256":"1711cf5cc0c4b2a036dd0a3cb63d08d69ad0057817aa20eb2f67a2ad5f4bedc9"}':'archive',
 'EXPECTED_MANIFEST={"bytes":8060875,"sha256":"3c926a678ad6cdce4638744da6c92ddb2610369f30d326561600ed9157804235"}':'manifest',
 'EXPECTED_PHYSICAL={"bytes":3150909,"sha256":"a66f7078b9f41b49c538074e34249de1ef7d54ef661380b4462b201ed1c3b514"}':'physical',
}

def need(ok, message):
 if not ok: raise ValueError(message)

def ident(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def physical(s):
 return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def read(path,*,maximum_bytes=None):
 path=Path(path);before=path.lstat()
 need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,'single-link regular input: '+str(path))
 if maximum_bytes is not None:
  need(type(maximum_bytes) is int and maximum_bytes>=0,'nonnegative input byte limit')
  need(before.st_size<=maximum_bytes,'input exceeds maximum bytes')
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  need(physical(os.fstat(fd))==physical(before),'input changed before open')
  with os.fdopen(fd,'rb',closefd=False) as stream:
   raw=stream.read() if maximum_bytes is None else stream.read(maximum_bytes+1)
  need(maximum_bytes is None or len(raw)<=maximum_bytes,'input exceeds maximum bytes')
  need(physical(os.fstat(fd))==physical(before) and physical(path.lstat())==physical(before),'input changed during read')
 finally: os.close(fd)
 return raw,stat.S_IMODE(before.st_mode)

def encoded(value): return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()

def put(path,raw,mode=0o644):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
 try:
  with os.fdopen(fd,'wb',closefd=False) as stream:
   stream.write(raw);stream.flush();os.fchmod(fd,mode);os.fsync(fd);owned=physical(os.fstat(fd))
  need(physical(path.lstat())==owned,'new file replaced before readback')
 finally: os.close(fd)
 need(read(path)==(raw,mode),'new file readback differs')

def unique(pairs):
 result={}
 for key,value in pairs:
  need(key not in result,'duplicate JSON field');result[key]=value
 return result

def canonical(name):
 need(type(name) is str,'text path required');p=PurePosixPath(name)
 need(p.as_posix()==name and not p.is_absolute() and name not in ('','.') and '..' not in p.parts
      and not any(c in name for c in '\0\r\n\\'),'unsafe relative path')
 return name

def clean_environment():
 env={k:v for k,v in os.environ.items() if not k.startswith(('GIT_','CARGO_','RUST','LD_','PYTHON'))}
 env.update(PYTHONDONTWRITEBYTECODE='1',LC_ALL='C',GIT_NO_REPLACE_OBJECTS='1',GIT_NO_LAZY_FETCH='1',
            GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null')
 return env

class Commands:
 def __init__(self,evidence):
  self.evidence,self.rows=evidence,[];self.environment=clean_environment()
 def run(self,label,argv,*,cwd=None,timeout=300,data=None,output=None,env=None):
  directory=self.evidence/label;directory.mkdir(parents=True,exist_ok=False)
  stdout_path=directory/'stdout.raw' if output is None else output;started=time.monotonic()
  row={'argv':list(map(str,argv)),'cwd':None if cwd is None else str(cwd),'timeout_seconds':timeout,'label':label}
  put(directory/'request.json',encoded(row))
  with stdout_path.open('xb') as stdout,(directory/'stderr.raw').open('xb') as stderr:
   process=subprocess.Popen(row['argv'],cwd=cwd,env=env or self.environment,
      stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,stdout=stdout,stderr=stderr)
   try: process.communicate(input=data,timeout=timeout)
   except BaseException:
    if process.poll() is None:
     process.terminate();process.wait(timeout=30)
    row['failed']=True;raise
   finally:
    row.update(returncode=process.returncode,seconds=time.monotonic()-started)
    put(directory/'result.json',encoded(row));self.rows.append(row)
  need(process.returncode==0,'actual command failed: '+label)
  return stdout_path.read_bytes() if output is None else stdout_path

def file_pin(path):
 before=path.lstat();need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,'regular single-link artifact')
 digest=hashlib.sha256()
 with path.open('rb') as stream:
  need(physical(os.fstat(stream.fileno()))==physical(before),'artifact replaced')
  for block in iter(lambda:stream.read(1<<20),b''): digest.update(block)
  need(physical(os.fstat(stream.fileno()))==physical(before),'artifact changed')
 need(physical(path.lstat())==physical(before),'artifact changed after read')
 return {'bytes':before.st_size,'sha256':digest.hexdigest()}

def actual_files(root):
 rows={}
 for directory,directories,files in os.walk(root,followlinks=False):
  directories.sort()
  for name in directories: need(not (Path(directory)/name).is_symlink(),'linked directory')
  for name in sorted(files):
   p=Path(directory)/name;raw,mode=read(p);rows[p.relative_to(root).as_posix()]={**ident(raw),'mode':mode}
 return rows

def git_context(source,commands,prefix):
 result={}
 for label,args in {'head':['rev-parse','HEAD'],'stage':['ls-files','--stage'],'flags':['ls-files','-v'],
                    'refs':['show-ref'],'status':['status','--porcelain','--untracked-files=all']}.items():
  raw=commands.run(prefix+'-'+label,['git','--no-replace-objects',*args],cwd=source,timeout=60)
  result[label]=ident(raw)
  if label=='status': need(not raw,'prepared checkpoint is dirty')
 result['index']=ident(read(source/'.git/index')[0]);return result


def required_objects(admission):
 wanted=admission['git_required_present_objects']
 need(type(wanted) is list and bool(wanted),'required Git object roster')
 result={}
 for row in wanted:
  need(type(row) is list and len(row)==3,'required Git object row')
  oid,kind,size=row
  need(type(oid) is str and re.fullmatch(r'[0-9a-f]{40}',oid)
       and kind in {'blob','tree','commit','tag'} and type(size) is int and size>=0,
       'invalid required Git object')
  need(oid not in result,'duplicate required Git object');result[oid]=(kind,size)
 return result

def recovery_objects(config,admission):
 """Admit only reviewed, pinned bytes for blobs already in the frozen roster."""
 fields=('git_object_recovery_file','git_object_recovery')
 if not any(field in config for field in fields): return ()
 need(all(field in config for field in fields),'incomplete Git object recovery configuration')
 name=canonical(config[fields[0]])
 need(PurePosixPath(name).name==name,'recovery file must be a sibling')
 path=HERE/name
 raw=read(path,maximum_bytes=8*1024*1024)[0]
 need(ident(raw)==config[fields[1]],'Git object recovery bytes differ')
 bundle=json.loads(raw,object_pairs_hook=unique)
 need(type(bundle) is dict and set(bundle)=={
      'schema','source_checkpoint','source_tree','admission','objects'},
      'Git object recovery fields')
 need(bundle['schema']=='trnm.worker-arm9-required-git-blob-recovery.v1'
      and bundle['source_checkpoint']==admission['head']
      and bundle['source_tree']==admission['tree']
      and bundle['admission']==config['admission'],'Git object recovery checkpoint differs')
 wanted=required_objects(admission);rows=bundle['objects']
 need(type(rows) is list and 0<len(rows)<=256,'bounded nonempty Git object recovery roster')
 recovered=[];seen=set();total=0
 for row in rows:
  need(type(row) is dict and set(row)=={'oid','type','bytes','sha256','base64','description'},
       'Git object recovery row fields')
  oid=row['oid']
  need(type(oid) is str and oid in wanted and oid not in seen,'foreign or duplicate recovery object')
  need(row['type']=='blob' and wanted[oid]==('blob',row['bytes'])
       and type(row['bytes']) is int and 0<=row['bytes']<=4*1024*1024,
       'recovery object must be an exact required blob')
  need(type(row['description']) is str and 0<len(row['description'])<=1024,
       'reviewed recovery description required')
  need(type(row['base64']) is str,'recovery blob encoding')
  payload=base64.b64decode(row['base64'],validate=True)
  need(base64.b64encode(payload).decode()==row['base64'],'noncanonical recovery blob encoding')
  need(ident(payload)=={key:row[key] for key in ('bytes','sha256')},'recovery blob bytes differ')
  actual=hashlib.sha1(b'blob '+str(len(payload)).encode()+b'\0'+payload,usedforsecurity=False).hexdigest()
  need(actual==oid,'recovery Git object identity differs')
  total+=len(payload);need(total<=4*1024*1024,'bounded total Git object recovery bytes')
  seen.add(oid);recovered.append((oid,payload))
 # Nothing has been written to an object database until the entire bundle passes.
 return tuple(recovered)

def restore_required_objects(recovery,fetch,commands):
 restored=[]
 for oid,raw in recovery:
  label='recover-required-'+oid
  actual=commands.run(label,['git','hash-object','-t','blob','-w','--stdin'],cwd=fetch,data=raw)
  need(actual==(oid+'\n').encode(),'recovered Git object identity differs')
  observed=commands.run(label+'-readback',['git','cat-file','blob',oid],cwd=fetch)
  need(observed==raw,'recovered Git object readback differs')
  restored.append({'oid':oid,'type':'blob',**ident(raw)})
 if restored:
  put(commands.evidence/'required-object-recovery.json',encoded({
   'schema':'trnm.worker-arm9-required-git-blob-recovery-receipt.v1',
   'objects':restored,'all_original_requirements_retained':True,
   'native_execution':False}))

def fetch_required_objects(missing,wanted,fetch,commands):
 for start in range(0,len(missing),256):
  batch=missing[start:start+256];label='fetch-required-'+str(start)
  need(all(oid in wanted for oid in batch),'foreign required-object fetch request')
  request={'schema':'trnm.worker-arm9-required-git-fetch-request.v1',
           'objects':[[oid,*wanted[oid]] for oid in batch]}
  put(commands.evidence/(label+'-objects.json'),encoded(request))
  try:
   commands.run(label,['git','-c','protocol.version=2','fetch','--no-tags',
       '--filter=blob:none','--no-write-fetch-head','--stdin','origin'],cwd=fetch,timeout=900,
       data=('\n'.join(batch)+'\n').encode())
  except Exception:
   stderr_path=commands.evidence/label/'stderr.raw'
   stderr=read(stderr_path)[0] if stderr_path.exists() else b''
   rejected=sorted(set(re.findall(rb'upload-pack: not our ref ([0-9a-f]{40})(?:\r?\n|$)',stderr)))
   put(commands.evidence/(label+'-failure.json'),encoded({
    'schema':'trnm.worker-arm9-required-git-fetch-failure.v1',
    'status':'FAIL_REQUIRED_OBJECT_FETCH','request':request,'stderr':ident(stderr),
    'remote_unavailable_objects':[
       [oid.decode(),*wanted[oid.decode()]] for oid in rejected if oid.decode() in batch],
    'all_original_requirements_retained':True,'native_execution':False}))
   raise

def prepare_source(admission,work,commands,recovery=()):
 fetch=work/'public-object-fetch';fetch.mkdir()
 commands.run('git-init-fetch',['git','init','--quiet'],cwd=fetch)
 commands.run('git-origin',['git','remote','add','origin',REPOSITORY],cwd=fetch)
 commands.run('git-promisor',['git','config','remote.origin.promisor','true'],cwd=fetch)
 commands.run('git-filter',['git','config','remote.origin.partialclonefilter','blob:none'],cwd=fetch)
 wanted=admission['git_required_present_objects'];wanted_map=required_objects(admission)
 roots=admission['git_history_roots']
 need(admission['head'] in roots and roots==sorted(set(roots)),'exact history roots')
 for start in range(0,len(roots),64):
  commands.run('fetch-history-'+str(start),['git','-c','protocol.version=2','fetch','--no-tags',
      '--filter=blob:none','--no-write-fetch-head','--stdin','origin'],cwd=fetch,timeout=900,
      data=('\n'.join(roots[start:start+64])+'\n').encode())
 restore_required_objects(recovery,fetch,commands)
 request=('\n'.join(row[0] for row in wanted)+'\n').encode()
 present=commands.run('required-objects-before',['git','cat-file','--batch-check'],cwd=fetch,data=request)
 missing=[line.split()[0].decode() for line in present.splitlines() if line.endswith(b' missing')]
 fetch_required_objects(missing,wanted_map,fetch,commands)
 actual=commands.run('required-objects-complete',['git','cat-file','--batch-check'],cwd=fetch,data=request)
 expected=''.join('%s %s %s\n'%tuple(row) for row in wanted).encode()
 need(actual==expected,'complete required Git object metadata differs')
 source=work/'source';source.mkdir()
 commands.run('git-init-source',['git','init','--quiet','--initial-branch=feature/chain-hia-native'],cwd=source)
 commands.run('source-origin',['git','remote','add','origin',REPOSITORY],cwd=source)
 pack=work/'required-objects.pack'
 commands.run('pack-actual-required-objects',['git','pack-objects','--stdout','--delta-base-offset',
      '--compression=6','--threads=2','--window-memory=256m'],cwd=fetch,timeout=1200,data=request,output=pack)
 index=work/'required-objects.idx'
 digest=commands.run('index-required-pack',['git','index-pack','-o',index,pack],timeout=300).decode().strip()
 need(re.fullmatch(r'[0-9a-f]{40}',digest),'actual Git pack identity')
 objects=source/'.git/objects/pack'
 os.rename(pack,objects/('pack-'+digest+'.pack'));os.rename(index,objects/('pack-'+digest+'.idx'))
 commands.run('verify-required-pack',['git','verify-pack','-v',objects/('pack-'+digest+'.idx')],timeout=600)
 commands.run('source-head',['git','update-ref','refs/heads/feature/chain-hia-native',admission['head']],cwd=source)
 tree=commands.run('source-tree',['git','rev-parse','HEAD^{tree}'],cwd=source).decode().strip()
 need(tree==admission['tree'],'public checkpoint tree differs')
 commands.run('source-read-tree',['git','read-tree','HEAD'],cwd=source)
 all_names=commands.run('source-index-names',['git','ls-files','-z'],cwd=source)
 commands.run('source-skip-absent',['git','update-index','--skip-worktree','-z','--stdin'],cwd=source,data=all_names)
 names=sorted(admission['source_files']);names_zero=b''.join(canonical(n).encode()+b'\0' for n in names)
 commands.run('source-materialized-flags',['git','update-index','--no-skip-worktree','-z','--stdin'],cwd=source,data=names_zero)
 process=subprocess.Popen(['git','cat-file','--batch'],cwd=source,env=commands.environment,
      stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 try:
  for name in names:
   row=admission['source_files'][name]
   process.stdin.write((row['git_blob']+'\n').encode());process.stdin.flush()
   header=process.stdout.readline().decode().strip().split()
   need(header==[row['git_blob'],'blob',str(row['bytes'])],'actual source Git blob differs')
   raw=process.stdout.read(row['bytes'])
   need(process.stdout.read(1)==b'\n' and ident(raw)=={k:row[k] for k in ('bytes','sha256')},name)
   need(row['mode'] in (0o644,0o755) and row['git_mode']==('100755' if row['mode']==0o755 else '100644'),'source mode')
   put(source/name,raw,row['mode'])
  process.stdin.close();error=process.stderr.read()
  need(process.wait(timeout=120)==0 and not error,'source Git batch failed')
 except BaseException:
  if process.poll() is None: process.terminate();process.wait(timeout=30)
  raise
 finally:
  process.stdin.close();process.stdout.close();process.stderr.close()
 actual=actual_files(source)
 expected={name:{k:row[k] for k in ('bytes','sha256','mode')} for name,row in admission['source_files'].items()}
 need({n:r for n,r in actual.items() if not n.startswith('.git/')}==expected,'complete checkpoint materialization differs')
 for field in ('arm_bound_inputs','x64_bound_inputs'):
  for name,pin in admission[field].items():
   need({k:expected[name][k] for k in pin}==pin,'original bound input differs: '+name)
 return source,expected

def make_capsule(source,physical_sources,admission,work,commands):
 before=actual_files(source);context=git_context(source,commands,'capsule-before')
 records={'source/'+name:pin for name,pin in before.items()};physical_raw=encoded(physical_sources)
 manifest={'schema':'trnm.worker-hosted-checkpoint-portable-source-bundle.v1','head':admission['head'],
  'tree':admission['tree'],'physical_sources':physical_sources,'physical_source_manifest':ident(physical_raw),
  'transport_records':records,'git_context':{k:v for k,v in context.items() if k!='index'},'git_index':context['index'],
  'source_bytes_modes_unchanged':True,'root_git_context_and_index_unchanged':True,
  'origin_interval_boundary':'new-public-checkpoint-checkout-before-after','original_local_git_config_copied':False,
  'source_file_count':len(physical_sources),'new_execution_environment':True,'native_started':False}
 manifest_raw=encoded(manifest);archive=work/'source.tar.gz'
 with archive.open('xb') as output,gzip.GzipFile(fileobj=output,mode='wb',filename='',mtime=0) as zipped:
  with tarfile.open(fileobj=zipped,mode='w|') as tar:
   for name,raw in [('source-manifest.json',manifest_raw),('physical-source-manifest.json',physical_raw)]:
    item=tarfile.TarInfo(name);item.size,item.mode,item.mtime=len(raw),0o644,0;tar.addfile(item,io.BytesIO(raw))
   for name,row in records.items():
    raw,mode=read(source/name.removeprefix('source/'))
    need({**ident(raw),'mode':mode}==row,'capsule source changed')
    item=tarfile.TarInfo(name);item.size,item.mode,item.mtime=len(raw),mode,0;tar.addfile(item,io.BytesIO(raw))
 need(actual_files(source)==before and git_context(source,commands,'capsule-after')==context,'public source/Git interval changed')
 values={'archive':file_pin(archive),'manifest':ident(manifest_raw),'physical':ident(physical_raw)}
 original=read(HERE/'original-extractor.py')[0]
 need(ident(original)==ORIGINAL_EXTRACTOR,'original extraction method changed')
 rendered=original.decode();operations=[]
 for old,field in OLD_EXTRACTOR_VALUES.items():
  new=field if field.startswith('MOUNT=') else old.split('=',1)[0]+'='+json.dumps(values[field],separators=(',',':'))
  need(rendered.count(old)==1,'exact extractor literal required');rendered=rendered.replace(old,new,1)
  operations.append({'before':old,'after':new})
 recovered=rendered
 for row in reversed(operations):
  need(recovered.count(row['after'])==1,'exact extractor inverse required')
  recovered=recovered.replace(row['after'],row['before'],1)
 need(recovered.encode()==original,'extractor inverse differs')
 extractor=work/'rendered-extractor.py';put(extractor,rendered.encode())
 put(commands.evidence/'source-capsule.json',encoded({**values,'extractor':ident(rendered.encode()),
  'literal_operations':operations,'original_extractor':ORIGINAL_EXTRACTOR,'source_checkpoint':admission['head'],
  'all_original_function_bodies_preserved':True}))
 return archive,extractor

def create_owned_scope(commands,image,name,token):
 argv=['docker','run','--detach','--pull=never','--name',name,
  '--label','org.trillionnium.worker-arm9.task='+token,'--cpus','2',
  '--memory','6442450944','--memory-swap','12884901888','--pids-limit','2048','--shm-size','67108864',
  '--network','bridge','--tmpfs',MOUNT+':rw,exec,nosuid,nodev,size=3221225472,mode=0700',image,'/bin/sleep','infinity']
 actual=commands.run('create-dedicated-native-scope',argv,timeout=120).decode().strip()
 need(re.fullmatch(r'[0-9a-f]{64}',actual),'actual new container ID required')
 inspected=json.loads(commands.run('native-scope-inspect',['docker','inspect',actual],timeout=60),object_pairs_hook=unique)
 need(type(inspected) is list and len(inspected)==1,'exactly one created container required')
 scope=inspected[0]
 need(scope['Id']==actual and scope['Image']==image and scope['Name']=='/'+name
      and scope['Config']['Labels'].get('org.trillionnium.worker-arm9.task')==token
      and scope['State']['Running'] is True,'created container ownership differs')
 return actual


def route_configuration(filename):
 """Select another pinned source checkpoint while preserving the image inputs."""
 filename=canonical(filename)
 need(PurePosixPath(filename).name==filename,'route configuration must be a sibling')
 raw=read(HERE/filename,maximum_bytes=65536)[0]
 config=json.loads(raw,object_pairs_hook=unique)
 need(type(config) is dict and config.get('schema')=='trnm.worker-arm9-hosted-route-config.v1',
      'hosted route configuration schema')
 if filename!='route-config.json':
  original=json.loads(read(HERE/'route-config.json',maximum_bytes=65536)[0],object_pairs_hook=unique)
  source_fields={'source_checkpoint','source_tree','admission_file','admission',
                 'git_object_recovery_file','git_object_recovery'}
  need(set(config)==set(original)
       and {k:v for k,v in config.items() if k not in source_fields}
           == {k:v for k,v in original.items() if k not in source_fields},
       'current route must preserve all original image and fixture inputs')
 return config,ident(raw)

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--source-checkpoint',required=True)
 parser.add_argument('--route-config',default='route-config.json')
 parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
 need(platform.system()=='Linux' and platform.machine()=='aarch64' and os.environ.get('RUNNER_OS')=='Linux'
      and os.environ.get('RUNNER_ARCH')=='ARM64','actual hosted native Linux/aarch64 required')
 need(os.sysconf('SC_PAGE_SIZE')==4096,'original 4 KiB page requirement')
 need(args.output.is_absolute() and not args.output.exists()
      and args.output.parent.resolve(strict=True)==args.output.parent,'fresh absolute output')
 args.output.mkdir(mode=0o700);evidence=args.output/'evidence';evidence.mkdir();work=args.output/'work';work.mkdir()
 commands=Commands(evidence);container=None;swap_path=None;sealed=False
 result={'schema':'trnm.worker-arm9-genuine-hosted-qualification.v1','status':'FAIL',
  'source_checkpoint':args.source_checkpoint,'workflow_sha':os.environ.get('GITHUB_SHA'),
  'original_image_identity_claimed':False,'root_or_remote_installation':False,
  'hosted_job_outer_limit_seconds':21600,'old_H_outer_limit_known':False,'original_native_driver':ORIGINAL_DRIVER,
  'original_native_inner_timeouts_changed':False}
 try:
  config,route_pin=route_configuration(args.route_config)
  result['route_config']={'file':args.route_config,**route_pin}
  packed=read(HERE/canonical(config['admission_file']))[0]
  need(ident(packed)==config['admission'],'frozen source admission bytes differ')
  with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream:
   raw=stream.read(32*1024*1024+1);need(len(raw)<=32*1024*1024 and not stream.read(1),'bounded complete admission')
  admission=json.loads(raw,object_pairs_hook=unique)
  need(admission['schema']=='trnm.worker-arm9-hosted-checkpoint-source-admission.v1'
       and admission['repository']==REPOSITORY and admission['head']==args.source_checkpoint
       and config['source_checkpoint']==admission['head'] and config['source_tree']==admission['tree']
       and re.fullmatch(r'[0-9a-f]{40}',args.source_checkpoint),'actual checkpoint admission required')
  need(len(admission['source_files'])==admission['source_file_count']==16234
       and len(admission['arm_bound_inputs'])==1794 and len(admission['x64_bound_inputs'])==1804,
       'complete original current-source domains required')
  need(ident(read(HERE/'original-arm9-driver.py')[0])==ORIGINAL_DRIVER,'original nine driver differs')
  result['admission']=ident(packed)
  need(read(HERE/'Dockerfile')[0].splitlines()[0].decode()=='FROM '+config['ubuntu_base'],
       'actual Dockerfile base differs from recorded base')
  result['host']={'uname':list(platform.uname()),'image_os':os.environ.get('ImageOS'),
                  'image_version':os.environ.get('ImageVersion'),'runner_environment':os.environ.get('RUNNER_ENVIRONMENT')}
  required_host_disk=(6<<30)+2*sum(r['bytes'] for r in admission['source_files'].values())+2*sum(r[2] for r in admission['git_required_present_objects'])+(2<<30)+840548352+67108864
  result['host_disk']={'available':shutil.disk_usage(work).free,'preparation_required':required_host_disk}
  need(shutil.disk_usage(work).free>required_host_disk,'host disk cannot preserve inputs, tools, swap and complete output')
  recovery=recovery_objects(config,admission)
  if recovery: result['git_object_recovery']=config['git_object_recovery']
  source,files=prepare_source(admission,work,commands,recovery);archive,extractor=make_capsule(source,files,admission,work,commands)
  docker_info=commands.run('docker-info',['docker','info','--format','{{json .}}'],timeout=60);info=json.loads(docker_info)
  need(info['Architecture'] in ('aarch64','arm64') and info['OSType']=='linux','native ARM Linux daemon required')
  put(evidence/'docker-native-info.json',docker_info)
  swap_total=int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('SwapTotal:')))*1024
  if swap_total<6<<30:
   swap_path=work/'owned-arm9.swap';fd=os.open(swap_path,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
   try: os.posix_fallocate(fd,0,6<<30);os.fsync(fd)
   finally: os.close(fd)
   commands.run('owned-swap-format',['sudo','mkswap',swap_path],timeout=120)
   commands.run('owned-swap-enable',['sudo','swapon',swap_path],timeout=120)
  commands.run('build-new-native-image',['docker','build','--platform','linux/arm64','--iidfile',work/'new-image.id',
      '-f',HERE/'Dockerfile',HERE],timeout=3600)
  image=(work/'new-image.id').read_text().strip();need(re.fullmatch(r'sha256:[0-9a-f]{64}',image),'new image identity required')
  result['new_image']=image;result['new_image_base']=config['ubuntu_base']
  commands.run('new-image-inspect',['docker','image','inspect',image],timeout=60)
  name='trnm-worker-arm9-'+str(os.getpid())+'-'+os.environ.get('GITHUB_RUN_ATTEMPT','1')
  token=os.urandom(16).hex()
  result['scope_request']={'name':name,'task_label':token}
  container=create_owned_scope(commands,image,name,token)
  result['owned_container_id']=container
  commands.run('install-exact-extractor',['docker','cp',extractor,container+':/opt/trnm-hosted-tools/rendered-extractor.py'],timeout=60)
  with archive.open('rb') as inp,(evidence/'extract.stdout.raw').open('xb') as stdout,(evidence/'extract.stderr.raw').open('xb') as stderr:
   p=subprocess.run(['docker','exec','-i',container,'/usr/bin/python3','-B','/opt/trnm-hosted-tools/rendered-extractor.py'],
                    stdin=inp,stdout=stdout,stderr=stderr,timeout=1800,env=commands.environment)
  need(p.returncode==0,'original complete extractor rejected actual source/resources')
  commands.run('prepare-original-offline-cache',['docker','exec',container,'/usr/bin/python3','-B','/opt/trnm-hosted-tools/guest.py','cache'],timeout=900)
  # The original guest retains p.wait() with no timeout. Only the explicitly new
  # hosted service's six-hour job ceiling applies outside its unchanged budgets.
  commands.run('original-arm-nine',['docker','exec',container,'/usr/bin/python3','-B','/opt/trnm-hosted-tools/original-arm9-driver.py'],timeout=None)
  result['status']='PASS_ORIGINAL_NINE_IN_NEW_HOSTED_ENVIRONMENT_PENDING_COMPLETE_SEAL'
 except BaseException as error: result.update(error=str(error),traceback=traceback.format_exc())
 finally:
  if container is not None:
   try:
    complete=evidence/'complete-arm-native-evidence.tar.gz'
    commands.run('seal-complete-native-evidence',['docker','exec',container,'/usr/bin/python3','-B','/opt/trnm-hosted-tools/guest.py','seal'],timeout=1200,output=complete)
    from guest import verify_seal
    capsule=json.loads(read(evidence/'source-capsule.json')[0],object_pairs_hook=unique)
    result['complete_seal']=verify_seal(complete,expected_mount=MOUNT,
        expected_source_manifest=capsule['manifest'],expected_physical_manifest=capsule['physical'])
    result['complete_seal']['archive']=file_pin(complete);sealed=True
    if result['status'].startswith('PASS_'):
     need(result['complete_seal']['native_status']=='PASS_ACTUAL_NINE_ARM_NATIVE_AND_ORIGINAL_CURRENT_READER','original native result missing')
     result['status']='PASS_ORIGINAL_NINE_AND_COMPLETE_EVIDENCE_IN_NEW_HOSTED_ENVIRONMENT'
   except BaseException as error:
    result.update(status='FAIL_COMPLETE_EVIDENCE_OR_NATIVE',seal_error=str(error),seal_traceback=traceback.format_exc())
   if sealed:
    try:
     commands.run('stop-only-sealed-owned-container',['docker','stop','--time','30',container],timeout=60)
     if swap_path is not None: commands.run('disable-only-owned-swap',['sudo','swapoff',swap_path],timeout=120)
    except BaseException as error: result.update(status='FAIL_OWNED_SCOPE_CLEANUP',cleanup_error=str(error))
  result['commands']=commands.rows;put(evidence/'result.json',encoded(result));print(json.dumps(result,sort_keys=True),flush=True)
 return 0 if result['status']=='PASS_ORIGINAL_NINE_AND_COMPLETE_EVIDENCE_IN_NEW_HOSTED_ENVIRONMENT' else 1

if __name__=='__main__': raise SystemExit(main())
