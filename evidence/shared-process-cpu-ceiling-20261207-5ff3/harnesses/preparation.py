import pathlib,subprocess,json,hashlib,sys,os,re
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';out=root/'stage5'/'primitive';assert not out.exists();out.mkdir()
data=json.loads(sys.argv[1]);parent='e40ea8da9fd1ee83d8c886fdbbd2ad6f4433e16d';branch='feature/chain-process-cpu-ceiling-20261207-5ff3'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==parent
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
env=os.environ.copy();env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];env['RUSTUP_HOME']='/home/qq/.rustup';env['CARGO_HOME']=str(root/'cargo')
def run(name,cmd):
 p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/(name+'.log')).write_bytes(p.stdout)
 print(json.dumps({'name':name,'exit_code':p.returncode,'bytes':len(p.stdout),'sha256':hashlib.sha256(p.stdout).hexdigest()}),flush=True)
 assert p.returncode==0,p.stdout.decode();return p.stdout
run('preflight',['bash','scripts/project-preflight.sh'])
run('branch',['git','switch','-c',branch])
module='trillionnium/crates/trnm-pon-node/src/process_cpu_ceiling.rs'
test='trillionnium/crates/trnm-pon-node/tests/native_process_cpu_ceiling.rs'
doc='docs/development/LOCAL_PROCESS_CPU_CEILING_V1.md'
for p,key in [(module,'module'),(test,'tests'),(doc,'doc')]:
 path=repo/p;assert not path.exists();path.write_text(data[key])
lib='trillionnium/crates/trnm-pon-node/src/lib.rs';p=repo/lib;before=p.read_bytes()
assert hashlib.sha256(before).hexdigest()=='b58502defcf490f6844d1e775de8cd2dc14b6ab2dbbcb0b7c078b55830fa4fdb'
old='pub mod public_submit;\n';assert before.decode().count(old)==1
p.write_text(before.decode().replace(old,'/// Absolute kernel CPU ceiling for an explicitly disposable process only.\npub mod process_cpu_ceiling;\n'+old))
packet='trillionnium/crates/trnm-pon-node/src/packet_observer_cli.rs';p=repo/packet;before=p.read_text()
assert hashlib.sha256(before.encode()).hexdigest()=='bbc2bcde7770c6a02426fb4fe81d08f5a4c6ccc75f84b3cd51a09d41a06de966'
start=before.index('#[cfg(target_os = "linux")]\nfn install_cpu_ceiling(');end=before.index('\nstruct OwnedChild {',start)
replacement='''fn install_cpu_ceiling(seconds: u64) -> Result<()> {
    use trnm_pon_node::process_cpu_ceiling::{
        install_absolute_process_cpu_ceiling, CpuCeilingError,
    };
    install_absolute_process_cpu_ceiling(seconds)
        .map(|_| ())
        .map_err(|error| {
            Error::from(match error {
                CpuCeilingError::Budget => "PACKET_OBSERVATION_CPU_BUDGET",
                CpuCeilingError::Unavailable => "PACKET_OBSERVATION_CPU_UNAVAILABLE",
                CpuCeilingError::Unsupported => "PACKET_OBSERVATION_CPU_UNSUPPORTED",
            })
        })
}
'''
after=before[:start]+replacement+before[end:];p.write_text(after)
assert after[after.index('\nstruct OwnedChild {'):]==before[end:]
paths=[module,test,doc,lib,packet]
run('format',['rustfmt','--edition','2021','--config','skip_children=true',module,test,lib,packet])
inventory='trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs';map_path='config/pon/pq-corpus-current-source-v2.json';reader_path='scripts/ci/pq_corpus_current_v2.py'
old_map=(repo/map_path).read_bytes();old_reader=(repo/reader_path).read_text();m=json.loads(old_map)
frozen=json.loads((repo/'config/pon/pq-cross-branch-corpus-v1.json').read_text())['pinned_blobs']
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
old_blob_map=m['current_git_blob_map_sha256'];run('inventory-refresh',['python3','scripts/refresh_distributed_source_inventory.py'])
updated=[];new_replacements=[]
for path in [lib,packet,inventory]:
 raw=(repo/path).read_bytes()
 if path in m['replacements']:
  m['replacements'][path]['current_git_blob']=blob(raw);m['replacements'][path]['current_sha256']=hashlib.sha256(raw).hexdigest();updated.append(path)
 elif path in frozen:
  m['replacements'][path]={'frozen_git_blob':frozen[path],'current_git_blob':blob(raw),'current_sha256':hashlib.sha256(raw).hexdigest()};new_replacements.append(path);updated.append(path)
 elif path in m['additions']:
  m['additions'][path]={'current_git_blob':blob(raw),'current_sha256':hashlib.sha256(raw).hexdigest()};updated.append(path)
