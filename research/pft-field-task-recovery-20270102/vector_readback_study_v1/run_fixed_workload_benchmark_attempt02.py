"""Same-environment, preregistered complete-operation cost comparison."""
import os
for _thread_variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
                         'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_thread_variable] = '1'

from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import platform
import resource
import statistics
import subprocess
import sys
import time
import zipfile

ROOT = Path('/workspace/scratch/05110bb45cdf/pft_continuation/chain')
STUDY = Path(__file__).resolve().parent
RUN = STUDY/'attempt02_executor_recovery'
ARCHIVE = ROOT/'.recovery/integration_recovery_replay/artifacts_recovery_replay.zip'
BASE = Path('/workspace/scratch/05110bb45cdf/pft_continuation/private_ci/tools/parameter_field/gaussian_decoupling_field.py')
FEEDBACK = BASE.with_name('gaussian_feedback_fbsde.py')
BASE_SHA = 'a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad'
FEEDBACK_SHA = 'c5c7bca9507cb5e6d3a8b549a82cbb30147bca05e5f09bfe063c7771245b9d02'
VECTOR_SHA = '1abe6707e0c1184888a78001aa7447fa108ce741dba13bfaec3cf08974ea4fc6'
ARCHIVE_SHA = '8eddeb8b804cc2adef19d67aafc80412eba893e21c5359f4575a6cd38dd89c69'
PRODUCT_PINS = {
    'scripts/pft_field_task_v1.py': '73b2173a0487544cc1fc8af4101177c07aa90e848a690c2ff16a5983323903c1',
    'scripts/pft_field_contract_v1.py': 'fe4b26665081ca6133c30ee445af4272d762aa6a6d5ca9ee33d410cb87ee8c15',
    'scripts/pft_fixed_numeric_v1.py': '8346e532e4cfc1d52cfaeb836c53df88e3033bcef1db16fd009e5b7aa6afece3',
    'scripts/pft_gaussian_scalar_v1.py': '06610223ece446cc0384366e4f3ab76c4eace7423d57c195d5bd80d8fee0a6fc',
    'scripts/pft_gaussian_adapter_v1.py': '2e05afbf7a6353fe95e54ac708207da5a01bb9210a9a7695a48b92081345b083',
    'scripts/test_pft_field_task_v1.py': 'eef7b442892d0a41a7e79531d0b25dfc8370d1c9feb9c656a107e824947a85a6',
    'config/pon/pft-field-task-profile-v1.json': 'd7c243e310c784dac0a06bc613490580db8e18af41ecc015e6a26a0ab8db81b9',
    'docs/development/PFT_FIELD_TASK_V1.md': '50c4c1befc5485342b6812388e1123f6a83ec7216bf75adaff4884c271085cf0',
    'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': '413434cbcb5a74c027563afd9d4fa9d7bf47a65ad2a33076e136fd64f2d1b594',
}
CASES = [
    ('01_evaluate_selected', '1e39a1b5c901e554343c341ed8dc25b15c371c385bac8d6d5f6b5a32cce01f1a'),
    ('02_update_train1000', 'b95d13307697f19c57cebac2a8fb85d658ed5cb54ca0e8ea8a1f3b702cac4118'),
    ('03_evaluate_feedback', '4a7cb5e12398fe6bbe4e64c9fd53d0c36ff309628de797c726156a92fba0310f'),
    ('04_update_protected64', 'd508bcf7c5b9a6a8120b328c496219119a499fd306f2334cd6ce6c7e231659cc'),
]
ENGINES = ['producer', 'scalar', 'vector']
CURRENT = None
STARTED = time.perf_counter()


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(name, value):
    with (RUN/name).open('x') as target:
        json.dump(value, target, sort_keys=True, indent=2, allow_nan=False)
        target.write('\n')


def event(value):
    with (RUN/'timing_events.jsonl').open('a') as target:
        target.write(json.dumps(value, sort_keys=True, allow_nan=False)+'\n')
    print(json.dumps({key:value.get(key) for key in ('case','engine','phase','repetition','status','seconds')}), flush=True)


def cold_imports():
    records = []
    for mode in ('scalar_api', 'vector_api', 'producer_api_and_pinned_sources'):
        start = time.perf_counter()
        process = subprocess.run([sys.executable, '-B', str(STUDY/'cold_import_probe.py'), mode],
                                 capture_output=True, text=True, timeout=90)
        elapsed = time.perf_counter() - start
        item = dict(mode=mode, subprocess_wall_seconds=elapsed, returncode=process.returncode,
                    stderr=process.stderr, stdout=process.stdout)
        if process.returncode:
            event(dict(phase='cold_import', status='failed', **item))
            raise ValueError('COLD_IMPORT_FAILED')
        item['probe'] = json.loads(process.stdout)
        if item['probe']['process_peak_rss_kib'] > 512 * 1024:
            event(dict(phase='cold_import', status='rss-budget-exceeded', **item))
            raise ValueError('COLD_IMPORT_RSS_BUDGET_EXCEEDED')
        records.append(item)
        event(dict(phase='cold_import', status='passed', **item))
    return records


