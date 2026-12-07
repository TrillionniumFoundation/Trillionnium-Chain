import pathlib,json,hashlib,subprocess,os,time,sys,shutil,re,stat,datetime
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'metadata';out=stage/'verification-attempt-01'
head='af6e466ca45188d2fb64742227026329a104a412';parent='ed6f5b661a7c73d884a7f88b83ae39a02d1438c2';tree='fa3e3ce804899a8fb4c3e2d0b65037ca09dee7d1'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==head
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
assert not out.exists();out.mkdir()
payload=json.loads(sys.argv[1])
env=os.environ.copy();env.update({'RUSTUP_HOME':'/home/qq/.rustup','CARGO_HOME':str(root/'cargo'),'CARGO_TARGET_DIR':str(root/'target'),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_TEST_DEBUG':'0','CARGO_PROFILE_DEV_DEBUG':'0','PYTHONDONTWRITEBYTECODE':'1','CARGO_TERM_COLOR':'never'});env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];os.nice(10)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def pretty(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n')
manifest=json.loads((stage/'SOURCE_MANIFEST.json').read_text())
for f in manifest:
 raw=(repo/f['path']).read_bytes();assert sha(raw)==f['sha256'] and blob(raw)==f['git_blob']
changed=json.loads((stage/'COMMIT_IDENTITY.json').read_text())['changed_paths']
rust=[p for p in changed if p.endswith('.rs')]
checks=[('preflight',['bash','scripts/project-preflight.sh']),('source-inventory',['python3','scripts/refresh_distributed_source_inventory.py','--check']),('source-correspondence',['python3','scripts/ci/pq_corpus_current_v2.py']),('negative-source-controls',['python3','scripts/ci/test_pq_corpus_current_v2.py']),('format',['rustfmt','--edition','2021','--check','--config','skip_children=true',*rust]),('source-diff-check',['git','diff','--check',parent,head])]
receipts=[]
for name,cmd in checks:
 started=time.monotonic();p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300);(out/(name+'.log')).write_bytes(p.stdout)
 rec=dict(name=name,command=cmd,exit_code=p.returncode,elapsed_seconds=time.monotonic()-started,log_bytes=len(p.stdout),log_sha256=sha(p.stdout),source_head=head);receipts.append(rec);pretty(out/'receipts.json',receipts);print(json.dumps(rec),flush=True)
 assert p.returncode==0,p.stdout.decode('utf-8','replace')
guard=json.loads((out/'source-correspondence.log').read_text());assert guard['status']=='HOLD' and guard['source_revision_bound'] is False and guard['current_declared_path_count']==2650
cmd=['cargo','metadata','--locked','--format-version','1','--filter-platform','x86_64-unknown-linux-gnu','--manifest-path','trillionnium/Cargo.toml']
p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300);(out/'cargo-metadata.raw.json').write_bytes(p.stdout);(out/'cargo-metadata.stderr').write_bytes(p.stderr);assert p.returncode==0
metadata=json.loads(p.stdout);graph_path='evidence/native-hepta-panel-grading-20261207-5ff3/graph-platform-attempt-01/exact-resolved-graph.json';graph_raw=(repo/graph_path).read_bytes();original=json.loads(graph_raw);assert metadata['resolve']==original['resolve'] and metadata['workspace_members']==original['workspace_members']
identities=[]
for path in ['trillionnium/Cargo.toml','trillionnium/Cargo.lock','trillionnium/crates/trnm-pon-node/Cargo.toml','rust-toolchain.toml','scripts/dev_owned_evaluation.py','scripts/w1_owned_process_collector_v1.py','scripts/dev_owned_wait4_timeval.py','scripts/dev_hepta_head_owned.py','trillionnium/crates/trnm-pon-node/src/process_cpu_ceiling.rs','trillionnium/crates/trnm-pon-node/examples/hepta_head_process.rs','trillionnium/crates/trnm-pon-node/examples/support/hepta_head_target.rs','trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs','config/pon/pq-corpus-current-source-v2.json','scripts/ci/pq_corpus_current_v2.py']:
 raw=(repo/path).read_bytes();assert raw==subprocess.check_output(['git','show',parent+':'+path],cwd=repo)
 identities.append({'path':path,'bytes':len(raw),'sha256':sha(raw),'git_blob':blob(raw),'unchanged_from_parent':True})
