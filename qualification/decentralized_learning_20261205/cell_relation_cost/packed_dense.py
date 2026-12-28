"""Independent research component for canonical block-diagonal W1 packing.

This does not replace MM3's relation or any Node admission.  The caller supplies
independently replayed operators and an independently admitted context digest.
Each ordered group uses disjoint row, inner and column ranges in the SAME fixed
64-wide W1 relation.  All source inputs, signed outputs and cross padding remain
checked.  A valid component result never consumes a request or grants rewards.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import struct
import sys

from contract_wire import H, canonical, u64, unique
import useful_cell_source_guard_v2 as source_guard
import work_oracle as work


ROOT = Path(__file__).resolve().parents[3]
NAMESPACE = 'pon-mm3-block-diagonal-dense-research-v1'
MAX_OPERATIONS = 12
MAX_BUNDLE_BYTES = 2 * 1024 * 1024
I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
SOURCES = (
    'qualification/decentralized_learning_20261205/cell_relation_cost/packed_dense.py',
    'formal/pon-nakamoto-v1/work_oracle.py',
    'formal/pon-nakamoto-v1/contract_wire.py',
    'formal/pon-nakamoto-v1/useful_cell_source_guard_v2.py',
    'config/pon/work-profile-v1.json',
)
IMPORT_SOURCE = {name: (ROOT / name).read_bytes() for name in SOURCES}


def require(value, code):
    if not value:
        raise ValueError(code)


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def current_identity():
    source_guard.verify_sources(ROOT, IMPORT_SOURCE)
    return {
        'namespace': NAMESPACE,
        'sources': {name: hashlib.sha256(raw).hexdigest() for name, raw in IMPORT_SOURCE.items()},
        'runtime': {'name': sys.implementation.name, 'version': list(sys.version_info[:3])},
        'parameters': {
            'width': work.N, 'noise_rank': work.R, 'prime': work.Q,
            'proof_bytes': work.PROOF_BYTES, 'max_operations': MAX_OPERATIONS,
            'packing': 'ordered-greedy-row-inner-column-disjoint;all-sums-at-most-width',
            'signed': 'unique-centered-residue;strict-double-row-bound-below-prime',
            'padding': 'full-input-equality-and-every-cross-or-unused-output-cell-zero',
        },
    }


def _tensor(value):
    require(type(value) is dict and set(value) == {'dtype', 'shape', 'values'}, 'PACK_TENSOR_FIELDS')
    shape = value['shape']
    require(value['dtype'] == 'i64' and type(shape) is list and len(shape) == 2
            and all(type(v) is int and 1 <= v <= work.N for v in shape), 'PACK_TENSOR_SHAPE')
    data = value['values']
    require(type(data) is list and len(data) == shape[0] * shape[1]
            and all(type(v) is int and I64_MIN <= v <= I64_MAX for v in data), 'PACK_TENSOR_VALUES')
    return {'dtype': 'i64', 'shape': list(shape), 'values': list(data)}


def _operations(operations):
    require(type(operations) is list and 1 <= len(operations) <= MAX_OPERATIONS, 'PACK_OPERATOR_COUNT')
    result, names = [], set()
    for operation in operations:
        require(type(operation) is dict and set(operation) == {'id', 'weight', 'input', 'output'}, 'PACK_OPERATOR_FIELDS')
        name = operation['id']
        require(type(name) is str and re.fullmatch('[a-z][a-z0-9_]{0,63}', name) is not None
                and name not in names, 'PACK_OPERATOR_ID')
        names.add(name)
        weight, source, output = (_tensor(operation[key]) for key in ('weight', 'input', 'output'))
        rows, inner = weight['shape']
        columns, source_inner = source['shape']
        require(inner == source_inner and output['shape'] == [columns, rows], 'PACK_OPERATOR_SHAPE')
        # Python integers are unbounded: no machine-width overflow may shrink
        # this conservative exact row bound before field conversion.
        bounds = [sum(abs(weight['values'][row * inner + k]) *
                      max(abs(source['values'][col * inner + k]) for col in range(columns))
                      for k in range(inner)) for row in range(rows)]
        require(all(2 * value < work.Q for value in bounds), 'PACK_SIGNED_BOUND')
        result.append({'id': name, 'weight': weight, 'input': source,
                       'output': output, 'bounds': bounds})
    return result


def _groups(operations):
    groups, members = [], []
    row_offset = inner_offset = column_offset = 0
    for ordinal, operation in enumerate(operations):
        rows, inner = operation['weight']['shape']
        columns = operation['input']['shape'][0]
        if members and max(row_offset + rows, inner_offset + inner, column_offset + columns) > work.N:
            groups.append(members)
            members = []
            row_offset = inner_offset = column_offset = 0
        members.append({'ordinal': ordinal, 'id': operation['id'], 'rows': rows,
                        'inner': inner, 'columns': columns, 'row_offset': row_offset,
                        'inner_offset': inner_offset, 'column_offset': column_offset})
        row_offset += rows
        inner_offset += inner
        column_offset += columns
    if members:
        groups.append(members)
    return groups


def _tile(operations, members):
    a, b = [0] * work.CELLS, [0] * work.CELLS
    for member in members:
        operation = operations[member['ordinal']]
        ro, io, co = (member[key] for key in ('row_offset', 'inner_offset', 'column_offset'))
        rows, inner, columns = (member[key] for key in ('rows', 'inner', 'columns'))
        for row in range(rows):
            for k in range(inner):
                a[(ro + row) * work.N + io + k] = operation['weight']['values'][row * inner + k] % work.Q
        for col in range(columns):
            for k in range(inner):
                b[(io + k) * work.N + co + col] = operation['input']['values'][col * inner + k] % work.Q
    return {'a': a, 'b': b, 'task': work.task_id(a, b),
            'material': work.field_bytes(a) + work.field_bytes(b)}


def _check_product(operations, members, product):
    require(type(product) is list and len(product) == work.CELLS
            and all(type(v) is int and 0 <= v < work.Q for v in product), 'PACK_PRODUCT_FIELD')
    expected, bounds, occupied = [0] * work.CELLS, [0] * work.CELLS, [False] * work.CELLS
    for member in members:
        operation = operations[member['ordinal']]
        for row in range(member['rows']):
            for col in range(member['columns']):
                slot = (member['row_offset'] + row) * work.N + member['column_offset'] + col
                require(not occupied[slot], 'PACK_OUTPUT_OVERLAP')
                occupied[slot] = True
                expected[slot] = operation['output']['values'][col * member['rows'] + row]
                bounds[slot] = operation['bounds'][row]
    for slot, value in enumerate(product):
        if not occupied[slot]:
            require(value == 0, 'PACK_PRODUCT_PADDING')
        else:
            signed = value - work.Q if 2 * value > work.Q else value
            require(abs(signed) <= bounds[slot], 'PACK_PRODUCT_RANGE')
            require(signed == expected[slot], 'PACK_PRODUCT_MISMATCH')


def _prepare(operations, context_sha256, target, expected_program):
    require(type(context_sha256) is str and re.fullmatch('[0-9a-f]{64}', context_sha256) is not None,
            'PACK_CONTEXT')
    require(type(target) is bytes and len(target) == 32 and target != bytes(32), 'PACK_TARGET')
    program = current_identity()
    # The external identity must bind canonical types, not Python's
    # equality aliases (for example 64 == 64.0 or 1 == True).
    require(type(expected_program) is dict, 'PACK_PROGRAM')
    try:
        expected_program_bytes = canonical(expected_program)
    except (TypeError, ValueError) as error:
        raise ValueError('PACK_PROGRAM') from error
    require(canonical(program) == expected_program_bytes, 'PACK_PROGRAM')
    operations = _operations(operations)
    groups = _groups(operations)
    statement = {'schema': NAMESPACE + '/statement', 'context_sha256': context_sha256,
                 'program_sha256': digest(program), 'operations_sha256': digest(operations),
                 'target': target.hex(), 'groups': groups}
    return operations, groups, digest(statement), program


def _challenge(statement, ordinal, tile, nonce):
    require(type(nonce) is int and 0 <= nonce < (1 << 64), 'PACK_NONCE')
    return H(NAMESPACE + '/challenge', bytes.fromhex(statement), u64(ordinal), tile['task'], u64(nonce))


def prove(operations, context_sha256, target, *, expected_program, max_attempts=1):
    require(type(max_attempts) is int and 1 <= max_attempts <= 64, 'PACK_ATTEMPT_CAP')
    operations, groups, statement, program = _prepare(operations, context_sha256, target, expected_program)
    entries = []
    for ordinal, members in enumerate(groups):
        tile = _tile(operations, members)
        for nonce in range(max_attempts):
            challenge = _challenge(statement, ordinal, tile, nonce)
            proof = work.prove(challenge, tile['a'], tile['b'])
            if H('ticket', challenge, proof[-32:]) <= target:
                break
        else:
            raise ValueError('PACK_SEARCH_EXHAUSTED')
        product = list(struct.unpack('<' + 'I' * work.CELLS, proof[4 + 8 * work.CELLS:-32]))
        _check_product(operations, members, product)
        entries.append({'ordinal': ordinal, 'nonce': nonce, 'proof_hex': proof.hex()})
    raw = canonical({'schema': NAMESPACE + '/bundle', 'statement_sha256': statement, 'tiles': entries})
    require(len(raw) <= MAX_BUNDLE_BYTES, 'PACK_BUNDLE_LIMIT')
    require(current_identity() == program, 'PACK_PROGRAM_CHANGED')
    return raw


def verify(operations, context_sha256, target, bundle, *, expected_program):
    operations, groups, statement, program = _prepare(operations, context_sha256, target, expected_program)
    require(type(bundle) is bytes and 0 < len(bundle) <= MAX_BUNDLE_BYTES, 'PACK_BUNDLE_LIMIT')
    value = json.loads(bundle, object_pairs_hook=unique,
                       parse_constant=lambda _: (_ for _ in ()).throw(ValueError('PACK_JSON')))
    require(canonical(value) == bundle, 'PACK_BUNDLE_CANONICAL')
    require(type(value) is dict and set(value) == {'schema', 'statement_sha256', 'tiles'}
            and value['schema'] == NAMESPACE + '/bundle', 'PACK_BUNDLE_SCHEMA')
    require(value['statement_sha256'] == statement, 'PACK_STATEMENT')
    require(type(value['tiles']) is list and len(value['tiles']) == len(groups), 'PACK_TILE_COUNT')
    for ordinal, (members, entry) in enumerate(zip(groups, value['tiles'])):
        require(type(entry) is dict and set(entry) == {'ordinal', 'nonce', 'proof_hex'}
                and type(entry['ordinal']) is int and entry['ordinal'] == ordinal, 'PACK_TILE_ORDER')
        raw = entry['proof_hex']
        require(type(raw) is str and len(raw) == 2 * work.PROOF_BYTES
                and re.fullmatch('[0-9a-f]+', raw) is not None, 'PACK_PROOF_HEX')
        proof = bytes.fromhex(raw)
        tile = _tile(operations, members)
        require(proof[4:4 + 8 * work.CELLS] == tile['material'], 'PACK_INPUT_MATERIAL')
        challenge = _challenge(statement, ordinal, tile, entry['nonce'])
        _, product = work.verify(challenge, tile['task'], target, proof)
        _check_product(operations, members, product)
    require(current_identity() == program, 'PACK_PROGRAM_CHANGED')
    return {'schema': NAMESPACE + '/verification', 'statement_sha256': statement,
            'operator_count': len(operations), 'complete_w1_transcripts_verified': len(groups),
            'all_operator_outputs_and_cross_padding_checked': True,
            'component_valid': True, 'original_mm3_relation_replaced': False,
            'source_origin_authenticated': False, 'request_consumed': False,
            'native_node_admission': False, 'work_security_qualified': False,
            'model_quality_qualified': False, 'public_reward_eligible': False,
            'production_qualified': False}
