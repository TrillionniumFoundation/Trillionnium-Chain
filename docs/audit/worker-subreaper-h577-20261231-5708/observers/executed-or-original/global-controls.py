from pathlib import Path
import json,os,re,stat,subprocess,sys,traceback,unittest
expected=json.loads(sys.stdin.read())['head']
root=Path('/tmp/chain-hia-5708534238ec-validation');sys.path.insert(0,str(root))
from hia.platform.worker_subreaper_current_v2 import source_contract as source,publish
from hia.platform.worker_subreaper_consumer_v1 import provenance
from hia.tools import qualify,worker_suite,component_partition as partition,qualify_components_ci as collector
out=Path('/home/qian-qi/chain-hia-5708534238ec-runtime-v1/worker-final-h577-v1/global-controls');out.mkdir()
report={'schema':'trnm.worker-subreaper-current-route-execution.v2','status':'FAIL',
 'evidence_identity':{'execution_head':expected,'evidence_commit_is_separate':True,'historical_executions_relabelled':False,'later_evidence_readback_is_not_a_test_rerun':True},
 'requested_head':expected,'whole_worker_qualified':False,'whole_chain_native':False}
modules=('hia.tests.test_worker_subreaper_current_v2',
 'hia.tests.test_worker_subreaper_consumer_current_v2',
 'hia.tests.test_worker_subreaper_current_route_v2',
 'hia.tests.test_worker_runtime_profile',
 'hia.tests.test_node_history_current_route_lifecycle_v1')
required_observers=(
 'hia/tools/oracle_current_scope_v2.py','hia/tests/oracle_native_current_v2.py',
 'hia/tests/test_node_history_current_route_lifecycle_v1.py',
 'hia/tools/node_history_persistent_current_route_v2.py',
 'hia/tools/node_history_binding_current_route_v3.py',
 'hia/tools/node_history_legacy_kv_current_route_v2.py',
 'hia/tools/node_history_full_owner_current_route_v2.py',
 'hia/tests/test_node_history_full_owner_current_route_v2.py',
 'hia/tests/test_node_history_full_owner_current_scope_v2.py',
 'hia/tests/test_node_history_persistent_full_owner_current_v2.py',
 'hia/tests/node_history_full_owner_current_rust_v2.json',
 'hia/tests/node_history_full_owner_current_reference_v2.py',
 'hia/tools/mempool_typed_phases_current_route_v2.py',
 'config/pon/pq-cross-branch-corpus-v1.json')
def physical_sources(digests):
 result={}
 for name,digest in digests.items():
  path=root/name
  info=path.lstat()
  assert stat.S_ISREG(info.st_mode), ('Non-regular qualification source',name)
  raw=path.read_bytes()
  assert qualify.digest(raw)==digest, ('Source changed during capture',name)
  result[name]={'bytes':len(raw),'mode':format(stat.S_IMODE(info.st_mode),'04o'),'sha256':digest}
 return result
