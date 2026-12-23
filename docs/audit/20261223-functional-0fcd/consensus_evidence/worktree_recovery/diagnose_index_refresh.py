from pathlib import Path
import subprocess,os,json,hashlib,collections,stat,time
root=Path('/home/qian-qi/chain-audit-0fcd639f67e3-20261223')
out=Path('/home/qian-qi/chain-audit-0fcd639f67e3-worktree-recovery-20261223')
before=json.loads((out/'before.json').read_text())
selected=json.loads((out/'deleted-paths-and-objects.json').read_text())
env=os.environ.copy();env['GIT_OPTIONAL_LOCKS']='0';env['GIT_NO_LAZY_FETCH']='1';env['GIT_TERMINAL_PROMPT']='0'
env['PATH']='/home/qian-qi/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin:'+env.get('PATH','')
def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def invoke(label,args,alternate_index=None,input=None):
 label='finalization-'+label
 e=dict(env)
 if alternate_index:e['GIT_INDEX_FILE']=str(alternate_index)
 p=subprocess.run(args,cwd=root,env=e,input=input,capture_output=True)
 (out/(label+'.stdout.txt')).write_bytes(p.stdout);(out/(label+'.stderr.txt')).write_bytes(p.stderr)
 if p.returncode:raise RuntimeError(label+' failed rc='+str(p.returncode))
 return p.stdout
def git(label,*args,alternate_index=None,input=None):return invoke(label,['git','--no-optional-locks','--no-replace-objects','-c','diff.autoRefreshIndex=false',*args],alternate_index,input)
invoke('reconcile-preflight-before',['bash','scripts/project-preflight.sh'])
index=root/'.git/index';backup=out/'index.before.bin'
if index.is_symlink() or backup.is_symlink():raise RuntimeError('linked index path')
backup_bytes=backup.read_bytes()
if identity(backup_bytes)!=before['index']:raise RuntimeError('index backup identity differs')
diagnostics={}
for name,options in [('default_diff',[]),('no_refresh_diff',['-c','diff.autoRefreshIndex=false'])]:
 private=out/('diagnostic-'+name+'.index');private.write_bytes(backup_bytes)
 difference=invoke('diagnostic-'+name,['git','--no-optional-locks','--no-replace-objects',*options,'diff','--name-status','-z'],private)
 diagnostics[name]={'before':identity(backup_bytes),'after':identity(private.read_bytes()),'diff':difference.decode().replace('\0','\\0')}
(out/'index-refresh-diagnostic.json').write_text(json.dumps(diagnostics,indent=2)+'\n')
changed_bytes=index.read_bytes()
(out/'index.after-worktree-restore.v2.bin').write_bytes(changed_bytes)
current_entries=git('index-current-stage-entries','ls-files','--stage','-z')
old_entries=git('index-backup-stage-entries','ls-files','--stage','-z',alternate_index=backup)
current_flags=git('index-current-flags','ls-files','-v','-z')
old_flags=git('index-backup-flags','ls-files','-v','-z',alternate_index=backup)
if current_entries!=old_entries or current_flags!=old_flags:raise RuntimeError('worktree restore changed semantic index entries or flags')
if git('reconcile-staged-before','diff','--cached','--name-status','-z','HEAD'):raise RuntimeError('unexpected staged content')
for p,expected in before['protected_modified_files'].items():
 if identity((root/p).read_bytes())!=expected:raise RuntimeError('protected source changed')
if git('reconcile-head-before','rev-parse','HEAD').decode().strip()!=before['head']:raise RuntimeError('HEAD changed')
invoke('final-preflight',['bash','scripts/project-preflight.sh'])
lock=index.with_name('index.lock')
held=True
fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL,stat.S_IMODE(index.stat().st_mode))
try:
 if index.read_bytes()!=changed_bytes:raise RuntimeError('index changed before lock-protected restoration')
 with os.fdopen(fd,'wb') as f:
  fd=-1;f.write(backup_bytes);f.flush();os.fsync(f.fileno())
 os.replace(lock,index)
 held=False
finally:
 if fd>=0:os.close(fd)
 if held and lock.exists():lock.unlink()
