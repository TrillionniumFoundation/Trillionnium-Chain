#!/usr/bin/env python3
"""Paired MM3 full replay observations with original and packed dense proofs.

The packed arm is an explicitly separate research witness.  It replays the
unchanged original model, preprocessing, training, state, output and segments;
it is not accepted by the original MM3 verifier or a native Node.  Costs include
packing, full scalar replay, source checks and canonical witness construction.
"""
import copy
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'formal/pon-nakamoto-v1'))
from contract_wire import canonical
import useful_cell_multimodal_execution_v3 as execution
import useful_cell_multimodal_relation_v3 as relation
from qualification.decentralized_learning_20261205.cell_relation_cost import packed_dense as packed
from test_useful_cell_multimodal_execution_v3 import (
    audio_part, image_part, inputs_fixture, multimodal_model, state_fixture,
    text_part, training_fixture,
)

NAMESPACE = 'pon-mm3-packed-cost-witness-research-v1'
DRIVER_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def timed(action):
    wall, cpu = time.monotonic_ns(), time.process_time_ns()
    value = action()
    return value, {'wall_ns': time.monotonic_ns() - wall,
                   'process_cpu_ns': time.process_time_ns() - cpu}


def put(path, value):
    raw = value if isinstance(value, bytes) else canonical(value)
    with path.open('xb') as stream:
        stream.write(raw)
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def context(raw, before, expected):
    # The original owner-frozen contract binds source program, all raw inputs,
    # full model, policy and consumer scope. None is selected from the new proof.
    return packed.digest({'schema': NAMESPACE + '/context', 'driver_sha256': DRIVER_SHA256,
                          'original_contract_hex': raw.hex(), 'before': before,
                          'owner_expected': expected})


def prove_packed(raw, model, inputs, before, expected, program):
    original_program = relation.current_identity()
    value = relation._bound_contract(raw, model, inputs, before, original_program)
    result = execution.execute(model, inputs, before, value['policy'])
    bundle = packed.prove(result['operations'], context(raw, before, expected),
                          bytes.fromhex(value['proof']['target']), expected_program=program)
    cid = relation.contract_id(raw)
    segments = relation._segments(cid, result)
    witness = canonical({'schema': NAMESPACE, 'model': model, 'inputs': inputs,
                         'dense_bundle': json.loads(bundle), 'segments': segments,
                         'after_model': result['after_model']})
    if relation.current_identity() != original_program:
        raise ValueError('COMPARE_ORIGINAL_PROGRAM_CHANGED')
    return {'witness': witness, 'after_state': result['after_state'],
            'after_model': result['after_model'],
            'output': relation._output(value, cid, result, segments)}


def verify_packed(raw, before, proof, expected, program):
    value, owner = relation._expected(raw, before, expected)
    before = execution.validate_state(owner['before_state'])
    original_program = relation.current_identity()
    for name in ('program_sha256', 'parameters_sha256'):
        if original_program[name] != owner[name]:
            raise ValueError('COMPARE_EXPECTED_PROGRAM')
    witness = relation.strict_json(proof['witness'], relation.WITNESS_LIMIT, 'COMPARE_WITNESS')
    if (type(witness) is not dict or set(witness) !=
            {'schema', 'model', 'inputs', 'dense_bundle', 'segments', 'after_model'}
            or witness['schema'] != NAMESPACE):
        raise ValueError('COMPARE_WITNESS_FIELDS')
    relation._bound_contract(raw, witness['model'], witness['inputs'], before, original_program)
    result = execution.execute(witness['model'], witness['inputs'], before, value['policy'])
    checked = packed.verify(result['operations'], context(raw, before, owner),
                            bytes.fromhex(value['proof']['target']), canonical(witness['dense_bundle']),
                            expected_program=program)
    segments = relation._segments(owner['contract_id'], result)
    for actual, wanted in (
        (proof['after_state'], result['after_state']),
        (witness['after_model'], result['after_model']),
        (proof['after_model'], result['after_model']),
        (witness['segments'], segments),
        (proof['output'], relation._output(value, owner['contract_id'], result, segments)),
    ):
        if canonical(actual) != canonical(wanted):
            raise ValueError('COMPARE_COMPLETE_MM3_REPLAY')
    if relation.current_identity() != original_program:
        raise ValueError('COMPARE_ORIGINAL_PROGRAM_CHANGED')
    return {**checked, 'original_full_model_and_segments_replayed': True,
            'training_step_replayed': value['policy']['training'] is not None,
            'before_model_artifact': execution.artifact(witness['model']),
            'after_model_artifact': execution.artifact(result['after_model'])}


