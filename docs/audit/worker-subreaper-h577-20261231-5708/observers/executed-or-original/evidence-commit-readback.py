from pathlib import Path
import hashlib,json,re,stat,subprocess,sys,traceback
request=json.loads(sys.stdin.read())
expected=request['head'];execution=request['source_head']
approved=request['evidence_paths']
assert re.fullmatch(r'[0-9a-f]{40}',expected) and re.fullmatch(r'[0-9a-f]{40}',execution) and expected!=execution
assert isinstance(approved,list) and approved and len(approved)==len(set(approved))
assert all(isinstance(name,str) and not Path(name).is_absolute() and '..' not in Path(name).parts for name in approved)
root=Path('/tmp/chain-hia-5708534238ec-validation');sys.path.insert(0,str(root))
from hia.platform.worker_subreaper_current_v2 import source_contract as source,publish
from hia.platform.worker_subreaper_consumer_v1 import provenance
from hia.tools import qualify,worker_suite
out=Path('/home/qian-qi/chain-hia-5708534238ec-runtime-v1/worker-final-h577-v1/evidence-commit-readback');out.mkdir()
report={'schema':'trnm.worker-subreaper-evidence-commit-readback.v1','status':'FAIL',
 'requested_head':expected,'source_execution_head':execution,'tests_executed_at_evidence_head':0,
 'source_head_executions_relabelled':False,'readback_only':True,
 'whole_worker_native':False,'whole_chain_native':False}
stable=lambda values:{name:{key:pin[key] for key in ('bytes','mode','sha256')} for name,pin in values.items()}
def pin_file(path):
 raw=path.read_bytes()
 return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def physical_sources(digests):
 result={}
 for name,digest in digests.items():
  path=root/name;info=path.lstat()
  assert stat.S_ISREG(info.st_mode),name
  raw=path.read_bytes()
  assert qualify.digest(raw)==digest,name
  result[name]={'bytes':len(raw),'mode':format(stat.S_IMODE(info.st_mode),'04o'),'sha256':digest}
 return result
try:
 assert source.git(root,'rev-parse','HEAD').decode().strip()==expected
 source.git(root,'merge-base','--is-ancestor',execution,expected)
 reference_paths={
  'committed_source':Path('/tmp/chain-subreaper-committed-readback-5708534238ec-01/report.json'),
  'global_controls':Path('/home/qian-qi/chain-hia-5708534238ec-runtime-v1/worker-final-h577-v1/global-controls/report.json'),
  'actual_worker_methods':Path('/home/qian-qi/chain-hia-5708534238ec-runtime-v1/worker-final-h577-v1/isolated-worker-eight/report.json')}
 references={name:json.loads(path.read_text()) for name,path in reference_paths.items()}
 assert all(value['status']=='PASS' and value['head']==execution for value in references.values())
 global_directory=reference_paths['global_controls'].parent
 h_complete_path=global_directory/'complete-source-before.json'
 h_physical_path=global_directory/'complete-source-physical-before.json'
 h_complete=json.loads(h_complete_path.read_text());h_physical=json.loads(h_physical_path.read_text())
 before=source.capture(root);outputs_before={name:provenance.pin(root/name) for name in publish.OUTPUTS}
 complete_before=qualify.sources();physical_before=physical_sources(complete_before)
 assert stable(before)==stable(references['committed_source']['source_before'])
 assert stable(outputs_before)==stable(references['committed_source']['outputs_before'])
 assert complete_before==h_complete and physical_before==h_physical
 inputs=set(before)|set(outputs_before)|set(complete_before)
 delta=source.git(root,'diff-tree','-r','--no-commit-id','--no-renames','--raw','--abbrev=40','-z',execution,expected)
 (out/'source-to-evidence.raw').write_bytes(delta)
 parts=delta.split(b'\0')
 if parts[-1]==b'':parts.pop()
 assert len(parts)%2==0
 changes=[]
 for index in range(0,len(parts),2):
  fields=parts[index].decode('ascii').split()
  assert len(fields)==5 and fields[0].startswith(':')
  name=parts[index+1].decode('utf-8')
  changes.append({'path':name,'old_mode':fields[0][1:],'new_mode':fields[1],
    'old_blob':fields[2],'new_blob':fields[3],'status':fields[4]})
 changed={entry['path'] for entry in changes}
 assert changes and len(changed)==len(changes)
 assert changed<=set(approved),('Unapproved evidence-commit paths',sorted(changed-set(approved)))
 assert changed.isdisjoint(inputs),('Qualification input changed',sorted(changed&inputs))
 committed=publish.verify_existing(root,expected)
 assert committed['head']==expected and committed['committed_source_verified'] is True
 source.unchanged(root,before);source.unchanged(root,outputs_before)
 complete_after=qualify.sources();physical_after=physical_sources(complete_after)
 assert complete_after==complete_before and physical_after==physical_before
 assert source.git(root,'rev-parse','HEAD').decode().strip()==expected
 (out/'verify-existing.json').write_text(json.dumps(committed,sort_keys=True,indent=2)+'\n')
 (out/'evidence-commit-complete-source.json').write_bytes(worker_suite.encoded(complete_after))
 (out/'evidence-commit-complete-source-physical.json').write_bytes(worker_suite.encoded(physical_after))
 report.update(status='PASS',head=expected,source_execution_head=execution,
  committed_source_verified=True,producer_source_count=len(before),native_output_count=len(outputs_before),
  complete_source_count=len(complete_before),finite_union_count=len(inputs),
  source_to_evidence_git_modes_and_blobs_unchanged=True,source_to_evidence_physical_bytes_and_modes_unchanged=True,
  qualification_source_membership_unchanged=True,source_interval_unchanged=True,
  evidence_changes=changes,approved_evidence_paths=approved,
  source_execution_reports={name:pin_file(path) for name,path in reference_paths.items()},
  source_execution_global_map=pin_file(h_complete_path),source_execution_global_physical_map=pin_file(h_physical_path),
  source_executed_control_count=references['global_controls']['tests_run'],
  source_executed_worker_method_count=references['actual_worker_methods']['tests_run'],
  evidence_head_is_only_in_external_receipt=True)
except BaseException as error:
 report.update(error=repr(error),traceback=traceback.format_exc())
finally:
 (out/'report.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
 print(json.dumps({key:report[key] for key in ('status','head','source_execution_head','finite_union_count','tests_executed_at_evidence_head','error') if key in report}),flush=True)
 if report['status']!='PASS':print(report.get('traceback',''),flush=True)
raise SystemExit(0 if report['status']=='PASS' else 1)