graph=dict(source_head=head,command=cmd,exit_code=0,metadata_bytes=len(p.stdout),metadata_sha256=sha(p.stdout),resolved_nodes=len(metadata['resolve']['nodes']),workspace_packages=len(metadata['workspace_members']),complete_resolve_exactly_equal_to_parent=True,workspace_members_exactly_equal_to_parent=True,parent_complete_graph=graph_path,parent_graph_sha256=sha(graph_raw),unchanged_sources=identities)
pretty(out/'exact-cargo-graph-comparison.json',graph);assert graph['resolved_nodes']==135 and graph['workspace_packages']==26
native={}
for name in ['native-tests','strict-clippy']:
 rec=json.loads((stage/'native-attempt-02'/(name+'.receipt.json')).read_text());raw=(stage/'native-attempt-02'/(name+'.log')).read_bytes()
 assert rec['exit_code']==0 and not rec['timed_out'] and sha(raw)==rec['log_sha256'] and len(raw)==rec['log_bytes'];native[name]=rec
native_log=(stage/'native-attempt-02/native-tests.log').read_text()
assert '23 passed; 0 failed;' in native_log and '33 passed; 0 failed; 1 ignored;' in native_log
for phase in ['intent','node_begin','running','computed','complete']:assert 'controlled child phase='+phase+' exit=77' in native_log
external=json.loads((stage/'native-attempt-02/external-prediction.receipt.json').read_text())
assert external['exit_code']==0 and external['same_exact_stdout_bytes']
for suffix in ['stdout','stderr']:
 raw=(stage/'native-attempt-02'/('external-prediction.'+suffix)).read_bytes();assert len(raw)==external[suffix+'_bytes'] and sha(raw)==external[suffix+'_sha256']
assert (repo/external['reference_path']).read_bytes()==(stage/'native-attempt-02/external-prediction.stdout').read_bytes()
prefix='evidence/native-hepta-metadata-admission-20261207-5ff3';dest=repo/prefix
assert sorted(p.name for p in dest.iterdir())==['CANDIDATE.json'];excluded=[]
for dirname in ['native-attempt-01','native-attempt-02','verification-attempt-01']:
 for path in sorted((stage/dirname).rglob('*')):
  if not path.is_file():continue
  assert not path.is_symlink() and stat.S_ISREG(path.lstat().st_mode)
  raw=path.read_bytes();rel=path.relative_to(stage)
  if rel.as_posix()=='verification-attempt-01/cargo-metadata.raw.json':
   excluded.append({'path':str(path),'relative_path':str(rel),'bytes':len(raw),'sha256':sha(raw),'reason':'complete resolve/workspace graph exactly represented by retained parent'});continue
  assert not raw.startswith(b'\x7fELF')
  target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
for path in sorted(stage.glob('*.log')):
 target=dest/'preparation'/path.name;target.parent.mkdir(exist_ok=True);shutil.copyfile(path,target)
