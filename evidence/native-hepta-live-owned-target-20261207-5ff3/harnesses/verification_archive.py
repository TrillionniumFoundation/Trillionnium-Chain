import pathlib,json,hashlib,subprocess,os,time,sys,shutil,re,stat,tarfile,io
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'live';out=stage/'verification-attempt-01'
head='1a51f678f476e42da9dfd2628f9bb45bef0d79a5';base='b008799dfd1ee37239439498274dd18f229856e3';tree='85d7c36eb21a69b5a88733b89eaccdd346336eca';published_base='ed6f5b661a7c73d884a7f88b83ae39a02d1438c2'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==head
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
assert not out.exists();out.mkdir()
payload={'harnesses':{},'observations':{}}
for arg in sys.argv[1:]:
 for e in json.loads(arg):
  if e['section']=='readme':payload['readme']=e['value']
  else:payload[e['section']][e['key']]=e['value']
env=os.environ.copy();env.update({'RUSTUP_HOME':'/home/qq/.rustup','CARGO_HOME':str(root/'cargo'),'CARGO_TARGET_DIR':str(root/'target'),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_TEST_DEBUG':'0','CARGO_PROFILE_DEV_DEBUG':'0','PYTHONDONTWRITEBYTECODE':'1','CARGO_TERM_COLOR':'never'});env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];os.nice(10)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def pretty(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n')
identity=json.loads((stage/'source-fix-02/COMMIT_IDENTITY.json').read_text());assert identity['source_head']==head
manifest=identity['files']
for f in manifest:
 raw=(repo/f['path']).read_bytes();assert sha(raw)==f['sha256'] and blob(raw)==f['git_blob']
rust=[f['path'] for f in manifest if f['path'].endswith('.rs')]
checks=[('preflight',['bash','scripts/project-preflight.sh']),('source-inventory',['python3','scripts/refresh_distributed_source_inventory.py','--check']),('source-correspondence',['python3','scripts/ci/pq_corpus_current_v2.py']),('negative-source-controls',['python3','scripts/ci/test_pq_corpus_current_v2.py']),('format',['rustfmt','--edition','2021','--check','--config','skip_children=true',*rust]),('source-diff-check',['git','diff','--check',base,head])]
receipts=[]
for name,cmd in checks:
 start=time.monotonic();p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300);(out/(name+'.log')).write_bytes(p.stdout)
 rec={'name':name,'command':cmd,'exit_code':p.returncode,'elapsed_seconds':time.monotonic()-start,'log_bytes':len(p.stdout),'log_sha256':sha(p.stdout),'source_head':head};receipts.append(rec);pretty(out/'receipts.json',receipts);print(json.dumps(rec),flush=True)
 assert p.returncode==0,p.stdout.decode('utf-8','replace')
guard=json.loads((out/'source-correspondence.log').read_text());assert guard['status']=='HOLD' and guard['source_revision_bound'] is False and guard['current_declared_path_count']==2650
cmd=['cargo','metadata','--locked','--format-version','1','--filter-platform','x86_64-unknown-linux-gnu','--manifest-path','trillionnium/Cargo.toml']
p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300);(out/'cargo-metadata.raw.json').write_bytes(p.stdout);(out/'cargo-metadata.stderr').write_bytes(p.stderr);assert p.returncode==0
metadata=json.loads(p.stdout);graph_path='evidence/native-hepta-panel-grading-20261207-5ff3/graph-platform-attempt-01/exact-resolved-graph.json';graph_raw=(repo/graph_path).read_bytes();original=json.loads(graph_raw);assert metadata['resolve']==original['resolve'] and metadata['workspace_members']==original['workspace_members']
unchanged=[]
for path in ['trillionnium/Cargo.toml','trillionnium/Cargo.lock','trillionnium/crates/trnm-pon-node/Cargo.toml','rust-toolchain.toml','scripts/dev_owned_evaluation.py','scripts/w1_owned_process_collector_v1.py','scripts/dev_owned_wait4_timeval.py','scripts/dev_hepta_head_owned.py','trillionnium/crates/trnm-pon-node/src/process_cpu_ceiling.rs','trillionnium/crates/trnm-pon-node/examples/support/hepta_cell_head_v1.rs','trillionnium/crates/trnm-pon-node/examples/support/hepta_head_target_tests.rs','trillionnium/crates/trnm-pon-node/examples/support/hepta_head_grading_tests.rs']:
 raw=(repo/path).read_bytes();assert raw==subprocess.check_output(['git','show',base+':'+path],cwd=repo)
 unchanged.append({'path':path,'bytes':len(raw),'sha256':sha(raw),'git_blob':blob(raw),'unchanged_from_metadata_parent':True})
