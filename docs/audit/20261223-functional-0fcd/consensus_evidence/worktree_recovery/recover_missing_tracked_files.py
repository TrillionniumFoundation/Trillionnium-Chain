from pathlib import Path
import subprocess,os,json,hashlib,time,shutil
root=Path('/home/qian-qi/chain-audit-0fcd639f67e3-20261223')
out=Path('/home/qian-qi/chain-audit-0fcd639f67e3-worktree-recovery-20261223')
before=json.loads((out/'before.json').read_text())
env=os.environ.copy();env['GIT_OPTIONAL_LOCKS']='0';env['GIT_NO_LAZY_FETCH']='1';env['GIT_TERMINAL_PROMPT']='0'
env['PATH']='/home/qian-qi/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin:'+env.get('PATH','')
def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
commands=[]
def command(label,argv,stdin=None,timeout=120):
 start=time.monotonic()
 p=subprocess.run(argv,cwd=root,env=env,input=stdin,capture_output=True,timeout=timeout)
 (out/(label+'.stdout.txt')).write_bytes(p.stdout);(out/(label+'.stderr.txt')).write_bytes(p.stderr)
 row={'label':label,'argv':argv,'returncode':p.returncode,'seconds':time.monotonic()-start,'stdout':identity(p.stdout),'stderr':identity(p.stderr)}
 commands.append(row);(out/'recovery-commands.json').write_text(json.dumps(commands,indent=2)+'\n')
 return p
def git(label,*args,stdin=None,timeout=120):
 p=command(label,['git','--no-replace-objects',*args],stdin,timeout)
 if p.returncode:raise RuntimeError(label+' failed rc='+str(p.returncode))
 return p.stdout
index=root/'.git/index'
if identity(index.read_bytes())!=before['index']:raise RuntimeError('index changed before recovery')
if git('head-before-recovery','rev-parse','HEAD').decode().strip()!=before['head']:raise RuntimeError('HEAD changed before recovery')
for name,expected in before['protected_modified_files'].items():
 if identity((root/name).read_bytes())!=expected:raise RuntimeError('protected source changed before recovery')
url=git('origin-url-check','config','--local','--get','remote.origin.url').decode().strip()
if url!='https://github.com/TrillionniumFoundation/Trillionnium-Chain.git':raise RuntimeError('canonical origin differs')
login=command('github-current-account',['gh','api','user','--jq','.login'],timeout=60)
if login.returncode or login.stdout.strip()!=b'ProfHepta':raise RuntimeError('authorized account is not current')
git('canonical-network-read','ls-remote','--heads','origin','feature/chain-hia-native',timeout=90)
if shutil.disk_usage(root).free < 20*1024**3:raise RuntimeError('insufficient recovery headroom')
metadata=[('remote.origin.promisor','true'),('remote.origin.partialclonefilter','blob:none')]
(out/'promisor-metadata-plan.json').write_text(json.dumps({'before':before['configuration'],'planned_local_only':dict(metadata),'origin_unchanged':True,'tls_policy_unchanged':True},indent=2)+'\n')
for key,value in metadata:git('set-local-'+key,'config','--local',key,value)
fetch=command('fetch-exact-missing-objects',['git','--no-replace-objects','-c','fetch.negotiationAlgorithm=noop','fetch','--no-tags','--no-write-fetch-head','--recurse-submodules=no','--filter=blob:none','origin','--stdin'],stdin=(out/'missing-object-ids.txt').read_bytes(),timeout=900)
if fetch.returncode:raise RuntimeError('canonical exact object fetch failed rc='+str(fetch.returncode))
missing_ids=(out/'missing-object-ids.txt').read_bytes()
objects=git('objects-after-fetch','cat-file','--batch-check=%(objectname) %(objecttype) %(objectsize)',stdin=missing_ids)
missing=[line for line in objects.decode().splitlines() if line.endswith(' missing')]
if missing:raise RuntimeError('requested blobs still missing: '+str(len(missing)))
if identity(index.read_bytes())!=before['index']:raise RuntimeError('object fetch changed index')
if git('diff-before-restore','diff','--name-status','-z')!=(out/'diff.before.z').read_bytes():raise RuntimeError('worktree changed during fetch')
for name,expected in before['protected_modified_files'].items():
 if identity((root/name).read_bytes())!=expected:raise RuntimeError('protected source changed during fetch')
restore=command('restore-exact-deleted-head-files',['git','--no-replace-objects','--literal-pathspecs','restore','--source=HEAD','--worktree','--pathspec-from-file='+str(out/'deleted-paths.before.z'),'--pathspec-file-nul'],timeout=900)
if restore.returncode:raise RuntimeError('exact worktree restore failed rc='+str(restore.returncode))
final=git('diff-after-restore','diff','--name-status','-z')
records=final.split(b'\0')
if records[-1]==b'':records.pop()
pairs=[(records[i].decode(),records[i+1].decode()) for i in range(0,len(records),2)]
if sorted(pairs)!=sorted(('M',p) for p in before['modified_paths']):raise RuntimeError('remaining worktree differences are not the protected two M')
staged=git('staged-after-restore','diff','--cached','--name-status','-z','HEAD')
if staged:raise RuntimeError('index acquired staged changes')
protected={p:identity((root/p).read_bytes()) for p in before['protected_modified_files']}
if protected!=before['protected_modified_files']:raise RuntimeError('protected sources changed')
if identity(index.read_bytes())!=before['index']:raise RuntimeError('worktree recovery changed exact index bytes')
head=git('head-after-restore','rev-parse','HEAD').decode().strip()
if head!=before['head']:raise RuntimeError('HEAD changed')
preflight=command('preflight-after-restore',['bash','scripts/project-preflight.sh'])
if preflight.returncode:raise RuntimeError('final preflight refused')
result={'schema':'trnm-dedicated-checkout-missing-files-recovery-v1','status':'PASS','root':str(root),'evidence':str(out),'source_commit':head,'restored_deleted_paths':before['deleted_count'],'fetched_unique_blobs':before['missing_unique_blobs'],'remaining_diff':pairs,'staged_diff_bytes':len(staged),'index_before':before['index'],'index_after':identity(index.read_bytes()),'index_unchanged':identity(index.read_bytes())==before['index'],'protected_modified_files':protected,'protected_files_unchanged':protected==before['protected_modified_files'],'local_promisor_metadata':dict(metadata),'origin_unchanged':git('origin-after-recovery','config','--local','--get','remote.origin.url').decode().strip()==url,'tls_policy_unchanged':True,'preflight_exit_code':preflight.returncode,'native_executed':False,'research_tests_executed':False,'commands':commands}
(out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='commands'},indent=2))
