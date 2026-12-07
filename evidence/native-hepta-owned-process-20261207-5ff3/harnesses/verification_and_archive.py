import pathlib,json,hashlib,subprocess,os,time,re,sys,shutil,datetime,stat
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage5'/'owned';out=stage/'verification-attempt-01'
assert not out.exists();out.mkdir()
payload=json.loads(sys.argv[1]);head='d08a0621a43e21827c1318187256b970b4975525';parent='9f9d8830824f923767147ba40e6c3add5e0277c1'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==head
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
env=os.environ.copy();env.update({'RUSTUP_HOME':'/home/qq/.rustup','CARGO_HOME':str(root/'cargo'),'CARGO_TARGET_DIR':str(root/'target'),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_TEST_DEBUG':'0','CARGO_PROFILE_DEV_DEBUG':'0','PYTHONDONTWRITEBYTECODE':'1'});env['PATH']='/home/qq/.cargo/bin:'+env['PATH'];os.nice(10)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pretty(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n')
checks=[
 ('archive-preflight',['bash','scripts/project-preflight.sh']),
 ('source-inventory',['python3','scripts/refresh_distributed_source_inventory.py','--check']),
 ('source-correspondence',['python3','scripts/ci/pq_corpus_current_v2.py']),
 ('negative-source-controls',['python3','scripts/ci/test_pq_corpus_current_v2.py']),
 ('format',['rustfmt','--edition','2021','--check','--config','skip_children=true','trillionnium/crates/trnm-pon-node/examples/hepta_head_process.rs']),
 ('diff-check',['git','diff','--check',parent,head])]
receipts=[]
for name,cmd in checks:
 started=time.monotonic();p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300);(out/(name+'.log')).write_bytes(p.stdout)
 rec=dict(name=name,command=cmd,exit_code=p.returncode,elapsed_seconds=time.monotonic()-started,log_bytes=len(p.stdout),log_sha256=sha(p.stdout),source_head=head);receipts.append(rec);pretty(out/'receipts.json',receipts);print(json.dumps(rec),flush=True)
 if p.returncode:print(p.stdout.decode('utf-8','replace'),flush=True)
assert all(r['exit_code']==0 for r in receipts)
correspondence=json.loads((out/'source-correspondence.log').read_text());assert correspondence['status']=='HOLD' and correspondence['source_revision_bound'] is False and correspondence['current_declared_path_count']==2650
cmd=['cargo','metadata','--locked','--format-version','1','--filter-platform','x86_64-unknown-linux-gnu','--manifest-path','trillionnium/Cargo.toml']
p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300);(out/'cargo-metadata.raw.json').write_bytes(p.stdout);(out/'cargo-metadata.stderr').write_bytes(p.stderr);assert p.returncode==0
metadata=json.loads(p.stdout);graph_path='evidence/native-hepta-panel-grading-20261207-5ff3/graph-platform-attempt-01/exact-resolved-graph.json';graph_raw=(repo/graph_path).read_bytes();original=json.loads(graph_raw)
assert metadata['resolve']==original['resolve'] and metadata['workspace_members']==original['workspace_members']
identities=[]
for path in [
 'trillionnium/Cargo.toml','trillionnium/Cargo.lock','trillionnium/crates/trnm-pon-node/Cargo.toml','rust-toolchain.toml',
 'scripts/dev_owned_evaluation.py','scripts/w1_owned_process_collector_v1.py','scripts/dev_owned_wait4_timeval.py',
 'trillionnium/crates/trnm-pon-node/src/process_cpu_ceiling.rs',
 'trillionnium/crates/trnm-pon-node/examples/support/hepta_cell_head_v1.rs',
 'trillionnium/crates/trnm-pon-node/examples/support/hepta_head_grading.rs',
 'trillionnium/crates/trnm-pon-node/examples/support/hepta_head_target.rs']:
 raw=(repo/path).read_bytes();assert raw==subprocess.check_output(['git','show',parent+':'+path],cwd=repo)
 identities.append({'path':path,'bytes':len(raw),'sha256':sha(raw),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),'unchanged_from_parent':True})
