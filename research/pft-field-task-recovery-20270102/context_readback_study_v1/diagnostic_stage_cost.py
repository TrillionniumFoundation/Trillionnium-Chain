"""Two frozen Update readbacks with call-local diagnostic instrumentation."""
import os
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
    os.environ[key] = '1'
import hashlib
import io
import json
from pathlib import Path
import resource
import sys
import time
import zipfile
import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
CHAIN = RESEARCH.parents[1]
OUTPUT = HERE/'diagnostic_v1'
sys.path[:0] = [str(CHAIN/'scripts'), str(RESEARCH/'vector_readback_study_v1')]
import pft_field_contract_v1 as contract
import vector_readback_v1 as vector

PINS = {
    CHAIN/'scripts/pft_field_contract_v1.py': 'fe4b26665081ca6133c30ee445af4272d762aa6a6d5ca9ee33d410cb87ee8c15',
    RESEARCH/'vector_readback_study_v1/vector_readback_v1.py': '1abe6707e0c1184888a78001aa7447fa108ce741dba13bfaec3cf08974ea4fc6',
    RESEARCH/'evidence/PFT_Chain_Recovery_and_Vector_Evidence_20270102.zip': '37073b1228634799805a65f87bd8962d5c45e289fdf6e62d0dd9f54a350fe0a8',
}
CASE_PINS = {
    '02_update_train1000': 'b95d13307697f19c57cebac2a8fb85d658ed5cb54ca0e8ea8a1f3b702cac4118',
    '04_update_protected64': 'd508bcf7c5b9a6a8120b328c496219119a499fd306f2334cd6ce6c7e231659cc',
}


def save(name, value):
    with (OUTPUT/name).open('x') as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')


class Recorder:
    def __init__(self):
        self.stack = []
        self.groups = {}
        self.functions = {}
        self.decodes = []
        self.seen_bytes = set()
        self.svd_calls = 0

    def wrap(self, function, name, group):
        def measured(*args, **kwargs):
            repeated = False
            if name == 'decode':
                repeated = args[0] in self.seen_bytes
                self.seen_bytes.add(args[0])
            if name == 'numpy.linalg.svd':
                self.svd_calls += 1
            node = dict(children=0.0)
            self.stack.append(node)
            start = time.perf_counter()
            try:
                return function(*args, **kwargs)
            finally:
                elapsed = time.perf_counter()-start
                self.stack.pop()
                if self.stack:
                    self.stack[-1]['children'] += elapsed
                exclusive = max(0.0, elapsed-node['children'])
                self.groups[group] = self.groups.get(group, 0.0) + exclusive
                stats = self.functions.setdefault(name, dict(calls=0, inclusive_seconds=0.0, exclusive_seconds=0.0))
                stats['calls'] += 1
                stats['inclusive_seconds'] += elapsed
                stats['exclusive_seconds'] += exclusive
                if name == 'decode':
                    self.decodes.append(dict(bytes=len(args[0]), repeated_exact_bytes_in_this_call=repeated, seconds=elapsed))
        return measured


