from pathlib import Path
import os,sys,json,hashlib,subprocess,stat,urllib.request,urllib.parse,traceback,time
K=Path('/home/qian-qi/trnm-worker-ingress-v63-849732-r1')
G=K/'immutable-lineage-e2ebe-objects-r2/repository.git'
D=K/'genuine-donor-preview-r2/source'
B=Path('/home/qian-qi/trnm-native-genuine-worker-donor-849732-r1')
S=B/'source-r3';O=B/'restoration-r3'
H='d7624f818394c5d365f5d610dbd125396aa3cf7d'
TREE='b21a7b4984c743c12e86e3e56e97cae988480f73'
env={k:v for k,v in os.environ.items() if not k.startswith(('GIT_','PYTHON','TRNM_','HIA_'))}
env.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1')
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def fs(s):return {'dev':s.st_dev,'ino':s.st_ino,'mode':stat.S_IMODE(s.st_mode),'nlink':s.st_nlink,'uid':s.st_uid,'gid':s.st_gid,'bytes':s.st_size,'mtime_ns':s.st_mtime_ns,'ctime_ns':s.st_ctime_ns}
def read(p):
 p=Path(p);before=p.lstat();assert stat.S_ISREG(before.st_mode) and before.st_nlink==1,str(p)
 assert not any(x.is_symlink() for x in (p,*p.parents)),str(p)
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd);assert fs(a)==fs(before)
  with os.fdopen(fd,'rb',closefd=False)as f:raw=f.read()
  b=os.fstat(fd)
 finally:os.close(fd)
 assert fs(a)==fs(b)==fs(p.lstat()) and len(raw)==a.st_size,str(p)
 return raw,fs(a)
def save(p,data):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 raw=data if isinstance(data,bytes) else (json.dumps(data,sort_keys=True,indent=2)+'\n').encode()
 with p.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
 os.chmod(p,0o644);assert read(p)[0]==raw;return pin(raw)
def capture(root):
 data={}
 for d,dirs,files in os.walk(root):
  if Path(d)==root:dirs[:]=[n for n in dirs if n!='.git']
  dirs.sort()
  for n in sorted(files):
   p=Path(d)/n;r,f=read(p);data[p.relative_to(root).as_posix()]={**pin(r),**f,'git_blob':blob(r)}
 return data
commands=[]
def run(label,argv,cwd=K,stdin=None,timeout=120):
 t=time.monotonic();p=subprocess.run([str(x)for x in argv],cwd=cwd,env=env,input=stdin,capture_output=True,timeout=timeout)
 save(O/(label+'.stdout.raw'),p.stdout);save(O/(label+'.stderr.raw'),p.stderr)
 c={'argv':[str(x)for x in argv],'cwd':str(cwd),'returncode':p.returncode,'seconds':time.monotonic()-t,'timeout':timeout,'stdout':pin(p.stdout),'stderr':pin(p.stderr)}
 commands.append(c);save(O/(label+'.command.json'),c)
 assert p.returncode==0,(label,p.returncode,p.stderr[-2000:].decode(errors='replace'))
 return p.stdout
def git_ro(root,*a):return subprocess.check_output(['git','-C',str(root),*a],env=env,timeout=60)
def git_state(root):
 out={}
 for label,a in [('head',('rev-parse','HEAD')),('tree',('rev-parse','HEAD^{tree}')),('stage',('ls-files','--stage','-z')),('flags',('ls-files','-v','-z')),('refs',('show-ref',))]:
  if label=='refs':
   r=subprocess.run(['git','-C',str(root),*a],env=env,capture_output=True,timeout=60)
   assert r.returncode==0 or (r.returncode==1 and not r.stdout and not r.stderr),r.stderr
   out[label]={'returncode':r.returncode,'stdout':pin(r.stdout),'stderr':pin(r.stderr)}
  else:
   raw=git_ro(root,*a);out[label]=pin(raw)
 for n in ('HEAD','index','config','objects/info/alternates','packed-refs'):
  p=root/'.git'/n
  if p.is_file():r,f=read(p);out[n]={'identity':pin(r),'physical':f}
 return out
def bare_metadata():
 out={}
 for n in ('HEAD','config','packed-refs','objects/info/alternates'):
  p=G/n
  if p.is_file():r,f=read(p);out[n]={'identity':pin(r),'physical':f}
 return out
