"""Author private HIA pin admission; no hosted runtime admission implementation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'model_state_owner/authoring'))
sys.path.insert(0, os.environ['HIA_TOOLCHAIN_ROOT'])
from structured_ssa import compile_source
from hepta.hia_agent_assembly import assemble_program


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    constants = {
        'ADMISSION_MAGIC': int.from_bytes(b'GWA17V1\0', 'little'),
        'BINDING_RESPONSE_MAGIC': int.from_bytes(b'GWB15R1\0', 'little'),
    }
    authored = (HERE / 'admission.dsl.py').read_text()
    for name, value in constants.items():
        authored = authored.replace(name, str(value))
    raw = compile_source(authored, {},
                         program='trnm_generation_witness_constructor_admission_v17').encode()
    checked = assemble_program(raw)
    path = HERE.parent / 'admission.hepta'
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError('Frozen admission Core differs from structured authoring')
    else:
        with path.open('xb') as stream:
            stream.write(raw)
    print(json.dumps({'status': 'PASS', 'source_bytes': len(raw),
                      'source_sha256': hashlib.sha256(raw).hexdigest(),
                      'functions': len(checked.as_dict()['functions']),
                      'native_authority_provenance_supplied_by_caller': True}, sort_keys=True))


if __name__ == '__main__':
    main()