def case(directory, name, count, train):
    directory.mkdir()
    model = multimodal_model()
    inputs = [inputs_fixture(text_part(), image_part(), audio_part(), identity=index + 1)[0]
              for index in range(count)]
    before = state_fixture(model)
    policy = execution.default_policy(count)
    if train:
        policy['training'] = training_fixture('head_bias', denominator=32)
    parent = {'network': '31' * 32, 'parent_id': '32' * 32,
              'parent_state_root': '33' * 32, 'block_height': 41,
              'consensus_time_ms': 1500}
    original_program, program = relation.current_identity(), packed.current_identity()
    raw, freeze_time = timed(lambda: relation.freeze_contract(
        model, inputs, before, policy=policy, consumer='arithmetic-packed-cost-owner',
        allowed_use='research/cost-only', request_id='44' * 32, issued_at_ms=1000,
        deadline_ms=2000, parent_context=parent, target='ff' * 32))
    expected = {'contract_id': relation.contract_id(raw),
                'program_sha256': original_program['program_sha256'],
                'parameters_sha256': original_program['parameters_sha256'],
                'before_state': copy.deepcopy(before), 'consumer': 'arithmetic-packed-cost-owner',
                'allowed_use': 'research/cost-only', 'request_id': '44' * 32,
                'candidate_artifact': execution.artifact(model),
                'inputs_sha256': hashlib.sha256(canonical(inputs)).hexdigest(),
                'parent_context': copy.deepcopy(parent)}
    material = {filename: put(directory / filename, value) for filename, value in (
        ('model.json', model), ('inputs.json', inputs), ('before.json', before),
        ('policy.json', policy), ('contract.json', raw), ('owner-expected.json', expected),
        ('packed-program.json', program), ('original-program.json', original_program),
    )}
    samples, fingerprints = [], {}
    for repetition in range(3):
        sample = {'repetition': repetition, 'order': ['original', 'packed'] if repetition != 1 else ['packed', 'original']}
        proofs, verifications = {}, {}
        _, sample['direct_execution'] = timed(lambda: execution.execute(model, inputs, before, policy))
        for arm in sample['order']:
            if arm == 'original':
                proof, prove_time = timed(lambda: relation.prove_reference(raw, model, inputs, before, max_attempts=1))
                verified, verify_time = timed(lambda: relation.verify_historical_relation(
                    raw, before, proof['output'], proof['after_state'], proof['witness'], expected=expected))
            else:
                proof, prove_time = timed(lambda: prove_packed(raw, model, inputs, before, expected, program))
                verified, verify_time = timed(lambda: verify_packed(raw, before, proof, expected, program))
            proofs[arm], verifications[arm] = proof, verified
            sample[arm] = {'prove': prove_time, 'verify': verify_time,
                           'witness_bytes': len(proof['witness']),
                           'w1_transcripts': verified['complete_w1_transcripts_verified']}
            fingerprint = hashlib.sha256(proof['witness']).hexdigest()
            if arm not in fingerprints:
                fingerprints[arm] = fingerprint
                material[arm + '-witness.json'] = put(directory / (arm + '-witness.json'), proof['witness'])
                material[arm + '-verification.json'] = put(directory / (arm + '-verification.json'), verified)
            elif fingerprints[arm] != fingerprint:
                raise ValueError('COMPARE_REPEATED_WITNESS_CHANGED')
        for field in ('output', 'after_state', 'after_model'):
            if canonical(proofs['original'][field]) != canonical(proofs['packed'][field]):
                raise ValueError('COMPARE_ARMS_DISAGREE_' + field)
        samples.append(sample)
    # Original relation remains a separate owner. A fresh packed witness is not
    # accepted just because all actual model outputs happen to agree.
    try:
        relation.verify_historical_relation(raw, before, proofs['packed']['output'],
            proofs['packed']['after_state'], proofs['packed']['witness'], expected=expected)
    except ValueError as error:
        old_refusal = str(error)
    else:
        raise ValueError('COMPARE_ORIGINAL_ACCEPTED_PACKED_NAMESPACE')
    for field in ('output', 'after_state', 'after_model'):
        material[field + '.json'] = put(directory / (field + '.json'), proofs['original'][field])
    medians = {arm: {stage: statistics.median(sample[arm][stage]['wall_ns'] for sample in samples)
                     for stage in ('prove', 'verify')} for arm in ('original', 'packed')}
    return {'case': name, 'rows': count, 'training_enabled': train,
            'model_changed': model != proofs['original']['after_model'],
            'all_original_outputs_states_models_equal': True,
            'original_verifier_rejects_packed_witness': old_refusal,
            'freeze_contract': freeze_time, 'samples': samples, 'material': material,
            'median_wall_ns': medians,
            'median_wall_ratio_original_over_packed': {
                stage: {'numerator_ns': medians['original'][stage],
                        'denominator_ns': medians['packed'][stage]} for stage in ('prove', 'verify')},
            'quality_gain_measured': False, 'consensus_work_credit_equivalence_established': False}


def main():
    if len(sys.argv) != 2:
        raise SystemExit('usage: compare_packing.py NEW_OUTPUT_DIRECTORY')
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=False)
    source = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
    report = {'schema': NAMESPACE + '/observation', 'source_commit': source,
              'driver_sha256': DRIVER_SHA256, 'python': sys.version, 'platform': platform.platform(),
              'cases': [], 'status': 'RUNNING', 'native_node_execution': False,
              'held_out_quality_measured': False, 'public_reward_eligible': False,
              'scope': 'Three generated arithmetic fixtures, three repetitions each with alternating arm order. Full unchanged MM3 semantics replayed in both arms, fresh packed witness namespace, original target ff and historical time. No zero-knowledge/succinctness/work-hardness/production claim.'}
    put(output / 'driver.py', Path(__file__).read_bytes())
    started = time.monotonic_ns()
    try:
        for name, rows, train in (('one_forward', 1, False), ('one_training', 1, True), ('four_training', 4, True)):
            observed = case(output / name, name, rows, train)
            put(output / name / 'case-report.json', observed)
            report['cases'].append(observed)
        report['status'] = 'COMPLETED'
    except Exception as error:
        report.update(status='FAILED', error_type=type(error).__name__, error=str(error))
        raise
    finally:
        report['wall_ns'] = time.monotonic_ns() - started
        put(output / 'report.json', report)
    print(json.dumps({'status': report['status'], 'wall_ns': report['wall_ns'], 'cases': len(report['cases'])}))


if __name__ == '__main__':
    main()
