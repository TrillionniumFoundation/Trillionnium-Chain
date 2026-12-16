"""Derive V25 reconciliation without changing frozen predecessor units."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]


def derive():
    helper = ROOT / 'hia/platform/model_state_owner/authoring/structured_ssa.py'
    if hashlib.sha256(helper.read_bytes()).hexdigest() != '5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e':
        raise ValueError('Frozen structured SSA author changed')
    spec = importlib.util.spec_from_file_location('v25_structured_ssa', helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.compile_source((HERE / 'authoring/terminal.dsl.py').read_text(), {},
                                 program='trnm_generation_witness_owned_transport_terminal_v25')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    value = derive()
    path = HERE / 'terminal.hepta'
    if args.check:
        if path.read_text() != value:
            raise ValueError('Authored terminal HIA source changed')
    else:
        path.write_text(value)
    print(json.dumps({'mode': 'check' if args.check else 'write', 'bytes': len(value.encode()),
                      'sha256': hashlib.sha256(value.encode()).hexdigest()}, sort_keys=True))