graph=dict(source_head=head,command=cmd,exit_code=0,metadata_bytes=len(p.stdout),metadata_sha256=sha(p.stdout),resolved_nodes=len(metadata['resolve']['nodes']),workspace_packages=len(metadata['workspace_members']),complete_resolve_exactly_equal_to_parent=True,workspace_members_exactly_equal_to_parent=True,parent_complete_graph=graph_path,parent_graph_sha256=sha(graph_raw),unchanged_sources=identities)
pretty(out/'exact-cargo-graph-comparison.json',graph)
summary=json.loads((stage/'owned-attempt-01/SUMMARY.json').read_text());assert summary['all_expected_outcomes_observed'] and summary['commands']==13 and summary['actual_owned_invocations']==5
actual_receipts=json.loads((stage/'owned-attempt-01/receipts.json').read_text());assert len(actual_receipts)==13 and all(not r['timed_out'] and r['exit_code']==r['expected_exit'] for r in actual_receipts)
for r in actual_receipts:
 for suffix in ['stdout','stderr']:
  raw=(stage/'owned-attempt-01'/(r['name']+'.'+suffix)).read_bytes();assert sha(raw)==r[suffix+'_sha256'] and len(raw)==r[suffix+'_bytes']
native={}
for name in ['python-admission','native-tests','strict-clippy','binary-build']:
 rec=json.loads((stage/'native-attempt-01'/(name+'.receipt.json')).read_text());assert rec['exit_code']==0 and not rec['timed_out']
 raw=(stage/'native-attempt-01'/(name+'.log')).read_bytes();assert sha(raw)==rec['log_sha256'] and len(raw)==rec['log_bytes'];native[name]=rec
assert 'Ran 7 tests' in (stage/'native-attempt-01/python-admission.log').read_text()
assert '20 passed; 0 failed;' in (stage/'native-attempt-01/native-tests.log').read_text()
elf=json.loads((stage/'ELF_IDENTITY.json').read_text());assert sha(pathlib.Path(elf['path']).read_bytes())==elf['sha256']
prefix='evidence/native-hepta-owned-process-20261207-5ff3';dest=repo/prefix
assert sorted(p.name for p in dest.iterdir())==['CANDIDATE.json']
excluded=[];copied=[]
for dirname in ['native-attempt-01','owned-attempt-01','verification-attempt-01']:
 for path in sorted((stage/dirname).rglob('*')):
  if not path.is_file():continue
  assert not path.is_symlink() and stat.S_ISREG(path.lstat().st_mode)
  rel=path.relative_to(stage);raw=path.read_bytes()
  if rel.as_posix() in ('verification-attempt-01/cargo-metadata.raw.json','owned-attempt-01/controls/noncooperative'):
   excluded.append({'path':str(path),'relative_path':str(rel),'bytes':len(raw),'sha256':sha(raw),'reason':'complete resolve/workspace graph exactly represented by retained parent' if path.name=='cargo-metadata.raw.json' else 'actual ELF retained on execution host; exact source/build/identity retained in evidence'})
   continue
  assert not raw.startswith(b'\x7fELF'),str(path)
  target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target);copied.append(str(rel))
for name in ['COMMIT_IDENTITY.json','ELF_IDENTITY.json','SOURCE_MANIFEST.json']:shutil.copyfile(stage/name,dest/name)
pretty(dest/'HOST_RETAINED_BYTES.json',{'files':excluded,'native_elf':elf})
(dest/'harnesses').mkdir();(dest/'transport-observations').mkdir()
for name,value in payload['harnesses'].items():(dest/'harnesses'/name).write_text(value)
for name,value in payload['transport'].items():pretty(dest/'transport-observations'/name,value)
pretty(dest/'PUBLIC_SOURCES.json',payload['public_sources']);(dest/'README.md').write_text(payload['readme'])
production=subprocess.check_output(['git','diff',parent,head,'--','trillionnium/crates/trnm-pon-node/examples/hepta_head_process.rs','scripts/dev_hepta_head_owned.py'],cwd=repo);(dest/'production.diff').write_bytes(production)
result={
 'schema':'trnm-owned-native-hepta-execution-observation-v1','status':'NATIVE_OWNED_PROCESS_MEASURED_UNSETTLED',
 'source_commit':head,'source_tree':'3e4ef57df476b38d4979a42d80dd81171eb67efa','source_parent':parent,
 'scope':'Actual fixed preexec kernel process-seconds envelope and original owned wait4 observations for historical same-family dense output; no target/Node/M12 connection, current Evaluation permission, utility or payment.',
 'native_tests':{'python_admission_passed':7,'native_example_passed':20,'native_example_failed':0,'native_retained_codec_grading_tests':18,'native_new_argument_path_tests':2,'strict_clippy_passed':True},
 'native_receipts':native,'actual_owned_experiment':summary,'actual_command_receipts':actual_receipts,
 'other_checks':receipts,'cargo_graph':graph,
 'claim':{
  'actual_external_input_files':True,'actual_non_test_native_elf':True,'same_process_preexec_native_pid_observed':True,
  'same_process_cumulative_cpu_clock_order_observed':True,'owner_installs_kernel_cpu_ceiling_before_native_input':True,
  'sealed_elf_fd_exec_used':True,'inherited_limit_not_renewed':True,'actual_noncooperative_controls':2,
  'guard_unit':'absolute kernel per-process RLIMIT_CPU seconds',
  'raw_wait4_meter_scope':'collector and descendants actually reaped; excludes admission/caller/GPU',
  'nanosecond_contract_cap':False,'aggregate_task_tree_cap':False,'all_retry_budget':False,
  'supervisor_preparation_cost_capped':False,'full_physical_cost_completeness':False,'remote_execution_attestation':False,
  'dense_target_connected':False,'evaluation_purpose_authorization':False,'current_hepta_source_permission':False,
  'independent_label_owner':False,'independent_future_utility':False,'final_use':False,'adoption':False,
  'pouw_settlement':False,'production_activation':False,'source_revision_bound':False,'source_correspondence_status':'HOLD'},
 'original_grants':'Historical native artifacts only; expired grants and withdrawn ancestors are not renewed here.',
 'known_limits':['Same-UID/admin and dynamic dependency/stdlib trust retained.','Job-path refusal is not a durable target/full-host rollback defense.','SIGKILL alone has no unique causal attribution.','No fresh PanelPrediction reconstructed from external or historical JSON.'],
 'transport':'Read-only directory listing SSH failure after successful actual execution is preserved; no new execution was needed.',
 'publication':'LOCAL_IMMUTABLE_GIT_ONLY_AT_ARCHIVE_TIME','host_retained_bytes':excluded}
