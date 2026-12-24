"""Bind a new Rust custody entry to the unchanged qualified native runtime."""
from pathlib import Path
import argparse
import json
import shutil

from hia.platform.build import new_output
from hia.platform.worker_private_manual_continuation_v4 import build as manual_build
from .derive import boundary

HERE = Path(__file__).resolve().parent
ROOT = manual_build.ROOT
identity, save = manual_build.identity, manual_build.save


def sources():
    names = set(manual_build.sources())
    names.update(p.relative_to(ROOT).as_posix() for p in HERE.rglob('*')
                 if p.is_file() and '__pycache__' not in p.parts)
    wrapper = 'hia/tests/test_worker_private_automatic_continuation_v5.py'
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


def build(output):
    out = new_output(Path(output))
    if (HERE / 'rust_boundary.rs').read_bytes() != boundary():
        raise ValueError('Automatic v5 boundary differs from its checked derivation')
    before = sources()
    save(out / 'source-before.json', before)
    for name in before:
        target = out / 'source' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    library, dependency = manual_build.build(out / 'runtime')
    artifact_before = identity(library)
    inspection = manual_build.inspect_product(library, out / 'runtime/automatic/custody/v2')
    after = sources()
    save(out / 'source-after.json', after)
    if before != after or identity(library) != artifact_before:
        raise ValueError('Automatic v5 source or unchanged native runtime changed')
    proof = {'schema': 'trnm.worker-private-automatic-continuation-build.v5',
             'status': 'PASS', 'source_inputs': before, 'source_after': after,
             'dependency': dependency, 'inspection': inspection, 'artifact': artifact_before,
             'native_runtime_reused_byte_exact': True,
             'new_native_business_code': False, 'new_native_protocol': False,
             'versioned_rust_entry': 'Owner::prepare_automatic_v5',
             'real_poison_error_guard_retained': True,
             'legacy_entries_use_rust_custodian': False,
             'allocator_equivalence': False, 'whole_worker_native': False,
             'production_activation': False, 'semantic_qualification_by_this_build': False}
    save(out / 'build.json', proof)
    return library, proof


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    library, proof = build(args.output)
    print(json.dumps({'status': proof['status'], 'artifact': str(library), **identity(library)}))
