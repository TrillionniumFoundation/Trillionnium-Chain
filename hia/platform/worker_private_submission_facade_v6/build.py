"""Bind the safe facade to the unchanged complete HIA runtime and live factories."""
from pathlib import Path
import argparse
import json
import shutil

from hia.platform.build import new_output
from hia.platform.worker_private_automatic_continuation_v5 import build as automatic_build

HERE = Path(__file__).resolve().parent
ROOT = automatic_build.ROOT
identity, save = automatic_build.identity, automatic_build.save


def sources():
    names = set(automatic_build.sources())
    names.update(p.relative_to(ROOT).as_posix() for p in HERE.rglob('*')
                 if p.is_file() and '__pycache__' not in p.parts)
    names.update({
        'hia/platform/worker_private_pending_error_bridge/adapter.rs',
        'hia/platform/worker_private_manual_pending_error_bridge/adapter.rs',
        'hia/platform/worker_private_automatic_poison_error_bridge/adapter.rs',
        'hia/platform/worker_private_automatic_submission_v2/serde_error.rs',
    })
    wrapper = 'hia/tests/test_worker_private_submission_facade_v6.py'
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


def build(output):
    out = new_output(Path(output))
    before = sources()
    save(out / 'source-before.json', before)
    for name in before:
        target = out / 'source' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    library, dependency = automatic_build.build(out / 'runtime')
    artifact = identity(library)
    after = sources()
    save(out / 'source-after.json', after)
    if before != after or identity(library) != artifact:
        raise ValueError('Facade source or native runtime changed across build')
    proof = {'schema': 'trnm.worker-private-submission-facade-build.v6',
             'status': 'PASS', 'source_inputs': before, 'source_after': after,
             'dependency': dependency, 'artifact': artifact,
             'inspection': dependency['inspection'],
             'native_protocol_changed': False, 'new_native_business_code': False,
             'whole_worker_native': False, 'production_activation': False,
             'legacy_entries_use_rust_custodian': False,
             'semantic_qualification_by_this_build': False}
    save(out / 'build.json', proof)
    return library, proof


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    library, proof = build(args.output)
    print(json.dumps({'status': proof['status'], 'artifact': str(library), **identity(library)}))
