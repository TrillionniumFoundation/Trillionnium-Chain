"""Bind frozen native protocol owners and every new typed-adapter source."""
import hashlib
import json
from pathlib import Path
from hia.platform.generation_witness_constructor_v17.binding import bind_sources as constructor_sources

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink() and path.resolve(strict=True) == path,
         'Canonical actual regular input required: ' + str(path))
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def bind_sources():
    inputs = constructor_sources()
    lineage = json.loads((HERE / 'source-inputs.json').read_bytes())
    need(lineage['schema'] == 'trnm.generation-witness-owned-transport-source.v25',
         'Wrong typed owned source schema')
    for name, expected in lineage['frozen_sources'].items():
        path = ROOT / name
        need(identity(path) == expected, 'Frozen protocol/typed unit changed: ' + name)
        raw = path.read_bytes()
        need(path not in inputs or inputs[path] == raw, 'Frozen native source overlap changed')
        inputs[path] = raw
    components = ROOT / 'hia/components.json'
    manifest = json.loads(components.read_bytes())
    fragment = json.loads((HERE / 'component-fragment.json').read_bytes())
    need(manifest['schema'] == 'trnm.hia.component-includes.v1'
         and all(manifest['includes'].get(name) == value for name, value in fragment.items()),
         'The owned typed transport HIA include closure is not registered')
    additions = ROOT / 'config/hia-migration-additions-v2.json'
    inventory = json.loads(additions.read_bytes())
    foundation = json.loads((HERE / 'foundation-fragment.json').read_bytes())
    need([row for row in inventory['native_foundations'] if row['id'] == foundation['id']] == [foundation]
         and inventory['whole_chain_native'] is False and inventory['production_activation'] is False,
         'The owned typed transport foundation or retained scope differs')
    inputs[components] = components.read_bytes()
    inputs[additions] = additions.read_bytes()
    paths = [p for p in HERE.rglob('*') if p.is_file()]
    paths += [ROOT / 'hia/tests/test_settlement_generation_witness_owned_transport_v25_units.py',
              ROOT / 'hia/tests/rust_generation_witness_owned_transport_v25_reference.rs',
              ROOT / 'hia/tests/native_support.py', ROOT / 'hia/tools/toolchain.py']
    need(not any('__pycache__' in p.parts for p in paths), 'Use actual source without Python bytecode')
    for path in sorted(set(paths)):
        identity(path)
        inputs[path] = path.read_bytes()
    return inputs
