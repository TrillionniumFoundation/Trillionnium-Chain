"""Actual model admission histories and refusal/ownership counterexamples.

Accepted mutations and result bytes come from the complete original producer.
The corpus creates inputs and expected observations; it does not derive models.
"""
from __future__ import annotations

from hia.platform.execution_state.cases import ABSENT, History, patch_bytes


def admission_histories(produced: list[dict]) -> list[dict]:
    eligible = [row for row in produced if row['actual_admit']]
    if len(eligible) != 20:
        raise ValueError('Complete original admission producer roster differs')
    by_name = {row['name']: row for row in produced}
    result = []

    def request(row):
        return bytes.fromhex(row['context_hex'] + row['witness_hex'])

    def height(row):
        return int.from_bytes(bytes.fromhex(row['witness_hex'])[234:242], 'little') * 128

    def admit(h, row, state='s', status=0, payload=None, at=None, exact=False, stable=False):
        expected = {'status': status}
        if status:
            expected['data_hex'] = ''
        elif exact:
            expected['data_hex'] = row['admission_result_hex']
        h.step('model.admit', a=state, data=request(row) if payload is None else payload,
               arg=height(row) if at is None else at, expect=expected)
        if stable:
            h.steps[-1]['query_allocations'] = 'unchanged'

    def finish(h):
        case = h.finish()
        case['schema'] = 'trnm.model-state-history.v1'
        result.append(case)

    for row in eligible:
        if row['admitted_state'] is None or not row['admission_result_hex']:
            raise ValueError('Actual original mutation/result is missing')
        h = History('admit-original-produced-' + row['name'])
        h.state('s', row['state'])
        admit(h, row, exact=True)
        h.export('s', row['admitted_state'])
        h.step('state.root', a='s')
        admit(h, row, status=1045, stable=True)
        h.export('s', row['admitted_state'])
        h.step('state.clone', a='s', label='clone')
        h.step('state.drop', a='s')
        admit(h, row, state='clone', status=1045, stable=True)
        h.export('clone', row['admitted_state'])
        finish(h)

    for name in ('zero-base', 'release-mixed', 'graph-only', 'actual-genesis'):
        row = by_name[name]
        initial, admitted = row['state'], row['admitted_state']
        writes = {key: value for key, value in admitted.items() if key not in initial or value != initial[key]}
        parent_prefix = next(key[:-4] for key in initial if key.endswith(':meta'))
        candidate_prefix = next(key[:-4] for key in writes if key.endswith(':meta'))
        reads = {'model:current': initial['model:current']}
        release = 'release:' + initial['model:current']
        if release in initial:
            reads[release] = initial[release]
        for key in writes:
            reads[key] = initial.get(key, ABSENT)
        scans = {parent_prefix.replace('v3:', 'v2:'): {},
                 parent_prefix: {key: value for key, value in initial.items() if key.startswith(parent_prefix)},
                 candidate_prefix: {}}
        h = History('admit-view-complete-patch-' + name)
        h.state('s', initial)
        h.step('state.clone', a='s', label='concurrent')
        h.step('view.new', a='s', label='view')
        admit(h, row, status=66, stable=True)
        admit(h, row, state='view', exact=True)
        h.export('s', initial)
        h.step('patch.take', a='view', label='patch', arg=19, data=b'model-admission\0receipt')
        h.step('patch.export', a='patch', expect={'data_hex': patch_bytes(writes, reads, scans, 19, b'model-admission\0receipt').hex()})
        h.step('patch.current', a='patch', b='concurrent', expect={'result': 1})
        h.put('concurrent', candidate_prefix + 'late', None)
        h.step('patch.current', a='patch', b='concurrent', expect={'result': 0})
        h.step('state.remove', a='concurrent', key=candidate_prefix + 'late')
        h.step('patch.current', a='patch', b='concurrent', expect={'result': 1})
        h.step('patch.apply', a='patch', b='s')
        h.export('s', admitted)
        h.step('state.root', a='s')
        admit(h, row, status=1045, stable=True)
        finish(h)

    row = by_name['zero-base']
    initial, admitted = row['state'], row['admitted_state']
    update_key = next(key for key in admitted if key.startswith('linear-update-v3:'))
    candidate_prefix = next(key[:-4] for key in admitted if key.endswith(':meta') and key not in initial)
    variants = [
        ('wrong-update-before-missing-model', dict(initial, **{update_key: None}), 1043),
        ('typed-update-collision', dict(initial, **{update_key: dict(admitted[update_key], round=1.0)}), 1043),
        ('matching-update-before-missing-model', dict(initial, **{update_key: admitted[update_key]}), 205),
        ('matching-update-invalid-model', dict(admitted, **{candidate_prefix + 'meta': None}), 206),
        ('matching-update-dual-namespace', dict(admitted, **{candidate_prefix.replace('v3:', 'v2:') + 'extra': None}), 204),
        ('preexisting-identical-model', {key: value for key, value in admitted.items() if key != update_key}, 0),
        ('preexisting-model-invalid-metadata', {key: (None if key == candidate_prefix + 'meta' else value)
            for key, value in admitted.items() if key != update_key}, 206),
        ('preexisting-model-invalid-chunk', {key: ('A' + value[1:] if key == candidate_prefix + '00' else value)
            for key, value in admitted.items() if key != update_key}, 207),
    ]
    for name, state, status in variants:
        for use_view in (False, True):
            h = History('admit-collision-' + name + ('-view' if use_view else '-state'))
            h.state('s', state)
            target = 's'
            if use_view:
                h.step('view.new', a='s', label='view')
                target = 'view'
            admit(h, row, state=target, status=status, exact=status == 0)
            if use_view:
                h.export('s', state)
                h.step('patch.take', a='view', label='patch')
                h.step('patch.export', a='patch')
                h.step('patch.apply', a='patch', b='s')
            h.export('s', admitted if status == 0 else state)
            if status:
                admit(h, row, status=status, stable=True)
            finish(h)

    # Original store_model scans only the selected v3 namespace before writes.
    # A v2-only row is not an observed conflict until a later load sees both.
    for use_view in (False, True):
        old_key = candidate_prefix.replace('v3:', 'v2:') + 'retained'
        state = dict(initial, **{old_key: None})
        expected = dict(admitted, **{old_key: None})
        h = History('admit-v2-only-original-store-order-' + ('view' if use_view else 'state'))
        h.state('s', state)
        target = 's'
        if use_view:
            h.step('state.clone', a='s', label='concurrent')
            h.step('view.new', a='s', label='view')
            target = 'view'
        admit(h, row, state=target, exact=True)
        if use_view:
            h.export('s', state)
            h.step('patch.take', a='view', label='patch')
            h.step('patch.export', a='patch')
            h.put('concurrent', old_key, 1)
            h.step('patch.current', a='patch', b='concurrent', expect={'result': 1})
            h.step('patch.apply', a='patch', b='s')
        h.export('s', expected)
        admit(h, row, status=204, stable=True)
        h.export('s', expected)
        finish(h)

    context = bytes.fromhex(row['context_hex'])
    witness = bytes.fromhex(row['witness_hex'])
    broken_state = dict(initial)
    broken_state.pop('model:current')
    bad_version = bytearray(witness); bad_version[0] = 0
    bad_family = bytearray(witness); bad_family[10] ^= 1
    variants = [
        ('wire-before-round-family-parent', bytes(bad_version), 0, 1012),
        ('round-before-family-parent', bytes(bad_family), 0, 1044),
        ('family-before-parent', bytes(bad_family), 128, 1040),
        ('parent-after-preflight', witness, 128, 200),
    ]
    for name, wire, at, status in variants:
        h = History('admit-order-' + name)
        h.state('s', broken_state)
        h.step('view.new', a='s', label='view')
        admit(h, row, state='view', status=status, payload=context + wire, at=at)
        admit(h, row, state='view', status=status, payload=context + wire, at=at, stable=True)
        h.step('patch.take', a='view', label='patch')
        reads = {'model:current': ABSENT} if status == 200 else {}
        h.step('patch.export', a='patch', expect={'data_hex': patch_bytes({}, reads, {}, 0, b'').hex()})
        h.export('s', broken_state)
        finish(h)

    h = History('admit-original-round-boundaries')
    h.state('s', initial)
    for at in (0, 127, 256, (1 << 64) - 1):
        admit(h, row, at=at, status=1044, stable=True)
    admit(h, row, at=255)
    h.export('s', admitted)
    maximum = by_name['max-round']
    h.state('maximum', maximum['state'])
    admit(h, maximum, state='maximum', at=(1 << 64) - 1, status=1044, stable=True)
    h.export('maximum', maximum['state'])
    finish(h)

    # A decoded first operation may be noncanonical, but a later malformed
    # extent/header is rejected by decode before encode checks any operation.
    pair = bytearray(bytes.fromhex(by_name['three-targets']['witness_hex']))
    pair[244:246] = b'\0\x80'
    later_rank = 242 + 522 + 1
    pair[later_rank] = 0
    h = History('admit-decoder-precedence-and-no-writes')
    h.state('s', initial)
    admit(h, row, status=1014, payload=context + pair, stable=True)
    pair[later_rank] = 1
    admit(h, row, status=1011, payload=context + pair[:-1], stable=True)
    admit(h, row, status=1013, payload=context + pair, stable=True)
    h.export('s', initial)
    finish(h)

    refusals = []
    for name, index, status in (('parent-reference', 42, 1041), ('parent-artifact', 74, 1041),
                                ('candidate', 106, 1042), ('update', 138, 1042), ('contribution', 170, 1042)):
        changed = bytearray(witness); changed[index] ^= 1
        refusals.append((name, context + changed, status, False))
    for name, index in (('network', 0), ('parameters', 32), ('sender', 96)):
        changed = bytearray(context); changed[index] ^= 1
        refusals.append((name, changed + witness, 1042, False))
    changed = bytearray(witness); changed[244:246] = b'\xff\x7f'; changed[250:252] = b'\xff\x7f'
    refusals.append(('delta-range', context + changed, 1031, False))
    changed = bytearray(witness); changed[244:246] = b'\0\0'
    refusals.append(('noop-operation', context + changed, 1033, False))
    changed = bytearray(witness[:242]); changed[7] = 0
    refusals.append(('noop-model', context + changed, 1034, False))
    ranged = by_name['range-parent']
    changed = bytearray.fromhex(ranged['witness_hex']); changed[242] = 0
    refusals.append(('model-range', bytes.fromhex(ranged['context_hex']) + changed, 1032, True))
    for use_view in (False, True):
        h = History('admit-binding-and-numeric-refusals-' + ('view' if use_view else 'state'))
        h.state('s', initial); h.state('range', ranged['state'])
        if use_view:
            h.step('view.new', a='s', label='view')
            h.step('view.new', a='range', label='range-view')
        for _, payload, status, is_range in refusals:
            target = ('range-view' if use_view else 'range') if is_range else ('view' if use_view else 's')
            admit(h, ranged if is_range else row, state=target, payload=payload, status=status)
            admit(h, ranged if is_range else row, state=target, payload=payload, status=status, stable=True)
        if use_view:
            for view in ('view', 'range-view'):
                h.step('patch.take', a=view, label='patch-' + view)
                h.step('patch.export', a='patch-' + view)
        h.export('s', initial); h.export('range', ranged['state'])
        finish(h)
    return result
