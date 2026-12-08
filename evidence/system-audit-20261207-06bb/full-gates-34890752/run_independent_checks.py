"""Task-local recorder of independent original commands; no lane replacement."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,time
SOURCE=Path('/home/qq/chain-system-gates-06bb')
RUNS=Path('/home/qq/chain-system-gates-06bb-run')
SHA='34890752f3a6ca87af7b3f571e6143dec72ff093'
GROUPS=json.loads("{\"source-guards\":[[\"cargo\",\"metadata\",\"--locked\",\"--manifest-path\",\"trillionnium/Cargo.toml\",\"--all-features\",\"--format-version\",\"1\"],[\"scripts/ci/test_ci_source_integrity.py\"],[\"scripts/ci/test_pq_provider_ci.py\"],[\"scripts/ci/test_from_zero_host_ci.py\"],[\"scripts/ci/check_repository.py\"],[\"scripts/refresh_distributed_source_inventory.py\",\"--check\"]],\"current-corpus\":[[\"scripts/ci/run_pq_corpus_current_controls_v2.py\",\"--output\",\"@OUTPUT@/receipts/named-controls-local.json\"],[\"scripts/ci/pq_corpus_current_v2.py\",\"--root\",\"/home/qq/chain-system-gates-06bb\"]],\"current-references\":[[\"scripts/ci/test_pq_lifetime_current_v2.py\"],[\"scripts/ci/pq_lifetime_current_v2.py\"],[\"scripts/ci/test_pq_root_dependency_register.py\"],[\"scripts/ci/pq_root_dependency_register.py\"],[\"formal/pon-nakamoto-v1/test_joint_consensus_boundaries.py\"],[\"formal/pon-nakamoto-v1/test_joint_consensus_qualification.py\"],[\"formal/pon-nakamoto-v1/joint_consensus_qualification.py\",\"--check\"],[\"scripts/ci/test_w1_qrom_current_implementation_audit.py\"],[\"scripts/w1_qrom_current_implementation_audit.py\"],[\"scripts/ci/test_w1_upstream_security.py\"],[\"scripts/ci/w1_upstream_security.py\"],[\"scripts/ci/test_pq_proof_profile_binding.py\"],[\"scripts/ci/pq_proof_profile_binding.py\"],[\"scripts/ci/test_w1_qrom_current_ci.py\"],[\"scripts/ci/test_w1_stark_field_certificates.py\"],[\"scripts/w1_stark_field_certificates.py\"],[\"scripts/ci/test_w1_stark_route_audit.py\"],[\"scripts/w1_stark_route_audit.py\"],[\"scripts/ci/test_w1_lifetime_current_observation.py\"],[\"scripts/w1_lifetime_current_observation.py\"],[\"scripts/ci/test_w1_qrom_closure_current_controls.py\"],[\"scripts/ci/test_pq_lifetime_composition.py\"],[\"scripts/ci/pq_lifetime_composition.py\"],[\"scripts/ci/test_pq_content_chain_review.py\"],[\"scripts/ci/pq_content_chain_review.py\"],[\"scripts/ci/test_pq_chain_claim_guard.py\"],[\"scripts/ci/pq_chain_claim_guard.py\"]]}")
group=sys.argv[1]
assert group in GROUPS and 'GITHUB_ACTIONS' not in os.environ
prior=json.loads((RUNS/SHA/'repository-truth-attempt-01/report.json').read_text())
assert prior['expected_commit']==SHA and prior['source_before_after_identical'] is True
out=RUNS/SHA/(group+'-independent-attempt-01')
out.mkdir(parents=True,exist_ok=False)
for name in ('logs','cargo-home','target','tmp','receipts'):(out/name).mkdir()
env=dict(os.environ);env.update(prior['environment'])
env.update(CARGO_HOME=str(out/'cargo-home'),CARGO_TARGET_DIR=str(out/'target'),TMPDIR=str(out/'tmp'),RUNNER_TEMP=str(out/'tmp'),TRNM_CI_RECEIPT_DIR=str(out/'receipts'))
python=str(RUNS/'prerequisites-attempt-01/pon-state-env/bin/python')
commands=[([python]+row if row[0]!='cargo' else row) for row in GROUPS[group]]
commands=[[a.replace('@OUTPUT@',str(out)) for a in row] for row in commands]
steps=[]
report={'schema':'audit-independent-original-checks-v1','commit':SHA,'group':group,'scope':'independent original commands; not a replacement for the original failed lane','production_activation':False,'github_actions_reported':False,'steps':steps,'started_unix_ns':time.time_ns(),'runner_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
def run(name,argv):
 step={'name':name,'argv':argv,'started_unix_ns':time.time_ns()}
 print(json.dumps({'event':'start',**step}),flush=True)
 with (out/'logs'/(name+'.stdout')).open('xb') as stdout,(out/'logs'/(name+'.stderr')).open('xb') as stderr:
  process=subprocess.run(argv,cwd=SOURCE,env=env,stdout=stdout,stderr=stderr)
 step.update(exit_code=process.returncode,finished_unix_ns=time.time_ns())
 for stream in ('stdout','stderr'):
  p=out/'logs'/(name+'.'+stream);step[stream]={'path':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
 steps.append(step)
 with (out/'completed-commands.jsonl').open('a') as f:f.write(json.dumps(step,sort_keys=True)+'\n')
 print(json.dumps({'event':'finish',**step}),flush=True)
 return process.returncode
verify=[python,'-B','scripts/ci/verify_ci_source.py','--kind','head','--expected-head',SHA]
try:
 if run('source-before',verify+['--output',str(out/'source-before.json')])!=0:raise RuntimeError('source-before refused; no independent check executed')
 for i,argv in enumerate(commands):run(f'{i:02d}-'+('cargo-metadata' if argv[0]=='cargo' else Path(argv[1]).stem),argv)
finally:
 try:
  run('source-after',verify+['--output',str(out/'source-after.json')])
  report['source_before_after_identical']=(out/'source-before.json').read_bytes()==(out/'source-after.json').read_bytes()
 except Exception as error:
  report['source_after_error']=repr(error);report['source_before_after_identical']=False
 report['finished_unix_ns']=time.time_ns()
 report['result']='PASS' if report['source_before_after_identical'] and len(steps)==len(commands)+2 and all(x['exit_code']==0 for x in steps) else 'FAIL'
 (out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
 print(json.dumps({'event':'report','path':str(out/'report.json'),'result':report['result']}),flush=True)
raise SystemExit(0 if report['result']=='PASS' else 1)