old_entry=subprocess.check_output(['git','show',base+':trillionnium/crates/trnm-pon-node/examples/hepta_head_process.rs'],cwd=repo).decode();new_entry=(repo/'trillionnium/crates/trnm-pon-node/examples/support/hepta_head_process_entry.rs').read_text();marker='#[cfg(all(test, target_os = "linux"))]';assert old_entry[old_entry.index(marker):]==new_entry[new_entry.index(marker):]
graph={'source_head':head,'command':cmd,'exit_code':0,'metadata_bytes':len(p.stdout),'metadata_sha256':sha(p.stdout),'resolved_nodes':len(metadata['resolve']['nodes']),'workspace_packages':len(metadata['workspace_members']),'complete_resolve_exactly_equal_to_parent':True,'workspace_members_exactly_equal_to_parent':True,'parent_complete_graph':graph_path,'parent_graph_sha256':sha(graph_raw),'unchanged_sources':unchanged,'original_process_entry_test_block_exact_bytes_preserved':True}
assert graph['resolved_nodes']==135 and graph['workspace_packages']==26;pretty(out/'exact-cargo-graph-comparison.json',graph)
native={}
for name in ['native-tests','strict-clippy','binary-build']:
 rec=json.loads((stage/'native-attempt-03'/(name+'.receipt.json')).read_text());raw=(stage/'native-attempt-03'/(name+'.log')).read_bytes()
 assert rec['exit_code']==0 and not rec['timed_out'] and sha(raw)==rec['log_sha256'] and len(raw)==rec['log_bytes'] and rec['source_head']==head;native[name]=rec
log=(stage/'native-attempt-03/native-tests.log').read_text();assert log.count('40 passed; 0 failed; 1 ignored;')==2 and '28 passed; 0 failed;' in log
for phase in ['intent','node_begin','running','computed','complete']:assert log.count('controlled child phase='+phase+' exit=77')==2
for attempt,name,rc in [('native-attempt-01','native-tests',101),('native-attempt-02','native-tests',0),('native-attempt-02','strict-clippy',101)]:
 rec=json.loads((stage/attempt/(name+'.receipt.json')).read_text());raw=(stage/attempt/(name+'.log')).read_bytes();assert rec['exit_code']==rc and sha(raw)==rec['log_sha256'] and len(raw)==rec['log_bytes']
summary=json.loads((stage/'owned-attempt-02/SUMMARY.json').read_text());actual=json.loads((stage/'owned-attempt-02/receipts.json').read_text());assert summary['all_expected_outcomes_observed'] and summary['commands']==len(actual)==24 and summary['actual_owned_native_invocations']==5
assert len(json.loads((stage/'owned-attempt-02/receipts-before-resume.json').read_text()))==15
for rec in actual:
 assert not rec['timed_out'] and rec['exit_code']==rec['expected_exit'] and rec['source_head']==head
 for suffix in ['stdout','stderr']:
  raw=(stage/'owned-attempt-02'/(rec['name']+'.'+suffix)).read_bytes();assert sha(raw)==rec[suffix+'_sha256'] and len(raw)==rec[suffix+'_bytes']
elf=json.loads((stage/'deployment-attempt-01/ELF_IDENTITY.json').read_text());assert sha(pathlib.Path(elf['path']).read_bytes())==elf['sha256'] and pathlib.Path(elf['path']).stat().st_nlink==1 and elf['same_exact_elf_bytes']
prefix='evidence/native-hepta-live-owned-target-20261207-5ff3';dest=repo/prefix;assert sorted(p.name for p in dest.iterdir())==['CANDIDATE.json']
excluded=[]
for dirname in ['native-attempt-01','native-attempt-02','native-attempt-03','source-fix-01','source-fix-02','verification-attempt-01']:
 for path in sorted((stage/dirname).rglob('*')):
  if not path.is_file():continue
  assert not path.is_symlink() and stat.S_ISREG(path.lstat().st_mode)
  raw=path.read_bytes();rel=path.relative_to(stage)
  if rel.as_posix()=='verification-attempt-01/cargo-metadata.raw.json':
   excluded.append({'path':str(path),'relative_path':str(rel),'bytes':len(raw),'sha256':sha(raw),'reason':'complete resolve/workspace graph exactly represented by retained parent'});continue
  assert not raw.startswith(b'\x7fELF')
  target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
for dirname in ['owned-attempt-01','owned-attempt-02']:
 for path in sorted((stage/dirname).iterdir()):
  if not path.is_file():continue
  target=dest/dirname/path.name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
for path in sorted(stage.glob('*.log')):
 target=dest/'preparation'/path.name;target.parent.mkdir(exist_ok=True);shutil.copyfile(path,target)
