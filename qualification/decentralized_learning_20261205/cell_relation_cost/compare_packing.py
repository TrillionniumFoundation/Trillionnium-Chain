"""Explicit MM3 full-replay controls for the separate packed research witness.

Retains the original context, prove and verify functions, with no benchmark
runner, timing claims, native admission, payment, or production authority.
The original historical verifier and model are unchanged.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'formal/pon-nakamoto-v1'))
from contract_wire import canonical
import useful_cell_multimodal_execution_v3 as execution
import useful_cell_multimodal_relation_v3 as relation
from qualification.decentralized_learning_20261205.cell_relation_cost import packed_dense as packed

NAMESPACE = 'pon-mm3-packed-cost-witness-research-v1'
DRIVER_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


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
