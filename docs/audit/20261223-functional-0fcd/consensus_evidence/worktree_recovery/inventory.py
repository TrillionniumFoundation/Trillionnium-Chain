from pathlib import Path
import subprocess,os,json,hashlib,collections,urllib.parse
root=Path('/home/qian-qi/chain-audit-0fcd639f67e3-20261223')
out=Path('/home/qian-qi/chain-audit-0fcd639f67e3-worktree-recovery-20261223')
out.mkdir(mode=0o700,exist_ok=False)
env=os.environ.copy()
env['GIT_OPTIONAL_LOCKS']='0'
env['GIT_NO_LAZY_FETCH']='1'
env['PATH']='/home/qian-qi/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin:'+env.get('PATH','')
def run(argv,**kw):return subprocess.run(argv,cwd=root,env=env,capture_output=True,**kw)
def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def git(*args,**kw):
 p=run(['git','--no-replace-objects',*args],**kw)
 if p.returncode:raise RuntimeError('git read failed: '+repr(args)+' rc='+str(p.returncode))
 return p.stdout
index_path=Path(git('rev-parse','--git-path','index').decode().strip())
if not index_path.is_absolute():index_path=root/index_path
index_raw=index_path.read_bytes()
(out/'index.before.bin').write_bytes(index_raw)
before={'head':git('rev-parse','HEAD').decode().strip(),'branch':git('branch','--show-current').decode().strip(),'index':identity(index_raw)}
preflight=run(['bash','scripts/project-preflight.sh'])
(out/'preflight.stdout.txt').write_bytes(preflight.stdout);(out/'preflight.stderr.txt').write_bytes(preflight.stderr)
before['preflight_exit_code']=preflight.returncode
if preflight.returncode:raise RuntimeError('preflight refused')
staged=git('diff','--cached','--name-status','-z','HEAD')
(out/'staged.before.z').write_bytes(staged)
diff=git('diff','--name-status','-z')
(out/'diff.before.z').write_bytes(diff)
parts=diff.split(b'\0')
if parts[-1]==b'':parts.pop()
if len(parts)%2:raise RuntimeError('unreviewed diff record shape')
records=[{'status':parts[i].decode(),'path':parts[i+1].decode()} for i in range(0,len(parts),2)]
counts=dict(collections.Counter(r['status'] for r in records))
deleted=[r['path'] for r in records if r['status']=='D']
modified=[r['path'] for r in records if r['status']=='M']
expected=['trillionnium/crates/trnm-pon-node/src/store.rs','trillionnium/crates/trnm-pon-node/src/native_account_query_tests.rs']
before.update(diff_status_counts=counts,staged_diff_bytes=len(staged),deleted_count=len(deleted),modified_paths=modified,unreviewed_statuses=[s for s in counts if s not in ('D','M')])
if staged or set(modified)!=set(expected) or before['unreviewed_statuses']:raise RuntimeError('unexpected index or modification boundary')
before['protected_modified_files']={p:identity((root/p).read_bytes()) for p in expected}
head_rows=git('ls-tree','-r','-z','HEAD').split(b'\0')
tree={}
for row in head_rows:
 if not row:continue
 attr,path=row.split(b'\t',1);mode,typ,oid=attr.split()
 tree[path.decode()]={'mode':mode.decode(),'type':typ.decode(),'oid':oid.decode()}
index_rows=git('ls-files','--stage','-z').split(b'\0');index={}
for row in index_rows:
 if not row:continue
 attr,path=row.split(b'\t',1);mode,oid,stage=attr.split()
 if stage!=b'0':raise RuntimeError('unmerged index')
 index[path.decode()]={'mode':mode.decode(),'oid':oid.decode()}
selected={}
for p in deleted:
 if p not in tree or tree[p]['type']!='blob':raise RuntimeError('deleted path is not HEAD blob')
 if index.get(p)!={'mode':tree[p]['mode'],'oid':tree[p]['oid']}:raise RuntimeError('index differs from HEAD')
 if (root/p).exists() or (root/p).is_symlink():raise RuntimeError('deleted path now exists')
 selected[p]=tree[p]
oids=sorted({v['oid'] for v in selected.values()})
batch=run(['git','--no-replace-objects','cat-file','--batch-check=%(objectname) %(objecttype) %(objectsize)'],input=('\n'.join(oids)+'\n').encode())
if batch.returncode:raise RuntimeError('object inventory failed')
(out/'object-inventory.before.txt').write_bytes(batch.stdout)
objects={}
for row in batch.stdout.decode().splitlines():
 fields=row.split()
 objects[fields[0]]={'missing':True} if fields[1]=='missing' else {'type':fields[1],'bytes':int(fields[2]),'missing':False}
if set(objects)!=set(oids):raise RuntimeError('object inventory membership differs')
missing=[o for o in oids if objects[o]['missing']]
before.update(unique_deleted_blobs=len(oids),missing_unique_blobs=len(missing),missing_path_count=sum(objects[v['oid']]['missing'] for v in selected.values()),present_deleted_bytes=sum(objects[v['oid']].get('bytes',0) for v in selected.values()))
config={}
for key in ['extensions.partialClone','remote.origin.promisor','remote.origin.partialclonefilter','core.repositoryformatversion']:
 p=run(['git','config','--local','--get',key])
 config[key]={'returncode':p.returncode,'value':p.stdout.decode().strip() or None}
urlp=run(['git','config','--local','--get','remote.origin.url'])
url=urlp.stdout.decode().strip()
if '://' in url:
 u=urllib.parse.urlsplit(url);safe={'scheme':u.scheme,'hostname':u.hostname,'path':u.path,'userinfo_present':u.username is not None or u.password is not None}
else:safe={'canonical_scp_form':url=='git@github.com:TrillionniumFoundation/Trillionnium-Chain.git','url_present':bool(url)}
config['origin_url_shape']=safe
before['configuration']=config
before['shallow']=git('rev-parse','--is-shallow-repository').decode().strip()
before['index_after_readonly']=identity(index_path.read_bytes())
before['index_unchanged']=before['index']==before['index_after_readonly']
(out/'deleted-paths.before.z').write_bytes(b''.join(p.encode()+b'\0' for p in deleted))
(out/'deleted-paths-and-objects.json').write_text(json.dumps(selected,indent=2)+'\n')
(out/'missing-object-ids.txt').write_text('\n'.join(missing)+'\n')
(out/'before.json').write_text(json.dumps(before,indent=2)+'\n')
print(json.dumps({'evidence':str(out),**before},indent=2))
if not before['index_unchanged']:raise RuntimeError('readonly phase changed index')