for name in ['COMMIT_IDENTITY.json','SOURCE_MANIFEST.json','MAP_SCOPE.json','ELF_IDENTITY.json']:shutil.copyfile(stage/name,dest/name)
(dest/'deployment-attempt-01').mkdir();shutil.copyfile(stage/'deployment-attempt-01/ELF_IDENTITY.json',dest/'deployment-attempt-01/ELF_IDENTITY.json')
shutil.copyfile(stage/'source-export-1a51/INDEX.json',dest/'IMMUTABLE_SOURCE_EXPORT_INDEX.json')
runtime=[];archive=dest/'runtime-evidence.tar.gz'
with tarfile.open(archive,'w:gz',compresslevel=9) as tar:
 for dirname in ['owned-attempt-01','owned-attempt-02']:
  for path in sorted((stage/dirname).rglob('*')):
   if not path.is_file():continue
   assert not path.is_symlink();raw=path.read_bytes();assert not raw.startswith(b'\x7fELF')
   rel=str(path.relative_to(stage));m=path.stat();info=tarfile.TarInfo(rel);info.size=len(raw);info.mode=stat.S_IMODE(m.st_mode);info.mtime=int(m.st_mtime);info.uid=info.gid=0
   tar.addfile(info,io.BytesIO(raw));runtime.append({'path':rel,'bytes':len(raw),'sha256':sha(raw),'mode':oct(info.mode)})
with tarfile.open(archive,'r:gz') as tar:
 actual_members=tar.getmembers();assert len(actual_members)==len(runtime)
 for info,entry in zip(actual_members,runtime):
  assert info.isfile() and info.name==entry['path'];raw=tar.extractfile(info).read();assert len(raw)==entry['bytes'] and sha(raw)==entry['sha256']
pretty(dest/'RUNTIME_MANIFEST.json',{'files':runtime,'archive_bytes':archive.stat().st_size,'archive_sha256':sha(archive.read_bytes()),'headers':'Archive uid/gid normalized; mode/mtime retained; file contents exact. Historical evidence, not an owner restore capability.'})
bundle=dest/'original-local-source-history.bundle'
p=subprocess.run(['git','bundle','create',str(bundle),published_base+'..'+head],cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);assert p.returncode==0,p.stdout.decode()
pretty(dest/'HOST_RETAINED_BYTES.json',{'files':excluded,'built_elf':json.loads((stage/'ELF_IDENTITY.json').read_text()),'deployed_elf':elf,'original_source_bundle':{'path':str(stage/'SOURCE_BUNDLE.json'),'bytes':(stage/'SOURCE_BUNDLE.json').stat().st_size,'sha256':sha((stage/'SOURCE_BUNDLE.json').read_bytes()),'reason':'Exact original/follow-up source trees preserved in original Git history bundle; current source in repository.'}})
(dest/'harnesses').mkdir();(dest/'transport-observations').mkdir()
for name,value in payload['harnesses'].items():(dest/'harnesses'/name).write_text(value)
for name,value in payload['observations'].items():pretty(dest/'transport-observations'/name,value)
(dest/'README.md').write_text(payload['readme'])
result={'schema':'trnm-hepta-head-live-owned-target-observation-v1','status':'ACTUAL_LOCAL_NATIVE_ONCE_JOIN_VERIFIED_UNSETTLED','source_commit':head,'source_tree':tree,'source_comparison_base':base,'source_initial_candidate':'d06d1b78ae421735e90eb6cac7c7b8eb54da6c0e','source_driver_fix':'c22d4142c181714a7ffacced2f5a2889e6c667f1','source_variant_fix':head,'native_tests':{'owned_target_example_passed':40,'process_example_passed':28,'original_target_example_passed':40,'new_private_wire_owner_regressions':5,'retained_cases_overlap_across_examples':True,'retained_original_child_controls_per_target_example':5,'target_example_suites':2,'strict_clippy_passed':True,'standalone_elf_build_passed':True},'native_receipts':native,'external_owned_experiment':summary,'other_checks':receipts,'cargo_graph':graph,'source_check_scope':{'embedded_inventory_refreshed':True,'existing_frozen_declared_roster_paths':2650,'frozen_roster_widened':False,'new_head_file_bodies_directly_pinned_by_frozen_roster':False,'bridge_directly_pinned_by_frozen_roster':False,'source_revision_bound':False,'status':'HOLD','new_source_binding':'explicit file manifest, complete source Git tree and actual native runs'},'claim':{'actual_current_running_native_elf_approved_locally':True,'actual_unreaped_python_child_image_checked_before_request':True,'fixed_embedded_adapter_and_original_collector_called':True,'actual_fixed_native_sealed_fd_execution':True,'actual_live_return_connected_to_target_complete':True,'no_parent_q24_recalculation':True,'historical_bytes_do_not_reconstruct_fresh_result':True,'running_unknown_not_redispatched':True,'target_retained_node_m12_rollback_control':True,'m12_cost_completion_delivery_payment_untouched':True,'whole_host_rollback_protection':False,'independent_administrator_domain':False,'semantic_sybil_global_contribution_dedup':False,'evaluation_purpose_source_authorization':False,'independent_panel_label_owner':False,'future_utility':False,'full_physical_cost':False,'nanosecond_contract_cap':False,'aggregate_task_tree_cap':False,'final_use':False,'adoption':False,'pouw_settlement':False,'production_activation':False},'failed_observations':['pre-freeze native path inventory refusal','d06d development-driver compile errors','c22d large-enum strict Clippy refusal','original Cargo hardlinked ELF refused before worker launch','whole target directory snapshot assertion affected by read-created SQLite sidecars; original snapshot not persisted; no byte-equality claim recreated'],'no_native_rerun_for_rollback_harness_reconciliation':True,'runtime_archive':{'bytes':archive.stat().st_size,'sha256':sha(archive.read_bytes()),'member_files':len(runtime)},'original_local_source_history':{'bytes':bundle.stat().st_size,'sha256':sha(bundle.read_bytes()),'prerequisite':published_base},'publication':'LOCAL_IMMUTABLE_GIT_ONLY_AT_ARCHIVE_TIME'}
pretty(dest/'RESULT.json',result)
links=[]
for doc in [dest/'README.md',repo/'docs/development/HEPTA_HEAD_LIVE_OWNED_TARGET_V1.md']:
 for link in re.findall(r'\]\(([^)]+)\)',doc.read_text()):
  if link.startswith('https://'):
   assert link in ['https://man7.org/linux/man-pages/man5/proc_pid_exe.5.html','https://man7.org/linux/man-pages/man2/poll.2.html','https://docs.python.org/3/using/cmdline.html','https://man7.org/linux/man-pages/man2/getrlimit.2.html'];links.append({'document':str(doc.relative_to(repo)),'target':link,'method':'primary documentation opened during implementation'});continue
  p=doc.parent/link;assert p.is_file(),str(p);links.append({'document':str(doc.relative_to(repo)),'target':link,'sha256':sha(p.read_bytes()),'method':'existing exact local file'})