for name in ['COMMIT_IDENTITY.json','SOURCE_MANIFEST.json']:shutil.copyfile(stage/name,dest/name)
pretty(dest/'HOST_RETAINED_BYTES.json',{'files':excluded,'source_bundle':{'path':str(stage/'SOURCE_BUNDLE.json'),'bytes':(stage/'SOURCE_BUNDLE.json').stat().st_size,'sha256':sha((stage/'SOURCE_BUNDLE.json').read_bytes()),'reason':'each source is already frozen by exact Git tree and explicit manifest'}})
(dest/'harnesses').mkdir();(dest/'transport-observations').mkdir()
for name,value in payload['harnesses'].items():(dest/'harnesses'/name).write_text(value)
for name,value in payload['observations'].items():pretty(dest/'transport-observations'/name,value)
(dest/'README.md').write_text(payload['readme'])
(diff:=dest/'source.diff').write_bytes(subprocess.check_output(['git','diff',parent,head,'--',*changed],cwd=repo))
result={'schema':'trnm-hepta-head-metadata-admission-observation-v1','status':'NATIVE_METADATA_ADMISSION_VERIFIED_UNSETTLED','source_commit':head,'source_tree':tree,'source_parent':parent,'native_tests':{'process_example_passed':23,'target_example_passed':33,'target_child_helper_ignored_in_parent':1,'target_child_helper_actual_processes':5,'new_regressions':3,'shared_retained_tests_overlap':True,'strict_clippy_passed':True},'native_receipts':native,'external_output_equivalence':external,'other_checks':receipts,'cargo_graph':graph,'source_check_scope':{'existing_frozen_declared_roster_paths':2650,'existing_frozen_roster_enumerates_new_native_head_examples':False,'source_revision_bound':False,'status':'HOLD','new_files_bound_by':'explicit source file manifest, complete immutable Git tree and actual scoped native runs'},'claim':{'metadata_only_admission_does_not_evaluate_q24':True,'metadata_does_not_imply_numerical_success':True,'original_external_prediction_exact_bytes_preserved':True,'source_unchanged_after_execution':True,'typed_live_process_owner_join':False,'evaluation_purpose_source_authorization':False,'independent_panel_label_owner':False,'future_arrival_proof':False,'full_task_tree_cost_cap':False,'final_use':False,'adoption':False,'pouw_settlement':False,'production_activation':False},'failed_observations':[{'kind':'harness_staged_path_assertion','attempt':'native-attempt-01','before_source_commit':True,'before_rust_execution':True,'production_change_to_resolve':False},{'kind':'read_only_ssh_fetch_error','same_terminal_recovered':True,'replacement_experiment':False}],'original_grants':'Historical expired/withdrawn native artifact sources were not renewed.','publication':'LOCAL_IMMUTABLE_GIT_ONLY_AT_ARCHIVE_TIME'}
pretty(dest/'RESULT.json',result)
links=[]
for doc in [dest/'README.md',repo/'docs/development/HEPTA_HEAD_METADATA_ADMISSION_V1.md']:
 for link in re.findall(r'\]\(([^)]+)\)',doc.read_text()):
  assert not link.startswith('http'),link
  path=doc.parent/link;assert path.is_file(),str(path);links.append({'document':str(doc.relative_to(repo)),'target':link,'sha256':sha(path.read_bytes())})
pretty(dest/'markdown-links.json',{'checks':links})
for f in manifest:assert sha((repo/f['path']).read_bytes())==f['sha256']
files=[]
for path in sorted(dest.rglob('*')):
 if path.is_file():
  raw=path.read_bytes();files.append({'path':str(path.relative_to(repo)),'bytes':len(raw),'sha256':sha(raw),'git_blob':blob(raw)})
pretty(dest/'MANIFEST.json',{'source_commit':head,'files':files,'excludes':['MANIFEST.json']})
paths=[f['path'] for f in files]+[prefix+'/MANIFEST.json']
subprocess.run(['git','add','--sparse','-f','--',*paths],cwd=repo,check=True)
for path in paths:
 raw=(repo/path).read_bytes();assert subprocess.check_output(['git','show',':'+path],cwd=repo)==raw,path
staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=repo,text=True).splitlines();assert staged and all(p.startswith(prefix+'/') for p in staged)
msg=stage/'EVIDENCE_COMMIT_MESSAGE.txt';msg.write_text('test(chain): retain exact metadata admission and output compatibility runs\n\nFreeze original 23/33 example results, five child exits, strict Clippy,\nexternal byte-identical prediction, exact graph and all failed orchestration\nobservations. Explicitly stage every original log and verify all manifest\nGit blobs. Declared source guard remains HOLD outside these local examples.\nNo current Evaluation owner, live process join, future utility or settlement.\n')
p=subprocess.run(['git','-c','user.name=ChatGPT','-c','user.email=chatgpt@users.noreply.github.com','commit','--file',str(msg)],cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(stage/'evidence-commit.log').write_bytes(p.stdout);assert p.returncode==0,p.stdout.decode()
for path in paths:assert subprocess.check_output(['git','show','HEAD:'+path],cwd=repo)==(repo/path).read_bytes(),path
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
identity={'commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'tree':subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=repo,text=True).strip(),'source_commit':head,'source_parent':parent,'branch':'feature/chain-hepta-metadata-admission-20261207-5ff3','evidence_prefix':prefix,'files':len(paths),'source_unchanged':True,'all_manifest_paths_in_commit':True,'remote_published':False}
pretty(stage/'EVIDENCE_COMMIT_IDENTITY.json',identity)
bundle=stage/'stage6a-local-candidate.bundle';assert not bundle.exists();subprocess.run(['git','bundle','create',str(bundle),parent+'..HEAD'],cwd=repo,check=True)
print(json.dumps({'complete':True,'identity':identity,'bundle_bytes':bundle.stat().st_size,'bundle_sha256':sha(bundle.read_bytes()),'markdown_links':len(links)}),flush=True)
