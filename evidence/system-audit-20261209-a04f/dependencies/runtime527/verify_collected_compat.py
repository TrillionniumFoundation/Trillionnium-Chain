"""Verify collected bytes and scientific outcome separately from provider COMPLETE.

Not an independent worker or efficacy verifier. It checks the exact frozen task,
expected dependency hashes and non-skipped normal-test result in retained evidence.
"""
import ast
import base64
import hashlib
import json
from pathlib import Path
import sys

BASE=Path(__file__).resolve().parent

def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical_name(name):return name.lower().replace('_','-').replace('.','-')

def main():
    request=sys.argv[1]
    directory=Path(sys.argv[2])
    receipt=json.loads(Path(sys.argv[3]).read_text())['stdout']['result']
    assert receipt['request_id']==request
    assert receipt['state']=='COLLECTED'
    expected_source=json.loads((BASE/'kaggle-filelock442-02-frozen-source-receipt.json').read_text())
    assert receipt['intent']['source_sha256']==expected_source['source_sha256']
    assert receipt['account']=='qiqian' and receipt['provider']=='kaggle'
    assert receipt['intent']['accelerator']=='cpu' and receipt['intent']['timeout']==600
    assert receipt['execution_configuration']=={'network':'enabled','visibility':'private_notebook'}
    assert not receipt['outputs']['missing_expected_artifacts']
    for entry in receipt['outputs']['files']:
        name=entry['name']
        raw=(directory/name).read_bytes()
        assert len(raw)==entry['bytes'] and sha(raw)==entry['sha256'],name
    bundle=json.loads((directory/'filelock442-evidence.json').read_text())
    summary=json.loads((directory/'filelock442-summary.json').read_text())
    environment=json.loads((directory/'filelock442-environment.json').read_text())
    assert bundle['summary']==summary and bundle['environment']==environment
    assert summary['request_id']==request and environment['request_id']==request
    assert summary['frozen_capsule_sha256']==expected_source['capsule_sha256']
    assert summary['frozen_harness_sha256']==expected_source['harness_sha256']
    extracted={}
    output=directory/'verified-raw'
    for name,entry in bundle['files'].items():
        assert not name.startswith('/') and '..' not in Path(name).parts
        raw=base64.b64decode(entry['base64'],validate=True)
        assert len(raw)==entry['bytes'] and sha(raw)==entry['sha256'],name
        extracted[name]=raw
        path=output/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    result={'schema':'trnm-retained-normal-compatibility-byte-check-v1','request_id':request,
        'collection_hashes_verified':True,'provider_compute_succeeded':receipt['outcome']['compute_succeeded'],
        'provider_terminal_state':receipt['outcome']['provider_terminal_state'],
        'compatibility_passed':False,'classification':summary['status'],
        'qualification':False,'independent_custody_proven':False,
        'actual_test_count':summary['actual_test_count'],'raw_files_verified':len(extracted),
        'task_summary':summary,'environment':environment}
    if summary['status']=='PASS':
        selected=environment['selected']
        assert selected['implementation']=='CPython' and selected['version'][:2]==[3,12]
        assert selected['machine']=='x86_64'
        assert summary['compatibility_passed'] is True and summary['exit_code']==0
        tests=json.loads(extracted['evidence/tests-summary.json'])
        assert (tests['tests_run'],tests['skipped'],tests['failures'],tests['errors'])==(9,0,0,0)
        assert tests['was_successful'] is True and tests['qualification'] is False
        run=json.loads(extracted['evidence/run-summary.json'])
        assert run['status']=='PASS' and run['within_disk_budget'] is True
        assert all(step['exit_code']==0 for step in run['steps'])
        expected=json.loads((BASE/'old-closure-wheel-budget.json').read_text())['platforms']['x86_64']['wheels']
        expected_versions={canonical_name(x['name']):x['version'] for x in expected}
        versions=json.loads(extracted['evidence/exact-versions.stdout'])
        assert versions['expected']==versions['actual']==expected_versions
        assert versions['torch_cuda'] is None and versions['torch_hip'] is None
        install=json.loads(extracted['evidence/install-report.json'])
        observed={canonical_name(x['metadata']['name']):x for x in install['install']}
        assert set(observed)==set(expected_versions)
        for entry in expected:
            item=observed[canonical_name(entry['name'])]
            assert item['metadata']['version']==entry['version']
            assert item['download_info']['archive_info']['hashes']['sha256']==entry['sha256']
        assert json.loads(extracted['evidence/bootstrap-payload.json'])['sha256']=='f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13'
        assert extracted['evidence/pip-bootstrap-version.stdout'].strip()==b'26.3'
        capsule=json.loads((BASE/'old-cpu-source-capsule.json').read_text())
        source=json.loads(extracted['evidence/source-capsule-receipt.json'])
        assert set(source['files'])==set(capsule['files'])
        for name,entry in capsule['files'].items():assert source['files'][name]['sha256']==entry['sha256']
        methods=[]
        for name in ['scripts/test_llm_base_material_torch.py','scripts/test_filelock442_model_compat.py']:
            tree=ast.parse(base64.b64decode(capsule['files'][name]['base64']))
            methods.extend(n.name for c in tree.body if isinstance(c,ast.ClassDef)
                           for n in c.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_'))
        log=extracted['evidence/model-compatibility-tests.stderr'].decode()
        assert len(methods)==9 and all(name in log for name in methods)
        assert 'Ran 9 tests' in log and '\nOK\n' in log
        assert 'No broken requirements found.' in extracted['evidence/pip-check.stdout'].decode()
        result.update(compatibility_passed=True,original_tiny_tests_passed=7,
            additional_normal_controls_passed=2,installed_model_wheels_verified=31,
            tests=tests,private_target_bytes=run['bytes_in_private_target'])
    else:
        result['failure']=json.loads(extracted.get('evidence/failure.json',b'null'))
        result['steps']=json.loads(extracted.get('evidence/steps.json',b'[]'))
    (directory/'verified-result.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ['task_summary','environment','steps']},indent=2))

if __name__=='__main__':main()
