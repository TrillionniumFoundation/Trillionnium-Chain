"""Author the complete original Event Borsh validator in HIA."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
AUTHOR = 'hia/platform/model_state_owner/authoring/structured_ssa.py'
AUTHOR_SHA256 = '5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e'


def derive(reference_root):
    author = Path(reference_root).resolve(strict=True) / AUTHOR
    if hashlib.sha256(author.read_bytes()).hexdigest() != AUTHOR_SHA256:
        raise ValueError('The pinned HIA authoring translator changed')
    spec = importlib.util.spec_from_file_location('v32_codec_structured_ssa', author)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.compile_source((HERE / 'authoring/codec.dsl.py').read_text(), {},
                                 program='trnm_generation_event_codec_v32')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-root', required=True, type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = derive(args.reference_root).encode()
    path = HERE / 'codec.hepta'
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError('The HIA Event codec differs from its authoring source')
    else:
        path.write_bytes(raw)
    print(json.dumps({'source': str(path), 'bytes': len(raw),
                      'sha256': hashlib.sha256(raw).hexdigest(),
                      'original_rust_compared': False, 'native_execution_qualified': False}))


if __name__ == '__main__':
    main()