blobs=dict(frozen)
for p,v in m['replacements'].items():blobs[p]=v['current_git_blob']
for p,v in m['additions'].items():blobs[p]=v['current_git_blob']
m['current_git_blob_map_sha256']=hashlib.sha256(json.dumps(blobs,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
new_map=(json.dumps(m,sort_keys=True,indent=2)+'\n').encode();(repo/map_path).write_bytes(new_map)
old_pin=hashlib.sha256(old_map).hexdigest();assert old_reader.count(old_pin)==1 and old_reader.count(old_blob_map)==1
reader=old_reader.replace(old_pin,hashlib.sha256(new_map).hexdigest()).replace(old_blob_map,m['current_git_blob_map_sha256'])
for p in new_replacements:
 start=reader.index('EXPECTED_REPLACEMENT_PATHS = frozenset((');end=reader.index('))',start)
 section=reader[start:end];assert '    "'+p+'",' not in section
 entries=re.findall(r'^    "([^"]+)",$',section,re.M);entries.append(p);entries.sort()
 reader=reader[:start]+'EXPECTED_REPLACEMENT_PATHS = frozenset((\n'+''.join('    "'+x+'",\n' for x in entries)+reader[end:]
(repo/reader_path).write_text(reader)
paths += [inventory,map_path,reader_path]
run('inventory-check',['python3','scripts/refresh_distributed_source_inventory.py','--check'])
run('source-check',['python3','scripts/ci/pq_corpus_current_v2.py'])
run('diff-check',['git','diff','--check'])
files=[]
for path in paths:
 raw=(repo/path).read_bytes();files.append({'path':path,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':blob(raw),'content':raw.decode()})
candidate={'schema':'trnm-shared-process-cpu-candidate-v1','status':'CODE_CANDIDATE_EXECUTION_PENDING','base_commit':parent,'branch':branch,'source_files':[{k:v for k,v in f.items() if k!='content'} for f in files],'mapping_updates':updated,'new_reviewed_replacements':new_replacements,'retained_packet_supervisor_and_tests_byte_identical':True,'scope':'Shared original Linux RLIMIT_CPU primitive only. No dense worker activation, measured costs, task-tree/nanosecond budget, current data permission or settlement.'}
cp='evidence/shared-process-cpu-ceiling-20261207-5ff3/CANDIDATE.json';p=repo/cp;assert not p.exists();p.parent.mkdir(parents=True);p.write_text(json.dumps(candidate,sort_keys=True,indent=2)+'\n')
raw=p.read_bytes();files.append({'path':cp,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':blob(raw),'content':raw.decode()})
bundle=(json.dumps({'files':files,'parent':parent,'branch':branch},ensure_ascii=True,separators=(',',':'))+'\n').encode();(out/'SOURCE_BUNDLE.json').write_bytes(bundle)
(out/'SOURCE_MANIFEST.json').write_text(json.dumps([{k:v for k,v in f.items() if k!='content'} for f in files],sort_keys=True,indent=2)+'\n')
print(json.dumps({'files':candidate['source_files'],'candidate':cp,'source_bundle_bytes':len(bundle),'source_bundle_sha256':hashlib.sha256(bundle).hexdigest(),'new_replacements':new_replacements}),flush=True)