B.mkdir(exist_ok=True);assert not S.exists();O.mkdir();os.umask(0o022)
result={'schema':'trnm.genuine-d762-source-domain-materialization.v1','status':'FAIL','head':H,'tree':TREE,'source':str(S),'original_donor':str(D),'source_object_store':str(G),'complete_qualification_source_claimed':False,'native_executed':False}
try:
 old_before=capture(D);old_git=git_state(D);bare_before=bare_metadata()
 assert git_ro(D,'rev-parse','HEAD').decode().strip()==H
 save(O/'original-source-before.json',old_before);save(O/'original-git-before.json',old_git);save(O/'original-bare-metadata-before.json',bare_before)
 raw=run('exact-tree',['git','--git-dir',G,'ls-tree','-r','-z',H],timeout=60)
 tree={}
 for row in raw.split(b'\0'):
  if not row:continue
  meta,name=row.split(b'\t',1);mode,kind,oid=meta.decode().split();assert kind=='blob'
  n=name.decode();assert not Path(n).is_absolute() and '..'not in Path(n).parts
  tree[n]={'mode':int(mode,8)&0o777,'git_blob':oid}
 assert len(tree)==48409 and set(old_before)<=tree.keys()
 for n,x in old_before.items():assert x['git_blob']==tree[n]['git_blob'] and x['mode']==tree[n]['mode'],n
 worker={n for n in tree if n.startswith(('trillionnium/crates/trnm-worker-agent/','trillionnium/crates/trnm-types/'))}
 tests={n for n in tree if n.startswith('hia/tests/')}
 assert len(worker)==301 and len(tests)==1387
 names=set(old_before)|worker|tests|{n for n in ('AGENTS.md','.gitignore','scripts/project-preflight.sh','scripts/ci/project_boundary.py')if n in tree}
 save(O/'initial-selected-tree.json',{n:tree[n]for n in sorted(names)})
 run('clone-genuine-local',['git','clone','--shared','--no-checkout','--no-hardlinks',G,S])
 alternate=S/'.git/objects/info/alternates'
 expected_alternate=(str(G/'objects')+'\n').encode()
 if alternate.exists():assert read(alternate)[0]==expected_alternate
 else:save(alternate,expected_alternate)
 assert subprocess.check_output(['git','-C',str(S),'cat-file','-t',H],env=env,timeout=30)==b'commit\n'
 run('detached-genuine-head',['git','-C',S,'update-ref','--no-deref','HEAD',H],timeout=30)
 run('genuine-full-index',['git','-C',S,'read-tree',H],timeout=60)
 run('canonical-origin',['git','-C',S,'remote','set-url','origin','https://github.com/TrillionniumFoundation/Trillionnium-Chain.git'],timeout=30)
 assert git_ro(S,'rev-parse','HEAD^{tree}').decode().strip()==TREE
 oids=sorted({tree[n]['git_blob']for n in names})
 checks=run('check-local-objects',['git','-C',S,'cat-file','--batch-check=%(objectname) %(objecttype) %(objectsize)'],stdin=('\n'.join(oids)+'\n').encode(),timeout=60)
 missing=set()
 for line in checks.decode().splitlines():
  fields=line.split()
  if len(fields)==2 and fields[1]=='missing':missing.add(fields[0])
  else:assert len(fields)==3 and fields[1]=='blob'
 network=[]
 for oid in sorted(missing):
  name=next(n for n in sorted(names)if tree[n]['git_blob']==oid)
  url='https://raw.githubusercontent.com/TrillionniumFoundation/Trillionnium-Chain/'+H+'/'+urllib.parse.quote(name,safe='/')
  t=time.monotonic()
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'genuine-source-identity-recovery'}),timeout=60)as response:
   payload=response.read(16777217);status=response.status
  assert status==200 and len(payload)<=16777216 and blob(payload)==oid,(name,oid)
  native=run('import-missing-'+oid,['git','-C',S,'hash-object','-w','--stdin'],stdin=payload,timeout=30).decode().strip()
  assert native==oid
  network.append({'path':name,'git_blob':oid,'url':url,'status':status,'seconds':time.monotonic()-t,**pin(payload)})
 save(O/'genuine-missing-object-recovery.json',network)
 batch=run('read-selected-objects',['git','-C',S,'cat-file','--batch'],stdin=('\n'.join(oids)+'\n').encode(),timeout=120)
 objects={};offset=0
 for oid in oids:
  end=batch.index(b'\n',offset);header=batch[offset:end].decode().split();assert header[:2]==[oid,'blob'],header
  size=int(header[2]);raw=batch[end+1:end+1+size];assert len(raw)==size and batch[end+1+size:end+2+size]==b'\n' and blob(raw)==oid
  objects[oid]=raw;offset=end+2+size
 assert offset==len(batch)
 for n in sorted(names):
  p=S/n;p.parent.mkdir(parents=True,exist_ok=True);payload=objects[tree[n]['git_blob']]
  with p.open('xb')as f:f.write(payload);f.flush();os.fsync(f.fileno())
  os.chmod(p,tree[n]['mode']);observed,state=read(p)
  assert observed==payload and state['mode']==tree[n]['mode'] and blob(observed)==tree[n]['git_blob']
 materialized=capture(S)
 assert set(materialized)==names and all(materialized[n]['git_blob']==tree[n]['git_blob']and materialized[n]['mode']==tree[n]['mode']for n in names)
 stage=git_ro(S,'ls-files','--stage','-z');entries={}
 for row in stage.split(b'\0'):
  if not row:continue
  meta,name=row.split(b'\t',1);mode,oid,st=meta.decode().split();assert st=='0'
  entries[name.decode()]={'mode':int(mode,8)&0o777,'git_blob':oid}
 assert entries==tree
 assert capture(D)==old_before and git_state(D)==old_git and bare_metadata()==bare_before
 save(O/'materialized-source.json',materialized);save(O/'complete-index-tree.json',tree);save(O/'genuine-git-state.json',git_state(S))
 result.update(status='PASS_INITIAL_GENUINE_D762_301_WORKER_AND_COMPLETE_HIA_TESTS_DOMAIN',source_files=len(materialized),source_bytes=sum(x['bytes']for x in materialized.values()),complete_worker_types_files=len(worker),complete_hia_tests_files=len(tests),missing_blobs_recovered=len(network),old_donor_and_git_unchanged=True,original_bare_metadata_unchanged=True,full_index_entries=len(tree),full_index_matches_genuine_tree=True,original_recursive_getters_pending=True,commands=commands)
except BaseException as e:
 result.update(failure=repr(e),traceback=traceback.format_exc(),commands=commands)
 save(O/'result.json',result);raise
else:
 p=save(O/'result.json',result);print(json.dumps({'status':result['status'],'result':str(O/'result.json'),'identity':p,'source':str(S),'source_files':result['source_files'],'source_bytes':result['source_bytes']},sort_keys=True))