pretty(dest/'markdown-links.json',{'checks':links})
for f in manifest:assert sha((repo/f['path']).read_bytes())==f['sha256']
files=[]
for p in sorted(dest.rglob('*')):
 if p.is_file():
  raw=p.read_bytes();files.append({'path':str(p.relative_to(repo)),'bytes':len(raw),'sha256':sha(raw),'git_blob':blob(raw)})
pretty(dest/'MANIFEST.json',{'source_commit':head,'files':files,'excludes':['MANIFEST.json']})
paths=[f['path'] for f in files]+[prefix+'/MANIFEST.json']
subprocess.run(['git','add','--sparse','-f','--',*paths],cwd=repo,check=True)
for path in paths:assert subprocess.check_output(['git','show',':'+path],cwd=repo)==(repo/path).read_bytes(),path
staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=repo,text=True).splitlines();assert staged and all(p.startswith(prefix+'/') for p in staged)
msg=stage/'EVIDENCE_COMMIT_MESSAGE.txt';msg.write_text('test(chain): retain actual fixed-process target join and crash evidence\n\nExact1a51 source passed shared40/28/40 tests, strict Clippy, exact graph and\n24 actual CLI commands with five owned native invocations. Preserve original\ncompile, Clippy, hardlink and SQLite harness failures, actual0/1/1 crash paths,\nretained-target rollback, wrong ELF and real numerical refusal controls.\nAll runtime files retained with exact manifests; no Evaluation, utility or payment.\n')
p=subprocess.run(['git','-c','user.name=ChatGPT','-c','user.email=chatgpt@users.noreply.github.com','commit','--file',str(msg)],cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(stage/'evidence-commit.log').write_bytes(p.stdout);assert p.returncode==0,p.stdout.decode()
for path in paths:assert subprocess.check_output(['git','show','HEAD:'+path],cwd=repo)==(repo/path).read_bytes(),path
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
final={'commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'tree':subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=repo,text=True).strip(),'source_commit':head,'source_tree':tree,'branch':'feature/chain-hepta-live-owned-target-20261207-5ff3','evidence_prefix':prefix,'files':len(paths),'source_unchanged':True,'all_manifest_paths_in_commit':True,'remote_published':False}
pretty(stage/'EVIDENCE_COMMIT_IDENTITY.json',final)
complete=stage/'stage6-local-complete.bundle';assert not complete.exists();p=subprocess.run(['git','bundle','create',str(complete),published_base+'..HEAD'],cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);assert p.returncode==0
print(json.dumps({'complete':True,'identity':final,'runtime_archive_bytes':archive.stat().st_size,'runtime_files':len(runtime),'original_source_bundle_bytes':bundle.stat().st_size,'complete_bundle_bytes':complete.stat().st_size,'complete_bundle_sha256':sha(complete.read_bytes())}),flush=True)
