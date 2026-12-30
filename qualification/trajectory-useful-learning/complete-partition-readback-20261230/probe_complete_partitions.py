"""Actual worker/settlement input controls; fixed integer fixtures, not model utility."""
from __future__ import annotations
import argparse,copy,hashlib,json,platform,subprocess,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
FORMAL=ROOT/'formal/pon-nakamoto-v1'
sys.path.insert(0,str(FORMAL))
from contract_wire import H,canonical
from evaluation import CONTROL_ORDER
from evaluation_bundle import artifact_id,evaluate_bundle,freeze_bundle,partition_manifest
from experiments.settle_model import verify_observation
from test_evaluation_bundle import model,rows

def cases():
    out=[dict(name='valid_distinct_sources')]
    for source,target in [('evaluation_a','train'),('calibration','train'),('evaluation_a','evaluation_b'),('evaluation_b','consumer')]:
        for field in ['id','source_content_sha256']:
            for count in [1,24]:
                out.append(dict(name=f'{target}_reuses_{source}_{field}_{count}',source=source,target=target,field=field,count=count))
    return out+[dict(name='missing_training_input',missing='train')]

def observe(case):
    current,candidate=model(0),model(1)
    parts={name:rows(name) for name in ['train','calibration','evaluation_a','evaluation_b','consumer']}
    raw,_=freeze_bundle(source_commit='ab'*20,round_number=1,parent_release='00'*32,current=current,candidate=candidate,
        controls={name:copy.deepcopy(current) for name in CONTROL_ORDER},partitions=parts)
    if case.get('field'):
        for i in range(case['count']):parts[case['target']][i][case['field']]=parts[case['source']][i][case['field']]
    bundle=json.loads(raw);bundle['partitions']={name:partition_manifest(data) for name,data in parts.items()}
    raw=canonical(bundle);identity=H('evaluation-bundle-v3',raw).hex()
    with tempfile.TemporaryDirectory(prefix='chain-complete-partition-') as temporary:
        root=Path(temporary);model_raw=canonical(candidate)
        (root/'evaluation-bundle.json').write_bytes(raw);(root/'model.json').write_bytes(model_raw)
        for name,data in parts.items():(root/(name+'.json')).write_bytes(canonical(data))
        results={}
        for name in ['evaluation_a','evaluation_b']:
            value=evaluate_bundle(raw,identity,parts[name],name,calibration_rows=parts['calibration'])
            record=dict(evaluation_bundle=identity,evaluation_partition=name,model_artifact=artifact_id(candidate),
                predictions=value['predictions'],value_claim=value['value_claim'],
                whole_gain=dict(value['primary'],score=value['primary']['exploratory_score']),
                marginal=[dict(item,score=item['exploratory_score']) for item in value['marginal']],
                strong_reference=value['selected_reference'],strong_reference_artifact=value['reference_artifact'])
            results[name]=record;(root/(name+'-result.json')).write_bytes(canonical(record))
        report=dict(source='ab'*20,evaluation_bundle=identity,results=results,
            models=dict(artifact_hash=artifact_id(candidate),bytes=len(model_raw)))
        (root/'report.json').write_bytes(canonical(report))
        if case.get('missing'):(root/(case['missing']+'.json')).unlink()
        result_path=root/'worker-result.json'
        command=[sys.executable,str(FORMAL/'experiments/model_loop.py'),'--mode','evaluate',
            '--tasks',str(root/'evaluation_a.json'),'--model',str(root/'model.json'),
            '--evaluation-bundle',str(root/'evaluation-bundle.json'),'--bundle-hash',identity,
            '--partition','evaluation_a','--calibration',str(root/'calibration.json'),'--out',str(result_path)]
        process=subprocess.run(command,capture_output=True,text=True,timeout=30)
        worker=dict(returncode=process.returncode,artifact_created=result_path.exists(),
            error=process.stderr.strip().splitlines()[-1] if process.stderr else None)
        if result_path.exists():
            value=json.loads(result_path.read_text());worker.update(public_reward_eligible=value['public_reward_eligible'],cluster_gate=value['whole_gain']['cluster_gate'])
        try:
            verify_observation(root,identity);settlement=dict(accepted=True,error=None)
        except (ValueError,OSError) as error:
            settlement=dict(accepted=False,error=type(error).__name__+': '+str(error))
        return dict(case=case,expected_bundle=identity,worker=worker,settlement=settlement,ledger_created=(root/'chain').exists())

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args()
    start=time.perf_counter()
    subjects=['formal/pon-nakamoto-v1/evaluation_bundle.py','formal/pon-nakamoto-v1/experiments/model_loop.py','formal/pon-nakamoto-v1/experiments/settle_model.py']
    result=dict(schema='chain-complete-partition-probe-v1',
        source_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        source_files={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in subjects},
        python=platform.python_version(),fixture_only=True,real_model_training=False,
        unchanged_external_pin_substitution_test=False,observations=[observe(case) for case in cases()],
        public_reward_authority=False)
    result['elapsed_seconds']=time.perf_counter()-start
    with Path(args.output).open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps(dict(cases=len(result['observations']),elapsed_seconds=result['elapsed_seconds'],
        worker_accepts=sum(row['worker']['returncode']==0 for row in result['observations']),
        settlement_accepts=sum(row['settlement']['accepted'] for row in result['observations']))))
if __name__=='__main__':main()
