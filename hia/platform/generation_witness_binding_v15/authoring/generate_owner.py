"""Derive exact text; HIA Core admission and native execution remain separate."""
import argparse
import ast
import hashlib
import importlib.util
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]


def identity(body):
    return {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}


def derive():
    captures = json.loads((HERE / 'frozen-inputs.json').read_text())['original_sources']
    original = (ROOT / 'trillionnium/crates/trnm-pon-node/src/pq_rollback_witness.rs').read_bytes()
    assert identity(original) == captures['trillionnium/crates/trnm-pon-node/src/pq_rollback_witness.rs']
    match = re.search(r'(?m)^const GENERATION_BINDING_DOMAIN: &\[u8\] = (b".*");$', original.decode())
    assert match, 'Original generation domain is absent'
    domain = ast.literal_eval(match.group(1))
    assert isinstance(domain, bytes) and len(domain) == 51 and domain.endswith(b'\0')
    helper = ROOT / 'hia/platform/model_state_owner/authoring/structured_ssa.py'
    assert identity(helper.read_bytes()) == captures['hia/platform/model_state_owner/authoring/structured_ssa.py']
    spec = importlib.util.spec_from_file_location('generation_binding_v15_structured_ssa', helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    api = {}
    for relative, names in [
        ('src/crypto/pq_frame.hepta', ['pf_key_id']),
        ('src/crypto/sha512_stream.hepta', ['s512_init', 's512_update_work', 's512_final']),
    ]:
        signatures = module.signatures((ROOT / 'hia' / relative).read_text())
        api.update({name: signatures[name] for name in names})
    raw = (HERE / 'authoring/binding.dsl.py').read_text()
    replacements = {
        'REQUEST_MAGIC': int.from_bytes(b'GWB15V1\0', 'little'),
        'RESPONSE_MAGIC': int.from_bytes(b'GWB15R1\0', 'little'),
        'DOMAIN_SIZE': len(domain), 'CANONICAL_SIZE': len(domain) + 8 + 64 + 1974 * 2,
    }
    for name, value in replacements.items():
        raw = raw.replace(name, str(value))
    domain_body = ['def gb15_domain(w: mutbuf) -> u64:']
    domain_body += [f'    store_byte(w, {4096 + index}, {byte})' for index, byte in enumerate(domain)]
    domain_body.append(f'    return {len(domain)}')
    raw += '\n\n' + '\n'.join(domain_body) + '\n'
    rendered = module.compile_source(raw, api, program='trnm_generation_witness_binding_v15')
    return rendered, {
        'schema': 'trnm.generation-witness-binding-semantic-core.v15',
        'source': 'platform/generation_witness_binding_v15/owner.hepta',
        'original_domain_hex': domain.hex(), 'original_domain_bytes': len(domain),
        'canonical_bytes': replacements['CANONICAL_SIZE'],
        'output_bytes': 8192, 'scratch_bytes': 131328,
        'request_magic_hex': b'GWB15V1\0'.hex(), 'response_magic_hex': b'GWB15R1\0'.hex(),
        'binding_request': {'opcode': 0, 'generation_be64': 16, 'context_64': 24,
                            'witness_length_le64': 88, 'writer_length_le64': 96, 'spki_bytes': 104},
        'writer_pin_request': {'opcode': 1, 'bytes': 80, 'bound_writer_id_32': 16, 'custody_writer_id_32': 48},
        'response': {'opcode_le64': 8, 'canonical_length_le64': 16, 'binding_sha512_64': 24,
                     'witness_id_32': 88, 'writer_id_32': 120, 'canonical': 152},
        'status': {'success': 0, 'wire': 100, 'context_or_generation': 101, 'witness_der': 102,
                   'writer_der': 103, 'identity_separation': 104, 'writer_pin': 105,
                   'primitive': 106, 'abi_capacity': 109},
        'native_constructor_authentication_retired': False,
        'verifier_expansion_and_custody_retained': True,
        'independent_authority_pin_retained': True,
        'whole_chain_native': False, 'production_activation': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    rendered, contract = derive()
    source = HERE / 'owner.hepta'
    contract_path = HERE / 'contract.json'
    contract_text = json.dumps(contract, indent=2, sort_keys=True) + '\n'
    if args.check:
        assert source.read_text() == rendered
        assert contract_path.read_text() == contract_text
    else:
        if source.exists() or contract_path.exists():
            raise FileExistsError('Preserve prior authoring outputs; select a new attempt explicitly')
        source.write_text(rendered)
        contract_path.write_text(contract_text)
    print(json.dumps({'mode': 'check' if args.check else 'write', 'functions': rendered.count('\nfn '),
                      'owner': identity(rendered.encode()), 'canonical_bytes': contract['canonical_bytes'],
                      'native_execution': False}))


if __name__ == '__main__':
    main()
