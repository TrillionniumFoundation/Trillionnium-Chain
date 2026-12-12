"""Generate fixed JSON writers and a standalone HIA native freeze component.

The selected SHA-256 helpers are copied byte-for-byte from their Core-admitted
original component. Qualification separately binds and rechecks that source.
Nothing in this authoring script executes during native evaluation freezing.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, os.environ['HIA_TOOLCHAIN_ROOT'])
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source, signatures
from hia.platform.execution_state.build import declarations
from hepta.hia_agent_assembly import assemble_program


def literal(name, raw):
    lines = [f'def {name}(w: mutbuf, position: u64) -> u64:']
    for at in range(0, len(raw), 8):
        part = raw[at:at + 8]
        lines.append(f'    mf_word(w, position + {at}, {int.from_bytes(part, "little")}, {len(part)})')
    lines.append(f'    return position + {len(raw)}\n')
    return '\n'.join(lines)


def templates():
    literals = []
    def text(raw):
        name = 'mf_literal_' + str(len(literals))
        literals.append(literal(name, raw.encode('ascii')))
        return f'    p = {name}(w, p)'
    # These keys have the exact serde_json::Map order of the original Value.
    fields = {
        'adoption_start': 'mf_uint(w, p, start + 56)',
        'artifact': ('input', 264), 'author': ('string', 328),
        'candidate': ('input', 232), 'candidate_end': 'mf_uint(w, p, start + 15)',
        'commit_end': 'mf_uint(w, p, start + 31)', 'components_root': ('input', 296),
        'dataset': ('input', 200), 'disqualified_at_freeze': 'mf_array(r, w, p, 1)',
        'family': ('input', 136), 'generation': 'mf_uint(w, p, tr_read(r, 8) // 128)',
        'generation_context': ('work', 1728),
        'identity_scope': 'controlled-development-keys; common administration possible',
        'independent_governance_accepted': False,
        'max_score': 'mf_uint(w, p, tr_read(r, 16))',
        'model_and_task_contract': ('input', 168), 'network': ('input', 72),
        'objective_model_quality': False, 'parameters': ('input', 104),
        'parent': ('string', 392), 'profile': 'native-public-evaluation-quorum-dev-v2',
        'quorum': 'mf_uint(w, p, (2 * mf_count(r, 0) + 2) // 3)',
        'reveal_end': 'mf_uint(w, p, start + 47)',
        'review_policy': 'native-replay-quorum-and-record-only-appeals-v2',
        'roster': 'mf_array(r, w, p, 0)', 'schema': 'pon-native-frozen-evaluation-v2',
        'start': 'mf_uint(w, p, start)',
    }
    lines = ['def mf_plan(r: readbuf, w: mutbuf, p: u64) -> u64:',
             '    start = tr_read(r, 8) // 128 * 128']
    for i, (key, value) in enumerate(sorted(fields.items())):
        prefix = ('{' if i == 0 else ',') + json.dumps(key) + ':'
        if isinstance(value, tuple):
            lines.append(text(prefix + '"'))
            kind, source = value
            call = {'input': f'mf_hex_input(r, w, {source}, p)',
                    'work': f'mf_hex_work(w, {source}, p)',
                    'string': f'mf_copy_input(r, w, {source}, p, 64)'}[kind]
            lines.append('    p = ' + call); lines.append(text('"'))
        elif isinstance(value, str) and value.startswith('mf_'):
            lines.append(text(prefix)); lines.append('    p = ' + value)
        else:
            lines.append(text(prefix + json.dumps(value, separators=(',', ':'))))
    lines.append(text('}')); lines.append('    return p\n')
    result = ['def mf_result(w: mutbuf, size: u64) -> u64:', '    p = 8192',
              text('{"closed":null,"plan":'),
              '    p = mf_copy_work(w, 4096, p, size)',
              text(',"record_counts":{"appeals":0,"commits":0,"conflicts":0,"reveals":0},"round":"'),
              '    p = mf_hex_work(w, 1760, p)', text('","storage_revision":3}'),
              '    return p\n']
    for name, domain in (('mf_generation_domain', b'native-public-evaluation-generation-v2'),
                         ('mf_round_domain', b'native-public-evaluation-round-v2')):
        literals.append(literal(name, b'TRNM-PON1\0' + struct.pack('<H', len(domain)) + domain))
    return '\n'.join((*literals, '\n'.join(lines), '\n'.join(result)))


def generate():
    sha_path = ROOT / 'hia/src/crypto/sha256_stream.hepta'
    original = sha_path.read_bytes()
    assemble_program(original)
    functions = declarations(original)
    api = signatures(original.decode())
    api.pop('f0')
    own = compile_source((HERE / 'controller.py').read_text() + '\n' + templates(),
                         api, program='trnm_model_evaluation_freeze_v1').encode()
    own_names = set(declarations(own))
    selected = set()
    pending = {n.decode() for n in re.findall(rb'"function":"([A-Za-z_][A-Za-z_0-9]*)"', own)} - own_names
    while pending:
        name = pending.pop()
        if name in selected:
            continue
        if name not in functions:
            raise ValueError('Unknown native helper: ' + name)
        selected.add(name)
        pending.update({n.decode() for n in re.findall(rb'"function":"([A-Za-z_][A-Za-z_0-9]*)"', functions[name])} - selected - own_names)
    combined = own + b''.join(functions[n] for n in sorted(selected))
    assemble_program(combined)
    return combined, {'schema': 'trnm.model-evaluation-freeze-authoring.v1',
                      'source_sha256': hashlib.sha256(combined).hexdigest(),
                      'sha256_helpers_source': 'hia/src/crypto/sha256_stream.hepta',
                      'sha256_helpers_source_sha256': hashlib.sha256(original).hexdigest(),
                      'selected_helpers': sorted(selected), 'bytes': len(combined)}


if __name__ == '__main__':
    target = Path(sys.argv[1]).absolute()
    target.mkdir(mode=0o700)
    raw, receipt = generate()
    (target / 'freeze.hepta').write_bytes(raw)
    (target / 'authoring.json').write_text(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
    print(json.dumps(receipt, sort_keys=True))
