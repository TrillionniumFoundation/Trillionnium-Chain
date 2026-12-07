import pathlib,json,hashlib,subprocess,os,time,sys,shutil,re,stat,tarfile,io
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'live';out=stage/'verification-attempt-01'
head='1a51f678f476e42da9dfd2628f9bb45bef0d79a5';base='b008799dfd1ee37239439498274dd18f229856e3';tree='85d7c36eb21a69b5a88733b89eaccdd346336eca';published_base='ed6f5b661a7c73d884a7f88b83ae39a02d1438c2'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==head
assert subprocess.check_output(['git','diff','--cached','--name-only'],cwd=repo,text=True)==''
payload={'harnesses':{},'observations':{}}
for arg in sys.argv[1:]:
 for e in json.loads(arg):
  if e['section']=='readme':payload['readme']=e['value']
  else:payload[e['section']][e['key']]=e['value']
def sha(raw):return hashlib.sha256(raw).hexdigest()
def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def pretty(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n')
identity=json.loads((stage/'source-fix-02/COMMIT_IDENTITY.json').read_text());manifest=identity['files']
for f in manifest:assert sha((repo/f['path']).read_bytes())==f['sha256']
receipts=json.loads((out/'receipts.json').read_text())
for r in receipts:
 raw=(out/(r['name']+'.log')).read_bytes();assert r['exit_code']==0 and len(raw)==r['log_bytes'] and sha(raw)==r['log_sha256']
graph=json.loads((out/'exact-cargo-graph-comparison.json').read_text());assert graph['resolved_nodes']==135 and graph['workspace_packages']==26
native={name:json.loads((stage/'native-attempt-03'/(name+'.receipt.json')).read_text()) for name in ['native-tests','strict-clippy','binary-build']}
for name,r in native.items():assert r['exit_code']==0 and sha((stage/'native-attempt-03'/(name+'.log')).read_bytes())==r['log_sha256']
summary=json.loads((stage/'owned-attempt-02/SUMMARY.json').read_text());assert summary['commands']==24 and summary['actual_owned_native_invocations']==5
elf=json.loads((stage/'deployment-attempt-01/ELF_IDENTITY.json').read_text());assert sha(pathlib.Path(elf['path']).read_bytes())==elf['sha256']
prefix='evidence/native-hepta-live-owned-target-20261207-5ff3';dest=repo/prefix
assert not (dest/'README.md').exists()
runtime_manifest=json.loads((dest/'RUNTIME_MANIFEST.json').read_text());runtime=runtime_manifest['files'];archive=dest/'runtime-evidence.tar.gz'
assert archive.stat().st_size==runtime_manifest['archive_bytes'] and sha(archive.read_bytes())==runtime_manifest['archive_sha256']
metadata_path=out/'cargo-metadata.raw.json';raw=metadata_path.read_bytes()
excluded=[{'path':str(metadata_path),'relative_path':'verification-attempt-01/cargo-metadata.raw.json','bytes':len(raw),'sha256':sha(raw),'reason':'complete resolve/workspace graph exactly represented by retained parent'}]
bundle=dest/'original-local-source-history.bundle';assert not bundle.exists()
command=['git','bundle','create',str(bundle),published_base+'..HEAD']
p=subprocess.run(command,cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(stage/'archive-bundle-resume.log').write_bytes(p.stdout);assert p.returncode==0,p.stdout.decode()
pretty(dest/'ARCHIVE_BUNDLE_REF_RECONCILIATION.json',{'original_command':['git','bundle','create',str(bundle),published_base+'..'+head],'original_result':'fatal: Refusing to create empty bundle.','original_capture':'transport-observations/archive-bundle-ref-failure-terminal.json','corrected_command':command,'source_head_rechecked_before_bundle':head,'source_or_test_rerun':False,'bundle_bytes':bundle.stat().st_size,'bundle_sha256':sha(bundle.read_bytes())})
pretty(dest/'HOST_RETAINED_BYTES.json',{'files':excluded,'built_elf':json.loads((stage/'ELF_IDENTITY.json').read_text()),'deployed_elf':elf,'original_source_bundle':{'path':str(stage/'SOURCE_BUNDLE.json'),'bytes':(stage/'SOURCE_BUNDLE.json').stat().st_size,'sha256':sha((stage/'SOURCE_BUNDLE.json').read_bytes()),'reason':'Exact original/follow-up source trees preserved in original Git history bundle; current source in repository.'}})
(dest/'harnesses').mkdir();(dest/'transport-observations').mkdir()
for name,value in payload['harnesses'].items():(dest/'harnesses'/name).write_text(value)
for name,value in payload['observations'].items():pretty(dest/'transport-observations'/name,value)
(dest/'README.md').write_text(payload['readme'])
result={'schema':'trnm-hepta-head-live-owned-target-observation-v1','status':'ACTUAL_LOCAL_NATIVE_ONCE_JOIN_VERIFIED_UNSETTLED','source_commit':head,'source_tree':tree,'source_comparison_base':base,'source_initial_candidate':'d06d1b78ae421735e90eb6cac7c7b8eb54da6c0e','source_driver_fix':'c22d4142c181714a7ffacced2f5a2889e6c667f1','source_variant_fix':head,'native_tests':{'owned_target_example_passed':40,'process_example_passed':28,'original_target_example_passed':40,'new_private_wire_owner_regressions':5,'retained_cases_overlap_across_examples':True,'retained_original_child_controls_per_target_example':5,'target_example_suites':2,'strict_clippy_passed':True,'standalone_elf_build_passed':True},'native_receipts':native,'external_owned_experiment':summary,'other_checks':receipts,'cargo_graph':graph,'source_check_scope':{'embedded_inventory_refreshed':True,'existing_frozen_declared_roster_paths':2650,'frozen_roster_widened':False,'new_head_file_bodies_directly_pinned_by_frozen_roster':False,'bridge_directly_pinned_by_frozen_roster':False,'source_revision_bound':False,'status':'HOLD','new_source_binding':'explicit file manifest, complete source Git tree and actual native runs'},'claim':{'actual_current_running_native_elf_approved_locally':True,'actual_unreaped_python_child_image_checked_before_request':True,'fixed_embedded_adapter_and_original_collector_called':True,'actual_fixed_native_sealed_fd_execution':True,'actual_live_return_connected_to_target_complete':True,'no_parent_q24_recalculation':True,'historical_bytes_do_not_reconstruct_fresh_result':True,'running_unknown_not_redispatched':True,'target_retained_node_m12_rollback_control':True,'m12_cost_completion_delivery_payment_untouched':True,'whole_host_rollback_protection':False,'independent_administrator_domain':False,'semantic_sybil_global_contribution_dedup':False,'evaluation_purpose_source_authorization':False,'independent_panel_label_owner':False,'future_utility':False,'full_physical_cost':False,'nanosecond_contract_cap':False,'aggregate_task_tree_cap':False,'final_use':False,'adoption':False,'pouw_settlement':False,'production_activation':False},'failed_observations':['pre-freeze native path inventory refusal','d06d development-driver compile errors','c22d large-enum strict Clippy refusal','original Cargo hardlinked ELF refused before worker launch','whole target directory snapshot assertion affected by read-created SQLite sidecars; original snapshot not persisted; no byte-equality claim recreated','initial Git bundle literal-SHA range refused; named HEAD retry preserved exact source without rerun'],'no_native_rerun_for_rollback_harness_reconciliation':True,'runtime_archive':{'bytes':archive.stat().st_size,'sha256':sha(archive.read_bytes()),'member_files':len(runtime)},'original_local_source_history':{'bytes':bundle.stat().st_size,'sha256':sha(bundle.read_bytes()),'prerequisite':published_base},'publication':'LOCAL_IMMUTABLE_GIT_ONLY_AT_ARCHIVE_TIME'}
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