pretty(dest/'RESULT.json',result)
links=[];urls={s['url'] for s in payload['public_sources']}
for doc in [dest/'README.md',repo/'docs/development/HEPTA_HEAD_OWNED_PROCESS_V1.md']:
 for link in re.findall(r'\]\(([^)]+)\)',doc.read_text()):
  if link.startswith('https://'):
   assert link in urls;links.append({'document':str(doc.relative_to(repo)),'target':link,'method':'primary public source opened during review'});continue
  path=doc.parent/link;assert path.is_file(),str(path);links.append({'document':str(doc.relative_to(repo)),'target':link,'sha256':sha(path.read_bytes()),'method':'existing local file'})
pretty(dest/'markdown-links.json',{'checks':links})
files=[]
for path in sorted(dest.rglob('*')):
 if path.is_file():
  raw=path.read_bytes();files.append({'path':str(path.relative_to(repo)),'bytes':len(raw),'sha256':sha(raw),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()})
pretty(dest/'MANIFEST.json',{'source_commit':head,'files':files,'excludes':['MANIFEST.json']})
for f in json.loads((stage/'SOURCE_MANIFEST.json').read_text()):assert sha((repo/f['path']).read_bytes())==f['sha256']
subprocess.run(['git','diff','--check'],cwd=repo,check=True)
subprocess.run(['git','add','--sparse','--',prefix],cwd=repo,check=True)
staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=repo,text=True).splitlines();assert staged and all(p.startswith(prefix+'/') for p in staged)
msg=stage/'EVIDENCE_COMMIT_MESSAGE.txt';msg.write_text('test(chain): retain actual owned native process and CPU controls\n\nExact d08a062 source passed7 Python tests,20 native tests and strict Clippy.\nFive actual owned invocations cover native output, invariant refusal, fixed\npreexec1/2-second busy controls and inherited hard limit. Preserve raw wait4,\nkernel readbacks and history refusals. No target join, utility or settlement.\n')
p=subprocess.run(['git','-c','user.name=ChatGPT','-c','user.email=chatgpt@users.noreply.github.com','commit','--file',str(msg)],cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(stage/'evidence-commit.log').write_bytes(p.stdout);assert p.returncode==0,p.stdout.decode()
final={'commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'tree':subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=repo,text=True).strip(),'source_commit':head,'source_parent':parent,'branch':'feature/chain-hepta-owned-process-20261207-5ff3','evidence_prefix':prefix,'source_unchanged':True,'remote_published':False,'files':len(files)+1,'total_bytes':sum(f['bytes'] for f in files)}
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
pretty(stage/'EVIDENCE_COMMIT_IDENTITY.json',final)
bundle=stage/'stage5b-local-candidate.bundle';assert not bundle.exists()
p=subprocess.run(['git','bundle','create',str(bundle),parent+'..HEAD'],cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);assert p.returncode==0
print(json.dumps({'complete':True,'identity':final,'git_bundle_bytes':bundle.stat().st_size,'git_bundle_sha256':sha(bundle.read_bytes()),'markdown_links':len(links),'graph_nodes':graph['resolved_nodes'],'workspace_packages':graph['workspace_packages']}),flush=True)