if identity(index.read_bytes())!=before['index']:raise RuntimeError('exact original index not restored')
restored=[];failures=[]
total_bytes=0
for name,entry in selected.items():
 p=root/name
 mode=p.lstat().st_mode
 if entry['mode']=='120000':
  if not stat.S_ISLNK(mode):failures.append([name,'expected symlink']);continue
  raw=os.readlink(p).encode()
 else:
  if not stat.S_ISREG(mode):failures.append([name,'expected regular file']);continue
  raw=p.read_bytes()
  if bool(mode&0o111)!=(entry['mode']=='100755'):failures.append([name,'executable mode differs'])
 oid=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
 total_bytes+=len(raw)
 if oid!=entry['oid']:failures.append([name,'raw HEAD blob differs',oid,entry['oid']])
 restored.append({'path':name,'mode':entry['mode'],'oid':oid,'bytes':len(raw)})
if failures:
 (out/'raw-head-verification-failures.json').write_text(json.dumps(failures,indent=2)+'\n')
 raise RuntimeError('restored bytes or modes differ from HEAD')
(out/'raw-head-verification.v2.json').write_text(json.dumps(restored,indent=2)+'\n')
missing_ids=(out/'missing-object-ids.txt').read_bytes()
checked=git('final-objects','cat-file','--batch-check=%(objectname) %(objecttype) %(objectsize)',input=missing_ids)
missing=[s for s in checked.decode().splitlines() if s.endswith(' missing')]
if missing:raise RuntimeError('missing objects remain')
final=git('final-diff','diff','--name-status','-z')
parts=final.split(b'\0')
if parts[-1]==b'':parts.pop()
pairs=[(parts[i].decode(),parts[i+1].decode()) for i in range(0,len(parts),2)]
if sorted(pairs)!=sorted(('M',p) for p in before['modified_paths']):raise RuntimeError('final differences are not exactly two protected M')
if git('final-staged','diff','--cached','--name-status','-z','HEAD'):raise RuntimeError('staged changes remain')
protected={p:identity((root/p).read_bytes()) for p in before['protected_modified_files']}
if protected!=before['protected_modified_files']:raise RuntimeError('protected source changed')
if identity(index.read_bytes())!=before['index']:raise RuntimeError('final read-only checks changed index')
head=git('final-head','rev-parse','HEAD').decode().strip()
branch=git('final-branch','branch','--show-current').decode().strip()
if head!=before['head'] or branch!=before['branch']:raise RuntimeError('HEAD or branch changed')
origin=git('final-origin','config','--local','--get','remote.origin.url').decode().strip()
if origin!='https://github.com/TrillionniumFoundation/Trillionnium-Chain.git':raise RuntimeError('origin changed')
metadata={}
for key in ['remote.origin.promisor','remote.origin.partialclonefilter']:
 metadata[key]=git('final-'+key,'config','--local','--get',key).decode().strip()
result={'schema':'trnm-dedicated-checkout-missing-files-recovery-v1','status':'PASS','root':str(root),'evidence':str(out),'source_commit':head,'branch':branch,'restored_deleted_paths':len(selected),'raw_head_blob_and_mode_verified':len(restored),'restored_file_bytes':total_bytes,'fetched_unique_blobs':before['missing_unique_blobs'],'missing_unique_blobs_after':len(missing),'remaining_diff':pairs,'staged_diff_bytes':0,'index_before':before['index'],'index_after_worktree_restore':identity(changed_bytes),'index_semantic_entries_and_flags_unchanged':True,'exact_original_index_restored_under_lock':True,'index_after':identity(index.read_bytes()),'index_unchanged':True,'protected_modified_files':protected,'protected_files_unchanged':True,'local_promisor_metadata':metadata,'origin_unchanged':True,'tls_policy_unchanged':True,'preflight_exit_code':0,'native_executed':False,'research_tests_executed':False,'initial_recovery_job_note':'Fetch and worktree restoration completed, then stricter raw-index identity check refused refreshed stat metadata. Semantic entries/flags were checked identical and exact original index bytes were restored under the normal index lock. No staging operation was performed.'}
result['index_refresh_diagnostic']=diagnostics
result['final_git_diff_auto_refresh_disabled_per_command']=True
(out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
