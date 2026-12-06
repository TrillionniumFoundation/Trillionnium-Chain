#!/usr/bin/env python3
"""Bounded cost observation of the existing 2,551-parameter MM3 reference.

Explicit arithmetic fixtures, three repetitions each.  No network, GPU,
training-quality benchmark, paid owner, native Node or production qualification.
Timing includes each named public Python call and does not isolate arithmetic.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'formal/pon-nakamoto-v1'))
from contract_wire import canonical
import useful_cell_multimodal_execution_v3 as execution
import useful_cell_multimodal_relation_v3 as relation
import work_oracle as work
from test_useful_cell_multimodal_execution_v3 import (
    audio_part, image_part, inputs_fixture, multimodal_model, state_fixture,
    text_part, training_fixture,
)


def timed(action):
    wall, cpu = time.monotonic_ns(), time.process_time_ns()
    result = action()
    return result, {'wall_ns': time.monotonic_ns() - wall,
                    'process_cpu_ns': time.process_time_ns() - cpu}


def write(path, value):
    raw = value if isinstance(value, bytes) else canonical(value)
    with path.open('xb') as stream:
        stream.write(raw)
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def run_case(output, name, training_denominator):
    model = multimodal_model()
    inputs = inputs_fixture(text_part(), image_part(), audio_part())
    before = state_fixture(model)
    policy = execution.default_policy(1)
    if name == 'head_bias_training':
        policy['training'] = training_fixture('head_bias', denominator=training_denominator)
    parent = {'network': '31' * 32, 'parent_id': '32' * 32,
              'parent_state_root': '33' * 32, 'block_height': 41,
              'consensus_time_ms': 1500}
    program = relation.current_identity()
    raw, freeze_time = timed(lambda: relation.freeze_contract(
        model, inputs, before, policy=policy, consumer='arithmetic-cost-owner',
        allowed_use='research/cost-only', request_id='44' * 32,
        issued_at_ms=1000, deadline_ms=2000, parent_context=parent, target='ff' * 32))
    expected = {
        'contract_id': relation.contract_id(raw),
        'program_sha256': program['program_sha256'],
        'parameters_sha256': program['parameters_sha256'],
        'before_state': copy.deepcopy(before), 'consumer': 'arithmetic-cost-owner',
        'allowed_use': 'research/cost-only', 'request_id': '44' * 32,
        'candidate_artifact': execution.artifact(model),
        'inputs_sha256': hashlib.sha256(canonical(inputs)).hexdigest(),
        'parent_context': copy.deepcopy(parent),
    }
    directory = output / name
    directory.mkdir()
    material = {
        'model.json': model, 'inputs.json': inputs, 'before.json': before,
        'policy.json': policy, 'contract.json': raw, 'owner-expected.json': expected,
    }
    files = {filename: write(directory / filename, value)
             for filename, value in material.items()}
    samples = []
    first = None
    for repetition in range(3):
        direct, direct_time = timed(lambda: execution.execute(model, inputs, before, policy))
        proof, prove_time = timed(lambda: relation.prove_reference(
            raw, model, inputs, before, max_attempts=1))
        verified, verify_time = timed(lambda: relation.verify_historical_relation(
            raw, before, proof['output'], proof['after_state'], proof['witness'],
            expected=expected))
        if not verified['relation_valid'] or verified['public_reward_eligible']:
            raise ValueError('unexpected verification/authority result')
        if proof['after_model'] != direct['after_model'] or proof['after_state'] != direct['after_state']:
            raise ValueError('proof/direct state differs')
        stable = {
            'proof': hashlib.sha256(proof['witness']).hexdigest(),
            'direct': hashlib.sha256(canonical(direct)).hexdigest(),
            'verification': hashlib.sha256(canonical(verified)).hexdigest(),
        }
        if first is None:
            first = stable
            for filename, value in (
                ('witness.json', proof['witness']), ('output.json', proof['output']),
                ('after.json', proof['after_state']), ('after-model.json', proof['after_model']),
                ('verification.json', verified), ('direct-execution.json', direct),
            ):
                files[filename] = write(directory / filename, value)
        elif stable != first:
            raise ValueError('repeated fixed-fixture output changed')
        samples.append({
            'repetition': repetition, 'direct_execution': direct_time,
            'prove_reference': prove_time, 'verify_historical_relation': verify_time,
            'work_attempts': proof['work_attempts'], 'output_sha256': stable,
        })
    operations = []
    for operation in direct['operations']:
        rows, width = operation['weight']['shape']
        batch, input_width = operation['input']['shape']
        if width != input_width:
            raise ValueError('dense shape mismatch')
        operations.append({
            'id': operation['id'], 'weight_shape': [rows, width],
            'input_shape': [batch, width], 'dense_scalar_products': rows * width * batch,
            'padded_w1_width': work.N,
            'padded_dense_product_slots': work.N ** 3,
        })
    return {
        'case': name, 'fixture_kind': 'generated arithmetic, no quality labels from real tasks',
        'parameter_count': sum(len(value) for value in model['parameters'].values()),
        'rows': len(inputs), 'forward_dense_operations': operations,
        'forward_dense_scalar_products': sum(row['dense_scalar_products'] for row in operations),
        'padded_dense_product_slots': len(operations) * work.N ** 3,
        'padding_counts_exclude_noise_and_transcript_work': True,
        'padding_counts_are_not_a_verifier_cost_lower_bound': True,
        'binary_w1_proof_bytes': len(operations) * work.PROOF_BYTES,
        'witness_bytes': len(proof['witness']),
        'model_changed': model != proof['after_model'], 'training_policy': policy['training'],
        'freeze_contract': freeze_time, 'samples': samples, 'material': files,
        'program': program, 'verification': verified,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--case', choices=('both', 'forward', 'head_bias_training'), default='both')
    parser.add_argument('--training-denominator', type=int, choices=(32, 256), default=256)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output / 'driver.py', Path(__file__).read_bytes())
    source = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
    report = {
        'schema': 'trnm-mm3-reference-cost-observation-20261205-v1',
        'source_commit': source, 'python': sys.version,
        'platform': platform.platform(), 'machine': platform.machine(),
        'run_script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'fixture_source_sha256': hashlib.sha256((ROOT / 'formal/pon-nakamoto-v1/test_useful_cell_multimodal_execution_v3.py').read_bytes()).hexdigest(),
        'status': 'RUNNING', 'cases': [], 'native_execution': False,
        'selected_case': args.case, 'training_denominator': args.training_denominator,
        'quality_benchmark': False, 'work_security_qualified': False,
        'useful_learning_reward_qualified': False,
        'public_network_qualified': False,
        'scope': 'Sequential Python reference calls including validation, copying, hashing and serialization; same fixed inputs repeated. No original Host, fee, GPU, held-out utility or permissionless qualification.',
    }
    started = time.monotonic_ns()
    try:
        names = ('forward', 'head_bias_training') if args.case == 'both' else (args.case,)
        for name in names:
            report['cases'].append(run_case(args.output, name, args.training_denominator))
        report['status'] = 'COMPLETED'
    except Exception as error:
        report.update(status='FAILED', error_type=type(error).__name__, error=str(error))
        raise
    finally:
        report['wall_ns'] = time.monotonic_ns() - started
        write(args.output / 'report.json', report)
    print(json.dumps({'status': report['status'], 'wall_ns': report['wall_ns'],
                      'cases': len(report['cases'])}))


if __name__ == '__main__':
    main()
