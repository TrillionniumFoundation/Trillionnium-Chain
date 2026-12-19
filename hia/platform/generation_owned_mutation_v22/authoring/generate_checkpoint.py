"""Generate the V22 HIA publication gate for the frozen V11 checkpoint stage."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
HELPER_SHA256 = '5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e'


def derive():
    helper = ROOT / 'hia/platform/model_state_owner/authoring/structured_ssa.py'
    if hashlib.sha256(helper.read_bytes()).hexdigest() != HELPER_SHA256:
        raise ValueError('Frozen textual authoring helper changed')
    spec = importlib.util.spec_from_file_location('v22_checkpoint_authoring', helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.compile_source((HERE / 'checkpoint.dsl.py').read_text(), {},
                                 program='trnm_generation_owned_mutation_checkpoint_v22').encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = derive()
    path = HERE.parent / 'checkpoint.hepta'
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError('V22 checkpoint gate differs from its authoring')
    else:
        with path.open('xb') as stream:
            stream.write(raw)
    print(json.dumps({'status': 'PASS', 'bytes': len(raw),
                      'sha256': hashlib.sha256(raw).hexdigest()}, sort_keys=True))


if __name__ == '__main__':
    main()
