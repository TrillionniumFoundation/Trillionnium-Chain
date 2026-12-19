"""Generate the HIA classifier for the established private close ownership ABI."""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'model_state_owner/authoring'))
sys.path.insert(0, os.environ['HIA_TOOLCHAIN_ROOT'])
from structured_ssa import compile_source
from hepta.hia_agent_assembly import assemble_program


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = compile_source((HERE / 'cleanup.dsl.py').read_text(), {},
                         program='trnm_generation_recoverable_owner_cleanup_v20').encode()
    program = assemble_program(raw).as_dict()
    path = HERE.parent / 'cleanup.hepta'
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError('V20 cleanup classifier differs from its actual authoring')
    else:
        with path.open('xb') as stream:
            stream.write(raw)
    print(json.dumps({'status': 'PASS', 'source_bytes': len(raw),
                      'source_sha256': hashlib.sha256(raw).hexdigest(),
                      'functions': len(program['functions'])}, sort_keys=True))


if __name__ == '__main__':
    main()
