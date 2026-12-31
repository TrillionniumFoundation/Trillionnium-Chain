from pathlib import Path
import hashlib,json,sys,traceback
expected=json.loads(sys.stdin.read())['head']
root=Path('/tmp/chain-hia-5708534238ec-validation');sys.path.insert(0,str(root))
from hia.platform.worker_subreaper_current_v2 import source_contract as source,publish
from hia.platform.worker_subreaper_consumer_v1 import provenance
out=Path('/tmp/chain-subreaper-committed-readback-5708534238ec-01');out.mkdir()
report={'schema':'trnm.worker-subreaper-final-committed-source-readback.v2','status':'FAIL',
 'evidence_identity':{'execution_head':expected,'evidence_commit_is_separate':True,'historical_executions_relabelled':False,'later_evidence_readback_is_not_a_test_rerun':True},
 'requested_head':expected,'whole_worker_native':False,'whole_chain_native':False}
stable=lambda values:{name:{key:pin[key] for key in ('bytes','mode','sha256')} for name,pin in values.items()}
pin_file=lambda p:{'path':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
try:
 native_path=Path('/tmp/chain-subreaper-current-v2-publication-5708534238ec-05/report.json')
 installed_path=native_path.with_name('publication-installed-readback.json')
 native=json.loads(native_path.read_text());installed=json.loads(installed_path.read_text())
 assert native['status']=='PASS' and native['source_before']==native['source_after']
 qualified_head=installed['head']
 assert qualified_head=='357ab8ad36cc02eefd38143b27a4af49d367ce35'
 before=source.capture(root)
 outputs_before={name:provenance.pin(root/name) for name in publish.OUTPUTS}
 assert len(before)==102 and stable(before)==stable(native['source_before'])
 assert stable(outputs_before)==stable(native['outputs'])
 for name,value in native['outputs'].items():
  assert (root/name).read_bytes()==Path(value['path']).read_bytes(),name
 ordinary={}
 for selection,total in (('default',447),('selected',449)):
  path=Path('/tmp/chain-worker-subreaper-ordinary-'+selection+'-5708534238ec-05/report.json')
  value=json.loads(path.read_text())
  assert value['status']=='PASS' and value['source_before']==value['source_after']
  assert stable({name:value['source_before'][name] for name in before})==stable(before)
  ordinary[selection]={'source_byte_mode_match':True,'previously_executed_tests':total,'report':pin_file(path)}
 committed=publish.verify_existing(root,expected)
 assert committed['committed_source_verified'] is True and committed['head']==expected
 assert stable(committed['source_physical'])==stable(before)
 assert stable(committed['outputs'])==stable(outputs_before)
 source.unchanged(root,before);source.unchanged(root,outputs_before)
 (out/'verify-existing.json').write_text(json.dumps(committed,sort_keys=True,indent=2)+'\n')
 report.update(status='PASS',head=expected,historical_qualification_head=qualified_head,
  historical_qualification_head_preserved=True,source_count=102,native_output_count=2,
  qualified_source_byte_mode_match=True,freshly_emitted_outputs_equal_committed=True,
  source_before=before,source_after=source.capture(root),outputs_before=outputs_before,
  outputs_after={name:provenance.pin(root/name) for name in publish.OUTPUTS},
  source_interval_unchanged=True,committed_source_verified=True,
  native_report=pin_file(native_path),native_installed_readback=pin_file(installed_path),
  ordinary_reports=ordinary,tests_relabelled_as_new_head=False)
except BaseException as error:
 report.update(error=repr(error),traceback=traceback.format_exc())
finally:
 (out/'report.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
 print(json.dumps({key:report[key] for key in ('status','head','historical_qualification_head','source_count','native_output_count','committed_source_verified','error') if key in report}),flush=True)
 if report['status']!='PASS':print(report.get('traceback',''),flush=True)
raise SystemExit(0 if report['status']=='PASS' else 1)
