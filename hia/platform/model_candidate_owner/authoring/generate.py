"""Exact-source function selection, entry renaming and identical-helper sharing."""
from __future__ import annotations
from pathlib import Path
from hia.platform.execution_state.build import declarations, identity
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source, signatures
from .emitter import generate as generate_emitter

SHARED = frozenset({'im_decode_at', 'im_graph', 'im_same_digest', 'im_coeffs',
    'im_prefix', 'rac_read_le', 'tr_get', 'tr_put', 'tr_sha_compress',
    'tr_sha_feed_limit', 'tr_sha_final', 'tr_sha_final_limit', 'tr_sha_init',
    'tr_sha_rotr', 'tr_sha_update', 'tr_sha_update_limit', 'tr_sha_update_work',
    'tr_sha_update_work_limit'})
DISPATCH = '''def f0(wire: readbuf, out: mutbuf, scratch: mutbuf) -> u32:
    if length(out) == 7790:
        return mc_load(wire, out, scratch)
    if length(out) == 7886:
        return mc_bind(wire, out, scratch)
    return 103
'''


def rename_entry(body: bytes, name: str) -> bytes:
    if not body.startswith(b'fn f0(') or b'"function":"f0"' in body:
        raise ValueError('Entry is not the exact nonrecursive original f0')
    return body.replace(b'fn f0(', b'fn '+name.encode()+b'(', 1)


def merge_kernel(loader: bytes, binding: bytes) -> tuple[bytes, dict]:
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    functions = {}; shared = {}; aliases = {}
    for image, raw, entry in (('loader', loader, 'mc_load'), ('binding', binding, 'mc_bind')):
        selected = declarations(raw)
        if any(b'"function":"f0"' in body for body in selected.values()):
            raise ValueError('A source graph calls its external entry')
        for name, body in selected.items():
            if name == 'f0':
                renamed = rename_entry(body, entry)
                aliases[entry] = {'source': image, 'original': identity(body), 'renamed': identity(renamed)}
                body, name = renamed, entry
            if name in functions:
                if functions[name] != body:
                    raise ValueError('Shared helper differs byte-for-byte: '+name)
                shared[name] = identity(body)
            else:
                functions[name] = body
    if set(shared) != SHARED:
        raise ValueError('Exact eighteen-helper sharing inventory differs')
    api = signatures(b''.join(functions.values()).decode())
    own = compile_source(DISPATCH, api, 'trnm_model_candidate_kernel_v1').encode()
    combined = own + b''.join(functions[name] for name in sorted(functions))
    checked = assemble_program(combined)
    return render_assembly(checked.as_dict()).encode(), {
        'shared_original_functions': dict(sorted(shared.items())), 'renamed_entries': aliases,
        'private_output_span_selector': {'loader': 7790, 'binding': 7886},
        'unknown_span_status': 103, 'machine_relocations_patched': False,
        'functions': len(checked.as_dict()['functions'])}


def generate(sources: dict[str, bytes], original_emitter: bytes) -> tuple[dict[str, bytes], dict]:
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    functions = declarations(sources['controller'])
    if any(b'"function":"f0"' in body for body in functions.values()):
        raise ValueError('Original controller has a call to its external entry')
    original_entry = functions.pop('f0')
    functions['mc_model'] = rename_entry(original_entry, 'mc_model')
    api = signatures(b''.join(functions.values()).decode())
    authored = (Path(__file__).parent/'controller_source.py').read_text()
    own = compile_source(authored, api, 'trnm_model_candidate_owner_v1').encode()
    if set(declarations(own)).intersection(functions):
        raise ValueError('New controller shadows an original function')
    controller = own + b''.join(functions[name] for name in sorted(functions))
    controller = render_assembly(assemble_program(controller).as_dict()).encode()
    kernel, receipt = merge_kernel(sources['loader'], sources['binding'])
    emitter, literal = generate_emitter(original_emitter)
    emitter = render_assembly(assemble_program(emitter).as_dict()).encode()
    return {'controller': controller, 'kernel': kernel, 'emitter': emitter}, {
        'kernel': receipt, 'controller': {'entry_rename_only': True,
            'original_entry': identity(original_entry), 'renamed_entry': identity(functions['mc_model']),
            'original_functions': {name: identity(body) for name, body in sorted(functions.items())}},
        'adapter_literal': identity(literal), 'unchanged_elf_cap_bytes': 1048576,
        'unchanged_compiler_function_cap': 128}
