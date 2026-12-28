#!/usr/bin/env python3
"""Independent encoding vectors; no Node, model, ledger or native execution."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = 'pon-cell-stateful-native-int257-v1'
BOUND = 'pon-native-cell-task-computation-dev-v1'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def digest(domain, *parts):
    tag = domain.encode('ascii')
    framed = b'TRNM-PON1\0' + len(tag).to_bytes(2, 'little') + tag
    for part in parts:
        framed += len(part).to_bytes(4, 'little') + part
    return hashlib.sha256(framed).hexdigest()


def vectors():
    oracle = json.loads((ROOT / 'trillionnium/crates/trnm-pon-node/tests/data/cell_native_v1_oracle.json').read_bytes())
    owner = next(case['admission'] for case in oracle['cases'] if case['name'] == 'tool_proposal')
    model = digest(BASE + '/model', canonical(owner['model']))
    assert model == owner['before']['model_artifact']
    commitments = {
        'request': hashlib.sha256(canonical(owner)).hexdigest(),
        'model': model,
        'input': digest(BOUND + '/input', canonical(owner['inputs'])),
        'output_spec': digest(BOUND + '/output-spec', canonical({
            'cell_profile': BASE, 'claim_schema': BOUND + '/claim',
            'result': ['output', 'after_state', 'after_model', 'segment_root']})),
        'qualified_work': digest(BOUND + '/qualified-work', canonical({
            'cell_profile': BASE, 'work_target': owner['work_target'],
            'full_w1_proofs': 5, 'verification': 'full-replay'})),
        'evaluation_protocol': digest(BOUND + '/evaluation-protocol', canonical({
            'cell_profile': BASE, 'input_profile': owner['input_profile'], 'policy': owner['policy']})),
    }
    # Six fixed Hash fields, followed by Borsh Contribution discriminant 1
    # and its exact little-endian u64 training_cpu_ns/parameter_bytes fields.
    binding = b''.join(bytes([i]) * 32 for i in range(1, 7))
    binding += b'\1' + (10).to_bytes(8, 'little') + (20).to_bytes(8, 'little')
    def anchor(block, state, height):
        return {'network': [8] * 32, 'parameters': [9] * 32, 'genesis': [10] * 32,
                'block': [block] * 32, 'state_root': [state] * 32,
                'height': height, 'generation': height}
    context = {'binding_hex': binding.hex(), 'original_reservation': anchor(11, 13, 1),
               'original_begin': anchor(12, 14, 2)}
    return {'schema': BOUND + '/encoding-vectors', 'case': 'tool_proposal',
            'commitments': commitments, 'context': context,
            'native_context': digest(BOUND + '/native-context', canonical(context)),
            'native_execution': False, 'production_activation': False}


if __name__ == '__main__':
    print(canonical(vectors()).decode('ascii'))