def read_one(task, raw_result, case):
    recorder = Recorder()
    changed = []

    def patch(module, name, wrapped):
        changed.append((module, name, getattr(module, name)))
        setattr(module, name, wrapped)

    for name, group in [('decode','json_decode'), ('canonical','json_serialization'),
                        ('validate_task','admission'), ('unpack','admission'), ('matrix','admission'),
                        ('gaussian_artifact','admission'), ('feedback_artifact','admission'), ('paired_data','admission')]:
        wrapped = recorder.wrap(getattr(contract,name), name, group)
        patch(contract,name,wrapped)
        if hasattr(vector,name):
            patch(vector,name,wrapped)
    for name, group in [('_base_normalized','admission'),('_normalized','admission'),('_state','posterior'),
                        ('_update','update_algebra_and_remaining_checks'),('_point_values','query_algebra'),
                        ('_compare_points','point_comparison'),('_update_report','solver_claim_checks')]:
        patch(vector,name,recorder.wrap(getattr(vector,name),name,group))
    patch(np.linalg,'svd',recorder.wrap(np.linalg.svd,'numpy.linalg.svd','anchor_svd'))
    start = time.perf_counter()
    try:
        report = vector.verify_result_vector(task,raw_result)
        report_raw = contract.canonical(report)
        elapsed = time.perf_counter()-start
    finally:
        for module,name,original in reversed(changed):
            setattr(module,name,original)
    duplicate = sum(x['seconds'] for x in recorder.decodes if x['repeated_exact_bytes_in_this_call'])
    item = dict(case=case,status='passed',complete_readback_seconds=elapsed,
        exclusive_groups_seconds=recorder.groups,function_calls=recorder.functions,decode_calls=recorder.decodes,
        duplicate_decode_seconds=duplicate,duplicate_decode_fraction=duplicate/elapsed,
        unassigned_and_wrapper_seconds=elapsed-sum(recorder.groups.values()),
        numerical_readback_passes=1,fit_calls=0,svd_calls=recorder.svd_calls,
        result_sha256=contract.sha(raw_result),receipt_sha256=contract.sha(report_raw),
        scientific_receipt=report,process_prefix_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(case+'.json',item)
    print(json.dumps({key:item[key] for key in ('case','status','complete_readback_seconds','duplicate_decode_seconds','svd_calls')}),flush=True)
    return item


def main():
    OUTPUT.mkdir(exist_ok=False)
    for path,expected in PINS.items():
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError('DIAGNOSTIC_SOURCE_PIN_CHANGED')
    save('START.json',dict(scope='two-frozen-updates-once',planned_readbacks=2,planned_fits=0,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        plan_sha256=hashlib.sha256((HERE/'DIAGNOSTIC_PLAN.md').read_bytes()).hexdigest(),
        source_pins={str(path):digest for path,digest in PINS.items()},retry_performed=False))
    started = time.perf_counter()
    cases=[]
    archive_path=RESEARCH/'evidence/PFT_Chain_Recovery_and_Vector_Evidence_20270102.zip'
    with threadpool_limits(limits=1),zipfile.ZipFile(archive_path) as outer:
        inner_raw=outer.read('integration_recovery_replay/artifacts_recovery_replay.zip')
        with zipfile.ZipFile(io.BytesIO(inner_raw)) as inner:
            for name in ('02_update_train1000','04_update_protected64'):
                manifest_raw=inner.read(name+'/manifest.json')
                manifest=contract.decode(manifest_raw)
                payloads={key:inner.read(name+'/'+key+'.json') for key in manifest['bindings']}
                task=contract.validate_task(manifest_raw,CASE_PINS[name],payloads)
                cases.append(read_one(task,inner.read(name+'/result.json'),name))
        environment=dict(python=sys.version,numpy=np.__version__,native_threadpools=threadpool_info())
    total=sum(x['complete_readback_seconds'] for x in cases)
    duplicate=sum(x['duplicate_decode_seconds'] for x in cases)
    result=dict(status='passed',scope='diagnostic-only-no-optimization-yet',cases=cases,environment=environment,
        numerical_readback_passes=2,fit_calls=0,svd_calls=sum(x['svd_calls'] for x in cases),
        measured_readback_seconds=total,duplicate_decode_seconds=duplicate,duplicate_decode_fraction=duplicate/total,
        decision_gate_fraction=0.10,duplicate_decode_optimization_gate_passed=duplicate/total>=0.10,
        wall_seconds_including_input_loading=time.perf_counter()-started,
        instrumentation_overhead_included=True,stable_performance_proportions_established=False,
        model_selection_runs=0,additional_labels_read=0,model_quality_evaluated=False,
        additional_consensus_credit=0,authorizes_native_adoption=False,authorizes_hia=False)
    if result['svd_calls']!=1:
        raise ValueError('DIAGNOSTIC_OPERATION_COUNT_CHANGED')
    save('DIAGNOSTIC_RESULT.json',result)
    print(json.dumps({key:result[key] for key in ('status','numerical_readback_passes','fit_calls','svd_calls','duplicate_decode_fraction','duplicate_decode_optimization_gate_passed')}),flush=True)


if __name__=='__main__':
    try:
        main()
    except Exception as error:
        if OUTPUT.exists() and not (OUTPUT/'FAILURE.json').exists():
            save('FAILURE.json',dict(status='failed',error_type=type(error).__name__,message=str(error),retry_performed=False))
        raise
