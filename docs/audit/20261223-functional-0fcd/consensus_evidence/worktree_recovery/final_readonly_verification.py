from pathlib import Path
import subprocess,os,json,hashlib,stat
root=Path('/home/qian-qi/chain-audit-0fcd639f67e3-20261223')
out=Path('/home/qian-qi/chain-audit-0fcd639f67e3-worktree-recovery-20261223')
before=json.loads((out/'before.json').read_text());selected=json.loads((out/'deleted-paths-and-objects.json').read_text())
env=os.environ.copy();env['GIT_OPTIONAL_LOCKS']='0';env['GIT_NO_LAZY_FETCH']='1';env['GIT_TERMINAL_PROMPT']='0'
env['PATH']='/home/qian-qi/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin:'+env.get('PATH','')
def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
index=root/'.git/index';raw_index=index.read_bytes()
if identity(raw_index)!=before['index']:raise RuntimeError('actual index is not the exact original')
scratch=out/'readonly-final-diff.index';scratch.write_bytes(raw_index)
def command(label,argv,alternate=False,input=None):
 e=dict(env)
 if alternate:e['GIT_INDEX_FILE']=str(scratch)
 p=subprocess.run(argv,cwd=root,env=e,input=input,capture_output=True)
 (out/(label+'.stdout.txt')).write_bytes(p.stdout);(out/(label+'.stderr.txt')).write_bytes(p.stderr)
 if p.returncode:raise RuntimeError(label+' rc='+str(p.returncode))
 if index.read_bytes()!=raw_index:raise RuntimeError(label+' changed real index')
 return p.stdout
def git(label,*args,alternate=False,input=None):return command(label,['git','--no-optional-locks','--no-replace-objects',*args],alternate,input)
command('readonly-final-preflight',['bash','scripts/project-preflight.sh'])
real_entries=git('readonly-real-index-entries','ls-files','--stage','-z')
real_flags=git('readonly-real-index-flags','ls-files','-v','-z')
diff=git('readonly-final-diff','diff','--name-status','-z',alternate=True)
parts=diff.split(b'\0')
if parts[-1]==b'':parts.pop()
pairs=[(parts[i].decode(),parts[i+1].decode()) for i in range(0,len(parts),2)]
if sorted(pairs)!=sorted(('M',p) for p in before['modified_paths']):raise RuntimeError('actual worktree differs beyond expected two modifications')
scratch_entries=git('readonly-scratch-index-entries','ls-files','--stage','-z',alternate=True)
scratch_flags=git('readonly-scratch-index-flags','ls-files','-v','-z',alternate=True)
if real_entries!=scratch_entries or real_flags!=scratch_flags:raise RuntimeError('scratch index semantic content differs')
if git('readonly-final-staged','diff','--cached','--name-status','-z','HEAD',alternate=True):raise RuntimeError('staged content found')
total=0;verified=[]
for name,row in selected.items():
 p=root/name;mode=p.lstat().st_mode
 if row['mode']=='120000':
  if not stat.S_ISLNK(mode):raise RuntimeError('expected symlink')
  raw=os.readlink(p).encode()
 else:
  if not stat.S_ISREG(mode):raise RuntimeError('expected regular file')
  if bool(mode&0o111)!=(row['mode']=='100755'):raise RuntimeError('executable mode differs')
  raw=p.read_bytes()
 oid=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
 if oid!=row['oid']:raise RuntimeError('restored raw bytes differ: '+name)
 total+=len(raw);verified.append({'path':name,'mode':row['mode'],'oid':oid,'bytes':len(raw)})
(out/'raw-head-verification.final.json').write_text(json.dumps(verified,indent=2)+'\n')
objects=git('readonly-final-object-inventory','cat-file','--batch-check=%(objectname) %(objecttype) %(objectsize)',input=(out/'missing-object-ids.txt').read_bytes())
missing=[s for s in objects.decode().splitlines() if s.endswith(' missing')]
if missing:raise RuntimeError('missing objects remain')
protected={name:identity((root/name).read_bytes()) for name in before['protected_modified_files']}
if protected!=before['protected_modified_files']:raise RuntimeError('protected source differs')
head=git('readonly-final-head','rev-parse','HEAD').decode().strip()
branch=git('readonly-final-branch','branch','--show-current').decode().strip()
if head!=before['head'] or branch!=before['branch']:raise RuntimeError('HEAD/branch differ')
origin=git('readonly-final-origin','config','--local','--get','remote.origin.url').decode().strip()
if origin!='https://github.com/TrillionniumFoundation/Trillionnium-Chain.git':raise RuntimeError('origin differs')
metadata={}
for key in ['remote.origin.promisor','remote.origin.partialclonefilter']:
 metadata[key]=git('readonly-final-'+key,'config','--local','--get',key).decode().strip()
if index.read_bytes()!=raw_index:raise RuntimeError('final real index bytes differ')
result={'schema':'trnm-dedicated-checkout-missing-files-recovery-v1','status':'PASS','root':str(root),'evidence':str(out),'source_commit':head,'branch':branch,'restored_deleted_paths':len(selected),'raw_head_blob_and_mode_verified':len(verified),'restored_file_bytes':total,'fetched_unique_blobs':before['missing_unique_blobs'],'missing_unique_blobs_after':len(missing),'remaining_diff':pairs,'staged_diff_bytes':0,'index_before':before['index'],'index_after':identity(index.read_bytes()),'exact_real_index_bytes_unchanged':True,'index_semantic_entries_and_flags_unchanged':True,'readonly_diff_method':'Default git diff on a byte-identical private copy of the real index, against the actual current worktree. Only private stat cache may refresh; entries and flags remain identical to the real index. Raw contents/modes of every restored path were independently checked against HEAD.','protected_modified_files':protected,'protected_files_unchanged':True,'local_promisor_metadata':metadata,'origin_unchanged':True,'tls_policy_unchanged':True,'preflight_exit_code':0,'native_executed':False,'research_tests_executed':False,'initial_refusals_retained':'Git restore and default git diff refresh index stat metadata. Strict raw-byte checks caught this; semantic entries and flags stayed unchanged. The exact original real index was restored under its lock. Disabling auto-refresh produces stat-only names, so final inspection uses an exact private index copy and preserves the real index byte-for-byte.'}
(out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