def budget_check():
    if time.perf_counter() - STARTED > 600:
        raise ValueError('STUDY_TOTAL_TIME_BUDGET_EXCEEDED')
    if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss > 512 * 1024:
        raise ValueError('STUDY_RSS_BUDGET_EXCEEDED')


def install_counters(np, scipy_linalg, adapter, scalar):
    original_np_svd = np.linalg.svd
    original_sp_svd = scipy_linalg.svd
    original_loader = adapter.load_gaussian_executor
    original_scalar_state = scalar.gaussian_scalar_state

    def count_svd(original, library):
        def counted(*args, **kwargs):
            if CURRENT is not None:
                CURRENT['svd_calls'].append(dict(library=library, shape=list(np.asarray(args[0]).shape),
                    full_matrices=bool(kwargs.get('full_matrices', True))))
            return original(*args, **kwargs)
        return counted

    def counted_loader(*args, **kwargs):
        module = original_loader(*args, **kwargs)
        original_state = module.GaussianField._state
        original_fit = module.fit_readout

        def counted_state(self, t, inputs):
            if CURRENT is not None:
                CURRENT['posterior_blocks'].append(dict(rows=len(inputs), basis_count=len(self.centers),
                    state_dimension=self.centers.shape[1], output_dimension=self.readout.shape[1]))
            return original_state(self, t, inputs)

        def counted_fit(*fit_args, **fit_kwargs):
            if CURRENT is not None:
                CURRENT['fit_calls'] += 1
            return original_fit(*fit_args, **fit_kwargs)

        module.GaussianField._state = counted_state
        module.fit_readout = counted_fit
        return module

    def counted_scalar_state(field, t, rows):
        if CURRENT is not None:
            CURRENT['posterior_blocks'].append(dict(rows=len(rows), basis_count=len(field['centers']),
                state_dimension=len(field['centers'][0]), output_dimension=len(field['readout'][0])))
        return original_scalar_state(field, t, rows)

    np.linalg.svd = count_svd(original_np_svd, 'numpy.linalg.svd')
    scipy_linalg.svd = count_svd(original_sp_svd, 'scipy.linalg.svd')
    adapter.load_gaussian_executor = counted_loader
    scalar.gaussian_scalar_state = counted_scalar_state


def samples_summary(samples):
    return dict(samples_seconds=samples, median_seconds=statistics.median(samples),
                minimum_seconds=min(samples), maximum_seconds=max(samples))


