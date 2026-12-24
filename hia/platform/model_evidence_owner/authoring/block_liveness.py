"""Project unused block parameters while preserving every operation and CFG edge.

This is a source authoring transformation, not a change to the pinned compiler.
It does not remove an argument's defining instruction, even if that instruction
has no remaining result use. Calls, loads, stores, checked arithmetic, traps and
their evaluation order are preserved exactly.
"""
from __future__ import annotations
import copy
import hashlib
import json


def identity(raw: bytes) -> dict:
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def edges(term: dict) -> list[dict]:
    if term['op'] == 'jump':
        if set(term) != {'op', 'target', 'args'}:
            raise ValueError('Unsupported jump fields')
        return [term]
    if term['op'] == 'branch':
        if set(term) != {'op', 'cond', 'then', 'else'}:
            raise ValueError('Unsupported branch fields')
        result = [term['then'], term['else']]
        if any(set(edge) != {'target', 'args'} for edge in result):
            raise ValueError('Unsupported branch edge fields')
        return result
    if term['op'] == 'ret':
        if set(term) != {'op', 'values'}:
            raise ValueError('Unsupported return fields')
        return []
    raise ValueError('Unsupported terminator: '+str(term.get('op')))


def direct_uses(block: dict) -> set[str]:
    used = {value for operation in block['ops'] for value in operation['args']}
    term = block['term']
    edges(term)
    if term['op'] == 'branch':
        used.add(term['cond'])
    elif term['op'] == 'ret':
        used.update(term['values'])
    if any(not isinstance(value, str) for value in used):
        raise ValueError('Non-symbolic source operand')
    return used


def live_parameters(function: dict) -> dict[str, list[int]]:
    blocks = {block['id']: block for block in function['blocks']}
    if len(blocks) != len(function['blocks']) or function['entry'] not in blocks:
        raise ValueError('Invalid source block identity')
    locations = {}
    needed = {}
    for name, block in blocks.items():
        locations[name] = {row['name']: i for i, row in enumerate(block['params'])}
        if len(locations[name]) != len(block['params']):
            raise ValueError('Repeated source block parameter')
        needed[name] = {locations[name][value] for value in direct_uses(block)
                        if value in locations[name]}
        for edge in edges(block['term']):
            if edge['target'] not in blocks or len(edge['args']) != len(blocks[edge['target']]['params']):
                raise ValueError('Invalid complete source edge')
    # External function arguments and the entry signature never change.
    needed[function['entry']] = set(range(len(blocks[function['entry']]['params'])))
    changed = True
    while changed:
        changed = False
        for name, block in blocks.items():
            for edge in edges(block['term']):
                for index in tuple(needed[edge['target']]):
                    operand = edge['args'][index]
                    if operand in locations[name]:
                        parameter = locations[name][operand]
                        if parameter not in needed[name]:
                            needed[name].add(parameter)
                            changed = True
    return {name: sorted(indices) for name, indices in needed.items()}


def verify_projection(original: dict, projected: dict) -> dict:
    """Verify the actual projection independently of liveness computation.

    A retained operation may read only retained block parameters or its original
    preceding definitions. The unchanged Core verifier checks complete SSA,
    types and ownership after this structural proof.
    """
    if set(original) != set(projected) or any(original[k] != projected[k] for k in original if k != 'functions'):
        raise ValueError('Program metadata changed')
    if len(original['functions']) != len(projected['functions']):
        raise ValueError('Function inventory changed')
    functions = []
    removed_count = 0
    for before, after in zip(original['functions'], projected['functions'], strict=True):
        if set(before) != set(after) or any(before[k] != after[k] for k in before if k != 'blocks'):
            raise ValueError('Function ABI, identity or effects changed')
        if len(before['blocks']) != len(after['blocks']):
            raise ValueError('Control flow block inventory changed')
        maps = {}
        rows = []
        for left, right in zip(before['blocks'], after['blocks'], strict=True):
            if set(left) != set(right) or any(left[k] != right[k] for k in left if k not in ('params', 'term')):
                raise ValueError('Operation bytes/order or block identity changed')
            old = left['params']; kept = []; position = 0
            for parameter in right['params']:
                while position < len(old) and old[position] != parameter:
                    position += 1
                if position == len(old):
                    raise ValueError('Block parameter is changed or reordered')
                kept.append(position); position += 1
            if left['id'] in maps:
                raise ValueError('Repeated block in projected graph')
            maps[left['id']] = kept
            removed = [row for i, row in enumerate(old) if i not in kept]
            if left['id'] == before['entry'] and removed:
                raise ValueError('External entry parameter removed')
            remaining_uses = direct_uses(right)
            for edge in edges(right['term']):
                remaining_uses.update(edge['args'])
            if any(row['name'] in remaining_uses for row in removed):
                raise ValueError('Removed block parameter is still read')
            removed_count += len(removed)
            rows.append({'block': left['id'], 'kept_indices': kept,
                         'before_params': old, 'after_params': right['params'],
                         'removed_params': removed})
        for left, right in zip(before['blocks'], after['blocks'], strict=True):
            expected = copy.deepcopy(left['term'])
            for edge in edges(expected):
                if edge['target'] not in maps:
                    raise ValueError('Projected edge has unknown target')
                edge['args'] = [edge['args'][i] for i in maps[edge['target']]]
            if expected != right['term']:
                raise ValueError('Control flow, condition, return or retained edge argument changed')
        functions.append({'function': before['name'], 'blocks': rows,
                          'original_graph': identity(canonical(before)),
                          'projected_graph': identity(canonical(after))})
    return {'schema': 'trnm.hia.block-parameter-projection.v1', 'status': 'PASS',
            'removed_block_parameters': removed_count,
            'operations_removed': 0, 'operations_reordered': False,
            'function_abi_changed': False, 'control_flow_changed': False,
            'defining_instructions_retained': True, 'functions': functions}


def project(program: dict) -> tuple[dict, dict]:
    result = copy.deepcopy(program)
    for original, projected in zip(program['functions'], result['functions'], strict=True):
        kept = live_parameters(original)
        for block in projected['blocks']:
            block['params'] = [block['params'][i] for i in kept[block['id']]]
            for edge in edges(block['term']):
                edge['args'] = [edge['args'][i] for i in kept[edge['target']]]
    return result, verify_projection(program, result)


def transform(source: bytes) -> tuple[bytes, dict]:
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    original = assemble_program(source).as_dict()
    projected, receipt = project(original)
    raw = render_assembly(projected).encode()
    admitted = assemble_program(raw).as_dict()
    if admitted != projected:
        raise ValueError('Projected source does not reconstruct the proven graph')
    verify_projection(original, admitted)
    return raw, {**receipt, 'original_source': identity(source),
                 'projected_source': identity(raw), 'core_admission': 'PASS',
                 'pinned_compiler_modified': False}
