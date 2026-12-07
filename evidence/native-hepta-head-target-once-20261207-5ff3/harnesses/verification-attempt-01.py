import pathlib,json,hashlib,subprocess,os,time,re
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';out=root/'stage4'/'verification-attempt-01';assert not out.exists();out.mkdir()
env=os.environ.copy();env.update({'RUSTUP_HOME':'/home/qq/.rustup','CARGO_HOME':str(root/'cargo'),'CARGO_TARGET_DIR':str(root/'target'),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_TEST_DEBUG':'0'});env['PATH']='/home/qq/.cargo/bin:'+env['PATH']
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip();assert head=='193664cd8c9838efbc7baae804b3eae3c25f073f'
assert subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)==''
commands=[
('source-inventory',['python3','scripts/refresh_distributed_source_inventory.py','--check']),
('source-correspondence',['python3','scripts/ci/pq_corpus_current_v2.py']),
('negative-source-controls',['python3','scripts/ci/test_pq_corpus_current_v2.py']),
('format',['rustfmt','--edition','2021','--check','trillionnium/crates/trnm-pon-node/examples/hepta_head_target.rs','trillionnium/crates/trnm-pon-node/examples/support/hepta_head_target.rs','trillionnium/crates/trnm-pon-node/examples/support/hepta_head_target_tests.rs','trillionnium/crates/trnm-pon-node/examples/support/hepta_head_grading.rs']),
('retained-grader-clippy',['cargo','clippy','--locked','--profile','test','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--example','hepta_head_grade','--','-D','warnings']),
('diff-check',['git','diff','--check','e3dced9803e91d8a3f98c0f573fe3d276d3a864d','HEAD'])]
records=[]
for name,cmd in commands:
 start=time.monotonic();p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
 raw=p.stdout;(out/(name+'.log')).write_bytes(raw)
 record={'name':name,'command':cmd,'exit_code':p.returncode,'elapsed_seconds':time.monotonic()-start,'log_bytes':len(raw),'log_sha256':hashlib.sha256(raw).hexdigest(),'source_head':head};records.append(record);print(json.dumps(record),flush=True)
 if p.returncode:print(raw.decode('utf-8','replace'),flush=True)
(out/'receipts.json').write_text(json.dumps(records,sort_keys=True,indent=2)+'\n');assert all(x['exit_code']==0 for x in records)
cmd=['cargo','metadata','--locked','--format-version','1','--filter-platform','x86_64-unknown-linux-gnu','--manifest-path','trillionnium/Cargo.toml']
start=time.monotonic();p=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300)
(out/'cargo-metadata.raw.json').write_bytes(p.stdout);(out/'cargo-metadata.stderr').write_bytes(p.stderr);assert p.returncode==0
data=json.loads(p.stdout);parent_path=repo/'evidence/native-hepta-panel-grading-20261207-5ff3/graph-platform-attempt-01/exact-resolved-graph.json';parent_raw=parent_path.read_bytes();parent=json.loads(parent_raw)
assert data['resolve']==parent['resolve'];assert data['workspace_members']==parent['workspace_members']
paths=['trillionnium/Cargo.toml','trillionnium/Cargo.lock','trillionnium/crates/trnm-pon-node/Cargo.toml','rust-toolchain.toml','trillionnium/crates/trnm-pon-node/examples/support/hepta_cell_head_v1.rs','trillionnium/crates/trnm-pon-node/examples/support/hepta_cell_head_v1_tests.rs','trillionnium/crates/trnm-pon-node/examples/support/hepta_head_grading_tests.rs']
identities=[]
for path in paths:
 raw=(repo/path).read_bytes();prior=subprocess.check_output(['git','show','e3dced9803e91d8a3f98c0f573fe3d276d3a864d:'+path],cwd=repo);assert raw==prior,path
 identities.append({'path':path,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),'unchanged_from_parent':True})
examples=[{'name':x['name'],'src_path':x['src_path']} for package in data['packages'] if package['name']=='trnm-pon-node' for x in package['targets'] if 'example' in x['kind'] and x['name'].startswith('hepta_')]
graph={'command':cmd,'exit_code':p.returncode,'elapsed_seconds':time.monotonic()-start,'metadata_sha256':hashlib.sha256(p.stdout).hexdigest(),'metadata_bytes':len(p.stdout),'source_head':head,'packages':len(data['packages']),'resolved_nodes':len(data['resolve']['nodes']),'workspace_packages':len(data['workspace_members']),'complete_resolve_exactly_equal_to_parent':True,'workspace_members_exactly_equal_to_parent':True,'parent_complete_graph':'evidence/native-hepta-panel-grading-20261207-5ff3/graph-platform-attempt-01/exact-resolved-graph.json','parent_graph_sha256':hashlib.sha256(parent_raw).hexdigest(),'identities':identities,'native_example_targets':examples}
(out/'exact-cargo-graph-comparison.json').write_text(json.dumps(graph,sort_keys=True,indent=2)+'\n');print(json.dumps(graph),flush=True)
doc='docs/development/HEPTA_HEAD_LOCAL_TARGET_ONCE_V1.md';links=[]
for target in re.findall(r'\]\(([^)]+)\)',(repo/doc).read_text()):
 if target.startswith('https://'):
  assert target=='https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/e3dced9803e91d8a3f98c0f573fe3d276d3a864d'
  links.append({'target':target,'validation':'known published parent commit, retained locally; no API quota probe'});continue
 resolved=(repo/doc).parent/target;assert resolved.is_file();links.append({'target':target,'validation':'existing local file','sha256':hashlib.sha256(resolved.read_bytes()).hexdigest()})
(out/'markdown-links.json').write_text(json.dumps({'source_head':head,'checks':links},sort_keys=True,indent=2)+'\n')
after={'source_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'git_status':subprocess.check_output(['git','status','--porcelain'],cwd=repo,text=True)}
assert after['source_head']==head and after['git_status']==''
(out/'source-after.json').write_text(json.dumps(after,sort_keys=True,indent=2)+'\n');print(json.dumps({'complete':True,'checks':len(records),'markdown_links':len(links),'source_clean':True}),flush=True)