def measure_operation(api, vector, task, reference, engine, case, phase, repetition):
    global CURRENT
    feedback_path = FEEDBACK if api.decode(task.manifest_raw)['family'] == api.FEEDBACK_FAMILY else None
    CURRENT = dict(svd_calls=[], posterior_blocks=[], fit_calls=0,
                   numerical_readback_passes=0 if engine == 'producer' else 1)
    counters = CURRENT
    started = time.perf_counter()
    try:
        if engine == 'producer':
            raw = api.execute_task(task, BASE, feedback_path)
            receipt = None
        elif engine == 'scalar':
            receipt = api.verify_result(task, reference)
            raw = api.canonical(receipt)
        else:
            receipt = vector.verify_result_vector(task, reference)
            raw = api.canonical(receipt)
        elapsed = time.perf_counter() - started
    except Exception as error:
        elapsed = time.perf_counter() - started
        event(dict(case=case, engine=engine, phase=phase, repetition=repetition, seconds=elapsed,
            status='failed', counters=counters, error_type=type(error).__name__, message=str(error)))
        raise
    finally:
        CURRENT = None
    if engine == 'producer' and raw != reference:
        event(dict(case=case, engine=engine, phase=phase, repetition=repetition, seconds=elapsed,
            status='result-bytes-differ', counters=counters, reference_sha256=api.sha(reference), observed_sha256=api.sha(raw)))
        raise ValueError('PRODUCER_REFERENCE_BYTES_CHANGED_IN_FIXED_ENVIRONMENT')
    if engine == 'vector':
        accounting = receipt['execution_accounting']
        counters['posterior_blocks'] = accounting['posterior_evaluations']
        if accounting['svd_calls'] != len(counters['svd_calls']):
            event(dict(case=case, engine=engine, phase=phase, repetition=repetition, seconds=elapsed,
                status='accounting-mismatch', counters=counters, vector_accounting=accounting))
            raise ValueError('VECTOR_SVD_ACCOUNTING_MISMATCH')
    item = dict(case=case, engine=engine, phase=phase, repetition=repetition, seconds=elapsed,
        status='passed', counters=counters, output_bytes=len(raw), output_sha256=api.sha(raw),
        process_prefix_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if receipt is not None:
        item['scientific_status'] = receipt['scientific_result']['status']
        item['metrics'] = receipt['scientific_result']['metrics']
    event(item)
    budget_check()
    return item, receipt


def measure_json_only(api, task, reference, receipts):
    raw_objects = [task.manifest_raw] + [raw for _key, raw in task.payloads] + [reference]
    parsed_result = api.decode(reference)
    operations = {
        'decode_manifest_payloads_result': lambda: [api.decode(raw) for raw in raw_objects],
        'serialize_producer_result': lambda: api.canonical(parsed_result),
        'serialize_scalar_receipt': lambda: api.canonical(receipts['scalar']),
        'serialize_vector_receipt': lambda: api.canonical(receipts['vector']),
    }
    results = {}
    for name, operation in operations.items():
        times = []
        for repetition in range(6):
            start = time.perf_counter()
            operation()
            times.append(time.perf_counter()-start)
        results[name] = dict(warmup_seconds=times[0], **samples_summary(times[1:]),
            numerical_readback_passes=0, fit_calls=0, svd_calls=0)
    return results


def main():
    pins = {str(BASE): BASE_SHA, str(FEEDBACK): FEEDBACK_SHA,
            str(STUDY/'vector_readback_v1.py'): VECTOR_SHA, str(ARCHIVE): ARCHIVE_SHA}
    pins.update({str(ROOT/path): expected for path,expected in PRODUCT_PINS.items()})
    pins[str(STUDY/'cold_import_probe.py')] = 'e624d71e2670a992c2ffd682f25c3a70d8d82a5c68a4fa4f704beff9a558a839'
    for name, expected in pins.items():
        if file_sha(Path(name)) != expected:
            raise ValueError('STUDY_SOURCE_OR_INPUT_PIN_CHANGED: '+name)
    if (RUN/'timing_events.jsonl').exists():
        raise FileExistsError('Study log exists; no silent rerun')
    save('timing_start.json', dict(schema='trnm.pft.research-cost-start.v1',
        observation_kind='new-environment-fixed-workload-cost-study',
        source_pins=pins, runner_sha256=file_sha(Path(__file__)),
        recovery_attempt=2, recovery_plan_sha256=file_sha(RUN/'RECOVERY_PLAN.md'),
        plan_sha256=file_sha(STUDY/'PLAN.md'), timing_plan_sha256=file_sha(STUDY/'TIMING_PLAN.md'),
        warmups_per_case_engine=1, timed_repetitions_per_case_engine=5,
        expected_complete_operations=72, expected_fit_calls=12, expected_total_svd_calls=24,
        test_labels_accessed=False, model_selection_performed=False))
    cold = cold_imports()
    import numpy as np
    import scipy
    import scipy.linalg as scipy_linalg
    from threadpoolctl import threadpool_info, threadpool_limits
    sys.path[:0] = [str(ROOT/'scripts'), str(STUDY)]
    import pft_field_task_v1 as api
    import pft_gaussian_adapter_v1 as adapter
    import pft_gaussian_scalar_v1 as scalar
    import vector_readback_v1 as vector
    install_counters(np, scipy_linalg, adapter, scalar)
    case_results = []
    all_operations = []
    with threadpool_limits(limits=1), zipfile.ZipFile(ARCHIVE) as archive:
        environment = dict(python=sys.version, python_executable=sys.executable, platform=platform.platform(),
            machine=platform.machine(), processor=platform.processor(), numpy=np.__version__, scipy=scipy.__version__,
            native_threadpools=threadpool_info(), process_id=os.getpid(),
            same_process_for_all_warm_operations=True, thread_environment={key:os.environ[key] for key in
                ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')})
        loaded = []
        for case_index, (name, expected_sha) in enumerate(CASES):
            manifest_raw = archive.read(name+'/manifest.json')
            manifest = api.decode(manifest_raw)
            payloads = {key:archive.read(name+'/'+key+'.json') for key in manifest['bindings']}
            task = api.validate_task(manifest_raw, expected_sha, payloads)
            reference = archive.read(name+'/result.json')
            receipts = {}
            records = {engine:dict(warmup=None, timed=[]) for engine in ENGINES}
            for engine in ENGINES:
                item, receipt = measure_operation(api, vector, task, reference, engine, name, 'warmup', 0)
                records[engine]['warmup'] = item
                all_operations.append(item)
                if receipt is not None:
                    receipts[engine] = receipt
            for repetition in range(5):
                shift = (repetition + case_index) % len(ENGINES)
                order = ENGINES[shift:] + ENGINES[:shift]
                for engine in order:
                    item, receipt = measure_operation(api, vector, task, reference, engine, name, 'timed', repetition+1)
                    records[engine]['timed'].append(item)
                    all_operations.append(item)
                    if receipt is not None:
                        receipts[engine] = receipt
            stats = {engine:samples_summary([item['seconds'] for item in records[engine]['timed']]) for engine in ENGINES}
            producer_median, scalar_median, vector_median = [stats[engine]['median_seconds'] for engine in ENGINES]
            case_record = dict(case=name, task_kind=manifest['task_kind'], family=manifest['family'],
                manifest_sha256=expected_sha, result_sha256=api.sha(reference),
                input_bytes={key:len(raw) for key,raw in payloads.items()}, result_bytes=len(reference),
                records=records, statistics=stats,
                scalar_over_vector_median_ratio=scalar_median/vector_median,
                scalar_over_producer_median_ratio=scalar_median/producer_median,
                vector_over_producer_median_ratio=vector_median/producer_median,
                derived_producer_plus_scalar_seconds=producer_median+scalar_median,
                derived_producer_plus_vector_seconds=producer_median+vector_median,
                derived_pipeline_ratio=(producer_median+scalar_median)/(producer_median+vector_median),
                derived_pipeline_totals_are_not_separately_measured=True,
                scalar_receipt=receipts['scalar'], vector_receipt=receipts['vector'])
            save(name+'_complete_operations.json', case_record)
            case_results.append(case_record)
            loaded.append((task, reference, receipts))
        for case_record, (task, reference, receipts) in zip(case_results, loaded):
            case_record['json_only'] = measure_json_only(api, task, reference, receipts)
            budget_check()
    counts = dict(complete_operations=len(all_operations),
        warmup_operations=sum(x['phase']=='warmup' for x in all_operations),
        timed_operations=sum(x['phase']=='timed' for x in all_operations),
        numerical_readback_passes=sum(x['counters']['numerical_readback_passes'] for x in all_operations),
        fit_calls=sum(x['counters']['fit_calls'] for x in all_operations),
        svd_calls=sum(len(x['counters']['svd_calls']) for x in all_operations),
        posterior_blocks=sum(len(x['counters']['posterior_blocks']) for x in all_operations),
        json_only_operations=4*4*6, cold_import_probes=3)
    if counts['complete_operations'] != 72 or counts['fit_calls'] != 12 or counts['svd_calls'] != 24:
        raise ValueError('DECLARED_OPERATION_COUNT_MISMATCH')
    final = dict(schema='trnm.pft.research-complete-operation-cost.v1', status='passed',
        observation_kind='new-environment-fixed-workload-cost-study', original_vm_timings_compared=False,
        environment=environment, source_pins=pins, cold_imports=cold, cases=case_results, counts=counts,
        recovery_attempt=2, prior_interrupted_attempt_samples_included=False,
        elapsed_seconds_including_imports_and_diagnostic_work=time.perf_counter()-STARTED,
        process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        implementation_notes=dict(counting_wrapper_overhead_included=True, payload_disk_reads_in_warm_timer=False,
            producer_source_load_in_warm_timer=True, task_byte_revalidation_in_warm_timer=True,
            result_json_decode_in_reader_timer=True, output_json_serialization_in_all_warm_timers=True,
            producer_numerical_source_shared_by_vector=False, numpy_backend_shared=True,
            vector_rank_acceptance_equivalent_to_scalar=False),
        model_quality_evaluated=False, encoder_refits=0, model_selection_runs=0,
        validation_labels_accessed=False, test_labels_accessed=False,
        actual_consumer_use='not-observed', native_payment='not-observed', additional_consensus_credit=0,
        authorizes_hia=False, authorizes_native_adoption=False, authorizes_consensus_weight=False,
        frozen_scalar_profile_replaced=False, production_activation=False)
    save('TIMING_RESULT.json', final)
    print(json.dumps(dict(status=final['status'], counts=counts,
        elapsed_seconds=final['elapsed_seconds_including_imports_and_diagnostic_work'],
        cases=[dict(case=c['case'], statistics=c['statistics'],
                    scalar_over_vector_median_ratio=c['scalar_over_vector_median_ratio'],
                    vector_over_producer_median_ratio=c['vector_over_producer_median_ratio']) for c in case_results]),
        sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        failure = dict(status='failed', observation_kind='new-environment-fixed-workload-cost-study',
            error_type=type(error).__name__, message=str(error),
            elapsed_seconds=time.perf_counter()-STARTED, retry_performed=False)
        if not (RUN/'TIMING_FAILURE.json').exists():
            save('TIMING_FAILURE.json', failure)
        raise
