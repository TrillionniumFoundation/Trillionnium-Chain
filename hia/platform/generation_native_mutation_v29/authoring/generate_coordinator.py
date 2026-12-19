"""Author the HIA mutation state machine, retaining the original hash functions."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
HELPER_SHA256 = '5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e'
DEPENDENCIES = [
    {'source': 'src/crypto/sha512_arena.hepta', 'functions': [
        'sha512_arena', 'sha512_padding_byte', 'sha512_rotr64', 'sha512_work_load64',
        'sha512_work_store64', 'sha512_state_init', 'sha512_compress', 'sha512_load64', 'sha512_store64']},
    {'source': 'src/service_settlement/generation_recovery_checkpoint_v3.hepta',
     'functions': ['generation_recovery_checkpoint_prefix']},
]


def derive():
    helper = ROOT / 'hia/platform/model_state_owner/authoring/structured_ssa.py'
    if hashlib.sha256(helper.read_bytes()).hexdigest() != HELPER_SHA256:
        raise ValueError('Frozen textual authoring helper changed')
    spec = importlib.util.spec_from_file_location('v22_coordinator_authoring', helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    api = {}
    for row in DEPENDENCIES:
        signatures = module.signatures((ROOT / 'hia' / row['source']).read_text())
        api.update({name: signatures[name] for name in row['functions']})
    source = module.compile_source((HERE / 'coordinator.dsl.py').read_text(), api,
                                   program='trnm_generation_owned_mutation_coordinator_v22')
    return source.encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = derive()
    path = HERE.parent / 'coordinator.hepta'
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError('V22 coordinator differs from its HIA authoring')
    else:
        path.write_bytes(raw)
    print(json.dumps({'status': 'PASS', 'bytes': len(raw),
                      'sha256': hashlib.sha256(raw).hexdigest()}, sort_keys=True))


if __name__ == '__main__':
    main()
