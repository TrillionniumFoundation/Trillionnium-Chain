"""Four frozen real-data functional tasks, explicitly replayed after executor loss."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import resource
import sys
import time
import zipfile
import numpy as np
from threadpoolctl import threadpool_limits, threadpool_info

SOURCE=Path('/workspace/scratch/05110bb45cdf/pft_continuation/chain')
DIGITS=Path('/tmp/pft_continuation_05110_results/digits_v1')
PERSIST=Path(__file__).resolve().parent
OUTPUT=Path('/tmp/pft_continuation_05110_results/chain_recovery_replay')
BASE=DIGITS/'sources/gaussian_decoupling_field.py'
FEEDBACK=Path('/workspace/scratch/05110bb45cdf/pft_continuation/private_ci/tools/parameter_field/gaussian_feedback_fbsde.py')
MODE='recovery_replay_after_executor_loss'
sys.path.insert(0,str(SOURCE/'scripts'))
import pft_field_task_v1 as api

EXPECTED={
 'digits_source.csv.gz':'09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22',
 'encoder.json':'35e0035565c6a4ab77f7588aa1c0772dc2489e230ed38134a81c45a995de9500',
 'split.json':'afb75c181ea4ea95ff69850b322fa7ab03abecb3901149da787f1374d9225bce',
 'selected_field.json':'ec1fef79dca1b986313300847f80707a0ea186d686ae1fee793d5628020d07d0',
 'protocol.json':'991d2f5535951f6c6eee5bdd48fcf567c57751b0ebeaa25b7968b93b79e217e4',
 'sources/gaussian_decoupling_field.py':'a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad'}
FEEDBACK_SHA='c5c7bca9507cb5e6d3a8b549a82cbb30147bca05e5f09bfe063c7771245b9d02'


def write(path,raw):
    with path.open('xb') as target:target.write(raw)


def save(path,value):write(path,api.canonical(value))


def archive_stage(folder):
    with zipfile.ZipFile(PERSIST/'artifacts_recovery_replay.zip','a',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for path in sorted(folder.iterdir()):
            if path.is_file():archive.write(path,str(path.relative_to(OUTPUT)))


def run_task(name,kind,family,payloads):
    folder=OUTPUT/name;folder.mkdir()
    for key,raw in payloads.items():write(folder/(key+'.json'),raw)
    original=api.decode(payloads[{'FieldEvaluate':'field','FieldUpdate':'parent'}[kind]])
    base=original['base_field'] if family==api.FEEDBACK_FAMILY else original
    profile,inputs,_outputs,_bindings,objective=api.CONTRACTS[family,kind]
    bindings={key:api.sha(raw) for key,raw in payloads.items()}
    manifest=dict(schema=api.MANIFEST_SCHEMA,protocol_sha256=api.PROTOCOL_SHA256,
      task_id=api.sha(api.canonical({'name':name,'bindings':bindings})),task_kind=kind,family=family,numeric_profile=profile,
      input_semantics=inputs,output_semantics='full_u_at_t_x',objective=objective,
      domain=dict(state_dimension=len(base['centers'][0]),output_dimension=len(base['readout'][0]),time_interval=[0.,base['T']]),
      bindings=bindings,budget=dict(max_rows=1024,max_parameters=32768,max_work_terms=64000000),
      producer_code_sha256=EXPECTED['sources/gaussian_decoupling_field.py'])
    if family==api.FEEDBACK_FAMILY:manifest['feedback_code_sha256']=FEEDBACK_SHA
    raw_manifest=api.canonical(manifest);expected=api.sha(raw_manifest)
    write(folder/'manifest.json',raw_manifest)
    save(folder/'commission_expectation.json',dict(observation_kind=MODE,manifest_sha256=expected,
      source='caller expectation retained before recovery replay; no new paid commission'))
    start=time.perf_counter();task=api.validate_task(raw_manifest,expected,payloads);admitted=time.perf_counter()
    result=api.execute_task(task,BASE,FEEDBACK if family==api.FEEDBACK_FAMILY else None);produced=time.perf_counter()
    write(folder/'result.json',result);report=api.verify_result(task,result);verified=time.perf_counter()
    save(folder/'independent_readback.json',report)
    measurement=dict(observation_kind=MODE,reconstructed_original_log=False,task_id=manifest['task_id'],manifest_sha256=expected,
      task_kind=kind,family=family,validation_seconds=admitted-start,producer_seconds=produced-admitted,
      independent_readback_seconds=verified-produced,input_bytes={key:len(raw) for key,raw in payloads.items()},result_bytes=len(result),
      process_prefix_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
      status=report['scientific_result']['status'],metrics=report['scientific_result']['metrics'],
      actual_consumer_use=report['actual_consumer_use'],native_payment=report['native_payment'],additional_consensus_credit=0)
    save(folder/'measurement.json',measurement);save(PERSIST/(name+'_measurement_recovery_replay.json'),measurement)
    archive_stage(folder);print(json.dumps({'completed':name,**measurement}),flush=True)
    return api.decode(result),measurement


def main():
    OUTPUT.mkdir(parents=True, exist_ok=False)
    identities = {}
    for name, expected in EXPECTED.items():
        raw = (DIGITS/name).read_bytes()
        actual = api.sha(raw)
        if actual != expected:
            raise ValueError('FROZEN_INPUT_CHANGED: '+name)
        identities[name] = dict(bytes=len(raw), sha256=actual)
    if api.sha(FEEDBACK.read_bytes()) != FEEDBACK_SHA:
        raise ValueError('FEEDBACK_SOURCE_CHANGED')
    encoder = api.decode((DIGITS/'encoder.json').read_bytes())
    split = api.decode((DIGITS/'split.json').read_bytes())
    field_raw = (DIGITS/'selected_field.json').read_bytes()
    field = api.decode(field_raw)
    train_ids = split['row_ids']['train']
    validation_ids = split['row_ids']['validation'][:4]
    if len(train_ids) != 1000 or len(validation_ids) != 4:
        raise ValueError('FROZEN_SPLIT_SHAPE')
    if not (encoder['schema'] == 'hepta.digits.pca32.encoder.v1'
            and encoder['apply_formula'] == '((pixels / 16) - mean) @ components.T'
            and encoder['input_pixel_divisor'] == 16 and encoder['whiten'] is False):
        raise ValueError('FROZEN_ENCODER_SEMANTICS')
    mean = np.asarray(encoder['mean'], dtype=np.float64)
    components = np.asarray(encoder['components'], dtype=np.float64)
    if mean.shape != (64,) or components.shape != (32, 64):
        raise ValueError('FROZEN_ENCODER_SHAPE')
    lines = gzip.decompress((DIGITS/'digits_source.csv.gz').read_bytes()).splitlines()
    # Only train labels are parsed. Validation and held-out labels remain unused.
    train_parts = [lines[i].split(b',') for i in train_ids]
    train_pixels = [[int(v) for v in row[:64]] for row in train_parts]
    train_labels = np.asarray([int(row[64]) for row in train_parts], dtype=np.int64)
    validation_pixels = [[int(v) for v in lines[i].split(b',')[:64]] for i in validation_ids]
    pixels = np.asarray(train_pixels + validation_pixels, dtype=np.float64)
    if pixels.shape != (1004, 64) or not np.isfinite(pixels).all() or np.min(pixels) < 0 or np.max(pixels) > 16:
        raise ValueError('FROZEN_PIXEL_SHAPE_OR_RANGE')
    if train_labels.shape != (1000,) or np.min(train_labels) < 0 or np.max(train_labels) > 9:
        raise ValueError('TRAIN_LABEL_SHAPE_OR_RANGE')
    started = time.perf_counter()
    with threadpool_limits(limits=1):
        encoded = ((pixels / 16.0) - mean) @ components.T
        train_x, validation_x = encoded[:1000], encoded[1000:]
        targets = np.eye(10, dtype=np.float64)[train_labels]
        encoder_receipt = dict(observation_kind=MODE, reconstructed_original_log=False,
            dataset_sha256=EXPECTED['digits_source.csv.gz'], encoder_sha256=EXPECTED['encoder.json'],
            split_sha256=EXPECTED['split.json'], apply_formula=encoder['apply_formula'],
            train_row_ids=train_ids, validation_row_ids=validation_ids,
            train_labels_parsed=1000, validation_labels_parsed=0, test_labels_parsed=0,
            encoder_refits=0, model_selection_runs=0, model_quality_evaluations=0,
            validation_pixels=validation_pixels, native_threadpools=threadpool_info(),
            encoded_training_sha256=api.sha(api.canonical(train_x.tolist())),
            encoded_validation_sha256=api.sha(api.canonical(validation_x.tolist())))
        save(PERSIST/'encoder_receipt_recovery_replay.json', encoder_receipt)
        query_raw = api.canonical(dict(schema='trnm.pft.gaussian-query.v1', t=0.0, x=validation_x.tolist()))
        measurements = []
        evaluated, measurement = run_task('01_evaluate_selected', 'FieldEvaluate', api.GAUSSIAN_FAMILY,
            dict(field=field_raw, query=query_raw))
        measurements.append(measurement)
        parent = deepcopy(field)
        parent['readout'] = np.zeros_like(np.asarray(field['readout'], dtype=np.float64)).tolist()
        sample_ids = [api.sha(api.canonical(dict(source_sha256=EXPECTED['digits_source.csv.gz'], row_id=i))) for i in train_ids]
        pairs = dict(schema='trnm.pft.paired-readout-data.v1', source_sha256=EXPECTED['digits_source.csv.gz'],
            sample_ids=sample_ids, x=train_x.tolist(), y=targets.tolist(), ridge=1e-8,
            fit_time=0.0, fit_policy='weighted-ridge-fixed-basis-with-declared-protection-v1',
            sample_weights=None, protected_x=None)
        updated, measurement = run_task('02_update_train1000', 'FieldUpdate', api.GAUSSIAN_FAMILY,
            dict(parent=api.canonical(parent), pairs=api.canonical(pairs), query=query_raw))
        measurements.append(measurement)
        candidate = updated['value']['field']
        difference = float(np.max(np.abs(np.asarray(candidate['readout']) - np.asarray(field['readout']))))
        selected_scale = float(np.max(np.abs(np.asarray(field['readout']))))
        limit = 1e-9 + 1e-10 * selected_scale
        comparison = dict(observation_kind=MODE, reconstructed_original_log=False,
            compared_to='frozen pretest selected artifact; no reselection',
            readout_max_absolute_difference=difference, readout_comparison_limit=limit,
            readout_within_declared_comparison_limit=difference <= limit,
            candidate_canonical_sha256=api.sha(api.canonical(candidate)),
            selected_canonical_sha256=api.sha(api.canonical(field)),
            entire_canonical_artifact_identical=api.canonical(candidate) == api.canonical(field),
            validation_semantic_max_absolute_difference=float(np.max(np.abs(
                np.asarray(updated['value']['point_values']['semantic_u']) - np.asarray(evaluated['value']['semantic_u'])))),
            evaluated_test_labels=False, model_quality_evaluated=False)
        save(PERSIST/'candidate_comparison_recovery_replay.json', comparison)
        if difference > limit:
            raise ValueError('REPLAY_CANDIDATE_DIFF_EXCEEDS_DECLARED_COMPARISON_LIMIT')
        feedback_matrix = np.zeros((32, 10), dtype=np.float64)
        for i in range(10):
            feedback_matrix[i, i] = 0.05
        feedback = dict(schema=api.FEEDBACK_SCHEMA, family=api.FEEDBACK_FAMILY,
            numeric_profile=api.FEEDBACK_PROFILE, base_field=field, feedback_matrix=feedback_matrix.tolist())
        _feedback_result, measurement = run_task('03_evaluate_feedback', 'FieldEvaluate', api.FEEDBACK_FAMILY,
            dict(field=api.canonical(feedback), query=query_raw))
        measurements.append(measurement)
        protected_pairs = dict(pairs, sample_ids=sample_ids[:64], x=train_x[:64].tolist(),
            y=targets[:64].tolist(), protected_x=validation_x[:2].tolist())
        _protected, measurement = run_task('04_update_protected64', 'FieldUpdate', api.GAUSSIAN_FAMILY,
            dict(parent=field_raw, pairs=api.canonical(protected_pairs), query=query_raw))
        measurements.append(measurement)
        elapsed = time.perf_counter() - started
    summary = dict(observation_kind=MODE, reconstructed_original_log=False, status='passed',
        source_remote_commit='34dcceb80775f9ddaab6720c6c48ba501ee3ee34',
        runner_sha256=api.sha(Path(__file__).read_bytes()), profile_sha256=api.PROTOCOL_SHA256,
        input_identities=identities, feedback_code_sha256=FEEDBACK_SHA,
        shapes=dict(basis=128, state=32, semantic_output=10, training_rows=1000,
            validation_queries=4, protected_update_training_rows=64, protected_anchor_rows=2),
        tasks=measurements, candidate_comparison=comparison,
        train_labels_parsed=1000, validation_labels_parsed=0, test_labels_parsed=0,
        encoder_refits=0, model_selection_runs=0, model_quality_evaluations=0,
        funded_transactions=0, actual_consumer_use='not-observed', native_payment='not-observed',
        additional_consensus_credit=0, production_activation=False,
        recovery_replay_wall_seconds=elapsed,
        cost_scope='encoding and four complete tasks including artifact writes/compression; imports and final receipt writes excluded',
        process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(PERSIST/'summary_recovery_replay.json', summary)
    print(json.dumps({'summary': summary}), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        failure = dict(observation_kind=MODE, reconstructed_original_log=False,
            status='failed', error_type=type(error).__name__, message=str(error))
        failure_path = PERSIST/'FAILURE_recovery_replay.json'
        if not failure_path.exists():
            save(failure_path, failure)
        raise
