from pathlib import Path
import os,sys,json,unittest,traceback
expected=json.loads(sys.stdin.read())['head']
root=Path('/tmp/chain-hia-5708534238ec-validation');sys.path.insert(0,str(root))
from hia.platform.worker_subreaper_current_v2 import source_contract as source,publish
from hia.platform.worker_subreaper_consumer_v1 import libc_profile,provenance
from hia.tools import qualify,worker_suite,worker_runtime_profile
from hia.tools import worker_subreaper_current_route_v2 as routing
out=Path('/home/qian-qi/chain-hia-5708534238ec-runtime-v1/worker-final-h577-v1/isolated-worker-eight');out.mkdir()
report={'schema':'trnm.worker-subreaper-actual-isolated-worker-suite.v2','status':'FAIL',
 'evidence_identity':{'execution_head':expected,'evidence_commit_is_separate':True,'historical_executions_relabelled':False,'later_evidence_readback_is_not_a_test_rerun':True},
 'requested_head':expected,'whole_worker_native':False,'whole_chain_native':False}
try:
 committed=publish.verify_existing(root,expected)
 assert committed['head']==expected and committed['committed_source_verified']
 before=source.capture(root);assert len(before)==102
 assert before['hia/tools/worker_suite.py']['sha256']=='14362d3c7d663b0f4ff406f6a361ab5b73558e1d86da5bae29bfc43382fd81bb'
 outputs_before={name:provenance.pin(root/name) for name in publish.OUTPUTS}
 complete=qualify.sources()
 assert 'config/pon/pq-cross-branch-corpus-v1.json' in complete
 (out/'complete-source-before.json').write_bytes(worker_suite.encoded(complete))
 suite=unittest.TestLoader().loadTestsFromName(worker_runtime_profile.MODULE)
 identities=[case.id() for case in worker_suite.flatten(suite)]
 assert identities==sorted(routing.CURRENT) and len(identities)==8
 env=dict(os.environ)
 env[worker_runtime_profile.PACKAGE_ENV]='/tmp/chain-hia-runtime-ci-5708-final/hia-observations/worker-runtime-package/libc6_2.43-2ubuntu2.9_amd64.deb'
 parent_mount=os.stat('/proc/self/ns/mnt').st_ino
 result,builds,calls,linked,observed=worker_suite.run_parallel_suite(suite,complete,expected,out/'workers',environ=env)
 assert result.testsRun==8 and result.wasSuccessful() and not result.skipped and not result.errors and not result.failures
 assert observed['all_process_receipts_validated'] is True and len(observed['modules'])==1
 module=observed['modules'][0]
 assert module['validated'] is True and module['tests_run']==8 and module['returncode']==0
 receipt=json.loads((out/'workers'/module['receipt']).read_text())
 request=json.loads((out/'workers'/module['request']).read_text())
 assert request['runtime_profile']['profile']==worker_runtime_profile.PROFILE
 actual=receipt['runtime_profile']['before']
 assert receipt['runtime_profile']['after']==actual
 assert receipt['pid']==module['pid']==actual['pid']
 assert actual['pgrp']==actual['ppid'] and actual['pid']!=actual['ppid']
 assert actual['mount_namespace']!=parent_mount
 assert receipt['result']['started']==identities and receipt['result']['finished']==identities
 assert actual['libc']['libc_sha256']==libc_profile.EXPECTED['libc_sha256']
 assert actual['libc']['loader_identity']['sha256']==libc_profile.LOADER['sha256']
 source.unchanged(root,before);source.unchanged(root,outputs_before)
 complete_after=qualify.sources()
 (out/'complete-source-after.json').write_bytes(worker_suite.encoded(complete_after))
 assert complete_after==complete and source.git(root,'rev-parse','HEAD').decode().strip()==expected
 report.update(status='PASS',head=expected,source_before=before,source_after=source.capture(root),
  outputs_before=outputs_before,outputs_after={name:provenance.pin(root/name) for name in publish.OUTPUTS},
  temporary_directory=os.environ['TMPDIR'],complete_source_count=len(complete),complete_source_sha256=qualify.digest(worker_suite.encoded(complete)),
  global_qualification_source_interval_unchanged=True,tests_run=8,selected=identities,actual_worker_pid=actual['pid'],
  actual_worker_parent_pid=actual['ppid'],actual_worker_process_group=actual['pgrp'],
  parent_mount_namespace=parent_mount,actual_worker_mount_namespace=actual['mount_namespace'],
  runtime_profile=receipt['runtime_profile'],processes=observed,
  old_receipt_validator_used=True,source_interval_unchanged=True,committed_source_verified=True)
except BaseException as error:
 report.update(error=repr(error),traceback=traceback.format_exc())
finally:
 (out/'report.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
 print(json.dumps({key:report[key] for key in ('status','head','tests_run','complete_source_count','actual_worker_pid','actual_worker_parent_pid','parent_mount_namespace','actual_worker_mount_namespace','error') if key in report}),flush=True)
 if report['status']!='PASS':print(report.get('traceback',''),flush=True)
raise SystemExit(0 if report['status']=='PASS' else 1)
