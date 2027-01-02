"""Frozen 36-operation comparison of production and two research readbacks."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import platform
import resource
import statistics
import subprocess
import sys
import time
import zipfile

HERE=Path(__file__).resolve().parent
RESEARCH=HERE.parent
CHAIN=HERE.parents[2]
OUTPUT=HERE/'comparison_v1'
BASE=CHAIN.parent/'private_ci/tools/parameter_field/gaussian_decoupling_field.py'
ARCHIVE=RESEARCH/'evidence/PFT_Chain_Recovery_and_Vector_Evidence_20270102.zip'
OLD_DIR=RESEARCH/'vector_readback_study_v1'
ENGINES=['producer','original_vector','context']
CASES=[('02_update_train1000','b95d13307697f19c57cebac2a8fb85d658ed5cb54ca0e8ea8a1f3b702cac4118'),
       ('04_update_protected64','d508bcf7c5b9a6a8120b328c496219119a499fd306f2334cd6ce6c7e231659cc')]
PINS={
    BASE:'a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad',
    ARCHIVE:'37073b1228634799805a65f87bd8962d5c45e289fdf6e62d0dd9f54a350fe0a8',
    HERE/'context_readback_v1.py':'384a9ef022363230793fa8b32e2d79f4d7afbf1f612352ab7fc5b87197a495d7',
    OLD_DIR/'vector_readback_v1.py':'1abe6707e0c1184888a78001aa7447fa108ce741dba13bfaec3cf08974ea4fc6',
    OLD_DIR/'run_fixed_workload_benchmark.py':'ad2975b839a5d6a99381bcee23f3091cbdf0d0e6b30611ada2c5746115c7fd6a',
}
STARTED=time.perf_counter()


def sha_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(name,value):
    with (OUTPUT/name).open('x') as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n')


def event(value):
    with (OUTPUT/'operations.jsonl').open('a') as f:
        f.write(json.dumps(value,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({k:value.get(k) for k in ('case','engine','phase','repetition','status','seconds')}),flush=True)


def summary(values):
    return dict(samples_seconds=values,median_seconds=statistics.median(values),minimum_seconds=min(values),maximum_seconds=max(values))


def cold_imports():
    results=[]
    for engine in ENGINES:
        started=time.perf_counter()
        p=subprocess.run([sys.executable,'-B',str(HERE/'context_cold_import_probe.py'),engine],capture_output=True,text=True,timeout=45)
        record=dict(engine=engine,subprocess_seconds=time.perf_counter()-started,returncode=p.returncode,stdout=p.stdout,stderr=p.stderr)
        if p.returncode:
            save('COLD_IMPORT_FAILURE.json',record)
            raise ValueError('COLD_IMPORT_FAILED')
        record['probe']=json.loads(p.stdout)
        if record['probe']['process_peak_rss_kib']>512*1024:
            raise ValueError('COLD_IMPORT_RSS_BUDGET')
        results.append(record)
    return results


def main():
    OUTPUT.mkdir(exist_ok=False)
    for path,digest in PINS.items():
        if sha_file(path)!=digest:
            raise ValueError('COMPARISON_SOURCE_PIN_CHANGED: '+str(path))
    controls=json.loads((HERE/'CONTROL_RESULT.json').read_text())
    diagnostic=json.loads((HERE/'diagnostic_v1/DIAGNOSTIC_RESULT.json').read_text())
    if controls['status']!='passed' or controls['tests_run']!=9 or not diagnostic['duplicate_decode_optimization_gate_passed']:
        raise ValueError('COMPARISON_PREREQUISITES_NOT_MET')
    spec=importlib.util.spec_from_file_location('frozen_cost_counter_helpers',OLD_DIR/'run_fixed_workload_benchmark.py')
    helper=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    for path,digest in helper.PRODUCT_PINS.items():
        if sha_file(CHAIN/path)!=digest:
            raise ValueError('FROZEN_PRODUCT_CHANGED')
    save('START.json',dict(source_pins={str(p):h for p,h in PINS.items()},product_pins=helper.PRODUCT_PINS,
        runner_sha256=sha_file(Path(__file__)),plan_sha256=sha_file(HERE/'COMPARISON_PLAN.md'),
        cold_probe_sha256=sha_file(HERE/'context_cold_import_probe.py'),control_receipt_sha256=sha_file(HERE/'CONTROL_RESULT.json'),
        diagnostic_receipt_sha256=sha_file(HERE/'diagnostic_v1/DIAGNOSTIC_RESULT.json'),
        expected_operations=36,expected_fits=12,expected_svd_calls=30,automatic_retry=False))
    cold=cold_imports()
    import numpy as np
    import scipy
    import scipy.linalg as scipy_linalg
    from threadpoolctl import threadpool_info,threadpool_limits
    sys.path[:0]=[str(CHAIN/'scripts'),str(OLD_DIR),str(HERE)]
    import pft_field_task_v1 as api
    import pft_gaussian_adapter_v1 as adapter
    import pft_gaussian_scalar_v1 as scalar
    import vector_readback_v1 as original
    import context_readback_v1 as context
    helper.install_counters(np,scipy_linalg,adapter,scalar)
    records=[]
    case_results=[]
    with threadpool_limits(limits=1),zipfile.ZipFile(ARCHIVE) as outer:
        environment=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),
            native_threadpools=threadpool_info(),same_process_for_all_operations=True,process_id=os.getpid())
        with zipfile.ZipFile(io.BytesIO(outer.read('integration_recovery_replay/artifacts_recovery_replay.zip'))) as archive:
            for case_index,(name,expected) in enumerate(CASES):
                manifest_raw=archive.read(name+'/manifest.json')
                manifest=api.decode(manifest_raw)
                payloads={key:archive.read(name+'/'+key+'.json') for key in manifest['bindings']}
                task=api.validate_task(manifest_raw,expected,payloads)
                reference=archive.read(name+'/result.json')
                expected_metrics=None
                case_records={engine:dict(warmup=None,timed=[]) for engine in ENGINES}
                final_reports={}
                for repetition in range(6):
                    phase='warmup' if repetition==0 else 'timed'
                    shift=0 if repetition==0 else (repetition-1+case_index)%3
                    order=ENGINES[shift:]+ENGINES[:shift]
                    for engine in order:
                        counters=dict(svd_calls=[],posterior_blocks=[],fit_calls=0,numerical_readback_passes=0 if engine=='producer' else 1)
                        helper.CURRENT=counters
                        started=time.perf_counter()
                        try:
                            if engine=='producer':
                                raw=api.execute_task(task,BASE)
                                report=None
                            else:
                                reader=original if engine=='original_vector' else context
                                report=reader.verify_result_vector(task,reference)
                                raw=api.canonical(report)
                            elapsed=time.perf_counter()-started
                        except Exception as error:
                            event(dict(case=name,engine=engine,phase=phase,repetition=repetition,status='failed',
                                seconds=time.perf_counter()-started,counters=counters,error_type=type(error).__name__,message=str(error)))
                            raise
                        finally:
                            helper.CURRENT=None
                        def refuse_after_operation(code):
                            event(dict(case=name,engine=engine,phase=phase,repetition=repetition,status='failed',
                                seconds=elapsed,counters=counters,error_code=code))
                            raise ValueError(code)
                        if engine=='producer' and raw!=reference:
                            refuse_after_operation('PRODUCER_REFERENCE_BYTES_CHANGED')
                        item=dict(case=name,engine=engine,phase=phase,repetition=repetition,status='passed',seconds=elapsed,
                            counters=counters,output_bytes=len(raw),output_sha256=api.sha(raw),
                            process_prefix_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
                        if report is not None:
                            counters['posterior_blocks']=report['execution_accounting']['posterior_evaluations']
                            if report['execution_accounting']['svd_calls']!=len(counters['svd_calls']):
                                refuse_after_operation('SVD_ACCOUNTING_CHANGED')
                            metrics=report['scientific_result']['metrics']
                            if expected_metrics is None:
                                expected_metrics=metrics
                            if metrics!=expected_metrics:
                                refuse_after_operation('MATHEMATICAL_METRICS_CHANGED')
                            item['scientific_metrics']=metrics
                            final_reports[engine]=report
                            if engine=='context':
                                reuse=report['decoded_context_reuse']
                                if (reuse['requested_decode_calls'],reuse['actual_json_parses'],reuse['post_validation_cache_hits'],reuse['strict_validation_calls'])!=(9,5,4,1):
                                    refuse_after_operation('CONTEXT_OPERATION_COUNTS_CHANGED')
                                item['decoded_context_reuse']=reuse
                        event(item)
                        records.append(item)
                        if repetition==0:
                            case_records[engine]['warmup']=item
                        else:
                            case_records[engine]['timed'].append(item)
                        if time.perf_counter()-STARTED>300 or resource.getrusage(resource.RUSAGE_SELF).ru_maxrss>512*1024:
                            raise ValueError('COMPARISON_RESOURCE_BUDGET')
                stats={engine:summary([x['seconds'] for x in case_records[engine]['timed']]) for engine in ENGINES}
                result=dict(case=name,manifest_sha256=expected,result_sha256=api.sha(reference),records=case_records,
                    statistics=stats,final_scientific_receipts=final_reports,
                    original_over_context_median_ratio=stats['original_vector']['median_seconds']/stats['context']['median_seconds'],
                    context_over_producer_median_ratio=stats['context']['median_seconds']/stats['producer']['median_seconds'])
                save(name+'.json',result)
                case_results.append(result)
    counts=dict(complete_operations=len(records),fit_calls=sum(x['counters']['fit_calls'] for x in records),
        svd_calls=sum(len(x['counters']['svd_calls']) for x in records),numerical_readback_passes=sum(x['counters']['numerical_readback_passes'] for x in records),
        posterior_blocks=sum(len(x['counters']['posterior_blocks']) for x in records),warmup_operations=sum(x['phase']=='warmup' for x in records),cold_import_probes=3)
    if (counts['complete_operations'],counts['fit_calls'],counts['svd_calls'],counts['numerical_readback_passes'])!=(36,12,30,24):
        raise ValueError('COMPARISON_COUNT_MISMATCH')
    result=dict(status='passed',scope='new-same-environment-36-operation-context-study',cases=case_results,counts=counts,
        environment=environment,cold_imports=cold,wall_seconds_including_imports=time.perf_counter()-STARTED,
        process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        original_vm_timings_compared=False,prior_study_samples_combined=False,public_contract_changed=False,
        product_files_changed=[],model_selection_runs=0,additional_labels_read=0,model_quality_evaluated=False,
        additional_consensus_credit=0,authorizes_native_adoption=False,authorizes_hia=False)
    save('COMPARISON_RESULT.json',result)
    print(json.dumps(dict(status=result['status'],counts=counts,cases=[dict(case=c['case'],statistics=c['statistics'],
        original_over_context_median_ratio=c['original_over_context_median_ratio'],context_over_producer_median_ratio=c['context_over_producer_median_ratio']) for c in case_results])),flush=True)


if __name__=='__main__':
    try:
        main()
    except Exception as error:
        if OUTPUT.exists() and not (OUTPUT/'FAILURE.json').exists():
            save('FAILURE.json',dict(status='failed',error_type=type(error).__name__,message=str(error),automatic_retry=False))
        raise