try:
 assert source.git(root,'rev-parse','HEAD').decode().strip()==expected
 pre=subprocess.run(['bash','scripts/project-preflight.sh'],cwd=root,capture_output=True)
 (out/'preflight.stdout.raw').write_bytes(pre.stdout)
 (out/'preflight.stderr.raw').write_bytes(pre.stderr)
 assert pre.returncode==0
 committed=publish.verify_existing(root,expected)
 before=source.capture(root)
 outputs_before={name:provenance.pin(root/name) for name in publish.OUTPUTS}
 complete_before=qualify.sources()
 physical_before=physical_sources(complete_before)
 assert not any(name.startswith('docs/audit/') for name in complete_before)
 assert set(required_observers)<=set(complete_before)
 (out/'complete-source-before.json').write_bytes(worker_suite.encoded(complete_before))
 (out/'complete-source-physical-before.json').write_bytes(worker_suite.encoded(physical_before))
 (out/'source-before.json').write_text(json.dumps(before,sort_keys=True,indent=2)+'\n')
 suite=unittest.TestLoader().loadTestsFromNames(modules)
 cases=list(worker_suite.flatten(suite));identities=[case.id() for case in cases]
 assert cases and len(cases)==len(set(identities))
 per_module={module:sum(case.__class__.__module__==module for case in cases) for module in modules}
 assert all(per_module.values()) and sum(per_module.values())==len(cases)
 catalogue=collector.discover_identifiers(root)
 assert set(identities)<=set(catalogue), 'A selected control is absent from the actual routed catalogue'
 assert len(partition.PLANS)==21, 'The retained 21 partition plans changed'
 plans={plan:partition.descriptor(catalogue,'all',plan) for plan in partition.PLANS}
 (out/'actual-routed-catalogue.json').write_text(json.dumps(catalogue,sort_keys=True,indent=2)+'\n')
 (out/'complete-partition-closure.json').write_text(json.dumps(plans,sort_keys=True,indent=2)+'\n')
 command=[sys.executable,'-B','-m','unittest','-v',*modules]
 environment=dict(os.environ)
 runtime_environment={
  'TMPDIR':os.environ['TMPDIR'],
  'HIA_WORKER_SUBREAPER_LIBC_DEB':'/tmp/chain-hia-runtime-ci-5708-final/hia-observations/worker-runtime-package/libc6_2.43-2ubuntu2.9_amd64.deb',
  'HIA_WORKER_RUNTIME_PROFILE_EVIDENCE':str(out/'runtime-profile-controls')}
 environment.update(runtime_environment)
 with (out/'stdout.raw').open('xb') as stdout,(out/'stderr.raw').open('xb') as stderr:
  result=subprocess.run(command,cwd=root,stdout=stdout,stderr=stderr,env=environment,timeout=300)
 after=source.capture(root);source.unchanged(root,before);source.unchanged(root,outputs_before)
 complete_after=qualify.sources()
 physical_after=physical_sources(complete_after)
 (out/'complete-source-physical-after.json').write_bytes(worker_suite.encoded(physical_after))
 assert physical_after==physical_before, 'Global source bytes or physical modes changed'
 (out/'complete-source-after.json').write_bytes(worker_suite.encoded(complete_after))
 (out/'source-after.json').write_text(json.dumps(after,sort_keys=True,indent=2)+'\n')
 assert complete_after==complete_before,'Global qualification source map changed'
 assert source.git(root,'rev-parse','HEAD').decode().strip()==expected
 raw=(out/'stderr.raw').read_text()
 summaries=re.findall(r'^Ran (\d+) tests? in ([\d.]+)s$',raw,re.MULTILINE)
 assert result.returncode==0 and len(summaries)==1 and int(summaries[0][0])==len(cases) and re.search(r'^OK$',raw,re.MULTILINE)
 report.update(status='PASS',head=expected,command=command,environment_overrides=runtime_environment,returncode=0,tests_run=len(cases),
  control_module_counts=per_module,actual_catalogue_count=len(catalogue),
  actual_partition_plans=list(partition.PLANS),partition_plan_count=len(plans),
  complete_partition_closure_verified=True,
  selected=identities,source_count=len(before),native_output_count=len(outputs_before),
  source_interval_unchanged=True,complete_source_count=len(complete_before),
  complete_source_encoded_sha256=qualify.digest(worker_suite.encoded(complete_before)),
  global_qualification_source_interval_unchanged=True,global_source_physical_modes_unchanged=True,
  evidence_directory_outside_source_map='docs/audit/',committed_source_verified=True,
  observer_source_bindings={name:complete_before[name] for name in required_observers},
  finite_producer_does_not_recursively_bind_callers=True,elapsed_seconds=float(summaries[0][1]))
except BaseException as error:
 report.update(error=repr(error),traceback=traceback.format_exc())
finally:
 (out/'report.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
 print(json.dumps({key:report[key] for key in ('status','head','tests_run','source_count','complete_source_count','elapsed_seconds','error') if key in report}),flush=True)
 if (out/'stderr.raw').exists():print((out/'stderr.raw').read_text()[-30000:],flush=True)
 if report['status']!='PASS':print(report.get('traceback',''),flush=True)
raise SystemExit(0 if report['status']=='PASS' else 1)
